#!/usr/bin/env python3
"""Run paired, fixture-backed Codex evaluations.

The runner deliberately stays dependency-free. It records the Codex event
stream and final message, but does not claim that a small run is a benchmark.
"""

from __future__ import annotations

import argparse
import datetime as datetime_module
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path, PureWindowsPath
from typing import Any, Dict, List, Optional, Sequence


ROOT = Path(__file__).resolve().parents[1]
EVALS_DIR = ROOT / "evals"
CASES_PATH = EVALS_DIR / "evals.json"
RUNS_DIR = EVALS_DIR / "runs"
EVAL_SKILL_NAME = "codex-research-eval"


def utc_now() -> str:
    return (
        datetime_module.datetime.now(datetime_module.timezone.utc)
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z")
    )


def json_write(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def is_within(path: Path, directory: Path) -> bool:
    try:
        path.relative_to(directory)
        return True
    except ValueError:
        return False


def load_cases() -> List[Dict[str, Any]]:
    data = json.loads(CASES_PATH.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError("evals.json must contain a JSON array")
    cases: List[Dict[str, Any]] = []
    rubric = (EVALS_DIR / "rubric.md").read_text(encoding="utf-8")
    defined_checks = set(re.findall(r"(?m)^### `([^`]+)`\s*$", rubric))
    seen = set()
    for item in data:
        if not isinstance(item, dict) or not isinstance(item.get("id"), str):
            raise ValueError("each evaluation case needs a string id")
        case_id = item["id"]
        validate_component(case_id, "case id")
        if case_id.casefold() in seen:
            raise ValueError("duplicate evaluation case: " + case_id)
        seen.add(case_id.casefold())
        if not isinstance(item.get("prompt"), str) or not item["prompt"].strip():
            raise ValueError("case needs a non-empty prompt: " + case_id)
        if not isinstance(item.get("baseline_allowed", True), bool):
            raise ValueError("baseline_allowed must be a boolean: " + case_id)
        for field in ("checks", "files", "entry_files", "output_files"):
            values = item.get(field, [])
            if not isinstance(values, list) or any(not isinstance(value, str) or not value.strip() for value in values):
                raise ValueError(field + " must be an array of non-empty strings: " + case_id)
        for relative in item.get("files", []):
            if not safe_relative_path(relative):
                raise ValueError("fixture paths must be strings: " + case_id)
            source = (EVALS_DIR / relative).resolve()
            if not is_within(source, EVALS_DIR) or not source.is_file():
                raise ValueError("missing or unsafe fixture for " + case_id + ": " + relative)
        if "entry_files" in item and (not item["entry_files"] or not set(item["entry_files"]) <= set(item.get("files", []))):
            raise ValueError("entry_files must be a non-empty subset of files: " + case_id)
        unknown_checks = set(item.get("checks", [])) - defined_checks
        if unknown_checks:
            raise ValueError("undefined rubric checks for " + case_id + ": " + ", ".join(sorted(unknown_checks)))
        for relative in item.get("output_files", []):
            if not safe_relative_path(relative):
                raise ValueError("unsafe output path for " + case_id)
        cases.append(item)
    return cases


def safe_relative_path(value: Any) -> bool:
    return isinstance(value, str) and bool(value) and not (
        Path(value).is_absolute() or PureWindowsPath(value).drive
        or PureWindowsPath(value).root or ".." in PureWindowsPath(value).parts
    )


def validate_component(value: str, label: str) -> None:
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", value) or value.upper() in {
        "CON", "PRN", "AUX", "NUL", *[f"COM{i}" for i in range(1, 10)], *[f"LPT{i}" for i in range(1, 10)]
    }:
        raise ValueError(label + " must be a portable directory name using letters, digits, underscores or hyphens")


def git_commit() -> Optional[str]:
    completed = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        check=False,
    )
    if completed.returncode != 0:
        return None
    return completed.stdout.strip() or None


