"""
What the host answers near what this library answers, and where it differs: each claim that the
README makes of Python is run here, on each Python of the build.
"""

import re
import unicodedata

import pytest

import ltr8.unicode_units as units
from ltr8.unicode_units import _counts, _quote
from tests import LONE, LONE_LOW


def test_the_hosts_utf_8_sig_strips_a_byte_order_mark_and_utf_8_keeps_it() -> None:
    octets = b"\xef\xbb\xbfA"
    assert octets.decode("utf-8") == "\U0000feffA"
    assert octets.decode("utf-8-sig") == "A"
    assert units.decode_utf8(octets) == "\U0000feffA"
    assert units.code_point_length(octets) == 2
    assert units.utf16_length(octets) == 2


def test_the_hosts_encoder_refuses_a_lone_surrogate_and_the_library_counts_three() -> None:
    with pytest.raises(UnicodeEncodeError):
        LONE.encode("utf-8")
    assert LONE.encode("utf-8", "surrogatepass") == b"\xed\xa0\x80"
    assert units.utf8_length(LONE) == 3
    assert units.utf8_length(LONE + LONE_LOW) == 6
    assert len((LONE + LONE_LOW).encode("utf-8", "surrogatepass")) == 6


def test_a_high_surrogate_then_a_low_one_are_two_code_points_of_a_str() -> None:
    pair = chr(0xD83D) + chr(0xDE00)
    assert len(pair) == 2
    assert units.code_point_length(pair) == 2
    assert units.lone_surrogate_index(pair) == 0
    assert units.lone_surrogate_index(pair, 1) == 1
    assert units.quote(pair) == '"\\uD83D\\uDE00"'
    assert units.utf8_length(pair) == 6
    assert pair != "\U0001f600"
    with pytest.raises(UnicodeEncodeError):
        pair.encode("utf-8")


def test_the_hosts_decoder_holds_the_octets_in_its_error_and_the_library_error_does_not() -> None:
    octets = b"secret\xff"
    with pytest.raises(UnicodeDecodeError) as host:
        octets.decode("utf-8")
    assert host.value.object == octets
    assert (host.value.reason, host.value.start, host.value.end) == ("invalid start byte", 6, 7)
    with pytest.raises(units.Utf8SyntaxError) as ours:
        units.decode_utf8(octets)
    assert not issubclass(type(ours.value), UnicodeError)
    assert octets not in {value for value in vars(ours.value).values() if isinstance(value, bytes)}


def test_the_decoders_three_reasons_are_named_as_the_contract_names_them() -> None:
    for octets, reason, name in (
        (b"\xff", "INVALID_START", "invalid start byte"),
        (b"\xe2\x41", "INVALID_CONTINUATION", "invalid continuation byte"),
        (b"\xe2\x82", "TRUNCATED", "unexpected end of data"),
    ):
        with pytest.raises(UnicodeDecodeError) as host:
            octets.decode("utf-8")
        assert host.value.reason == name
        found = units.utf8_refusal(octets)
        assert found is not None and found.reason == reason


def test_the_hosts_replace_writes_one_replacement_a_maximal_subpart() -> None:
    for octets, count in ((b"\xe2\x82A", 2), (b"\xed\xa0\x80", 3), (b"\xf0\x80\x80\x80", 4)):
        assert len(octets.decode("utf-8", "replace")) == count
        assert units.code_point_length(octets) == count


def test_the_hosts_printable_and_repr_are_not_the_quotation() -> None:
    # An unassigned code point is not printable, and ``repr`` escapes it; the quotation does not.
    unassigned = "\U0000fffe"
    assert not unassigned.isprintable()
    assert repr(unassigned) != "'" + unassigned + "'"
    assert units.escape(unassigned) == unassigned
    # A default ignorable that is a mark is printable, and ``repr`` leaves it; the quotation
    # escapes it.
    joiner = "\U0000034f"
    assert joiner.isprintable()
    assert repr(joiner) == "'" + joiner + "'"
    assert units.escape(joiner) == "\\u034F"
    # The variation selectors are marks too.
    assert units.escape("\U0000fe0f") == "\\uFE0F"
    assert repr("\U0000fe0f") == "'" + "\U0000fe0f" + "'"
    # ``repr`` writes a quote and a backslash as they are in a quotation of the other kind.
    assert repr('"') == "'\"'"
    assert units.escape('"') == "\\u0022"


def test_the_hosts_unicode_data_follows_its_version_and_the_quotation_does_not() -> None:
    marks = [chr(point) for point in range(0x13439, 0x13440)]
    categories = {unicodedata.category(character) for character in marks}
    if unicodedata.unidata_version < "15":
        # Python 3.11: assigned in Unicode 15.0, so the host calls them unassigned.
        assert categories == {"Cn"}
    else:
        assert categories == {"Cf"}
    assert units.escape("".join(marks)) == "".join(f"\\u{{{ord(c):X}}}" for c in marks)


def test_no_pattern_has_a_group_a_look_or_a_possessive_run() -> None:
    # CPython 3.11.0 to 3.11.4 has a fault in ``re`` where the body of a possessive or atomic group
    # fails at or after a repeat. The two patterns of the library are each one class.
    for pattern in (_counts._SURROGATE, _quote._ESCAPED):
        source = pattern.pattern
        assert isinstance(source, str)
        assert source.startswith("[") and source.endswith("]")
        assert "(" not in source
        assert not re.search(r"[*+?}]\+|\(\?", source)
        assert "\\d" not in source and "\\w" not in source and "\\s" not in source


def test_the_pattern_of_surrogates_finds_the_first_of_every_position() -> None:
    for place in range(70):
        text = "a" * place + LONE + "b" * 5 + LONE_LOW
        assert units.lone_surrogate_index(text) == place
    assert units.lone_surrogate_index("\U0001f600" * 10 + LONE_LOW) == 10


def test_a_surrogate_range_is_found_at_each_edge() -> None:
    for point in (0xD7FF, 0xD800, 0xDBFF, 0xDC00, 0xDFFF, 0xE000):
        found = units.lone_surrogate_index("a" + chr(point))
        assert found == (1 if 0xD800 <= point <= 0xDFFF else None), hex(point)
