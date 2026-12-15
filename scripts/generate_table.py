#!/usr/bin/env python3
"""
Writes src/ltr8/unicode_units/_escaped.py, the code points that a quotation escapes, from the hub's
own statement of them: the table of The quotation in its conformance/cases/README.md, which
scripts/fetch-references.sh brings to .references/. Nothing of Unicode's data is read, so the table
is the same on every Python. ``--check`` writes nothing, and fails where the file is not what the
hub's statement makes.
"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
README = ROOT / ".references" / "conformance" / "cases" / "README.md"
PIN = ROOT / ".references" / "PIN"
TARGET = ROOT / "src" / "ltr8" / "unicode_units" / "_escaped.py"

HEADER = "| Escaped | What they are |"
_CODE_POINT = re.compile(r"U\+([0-9A-F]{4,6})(?: to U\+([0-9A-F]{4,6}))?")


def statement(readme: str) -> list[tuple[int, int]]:
    """The ranges that the hub's table of The quotation lists, in its order and unmerged."""
    lines = readme.splitlines()
    if lines.count(HEADER) != 1:
        raise SystemExit(f"generate_table: the README has {lines.count(HEADER)} tables of escapes")
    ranges: list[tuple[int, int]] = []
    for line in lines[lines.index(HEADER) + 2 :]:
        if not line.startswith("|"):
            break
        cell = line.split("|")[1]
        # The characters in backquotes are the quotation mark and the backslash, named beside.
        found = _CODE_POINT.findall(re.sub("`[^`]*`", "", cell))
        if not found:
            raise SystemExit(f"generate_table: no code point in the row {line!r}")
        ranges += [(int(first, 16), int(last or first, 16)) for first, last in found]
    return ranges


def merged(ranges: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """The ranges in ascending order, those that overlap or touch made one."""
    result: list[tuple[int, int]] = []
    for first, last in sorted(ranges):
        if result and first <= result[-1][1] + 1:
            result[-1] = (result[-1][0], max(result[-1][1], last))
        else:
            result.append((first, last))
    return result


def render(ranges: list[tuple[int, int]], pin: str) -> str:
    lines = [
        '"""The code points that a quotation escapes, as the hub states them.',
        "",
        f"The hub's commit is {pin}.",
        "",
        "Written by scripts/generate_table.py from the table of The quotation in the hub's",
        "conformance/cases/README.md, and checked in CI. Unicode's data is read by nothing.",
        '"""',
        "",
        "from typing import Final",
        "",
        "# The first and the last code point of each range, ascending, none touching another.",
        "ESCAPED: Final[tuple[tuple[int, int], ...]] = (",
    ]
    lines += [f"    (0x{first:04X}, 0x{last:04X})," for first, last in ranges]
    lines += [")", ""]
    return "\n".join(lines)


def main() -> int:
    if not README.is_file():
        print("generate_table: .references/ is not fetched: run scripts/fetch-references.sh")
        return 1
    pin = PIN.read_text(encoding="utf-8").strip()
    text = render(merged(statement(README.read_text(encoding="utf-8"))), pin)
    if sys.argv[1:] == ["--check"]:
        if not TARGET.is_file() or TARGET.read_text(encoding="utf-8") != text:
            print(f"generate_table: {TARGET.name} is not what the hub's statement makes")
            return 1
        print(f"generate_table: {TARGET.name} is what the hub's statement makes")
        return 0
    if sys.argv[1:]:
        print("usage: generate_table.py [--check]")
        return 2
    TARGET.write_text(text, encoding="utf-8")
    print(f"generate_table: wrote {TARGET.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