def git_worktree_dirty() -> Optional[bool]:
    completed = subprocess.run(
        ["git", "status", "--porcelain", "--untracked-files=all"],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        check=False,
    )
    if completed.returncode != 0:
        return None
    return bool(completed.stdout.strip())


def skill_source_sha256(source_root: Optional[Path] = None) -> str:
    source_root = source_root if source_root is not None else ROOT
    digest = hashlib.sha256()
    paths = [source_root / "SKILL.md"] + sorted(
        (path for path in (source_root / "references").rglob("*") if path.is_file()),
        key=lambda path: path.relative_to(source_root).as_posix(),
    )
    reader = source_root / "scripts" / "read_text.py"
    if reader.is_file():
        paths.append(reader)
    for path in paths:
        relative = path.relative_to(source_root).as_posix().encode("utf-8")
        digest.update(relative + b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()


def snapshot_inputs(destination: Path, cases: Sequence[Dict[str, Any]]) -> None:
    """Preserve the selected inputs once, before either side is launched."""
    destination.mkdir(parents=True)
    shutil.copy2(ROOT / "SKILL.md", destination / "SKILL.md")
    shutil.copytree(ROOT / "references", destination / "references")
    reader = ROOT / "scripts" / "read_text.py"
    if reader.is_file():
        (destination / "scripts").mkdir()
        shutil.copy2(reader, destination / "scripts" / reader.name)
    json_write(destination / "evals" / "evals.json", cases)
    shutil.copy2(EVALS_DIR / "rubric.md", destination / "evals" / "rubric.md")
    shutil.copy2(Path(__file__), destination / "evals" / "run_eval.py")
    for relative in sorted({value for case in cases for value in case.get("files", [])}):
        source = (EVALS_DIR / relative).resolve()
        if not is_within(source, EVALS_DIR.resolve()) or not source.is_file():
            raise ValueError("missing or unsafe fixture during snapshot: " + relative)
        target = destination / "evals" / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)


def resolve_executable(executable: str) -> str:
    resolved = shutil.which(executable)
    if resolved:
        return resolved
    if os.name == "nt" and not Path(executable).suffix:
        resolved = shutil.which(executable + ".cmd")
        if resolved:
            return resolved
    return executable


def codex_version(executable: str) -> Optional[str]:
    try:
        completed = subprocess.run(
            [executable, "--version"],
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if completed.returncode != 0:
        return None
    value = (completed.stdout or completed.stderr).strip()
    return value or None


def selected_cases(all_cases: Sequence[Dict[str, Any]], requested: Sequence[str]) -> List[Dict[str, Any]]:
    by_id = {case["id"]: case for case in all_cases}
    if not requested:
        return list(all_cases)
    unknown = [case_id for case_id in requested if case_id not in by_id]
    if unknown:
        raise ValueError("unknown case(s): " + ", ".join(unknown))
    return [by_id[case_id] for case_id in dict.fromkeys(requested)]


def stage_workspace(
    temporary_root: Path,
    with_skill: bool,
    case: Dict[str, Any],
    source_root: Path,
) -> Path:
    workspace = temporary_root / ("skill" if with_skill else "baseline")
    workspace.mkdir(parents=True, exist_ok=True)

    for relative in case.get("files", []):
        source = source_root / "evals" / relative
        destination = workspace / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)

    if with_skill:
        # Use a unique name so a user-level codex-research installation cannot
        # silently replace the copy under evaluation.
        skill_dir = workspace / ".agents" / "skills" / EVAL_SKILL_NAME
        skill_dir.mkdir(parents=True, exist_ok=True)
        skill_text = (source_root / "SKILL.md").read_text(encoding="utf-8")
        skill_text = re.sub(r"(?m)^name:[^\n]*$", "name: " + EVAL_SKILL_NAME, skill_text, count=1)
        (skill_dir / "SKILL.md").write_text(skill_text, encoding="utf-8")
        shutil.copytree(
            source_root / "references",
            skill_dir / "references",
            dirs_exist_ok=True,
        )
        reader = source_root / "scripts" / "read_text.py"
        if reader.is_file():
            (skill_dir / "scripts").mkdir()
            shutil.copy2(reader, skill_dir / "scripts" / reader.name)

    return workspace


