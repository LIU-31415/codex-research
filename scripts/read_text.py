"""Read UTF-8 text or a Markdown section without depending on shell encoding."""

import argparse
import json
from pathlib import Path
import re
import sys


ROOT = Path(__file__).resolve().parents[1]


def read_text(target):
    filename, separator, anchor = target.partition("#")
    path = Path(filename)
    if not path.is_absolute():
        path = (ROOT / path).resolve()
        if not path.is_relative_to(ROOT):
            raise ValueError("relative paths must stay within the Skill directory")
    path = path.resolve(strict=True)
    text = path.read_text(encoding="utf-8-sig")
    lines = text.splitlines(keepends=True)
    start, end = 0, len(lines)
    if separator:
        headings = []
        fence = None
        for index, line in enumerate(lines):
            marker = re.match(r"^ {0,3}(`{3,}|~{3,})", line)
            if marker:
                token = marker[1]
                if fence is None:
                    fence = token
                elif token[0] == fence[0] and len(token) >= len(fence):
                    fence = None
                continue
            heading = re.match(r"^ {0,3}(#{1,6})\s+(.+?)\s*#*\s*$", line)
            if heading and fence is None:
                slug = re.sub(r"[^\w\- ]", "", heading[2].lower()).replace(" ", "-")
                headings.append((index, len(heading[1]), slug))
        matches = [item for item in headings if item[2] == anchor]
        if len(matches) != 1:
            raise ValueError("section anchor must match exactly one heading: " + anchor)
        start, level, _ = matches[0]
        end = next((index for index, depth, _ in headings if index > start and depth <= level), len(lines))
    return {"source": path.as_posix(), "start_line": start + 1, "end_line": end, "text": "".join(lines[start:end])}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sources", nargs="+", help="absolute file or Skill-relative file[#heading-anchor]")
    args = parser.parse_args()
    try:
        records = [read_text(source) for source in args.sources]
    except (OSError, UnicodeError, ValueError) as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=True), file=sys.stderr)
        return 2
    # ASCII JSON preserves Unicode even when shell output is decoded using another code page.
    print(json.dumps(records, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
