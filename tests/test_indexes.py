"""The four conversions of an index, against the table's own starts, over every short text."""

import itertools

import pytest

import ltr8.unicode_units as units
from tests import LONE, LONE_LOW, reference

PIECES = ("a", "\U000000e9", "\U000020ac", "\U0001f600", LONE, LONE_LOW)
OCTET_PIECES = (
    b"A",
    b"\xc3\xa9",
    b"\xe2\x82\xac",
    b"\xf0\x9f\x98\x80",
    b"\xe2\x82",
    b"\x80",
    b"\xed\xa0",
    b"\xf0\x9f",
)


def _units(text: str) -> list[int]:
    """The UTF-16 index at which each code point begins, and the end."""
    places = []
    total = 0
    for character in text:
        places.append(total)
        total += 2 if ord(character) > 0xFFFF else 1
    return [*places, total]


def _texts() -> list[str]:
    return ["".join(each) for n in range(5) for each in itertools.product(PIECES, repeat=n)]


def _octets() -> list[bytes]:
    return [b"".join(each) for n in range(4) for each in itertools.product(OCTET_PIECES, repeat=n)]


def test_the_utf16_index_of_each_code_point_and_of_the_end() -> None:
    for text in _texts():
        places = _units(text)
        for index, place in enumerate(places):
            assert units.utf16_index(text, index) == place
        for index in (-1, len(text) + 1, -(2**31), 2**31 - 1):
            with pytest.raises(IndexError):
                units.utf16_index(text, index)


def test_the_code_point_of_each_utf16_index_rounds_down() -> None:
    for text in _texts():
        places = _units(text)
        for unit in range(places[-1] + 1):
            expected = max(index for index, place in enumerate(places) if place <= unit)
            assert units.code_point_index_of_utf16(text, unit) == expected
        for unit in (-1, places[-1] + 1, -(2**31), 2**31 - 1):
            with pytest.raises(IndexError):
                units.code_point_index_of_utf16(text, unit)


def test_a_high_surrogate_and_a_low_one_are_two_code_points_of_a_str() -> None:
    text = chr(0xD83D) + chr(0xDE00)
    assert len(text) == 2
    assert units.utf16_index(text, 1) == 1
    assert units.utf16_index(text, 2) == 2
    assert units.code_point_index_of_utf16(text, 1) == 1
    assert units.lone_surrogate_index(text) == 0
    assert units.utf8_length(text) == 6
    assert units.quote(text) == '"\\uD83D\\uDE00"'


def test_the_octet_of_each_code_point_and_the_code_point_of_each_octet() -> None:
    for octets in _octets():
        places = reference.starts(octets)
        for index, place in enumerate(places):
            assert units.utf8_index(octets, index) == place
        for index in (-1, len(places), -(2**31), 2**31 - 1):
            with pytest.raises(IndexError):
                units.utf8_index(octets, index)
        for octet in range(len(octets) + 1):
            expected = max(index for index, place in enumerate(places) if place <= octet)
            assert units.code_point_index_of_utf8(octets, octet) == expected, (octets, octet)
        for octet in (-1, len(octets) + 1, -(2**31), 2**31 - 1):
            with pytest.raises(IndexError):
                units.code_point_index_of_utf8(octets, octet)


def test_a_run_of_continuation_octets_is_a_subpart_each() -> None:
    octets = b"\xe2\x82\xac\x80\x80\x80\xe2\x82"
    assert [units.code_point_index_of_utf8(octets, i) for i in range(len(octets) + 1)] == [
        0, 0, 0, 1, 2, 3, 4, 4, 5,
    ]  # fmt: skip
    assert [units.utf8_index(octets, i) for i in range(6)] == [0, 3, 4, 5, 6, 8]


def test_the_range_forms_count_the_code_point_from_pos_and_the_unit_from_the_start() -> None:
    text = "a\U0001f600b\U000020ac" + LONE + "c"
    for pos in range(len(text) + 1):
        for endpos in range(pos, len(text) + 1):
            part = text[pos:endpos]
            before = _units(text)[pos]
            for index in range(len(part) + 1):
                got = units.utf16_index(text, index, pos, endpos)
                assert got == _units(part)[index] + before
            for unit in range(_units(part)[-1] + 1):
                got = units.code_point_index_of_utf16(text, unit + before, pos, endpos)
                assert got == units.code_point_index_of_utf16(part, unit)
            with pytest.raises(IndexError):
                units.code_point_index_of_utf16(text, before - 1, pos, endpos)
            with pytest.raises(IndexError):
                units.code_point_index_of_utf16(text, before + _units(part)[-1] + 1, pos, endpos)
    octets = b"A\xe2\x82\xac\xe2\x82\xf0\x9f\x98\x80\x80"
    for pos in range(len(octets) + 1):
        for endpos in range(pos, len(octets) + 1):
            piece = octets[pos:endpos]
            places = reference.starts(piece)
            for index in range(len(places)):
                assert units.utf8_index(octets, index, pos, endpos) == places[index] + pos
            for octet in range(len(piece) + 1):
                got = units.code_point_index_of_utf8(octets, octet + pos, pos, endpos)
                assert got == units.code_point_index_of_utf8(piece, octet)
            with pytest.raises(IndexError):
                units.code_point_index_of_utf8(octets, pos - 1, pos, endpos)
            with pytest.raises(IndexError):
                units.code_point_index_of_utf8(octets, endpos + 1, pos, endpos)


def test_the_messages_state_the_index_and_the_range_and_nothing_of_the_text() -> None:
    with pytest.raises(IndexError) as caught:
        units.utf16_index("ab", 3)
    assert str(caught.value) == "the code point index 3 is outside 0 to 2"
    with pytest.raises(IndexError) as caught:
        units.code_point_index_of_utf16("a\U0001f600", 4)
    assert str(caught.value) == "the UTF-16 index 4 is outside 0 to 3"
    with pytest.raises(IndexError) as caught:
        units.code_point_index_of_utf16("zz\U0001f600", 0, 2)
    assert str(caught.value) == "the UTF-16 index 0 is outside 2 to 4"
    with pytest.raises(IndexError) as caught:
        units.utf8_index(b"\xe2\x82A", -1)
    assert str(caught.value) == "the code point index -1 is outside 0 to 2"
    with pytest.raises(IndexError) as caught:
        units.utf8_index(b"\xe2\x82A", 3)
    assert str(caught.value) == "the code point index 3 is outside 0 to 2"
    with pytest.raises(IndexError) as caught:
        units.code_point_index_of_utf8(b"\xe2\x82A", 4, 1)
    assert str(caught.value) == "the octet index 4 is outside 1 to 3"
    for error in (IndexError, ValueError):
        assert error is not None


def test_a_character_split_across_a_piece_of_octets_is_read_whole() -> None:
    # A piece is 16,384 octets, and the four-octet character begins at the last 1, 2 or 3 of one.
    for before in (16380, 16381, 16382, 16383, 16384, 32767):
        octets = b"a" * before + "\U0001f600".encode() + b"b" * 5
        text = "a" * before + "\U0001f600" + "b" * 5
        assert units.decode_utf8(octets) == text
        assert units.code_point_length(octets) == len(text)
        assert units.utf16_length(octets) == len(text) + 1
        assert units.utf8_index(octets, before + 1) == before + 4
        assert units.code_point_index_of_utf8(octets, before + 2) == before
        assert units.code_point_index_of_utf8(octets, before + 4) == before + 1
        units.check_utf8(octets)
        refused = units.utf8_refusal(octets[: before + 2])
        assert refused is not None and (refused.index, refused.length) == (before, 2)