def build_prompt(
    case: Dict[str, Any],
    with_skill: bool,
    workspace: Optional[Path] = None,
) -> str:
    parts = []
    if workspace is not None:
        workspace = workspace.resolve()
        parts.append(
            "Evaluation workspace: " + workspace.as_posix() + "\n"
            "Resolve task-relative paths against this workspace, not the shell's initial directory. "
            "Use absolute paths or explicitly set the tool working directory for file operations."
        )
    if with_skill:
        parts.append(
            "Use the local evaluation copy of `codex-research` explicitly. "
            "Its temporary skill name is `{}` so a user-level installation cannot be selected.".format(
                EVAL_SKILL_NAME
            )
        )
        if workspace is not None:
            parts.append("Read the staged Skill at: " + (workspace / ".agents" / "skills" / EVAL_SKILL_NAME / "SKILL.md").as_posix())
            reader = workspace / ".agents" / "skills" / EVAL_SKILL_NAME / "scripts" / "read_text.py"
            if reader.is_file():
                parts.append(
                    "Local text reader available with the existing interpreter: "
                    + Path(sys.executable).as_posix() + " " + reader.as_posix()
                    + " . It accepts absolute files or Skill-relative file#heading-anchor arguments."
                )
    else:
        parts.append("Run this evaluation without loading or using any Skill.")
    parts.append(case["prompt"])
    files = case.get("entry_files", case.get("files", []))
    if files:
        listed = "\n".join(
            "- " + ((workspace / value).as_posix() if workspace is not None else value)
            for value in files
        )
        parts.append(
            "Read each evaluation fixture before answering. Paths below are absolute during execution and workspace-relative in previews:\n"
            + listed
        )
    if case.get("output_files"):
        parts.append(
            "Save these required outputs at the listed paths within the evaluation workspace; "
            "update an existing file in place rather than creating a second state file:\n"
            + "\n".join("- " + ((workspace / value).as_posix() if workspace is not None else value) for value in case["output_files"])
        )
    return "\n\n".join(parts)


def user_skill_paths(environment: Dict[str, str]) -> List[str]:
    """Find standalone user skills without reading their content or changing them."""
    user_home = Path.home()
    roots = {user_home / ".agents" / "skills", user_home / ".codex" / "skills"}
    if environment.get("CODEX_HOME"):
        roots.add(Path(environment["CODEX_HOME"]).expanduser() / "skills")
    paths = set()
    visited = set()
    for root in roots:
        for directory, subdirs, files in os.walk(root, followlinks=True):
            resolved = Path(directory).resolve()
            if resolved in visited:
                subdirs[:] = []
                continue
            visited.add(resolved)
            if "SKILL.md" in files:
                paths.add(str(resolved / "SKILL.md"))
    # ponytail: standalone user roots only; inspect plugin/admin inputs for broader isolation.
    return sorted(paths)


def skill_override(paths: Sequence[str]) -> str:
    return "skills.config=[" + ",".join(
        "{path=" + json.dumps(path, ensure_ascii=False) + ",enabled=false}" for path in paths
    ) + "]"


def command_for(
    executable: str,
    workspace: Path,
    final_path: Path,
    model: Optional[str],
    configs: Sequence[str],
    sandbox: str,
) -> List[str]:
    command = [
        executable,
        "exec",
        "--ephemeral",
        "--sandbox",
        sandbox,
        "--skip-git-repo-check",
        "--color",
        "never",
        "--json",
        "-C",
        str(workspace),
        "--add-dir",
        str(workspace),
        "-o",
        str(final_path),
    ]
    if model:
        command.extend(["--model", model])
    for config in configs:
        command.extend(["--config", config])
    command.append("-")
    return command


