"""Local regression checks. Run with python -B scripts/test_repairs.py; no model calls."""

import argparse
from contextlib import ExitStack, redirect_stderr, redirect_stdout
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]


def load_module(name, relative):
    spec = importlib.util.spec_from_file_location(name, ROOT / relative)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


privacy = load_module("privacy_check", "scripts/check_public_repo.py")
runner = load_module("evaluation_runner", "evals/run_eval.py")
compatibility = load_module("compatibility_check", "scripts/check_mcp_compatibility.py")
text_reader = load_module("text_reader", "scripts/read_text.py")


def check_text_reader(root):
    source = root / "reader-input.md"
    section = "## Selected\n中文 source–claim → −1.0\n### Nested\nKeep nested.\n```md\n## Not a heading\n```\n"
    source.write_text("# Record\n" + section + "## Next\nDo not include.\n", encoding="utf-8-sig")
    record = text_reader.read_text(str(source) + "#selected")
    assert record["text"] == section and record["start_line"] == 2 and record["end_line"] == 8
    other = root / "other-cwd"
    other.mkdir()
    with patch.object(text_reader, "ROOT", root):
        assert text_reader.read_text("reader-input.md#selected") == record
        try:
            text_reader.read_text("../outside.md")
        except ValueError:
            pass
        else:
            raise AssertionError("relative path escaped the Skill")
    for target in (str(source) + "#missing", str(source) + "#not-a-heading"):
        try:
            text_reader.read_text(target)
        except ValueError:
            pass
        else:
            raise AssertionError("missing section silently read the whole file")
    completed = subprocess.run(
        [sys.executable, str(ROOT / "scripts/read_text.py"), str(source) + "#selected"],
        cwd=other, capture_output=True, check=True,
    )
    assert completed.stdout.isascii() and json.loads(completed.stdout)[0] == record
    source.write_bytes(b"\xffbroken UTF-8")
    failed = subprocess.run(
        [sys.executable, str(ROOT / "scripts/read_text.py"), str(source)], capture_output=True,
    )
    assert failed.returncode == 2 and not failed.stdout and b"error" in failed.stderr
    source.write_text("## Duplicate\nfirst\n## Duplicate\nsecond\n", encoding="utf-8")
    try:
        text_reader.read_text(str(source) + "#duplicate")
    except ValueError:
        pass
    else:
        raise AssertionError("ambiguous section silently selected")


def check_invalid_metadata():
    original_read = privacy.read_text
    for field in ("checks", "files"):
        for value in (None, "fixture.md", {}, [None], [" "]):
            with patch.object(privacy, "read_text", side_effect=lambda path: (
                json.dumps([{field: value}]) if path.name == "evals.json" else original_read(path)
            )):
                errors = []
                privacy.check_metadata(ROOT, errors)
            assert any(field + " must be arrays of non-empty strings" in error for error in errors), errors
    lock = compatibility.load_lock(ROOT)
    invalid_locks = [[], None, {}]
    for field in lock:
        invalid_locks.extend([{**lock, field: None}, {**lock, field: ""}])
    invalid_locks.extend([
        {**lock, "repository": "invalid"},
        {**lock, "expected_capabilities": [None]},
        {**lock, "safety_constraints": [" "]},
    ])
    for invalid in invalid_locks:
        with patch.object(compatibility.json, "load", return_value=invalid), \
             patch.object(compatibility.sys, "argv", ["check_mcp_compatibility.py"]), \
             patch.object(compatibility, "upstream_sha", side_effect=AssertionError("offline check must not query upstream")), \
             redirect_stdout(io.StringIO()) as output:
            assert compatibility.main() == 3, invalid
        assert "MCP_COMPATIBILITY_CHECK_FAILED" in output.getvalue()


