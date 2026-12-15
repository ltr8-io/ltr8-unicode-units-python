"""The quotation, the escapes and the name: the frozen set, its digits, its 40 and its dots."""

import re
import subprocess
import sys
import unicodedata
from itertools import pairwise
from pathlib import Path

import pytest

import ltr8.unicode_units as units
from ltr8.unicode_units._escaped import ESCAPED
from tests import LONE, LONE_LOW

ROOT = Path(__file__).resolve().parent.parent
GENERATOR = ROOT / "scripts" / "generate_table.py"
README = ROOT / ".references" / "conformance" / "cases" / "README.md"


def _escaped() -> set[int]:
    return {point for first, last in ESCAPED for point in range(first, last + 1)}


def _expected_escape(point: int) -> str:
    if point <= 0xFFFF:
        return f"\\u{point:04X}"
    return "\\u{" + f"{point:X}" + "}"


def test_the_table_is_what_the_hubs_statement_makes() -> None:
    done = subprocess.run(
        [sys.executable, "-I", str(GENERATOR), "--check"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert done.returncode == 0, done.stdout + done.stderr


def test_the_table_is_30_ranges_in_order_and_none_touches_another() -> None:
    assert len(ESCAPED) == 30
    assert list(ESCAPED) == sorted(ESCAPED)
    assert all(first <= last for first, last in ESCAPED)
    assert all(a[1] + 1 < b[0] for a, b in pairwise(ESCAPED))
    assert len(_escaped()) == 6_323


def test_each_code_point_is_escaped_exactly_where_the_table_says() -> None:
    escaped = _escaped()
    # The whole of Unicode, in pieces that a quotation takes: 40 code points at most.
    for first in range(0, 0x110000, 40):
        piece = "".join(chr(point) for point in range(first, min(first + 40, 0x110000)))
        expected = "".join(
            _expected_escape(point) if point in escaped else chr(point)
            for point in range(first, min(first + 40, 0x110000))
        )
        assert units.escape(piece) == expected
        assert units.quote(piece) == f'"{expected}"'


def test_the_table_is_held_to_the_hosts_categories_so_that_a_new_one_is_seen() -> None:
    escaped = _escaped()
    categories = {"Cc", "Cf", "Cs", "Zl", "Zp"}
    named = {point for point in range(0x110000) if unicodedata.category(chr(point)) in categories}
    # Every code point of those categories that the host knows is escaped. A version of Unicode
    # that assigns another invisible character outside the reserved ranges is not, and is seen.
    assert named <= escaped
    beyond = escaped - named - {0x22, 0x5C}
    # What is escaped beyond them is the other invisible characters, which the hub names, and the
    # ranges Unicode reserves, and nothing the host calls a letter, a mark, a number or a symbol.
    assert all(unicodedata.category(chr(point)) in {"Cn", "Mn", "Lo", "Cf"} for point in beyond), [
        hex(point) for point in beyond if unicodedata.category(chr(point)) not in {"Cn", "Mn", "Lo"}
    ]


def test_the_set_does_not_follow_the_host() -> None:
    # U+13439 to U+1343F are Cf in Unicode 15.0 and later, and unassigned on Python 3.11. The
    # quotation escapes them on each Python.
    for point in range(0x13430, 0x13440):
        assert units.escape(chr(point)) == _expected_escape(point)
    # What the host's own answers differ in, which the README says: ``repr`` escapes an unassigned
    # code point, and the quotation does not; it escapes no code point beyond the set.
    assert units.escape("\U0000fffe") == "\U0000fffe"
    assert units.escape("\U000378f0") == "\U000378f0"
    assert not "\U0000fffe".isprintable()
    assert units.escape("\U0000e000") == "\U0000e000"
    assert units.escape("\U0000fffd") == "\U0000fffd"
    assert units.escape("\U0010ffff") == "\U0010ffff"


def test_the_digits_of_an_escape() -> None:
    cases = {
        "\x00": "\\u0000",
        "\x1f": "\\u001F",
        '"': "\\u0022",
        "\\": "\\u005C",
        "\x7f": "\\u007F",
        "\u00ad": "\\u00AD",
        "\u200b": "\\u200B",
        "\u2028": "\\u2028",
        "\ufeff": "\\uFEFF",
        "\uffa0": "\\uFFA0",
        "\U000110bd": "\\u{110BD}",
        "\U0001d173": "\\u{1D173}",
        "\U000e0001": "\\u{E0001}",
        "\U000e0020": "\\u{E0020}",
        "\U000e0fff": "\\u{E0FFF}",
        LONE: "\\uD800",
        LONE_LOW: "\\uDFFF",
    }
    for character, escape in cases.items():
        assert units.escape(character) == escape
        assert units.quote(character) == f'"{escape}"'
    assert units.escape("\U000e0fff\U000e1000") == "\\u{E0FFF}\U000e1000"


def test_a_quotation_shows_40_code_points_and_dots_where_more_follow() -> None:
    for size in (0, 1, 39, 40, 41, 42, 100):
        text = "a" * size
        shown = text[:40]
        assert units.quote(text) == f'"{shown}' + ('..."' if size > 40 else '"')
    # 40 code points of escapes, and the 41st that is not shown.
    text = "\x00" * 41
    assert units.quote(text) == '"' + "\\u0000" * 40 + '..."'
    assert units.quote(text[:40]) == '"' + "\\u0000" * 40 + '"'
    # Code points beyond U+FFFF are one each.
    text = "\U0001f600" * 41
    assert units.quote(text) == '"' + "\U0001f600" * 40 + '..."'
    assert units.escape(text) == "\U0001f600" * 41
    # A lone surrogate is one, and so is each of two together.
    text = LONE + LONE_LOW + "b" * 40
    assert units.quote(text) == '"\\uD800\\uDFFF' + "b" * 38 + '..."'
    assert units.escape("a" * 200 + "\x00") == "a" * 200 + "\\u0000"


def test_a_quotation_of_octets_is_that_of_the_text_each_subpart_one_replacement() -> None:
    assert units.quote(b"\xe2\x82A") == '"\ufffdA"'
    assert units.quote(b"\xed\xa0\x80") == '"\ufffd\ufffd\ufffd"'
    assert units.quote(b"\xf0\x80\x80\x80") == '"\ufffd\ufffd\ufffd\ufffd"'
    assert units.escape(b"\xef\xbf\xbd") == "\ufffd"
    assert units.escape(b"") == ""
    assert units.quote(b"") == '""'
    # 40 subparts and one more, and 164 octets of one code point each.
    assert units.quote(b"\xff" * 40) == '"' + "\ufffd" * 40 + '"'
    assert units.quote(b"\xff" * 41) == '"' + "\ufffd" * 40 + '..."'
    assert units.quote(b"\xf0\x9f\x98\x80" * 41) == '"' + "\U0001f600" * 40 + '..."'
    assert units.quote(b"\xf0\x9f\x98\x80" * 40) == '"' + "\U0001f600" * 40 + '"'
    for tail in range(4):
        octets = b"\xf0\x9f\x98\x80" * 40 + b"\xf0\x9f\x98\x80"[:tail]
        assert units.quote(octets) == '"' + "\U0001f600" * 40 + ('..."' if tail else '"')
    # An escaped code point of octets, with a 41st that a window of 164 would cut.
    assert units.quote(b"\x00" * 41) == '"' + "\\u0000" * 40 + '..."'
    big = b"\xc3\xa9" * 200
    assert units.quote(big) == '"' + "\u00e9" * 40 + '..."'
    assert units.escape(big) == "\u00e9" * 200
    assert units.escape(b"\x00" * 5000 + b"\xe2\x82") == "\\u0000" * 5000 + "\ufffd"


def test_the_escape_of_a_large_text_is_the_escape_of_each_piece() -> None:
    text = ("a\x00\u00e9\U000e0020" * 5000) + LONE
    expected = "a\\u0000\u00e9\\u{E0020}" * 5000 + "\\uD800"
    assert units.escape(text) == expected
    assert units.escape(text.encode("utf-8", "surrogatepass")[:-3]) == expected[:-6]


def test_the_name_of_a_code_point() -> None:
    assert units.code_point_name(0) == "U+0000"
    assert units.code_point_name(0x41) == "U+0041"
    assert units.code_point_name(0xFFFF) == "U+FFFF"
    assert units.code_point_name(0x10000) == "U+10000"
    assert units.code_point_name(0x1F600) == "U+1F600"
    assert units.code_point_name(0x10FFFF) == "U+10FFFF"
    assert units.code_point_name(0xD800) == "U+D800"
    assert units.code_point_name(0xDFFF) == "U+DFFF"
    for bad in (-1, 0x110000, -(2**31), 2**31 - 1, 2**64):
        with pytest.raises(ValueError, match=re.escape(f"{bad} is no code point")):
            units.code_point_name(bad)


def test_the_range_of_the_name_is_checked_at_each_edge() -> None:
    assert units.code_point_name(0x10FFFF).endswith("10FFFF")
    with pytest.raises(ValueError, match="no code point"):
        units.code_point_name(0x10FFFF + 1)
    with pytest.raises(ValueError, match="no code point"):
        units.code_point_name(-1)


def test_the_quotation_is_of_one_ordinary_str_whatever_is_given() -> None:
    class Loud(str):
        def __getitem__(self, key: object) -> str:
            raise AssertionError("a method of a subclass ran")

        def __len__(self) -> int:
            return 0

    assert units.quote(Loud("a\x00b")) == '"a\\u0000b"'
    assert units.escape(Loud("a\x00b"), 1) == "\\u0000b"
    assert type(units.quote(Loud("a"))) is str