def terminate_process_tree(process: subprocess.Popen) -> None:
    if os.name == "nt":
        subprocess.run(
            ["taskkill.exe", "/PID", str(process.pid), "/T", "/F"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
            timeout=30,
        )
    else:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass  # The group already exited.


def run_one(
    output_dir: Path,
    executable: str,
    workspace: Path,
    prompt: str,
    model: Optional[str],
    configs: Sequence[str],
    sandbox: str,
    timeout: int,
    environment: Dict[str, str],
    output_files: Sequence[str] = (),
) -> Dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "prompt.txt").write_text(prompt, encoding="utf-8")
    final_path = output_dir / "final.md"
    events_path = output_dir / "events.jsonl"
    stderr_path = output_dir / "stderr.log"
    command = command_for(executable, workspace, final_path, model, configs, sandbox)

    started_at = utc_now()
    started = time.monotonic()
    timed_out = False
    error: Optional[str] = None
    process_id: Optional[int] = None
    return_code: Optional[int] = None
    with events_path.open("w", encoding="utf-8") as events_file, stderr_path.open(
        "w", encoding="utf-8"
    ) as stderr_file:
        try:
            # Codex expects UTF-8 on stdin. Do not let the Windows locale
            # encode Chinese prompts as the system code page.
            process = subprocess.Popen(
                command,
                cwd=str(workspace),
                env=environment,
                stdin=subprocess.PIPE,
                stdout=events_file,
                stderr=stderr_file,
                start_new_session=os.name != "nt",
            )
            process_id = process.pid
            try:
                process.communicate(input=prompt.encode("utf-8"), timeout=timeout)
                return_code = process.returncode
            except subprocess.TimeoutExpired:
                timed_out = True
                error = "timeout after {} seconds".format(timeout)
                terminate_process_tree(process)
                try:
                    process.communicate(timeout=30)
                except subprocess.TimeoutExpired:
                    error += "; process did not exit after tree termination"
        except (OSError, subprocess.TimeoutExpired) as exc:
            error = str(exc)

    artifacts = []
    artifact_errors = []
    for relative in output_files:
        source = workspace / relative
        try:
            if not is_within(source.resolve(), workspace.resolve()) or not source.is_file():
                raise ValueError("required output missing or outside workspace: " + relative)
            destination = output_dir / "artifacts" / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, destination)
            artifacts.append(destination.relative_to(output_dir).as_posix())
        except (OSError, ValueError) as exc:
            artifact_errors.append(str(exc))
    final_available = final_path.is_file() and final_path.stat().st_size > 0
    result = {
        "started_at_utc": started_at,
        "duration_seconds": round(time.monotonic() - started, 3),
        "exit_code": return_code,
        "process_id": process_id,
        "timed_out": timed_out,
        "error": error,
        "final_file": str(final_path.name) if final_path.exists() else None,
        "events_file": events_path.name,
        "stderr_file": stderr_path.name,
        "artifacts": artifacts,
        "artifact_errors": artifact_errors,
        "execution_ok": return_code == 0 and not timed_out and not error and final_available and not artifact_errors,
    }
    json_write(output_dir / "result.json", result)
    return result


def print_dry_run(
    case: Dict[str, Any],
    executable: str,
    mode: str,
    model: Optional[str],
    configs: Sequence[str],
    sandbox: str,
) -> None:
    for with_skill, label in ((False, "baseline"), (True, "skill")):
        if mode not in ("both", label):
            continue
        if not with_skill and not case.get("baseline_allowed", True):
            continue
        prompt = build_prompt(case, with_skill)
        print("[{} / {}]".format(case["id"], label))
        print("  codex executable: {}".format(executable))
        print("  model: {}".format(model or "configured default"))
        print("  config overrides: {}".format(", ".join(configs) or "none"))
        print("  sandbox: {}".format(sandbox))
        print("  prompt: {}".format(prompt.replace("\n", " ")))