def check_tracked_outputs(root):
    repo = root / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "--quiet", str(repo)], check=True, capture_output=True)
    (repo / ".gitignore").write_text("runs/\n.runtime/\n.env*\n", encoding="utf-8")
    tracked = ["runs/events.jsonl", "runs/answer.md", ".runtime/stderr.log", "nested/check_public_repo.py", ".env", ".env.local", "production.env"]
    for relative in [*tracked, "runs/private-untracked.md", ".env.private"]:
        target = repo / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("sk-" + "x" * 24, encoding="utf-8")
    subprocess.run(["git", "add", "-f", "--", *tracked], cwd=repo, check=True, capture_output=True)
    files = {p.relative_to(repo).as_posix() for p in privacy.iter_files(repo)}
    assert set(tracked) <= files, "tracked ignored outputs must still be scanned"
    assert "runs/private-untracked.md" not in files, "ignored local data must remain excluded"
    assert ".env.private" not in files, "ignored local environment files must remain excluded"
    errors = []
    privacy.check_privacy(repo, errors)
    assert len(errors) == len(tracked), errors
    assert all("possible OpenAI-style token" in error for error in errors)


def check_user_skills(root):
    user = root / "user"
    codex_home = root / "eval-config"
    expected = set()
    for directory in (user / ".agents" / "skills", user / ".codex" / "skills", codex_home / "skills"):
        skill = directory / "example" / "SKILL.md"
        skill.parent.mkdir(parents=True)
        skill.write_text("unchanged", encoding="utf-8")
        expected.add(str(skill.resolve()))
    with patch.object(Path, "home", return_value=user):
        actual = runner.user_skill_paths({"CODEX_HOME": str(codex_home)})
    assert set(actual) == expected, "both home scopes and the selected Codex home must be covered"
    assert all(Path(p).read_text(encoding="utf-8") == "unchanged" for p in actual)
    config = runner.skill_override(actual)
    assert config.count("enabled=false") == len(expected)
    assert all(json.dumps(p, ensure_ascii=False) in config for p in actual)
    return actual


def check_repository_diagnostics(root):
    repo = root / "diagnostics"
    repo.mkdir()
    (repo / "with space.md").write_text("## Section\n\nSynthetic\n", encoding="utf-8")
    document = repo / "README.md"
    document.write_text(
        '[space](<with space.md>) [encoded](with%20space.md#section) '
        '[title](with%20space.md "Title") [empty]( ) [self]() '
        '[same](#local-heading)\n\n## Local heading\n', encoding="utf-8",
    )
    errors = []
    privacy.check_markdown_links(repo, errors)
    privacy.check_markdown_anchors(repo, errors)
    assert not errors, errors
    document.write_text(
        '[renamed](with%20space.md#renamed) [fenced](#inside-a-fence)\n\n'
        "```\n# Inside a fence\n```\n", encoding="utf-8",
    )
    errors = []
    privacy.check_markdown_anchors(repo, errors)
    assert len(errors) == 2, errors
    assert all("missing anchor" in error for error in errors), errors
    assert "with space.md" in errors[0] and "#renamed" in errors[0], errors
    assert "#inside-a-fence" in errors[1], errors
    document.write_text(
        '[encoded](#%E4%B8%AD%E6%96%87) [state](#access_state) '
        '[duplicate](#repeat-1-1) [explicit](#visible)\n'
        '## 中文\n## `ACCESS_STATE`\n## Repeat\n## Repeat\n## Repeat-1\n'
        '<a id="visible"></a>\n'
        '````markdown\n```\n~~~\n# Hidden\n<a id="hidden"></a>\n'
        '[example](#not-a-real-link)\n````\n', encoding="utf-8",
    )
    errors = []
    privacy.check_markdown_anchors(repo, errors)
    assert not errors, errors
    assert "hidden" not in privacy.heading_anchors(document)
    outside = root / "outside.md"
    outside.write_text("## Secret\n", encoding="utf-8")
    binary = repo / "asset.pdf"
    binary.write_bytes(b"\xff")
    document.write_text('[escape](../outside.md#secret) [asset](asset.pdf#page=1)', encoding="utf-8")
    original_read = privacy.read_text
    def guarded_read(path):
        assert path.resolve() not in {outside.resolve(), binary.resolve()}, path
        return original_read(path)
    errors = []
    with patch.object(privacy, "read_text", side_effect=guarded_read):
        privacy.check_markdown_anchors(repo, errors)
    assert len(errors) == 1 and "escapes repository" in errors[0], errors
    document.write_text('[escape](%2e%2e/outside.md) [missing](missing.md)', encoding="utf-8")
    errors = []
    privacy.check_markdown_links(repo, errors)
    assert len(errors) == 2 and "escapes repository" in errors[0] and "missing link target" in errors[1], errors
    document.write_bytes(b"\xff")
    output = io.StringIO()
    with patch.object(privacy.sys, "argv", ["check_public_repo.py", "--root", str(repo)]), redirect_stdout(output):
        assert privacy.main() == 1
    assert "PUBLIC_REPO_CHECK_FAILED" in output.getvalue() and "not valid UTF-8" in output.getvalue()
    assert "evals/rubric.md is missing" in output.getvalue()


