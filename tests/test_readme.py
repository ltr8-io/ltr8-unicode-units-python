"""
The README's examples, run as they are written, and the figures it states of the suite and of the
quotation. In an example, an expression with a comment after it has the value whose ``repr`` the
comment is.
"""

import ast
import re
import sys
from pathlib import Path
from typing import Any

import ltr8.unicode_units as library
from ltr8.unicode_units import _escaped, code_point_length, escape, quote
from tests.hub_adapter import ADAPTER

ROOT = Path(__file__).resolve().parent.parent
README = (ROOT / "README.md").read_text(encoding="utf-8")
# The suite's figures at the pin, as the adapter states them and the reader holds them.
RUN = ADAPTER.counts.run
SKIPPED = ADAPTER.counts.skipped
TOTAL = RUN + sum(SKIPPED.values())
DECLARED = frozenset(ADAPTER.declared)
_CAPABILITY = re.compile(r"^\| `([a-z0-9_]+)` \| ([0-9,]+) \|", re.MULTILINE)


def _capabilities() -> dict[str, int]:
    """The capabilities the hub's README lists that a case marks, by the number of cases that mark
    each, which the reader holds to the suite."""
    hub = (ROOT / ".suite" / "conformance" / "cases" / "README.md").read_text(encoding="utf-8")
    listed = {name: int(count.replace(",", "")) for name, count in _CAPABILITY.findall(hub)}
    return {name: count for name, count in listed.items() if count}


# The prose as one line, which is wrapped.
PROSE = " ".join(README.split())
# A block within a list is indented, and so is its fence.
_BLOCK = re.compile(r"^( *)```python\n(.*?)^\1```$", re.MULTILINE | re.DOTALL)
_STATED = re.compile(r"  # (.*)$")


class _Stated(ast.NodeTransformer):
    """Passes each expression that has a comment to ``check``, with the comment."""

    def __init__(self, lines: list[str]) -> None:
        self._lines = lines
        self.count = 0

    def visit_Expr(self, node: ast.Expr) -> ast.AST:
        assert node.end_lineno is not None
        comment = _STATED.search(self._lines[node.end_lineno - 1])
        if comment is None:
            return node
        self.count += 1
        arguments = [node.value, ast.Constant(comment[1])]
        return ast.Expr(ast.Call(ast.Name("check", ast.Load()), arguments, []))


def test_the_examples_answer_as_written() -> None:
    def check(value: object, stated: str) -> None:
        assert repr(value) == stated

    # One after another, as a reader meets them, so a later one uses the names of an earlier.
    names: dict[str, Any] = {"check": check}
    blocks = _BLOCK.findall(README)
    assert len(blocks) == README.count("```python") == 4
    stated = 0
    for indent, block in blocks:
        source = "".join(line.removeprefix(indent) for line in block.splitlines(keepends=True))
        transformer = _Stated(source.splitlines())
        tree = ast.fix_missing_locations(transformer.visit(ast.parse(source)))
        exec(compile(tree, "README.md", "exec"), names)
        # A comment after anything but an expression would not be checked.
        assert transformer.count == len(re.findall(_STATED.pattern, source, re.MULTILINE))
        stated += transformer.count
    assert stated == 21


def test_names_every_public_name() -> None:
    for name in library.__all__:
        assert f"`{name}" in README, name


def test_states_the_conformance_counts() -> None:
    assert f"{TOTAL:,} cases of 27 files" in PROSE
    assert f"skips the {SKIPPED['utf16_steps']:,} cases of the four steps" in PROSE
    assert f"It runs {RUN:,}" in PROSE
    assert {"utf16_steps"} == DECLARED
    marked = re.search(r"suite marks (.*?); the port", PROSE)
    assert marked is not None
    assert marked[1].replace(" and ", ", ").split(", ") == [
        f"{count:,} `{capability}`" for capability, count in _capabilities().items()
    ]
    assert "Python 3.11 or later" in PROSE
    assert sys.version_info >= (3, 11)


def test_states_the_quotation() -> None:
    assert "a table of 30 ranges, 6,323 code points" in PROSE
    assert len(_escaped.ESCAPED) == 30
    assert sum(high - low + 1 for low, high in _escaped.ESCAPED) == 6323
    assert "A quotation is of 40 code points" in PROSE
    assert quote("x" * 41).endswith('..."') and len(quote("x" * 41)) == 40 + 5
    assert escape("\U00000041\U0000007f") == "A\\u007F"
    assert code_point_length(b"\xe2\x82A") == 2


def test_states_the_rules_a_newcomer_meets() -> None:
    pair = chr(0xD83D) + chr(0xDE00)
    assert library.utf8_length(pair) == 6
    assert library.lone_surrogate_index(pair) == 0
    assert library.decode_utf8(b"\xef\xbb\xbfA") == "\U0000feffA"
    assert library.is_longer_than_code_points("", -1) and not library.is_shorter_than_code_points(
        "", -1
    )
    for octets, reason in (
        (b"\xc0\xaf", "INVALID_START"),
        (b"\xf5\x80\x80\x80", "INVALID_START"),
        (b"\xe0\x80\xaf", "INVALID_CONTINUATION"),
        (b"\xed\xa0\x80", "INVALID_CONTINUATION"),
        (b"\xf4\x90\x80\x80", "INVALID_CONTINUATION"),
    ):
        refusal = library.utf8_refusal(octets)
        assert refusal is not None and refusal.reason == reason and refusal.index == 0