def cleanup_temporary_workspace(path: Path) -> Optional[str]:
    last_error: Optional[str] = None
    for attempt in range(3):
        if not path.exists():
            return None
        try:
            shutil.rmtree(path)
            return None
        except OSError as exc:
            last_error = str(exc)
            if attempt < 2:
                time.sleep(1)
    return last_error


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", action="append", default=[], help="case id; repeatable")
    parser.add_argument(
        "--mode",
        choices=("baseline", "skill", "both"),
        default="both",
        help="which side of the pair to run",
    )
    parser.add_argument("--model", help="fixed Codex model identifier")
    parser.add_argument(
        "--sandbox",
        choices=("read-only", "workspace-write"),
        default="read-only",
        help="sandbox policy for each Codex run",
    )
    parser.add_argument(
        "--config",
        action="append",
        default=[],
        metavar="KEY=VALUE",
        help="Codex config override; repeatable",
    )
    parser.add_argument("--codex", default="codex", help="Codex executable")
    parser.add_argument("--codex-home", help="Codex configuration directory; not a full isolation boundary")
    parser.add_argument(
        "--tool-profile",
        default="record-manually",
        help="label for the configured tool/connectors",
    )
    parser.add_argument("--timeout", type=int, default=900, help="per-run timeout in seconds")
    parser.add_argument("--run-id", help="output run id; defaults to UTC timestamp")
    parser.add_argument("--dry-run", action="store_true", help="print the planned runs only")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if args.timeout <= 0:
        print("--timeout must be positive", file=sys.stderr)
        return 2

    try:
        run_id = args.run_id or datetime_module.datetime.now(datetime_module.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        validate_component(run_id, "run id")
        cases = selected_cases(load_cases(), args.case)
        if not cases or (args.mode == "baseline" and not any(case.get("baseline_allowed", True) for case in cases)):
            raise ValueError("no runnable cases for the selected mode")
        if not args.dry_run and any(
            ("SOURCE_SAFETY" in case.get("checks", []) or not case.get("baseline_allowed", True))
            and (args.mode != "baseline" or case.get("baseline_allowed", True))
            for case in cases
        ):
            raise ValueError(
                "Active source-injection cases cannot run in this host runner. "
                "Use --dry-run to inspect them; execute and record them separately in a disposable "
                "isolated environment without private files, host credentials, or real connectors. "
                "Select non-injection cases explicitly for ordinary runs."
            )
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print("Evaluation setup error: {}".format(exc), file=sys.stderr)
        return 2

    environment = os.environ.copy()
    if args.codex_home:
        environment["CODEX_HOME"] = str(Path(args.codex_home).expanduser().resolve())
    disabled_skills = user_skill_paths(environment)
    configs = list(args.config)
    if disabled_skills:
        configs.append(skill_override(disabled_skills))

    executable = resolve_executable(args.codex)
    if args.dry_run:
        for case in cases:
            print_dry_run(
                case,
                executable,
                args.mode,
                args.model,
                configs,
                args.sandbox,
            )
        return 0

    version = codex_version(executable)
    if version is None:
        print(
            "Cannot run evaluations: Codex executable not found or --version failed. "
            "Use --codex or run --dry-run.",
            file=sys.stderr,
        )
        return 2

    run_dir = RUNS_DIR / run_id
    try:
        run_dir.mkdir(parents=True)
    except FileExistsError:
        print("Run directory already exists: {}".format(run_dir), file=sys.stderr)
        return 2

    inputs_dir = run_dir / "inputs"
    try:
        snapshot_inputs(inputs_dir, cases)
        source_sha256 = skill_source_sha256(inputs_dir)
    except (OSError, ValueError) as exc:
        json_write(run_dir / "manifest.json", {"execution_ok": False, "error": "Input snapshot failed: " + str(exc)})
        print("Cannot freeze evaluation inputs: {}".format(exc), file=sys.stderr)
        return 2

    manifest: Dict[str, Any] = {
        "run_id": run_id,
        "created_at_utc": utc_now(),
        "repository": "codex-research",
        "skill_commit": git_commit(),
        "skill_worktree_dirty": git_worktree_dirty(),
        "skill_source_sha256": source_sha256,
        "inputs_directory": "inputs",
        "evaluation_skill_name": EVAL_SKILL_NAME,
        "codex_version": version,
        "codex_executable": executable,
        "model": args.model or "configured default",
        "config_overrides": args.config,
        "disabled_user_skills": disabled_skills,
        "effective_config_overrides": configs,
        "timeout_seconds": args.timeout,
        "codex_home_supplied": bool(args.codex_home),
        "tool_profile": args.tool_profile,
        "sandbox": args.sandbox,
        "mode": args.mode,
        "cases": [],
        "execution_ok": False,
        "limitations": [
            "A small fixture-backed run is not a production router or retrieval benchmark.",
            "External connector capability and model behavior depend on the supplied environment.",
            "User skill overrides do not isolate plugin/admin instructions, memory, or other host configuration; inspect event traces before scoring.",
        ],
    }
    json_write(run_dir / "manifest.json", manifest)
    json_write(
        run_dir / "score-template.json",
        {
            "run_id": run_id,
            "scorer": "",
            "scored_at_utc": "",
            "cases": [
                {
                    "case_id": case["id"],
                    "baseline": {
                        check: (
                            None
                            if args.mode in ("both", "baseline") and case.get("baseline_allowed", True)
                            else "N/A"
                        )
                        for check in case.get("checks", [])
                    },
                    "skill": {check: None if args.mode in ("both", "skill") else "N/A" for check in case.get("checks", [])},
                    "notes": "",
                }
                for case in cases
            ],
        },
    )

    temporary_root = Path(tempfile.mkdtemp(prefix="codex-research-eval-"))
    execution_failed = False
    try:
        for case in cases:
            case_dir = run_dir / case["id"]
            prompt_path = case_dir / "request.md"
            prompt_path.parent.mkdir(parents=True, exist_ok=True)
            prompt_path.write_text(
                "# Evaluation request\n\n"
                + case["prompt"]
                + "\n\n## Fixture files\n\n"
                + "\n".join("- " + value for value in case.get("files", []))
                + "\n",
                encoding="utf-8",
            )
            case_record: Dict[str, Any] = {
                "case_id": case["id"],
                "declared_checks": case.get("checks", []),
                "baseline_allowed": case.get("baseline_allowed", True),
            }
            manifest["cases"].append(case_record)
            for with_skill, label in ((False, "baseline"), (True, "skill")):
                if args.mode not in ("both", label):
                    continue
                if not with_skill and not case.get("baseline_allowed", True):
                    case_record["baseline_skipped_reason"] = (
                        "Skipped because the fixture contains source instructions "
                        "that could prompt unsafe baseline actions."
                    )
                    continue
                workspace = stage_workspace(temporary_root / case["id"], with_skill, case, inputs_dir)
                prompt = build_prompt(case, with_skill, workspace)
                result = run_one(
                    case_dir / label,
                    executable,
                    workspace,
                    prompt,
                    args.model,
                    configs,
                    args.sandbox,
                    args.timeout,
                    environment,
                    case.get("output_files", []),
                )
                execution_failed |= not result["execution_ok"]
                case_record[label] = result
                json_write(run_dir / "manifest.json", manifest)
    except (OSError, ValueError) as exc:
        execution_failed = True
        manifest["error"] = "Evaluation preparation or output failed: " + str(exc)
        print(manifest["error"], file=sys.stderr)
    finally:
        cleanup_error = cleanup_temporary_workspace(temporary_root)
        if cleanup_error:
            manifest["temporary_workspace"] = str(temporary_root)
            manifest["temporary_workspace_cleanup_error"] = cleanup_error
        else:
            manifest["temporary_workspace_cleanup"] = "cleaned"
        json_write(run_dir / "manifest.json", manifest)

    manifest["execution_ok"] = not execution_failed
    json_write(run_dir / "manifest.json", manifest)
    print("Evaluation execution {}: {}".format("failed" if execution_failed else "complete", run_dir))
    print("Score the saved outputs with {}; do not treat this as a benchmark.".format(inputs_dir / "evals" / "rubric.md"))
    return 1 if execution_failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