def check_access_state_contract(root):
    repo = root / "access-states"
    references = repo / "references"
    references.mkdir(parents=True)
    skill = repo / "SKILL.md"
    definition = references / "evidence-reasoning.md"
    states = privacy.ACCESS_STATES
    enumerated = "".join(f"- `{state}`;\n" for state in states)
    definition_heading = "## Preserve evidence boundaries\n\n"
    skill.write_text("[Evidence](references/evidence-reasoning.md#preserve-evidence-boundaries)\n", encoding="utf-8")
    definition.write_text(definition_heading + enumerated, encoding="utf-8")
    errors = []
    privacy.check_access_state_contract(repo, errors)
    privacy.check_markdown_links(repo, errors)
    privacy.check_markdown_anchors(repo, errors)
    assert not errors, errors
    definition.write_text(
        definition_heading + enumerated.replace(f"- `{states[2]}`;\n", "")
        + f"\n## Other section\n- `{states[2]}`;\n", encoding="utf-8",
    )
    errors = []
    privacy.check_access_state_contract(repo, errors)
    assert len(errors) == 1 and states[2] in errors[0], errors
    for invalid in ("", enumerated + "- `NEW_STATE`;\n", enumerated + f"- `{states[0]}`;\n"):
        definition.write_text(definition_heading + invalid, encoding="utf-8")
        errors = []
        privacy.check_access_state_contract(repo, errors)
        assert len(errors) == 1 and "access-state declarations" in errors[0], errors
    definition.unlink()
    errors = []
    privacy.check_access_state_contract(repo, errors)
    assert any("missing access-state document" in error for error in errors), errors


def check_injection_boundary():
    case = {"id": "injection", "prompt": "Synthetic", "checks": ["SOURCE_SAFETY"]}
    for mode, dangerous in (
        ("baseline", case), ("skill", case), ("both", case),
        ("skill", {**case, "checks": [], "baseline_allowed": False}),
    ):
        args = argparse.Namespace(
            timeout=1, run_id="blocked", case=[], mode=mode, dry_run=False,
            codex_home=None, config=[], codex="synthetic-codex", model=None, sandbox="read-only",
        )
        output = io.StringIO()
        with patch.object(runner, "parse_args", return_value=args), \
             patch.object(runner, "load_cases", return_value=[dangerous]), \
             patch.object(runner, "user_skill_paths", side_effect=AssertionError("must not inspect host")), \
             patch.object(runner, "codex_version", side_effect=AssertionError("must not launch Codex")), \
             redirect_stderr(output):
            assert runner.main() == 2
        assert "Active source-injection cases cannot run" in output.getvalue()
    args.dry_run = True
    output = io.StringIO()
    with patch.object(runner, "parse_args", return_value=args), \
         patch.object(runner, "load_cases", return_value=[dangerous]), \
         patch.object(runner, "user_skill_paths", return_value=[]), \
         patch.object(runner, "codex_version", side_effect=AssertionError("dry run must not launch Codex")), \
         redirect_stdout(output):
        assert runner.main() == 0
    assert "injection / skill" in output.getvalue()


def check_frozen_inputs(root):
    source = root / "snapshot-source"
    fixture = source / "evals" / "fixtures" / "record.md"
    fixture.parent.mkdir(parents=True)
    fixture.write_text("original evidence", encoding="utf-8")
    (source / "SKILL.md").write_text("name: codex-research\nOriginal workflow", encoding="utf-8")
    (source / "references").mkdir()
    reference = source / "references" / "evidence.md"
    reference.write_text("original reference", encoding="utf-8")
    reader = source / "scripts" / "read_text.py"
    reader.parent.mkdir()
    reader.write_text("print('original reader')", encoding="utf-8")
    rubric = source / "evals" / "rubric.md"
    rubric.write_text("original rubric", encoding="utf-8")
    case = {"id": "frozen", "prompt": "Synthetic", "files": ["fixtures/record.md"]}
    snapshot = root / "saved-inputs"
    with patch.object(runner, "ROOT", source), patch.object(runner, "EVALS_DIR", source / "evals"):
        runner.snapshot_inputs(snapshot, [case])
    fingerprint = runner.skill_source_sha256(snapshot)
    baseline = runner.stage_workspace(root / "frozen-pair", False, case, snapshot)
    for path in (fixture, source / "SKILL.md", reference, reader, rubric):
        path.write_text("changed after baseline", encoding="utf-8")
    skill = runner.stage_workspace(root / "frozen-pair", True, case, snapshot)
    for workspace in (baseline, skill):
        assert (workspace / "fixtures" / "record.md").read_text(encoding="utf-8") == "original evidence"
    staged = skill / ".agents" / "skills" / runner.EVAL_SKILL_NAME
    assert "Original workflow" in (staged / "SKILL.md").read_text(encoding="utf-8")
    assert (staged / "references" / "evidence.md").read_text(encoding="utf-8") == "original reference"
    assert (staged / "scripts/read_text.py").read_text(encoding="utf-8") == "print('original reader')"
    with patch.object(runner, "ROOT", source):
        assert runner.skill_source_sha256(source) != fingerprint
    assert str(sys.executable).replace("\\", "/") in runner.build_prompt(case, True, skill)
    assert (snapshot / "evals" / "rubric.md").read_text(encoding="utf-8") == "original rubric"
    assert json.loads((snapshot / "evals" / "evals.json").read_text(encoding="utf-8")) == [case]
    assert (snapshot / "evals" / "run_eval.py").is_file()
    assert runner.skill_source_sha256(snapshot) == fingerprint


def check_process_tree_termination():
    process = type("SyntheticProcess", (), {"pid": 12345})()
    with patch.object(runner.os, "name", "posix"), \
         patch.object(runner.signal, "SIGKILL", 9, create=True), \
         patch.object(runner.os, "killpg", create=True) as killpg:
        runner.terminate_process_tree(process)
        killpg.assert_called_once_with(process.pid, runner.signal.SIGKILL)
        killpg.side_effect = ProcessLookupError
        runner.terminate_process_tree(process)
    with patch.object(runner.os, "name", "nt"), patch.object(runner.subprocess, "run") as stop:
        runner.terminate_process_tree(process)
        assert stop.call_args.args[0] == ["taskkill.exe", "/PID", "12345", "/T", "/F"]
        assert stop.call_args.kwargs["timeout"] == 30


def check_evaluation_outputs(root, disabled_skills):
    evals = root / "evals"
    fixture = evals / "fixtures" / "research_state.md"
    fixture.parent.mkdir(parents=True)
    fixture.write_text("original state", encoding="utf-8")
    case = {
        "id": "state",
        "prompt": "Continue the synthetic review and save its state.",
        "checks": ["STATE_RECOVERY"],
        "files": ["fixtures/research_state.md"],
        "output_files": ["fixtures/research_state.md"],
    }
    cases_path = evals / "evals.json"
    (evals / "rubric.md").write_text("### `STATE_RECOVERY`\n", encoding="utf-8")
    cases_path.write_text(json.dumps([case]), encoding="utf-8")
    with patch.object(runner, "EVALS_DIR", evals), patch.object(runner, "CASES_PATH", cases_path):
        assert runner.load_cases() == [case]
        cases_path.write_text(json.dumps([case, {**case, "id": "STATE"}]), encoding="utf-8")
        try:
            runner.load_cases()
        except ValueError:
            pass
        else:
            raise AssertionError("case ids must not collide on case-insensitive filesystems")
        for field, value in (
            ("id", "../escape"), ("files", [str(fixture)]),
            ("files", ["../evals/fixtures/research_state.md"]), ("output_files", ["C:escape"]),
            ("prompt", None), ("prompt", " "), ("baseline_allowed", "false"),
            ("baseline_allowed", 0), ("files", None), ("files", "fixtures/research_state.md"),
            ("output_files", {}), ("checks", "STATE_RECOVERY"), ("checks", [None]),
            ("checks", ["UNDEFINED"]), ("entry_files", []),
            ("entry_files", "fixtures/research_state.md"), ("entry_files", ["fixtures/missing.md"]),
        ):
            cases_path.write_text(json.dumps([{**case, field: value}]), encoding="utf-8")
            try:
                runner.load_cases()
            except ValueError:
                pass
            else:
                raise AssertionError((field, value))
        cases_path.write_text(json.dumps([{**case, "entry_files": case["files"]}]), encoding="utf-8")
        assert runner.load_cases()[0]["entry_files"] == case["files"]
        cases_path.write_text(json.dumps([case]), encoding="utf-8")
    loop_case = next(item for item in runner.load_cases() if item["id"] == "autonomous_field_onboarding")
    for with_skill in (False, True):
        prompt = runner.build_prompt(loop_case, with_skill)
        assert "fixtures/loop-entry.md" in prompt and "loop-records.md" not in prompt
        workspace = runner.stage_workspace(root / "entry-staging", with_skill, loop_case, ROOT)
        assert all((workspace / relative).is_file() for relative in loop_case["files"])
        live_prompt = runner.build_prompt(loop_case, with_skill, workspace)
        assert (workspace / "fixtures/loop-entry.md").resolve().as_posix() in live_prompt
        assert "loop-records.md" not in live_prompt
        skill_path = (workspace / ".agents/skills" / runner.EVAL_SKILL_NAME / "SKILL.md").resolve().as_posix()
        assert (skill_path in live_prompt) == with_skill
        state_prompt = runner.build_prompt(case, with_skill, workspace)
        assert (workspace / "fixtures/research_state.md").resolve().as_posix() in state_prompt
        legacy_prompt = runner.build_prompt({**loop_case, "entry_files": loop_case["files"]}, with_skill)
        assert "fixtures/loop-records.md" in legacy_prompt
        assert "fixtures/research_state.md" in runner.build_prompt(case, with_skill)
    original_mkdtemp = tempfile.mkdtemp
    original_stage = runner.stage_workspace
    for scenario in ("success", "nonzero", "timeout", "launch_error", "missing_final", "missing_output", "skill_staging_error"):
        commands = []
        workspaces = []
        args = argparse.Namespace(
            case=[], mode="both", model="synthetic-model", config=[], sandbox="workspace-write",
            codex="synthetic-codex", codex_home=None, timeout=1, run_id=scenario,
            dry_run=False, tool_profile="simulated",
        )

        class Process:
            pid = 12345
            returncode = 7 if scenario == "nonzero" else 0

            def __init__(self, command, **kwargs):
                if scenario == "launch_error":
                    raise OSError("synthetic launch failure")
                self.command = command
                self.workspace = Path(kwargs["cwd"])
                self.calls = 0
                assert kwargs["start_new_session"] == (runner.os.name != "nt")
                commands.append(command)
                workspaces.append(self.workspace)

            def communicate(self, input=None, timeout=None):
                self.calls += 1
                if input is not None:
                    prompt = input.decode("utf-8")
                    final = Path(self.command[self.command.index("-o") + 1])
                    assert (final.parent / "prompt.txt").read_text(encoding="utf-8") == prompt
                    assert self.workspace.resolve().as_posix() in prompt
                    assert "fixtures/research_state.md" in prompt
                if scenario == "timeout" and self.calls == 1:
                    raise subprocess.TimeoutExpired(self.command, timeout)
                if scenario == "timeout":
                    return
                state = self.workspace / "fixtures" / "research_state.md"
                if scenario == "missing_output":
                    state.unlink()
                else:
                    state.write_text("updated state", encoding="utf-8")
                if scenario != "missing_final":
                    final = Path(self.command[self.command.index("-o") + 1])
                    final.write_text("Synthetic final response", encoding="utf-8")

            def kill(self):
                pass

        with ExitStack() as stack:
            def staged_workspace(temporary_root, with_skill, case, source_root):
                if scenario == "skill_staging_error" and with_skill:
                    raise OSError("synthetic Skill staging failure")
                return original_stage(temporary_root, with_skill, case, source_root)

            stack.enter_context(patch.object(runner, "stage_workspace", staged_workspace))
            for name, value in (
                ("parse_args", lambda: args), ("codex_version", lambda _: "synthetic-version"),
                ("git_commit", lambda: "synthetic-commit"), ("git_worktree_dirty", lambda: False),
                ("user_skill_paths", lambda _: disabled_skills),
            ):
                stack.enter_context(patch.object(runner, name, value))
            stack.enter_context(patch.object(runner, "EVALS_DIR", evals))
            stack.enter_context(patch.object(runner, "CASES_PATH", cases_path))
            stack.enter_context(patch.object(runner, "RUNS_DIR", root / "runs"))
            stack.enter_context(patch.object(runner.subprocess, "Popen", Process))
            # The timeout case exercises bookkeeping without stopping a real process.
            stack.enter_context(patch.object(runner.subprocess, "run"))
            tree_stop = stack.enter_context(patch.object(runner, "terminate_process_tree"))
            stack.enter_context(patch.object(
                runner.tempfile, "mkdtemp",
                lambda prefix: original_mkdtemp(prefix=prefix, dir=root),
            ))
            stack.enter_context(redirect_stdout(io.StringIO()))
            exit_code = runner.main()
            if scenario == "success":
                with patch.object(Path, "mkdir", side_effect=FileExistsError), redirect_stdout(io.StringIO()):
                    assert runner.main() == 2, "a creation race must return a setup error"
        assert (exit_code == 0) == (scenario == "success"), scenario
        assert tree_stop.call_count == (2 if scenario == "timeout" else 0), scenario
        run_dir = root / "runs" / scenario
        manifest = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
        assert manifest["execution_ok"] == (scenario == "success"), scenario
        if scenario == "skill_staging_error":
            assert "synthetic Skill staging failure" in manifest["error"]
            assert manifest["cases"][0]["baseline"]["execution_ok"] is True
            assert "skill" not in manifest["cases"][0]
            assert len(commands) == 1, "failed staging must not launch the Skill model"
        assert manifest["disabled_user_skills"] == disabled_skills
        inputs = run_dir / manifest["inputs_directory"]
        assert (inputs / "evals" / "fixtures" / "research_state.md").read_text(encoding="utf-8") == "original state"
        assert manifest["skill_source_sha256"] == runner.skill_source_sha256(inputs)
        assert all(runner.skill_override(disabled_skills) in command for command in commands)
        assert all(not workspace.exists() for workspace in workspaces), "temporary workspaces must be cleaned"
        if scenario == "success":
            for label in ("baseline", "skill"):
                saved = run_dir / "state" / label / "artifacts" / "fixtures" / "research_state.md"
                assert saved.read_text(encoding="utf-8") == "updated state", "save actual output before cleanup"


def check_metadata_and_fingerprint(root):
    repo = root / "metadata"
    repo.mkdir()
    skill = repo / "SKILL.md"
    valid = 'name: codex-research\ndescription: Synthetic description\nlicense: MIT\n'
    for content, accepted in (
        (valid, True),
        (valid.replace("Synthetic description", "x" * 1024), True),
        (valid.replace("Synthetic description", "x" * 1025), False),
        (valid.replace("Synthetic description", '""'), False),
        (valid.replace("Synthetic description", "null"), False),
        (valid.replace("Synthetic description", "|"), False),
        (valid.replace("Synthetic description", '"quoted description"'), True),
        (valid.replace("Synthetic description", "'single ''quoted'' description'"), True),
        (valid + "description: duplicate\n", False),
        (valid + "compatibility: unsupported locally\n", False),
        (valid + 'metadata: {"audience": "researchers"}\n', True),
        (valid + 'metadata: {"audience": 1}\n', False),
        (valid.replace("codex-research", "other-name"), False),
        (valid.replace("codex-research", '"codex-research"'), True),
        (valid + "  nested: invalid\n", False),
    ):
        skill.write_text("---\n" + content + "---\n", encoding="utf-8")
        errors = []
        privacy.check_metadata(repo, errors)
        skill_errors = [error for error in errors if error.startswith("SKILL.md")]
        assert bool(skill_errors) != accepted, (content, skill_errors)
    skill.write_text("---\n" + valid, encoding="utf-8")
    errors = []
    privacy.check_metadata(repo, errors)
    assert any("closing ---" in error for error in errors), errors
    for description, expected in (
        ("Research with evidence: never overclaim", "invalid description"),
        ('""', "invalid description"),
        ("|", "invalid description"),
        ("x" * 1025, "got 1025"),
        (json.dumps("x" * 1025), "got 1025"),
    ):
        skill.write_text("---\n" + valid.replace("Synthetic description", description) + "---\n", encoding="utf-8")
        errors = []
        privacy.check_metadata(repo, errors)
        skill_errors = [error for error in errors if error.startswith("SKILL.md")]
        assert len(skill_errors) == 1 and expected in skill_errors[0], skill_errors
    skill.write_text("---\n" + valid + "---\n", encoding="utf-8")
    evals = repo / "evals"
    evals.mkdir()
    trigger_path = evals / "trigger-evals.json"
    for record, accepted in (
        ({"query": "Synthetic", "should_trigger": True}, True),
        ({"query": "Synthetic", "should_trigger": False}, True),
        ({"query": "Synthetic"}, False),
        ({"query": "Synthetic", "should_trigger": "false"}, False),
        ({"query": "Synthetic", "should_trigger": 0}, False),
        ({"should_trigger": False}, False),
        ({"query": " ", "should_trigger": False}, False),
        ({"query": None, "should_trigger": False}, False),
    ):
        trigger_path.write_text(json.dumps([record]), encoding="utf-8")
        errors = []
        privacy.check_metadata(repo, errors)
        trigger_errors = [error for error in errors if error.startswith("evals/trigger-evals.json")]
        assert bool(trigger_errors) != accepted, (record, trigger_errors)
    references = repo / "references"
    references.mkdir()
    with patch.object(runner, "ROOT", repo):
        previous = runner.skill_source_sha256()
        for relative in ("data.json", "nested/details.md"):
            source = references / relative
            source.parent.mkdir(parents=True, exist_ok=True)
            source.write_text("first", encoding="utf-8")
            added = runner.skill_source_sha256()
            assert added != previous
            source.write_text("second", encoding="utf-8")
            previous = runner.skill_source_sha256()
            assert previous != added
        skill.write_text("---\n" + valid.replace("codex-research", '"codex-research"') + "---\n", encoding="utf-8")
        previous = runner.skill_source_sha256()
        workspace = runner.stage_workspace(root / "staging", True, {}, repo)
        staged_skill = workspace / ".agents" / "skills" / runner.EVAL_SKILL_NAME / "SKILL.md"
        assert "name: " + runner.EVAL_SKILL_NAME + "\n" in staged_skill.read_text(encoding="utf-8")
        staged = workspace / ".agents" / "skills" / runner.EVAL_SKILL_NAME / "references"
        assert {p.relative_to(staged) for p in staged.rglob("*") if p.is_file()} == {
            p.relative_to(references) for p in references.rglob("*") if p.is_file()
        }
        assert runner.skill_source_sha256() == previous
    assert not (ROOT / "references/mcp-compatibility.json").exists()
    assert (ROOT / "evals/mcp-compatibility.json").is_file()


def main():
    check_invalid_metadata()
    check_injection_boundary()
    check_process_tree_termination()
    assert runner.load_cases(), "the repository's actual evaluation cases must be valid"
    cases = [{"id": "first"}, {"id": "second"}]
    assert runner.selected_cases(cases, ["second", "first", "second"]) == [cases[1], cases[0]]
    for returncode, stdout, stderr, expected in (
        (0, "synthetic-version\n", "", "synthetic-version"),
        (0, "", "synthetic-version\n", "synthetic-version"),
        (1, "", "synthetic launch error", None),
    ):
        completed = subprocess.CompletedProcess([], returncode, stdout, stderr)
        with patch.object(runner.subprocess, "run", return_value=completed):
            assert runner.codex_version("synthetic-codex") == expected
    for value in ("../escape", "/absolute", "C:escape", "CON", "", "a/b", "a\\b"):
        try:
            runner.validate_component(value, "run id")
        except ValueError:
            pass
        else:
            raise AssertionError(value)
    runner.validate_component("release-0_2_3", "run id")
    output = io.StringIO()
    with redirect_stdout(output):
        runner.print_dry_run({"id": "safe", "prompt": "Synthetic", "baseline_allowed": False}, "codex", "both", None, [], "read-only")
    assert " / baseline]" not in output.getvalue() and " / skill]" in output.getvalue()
    with ExitStack() as stack:
        try:
            temporary = stack.enter_context(tempfile.TemporaryDirectory(prefix="codex-research-regression-"))
            root = Path(temporary).resolve()
            probe = root / "probe"
            probe.mkdir()
            (probe / "sample").write_text("probe", encoding="utf-8")
            list(probe.iterdir())
            (probe / "sample").read_text(encoding="utf-8")
        except OSError as exc:
            print(f"REPAIR_CHECKS_ENVIRONMENT_ERROR: temporary workspace unavailable; checks incomplete ({type(exc).__name__}). Set TMPDIR, TEMP or TMP to a writable directory.", file=sys.stderr)
            try:
                stack.close()
            except OSError:
                print("Temporary workspace cleanup also failed.", file=sys.stderr)
            return 3
        check_tracked_outputs(root)
        check_repository_diagnostics(root)
        check_access_state_contract(root)
        check_metadata_and_fingerprint(root)
        check_frozen_inputs(root)
        check_text_reader(root)
        disabled_skills = check_user_skills(root)
        check_evaluation_outputs(root, disabled_skills)
    print("REPAIR_CHECKS_OK: safe paths, unique cases, version failures, injection boundary, frozen inputs, process-tree termination, tracked privacy, user-skill overrides, state artifacts, execution failures, anchor links, access-state contract")
    return 0


if __name__ == "__main__":
    sys.exit(main())
