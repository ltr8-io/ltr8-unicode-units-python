"""A read of a part of a larger text, whose ``pos`` and ``endpos`` are as ``re`` takes them."""

import array
import re
import sys
from collections.abc import Callable
from functools import partial
from typing import Any

import pytest

import ltr8.unicode_units as units
from tests import LONE, LONE_LOW

WHOLE = re.compile(r"[\s\S]*")
TEXT = "a\U000000e9" + LONE + "\U000020ac\U0001f600" + LONE_LOW + "z"
OCTETS = b"a\xc3\xa9\xed\xa0\x80\xe2\x82\xac\xf0\x9f\x98\x80\xff\xe2\x82z"
POSITIONS = [*range(-3, 12), 100, sys.maxsize, -sys.maxsize, 2**64]


def _span(text: str | bytes, pos: int, endpos: int) -> tuple[int, int]:
    """Where ``re`` puts the range: it is the oracle of the clamping."""
    pattern: re.Pattern[Any] = re.compile(rb"[\s\S]*") if isinstance(text, bytes) else WHOLE
    # ``re`` takes a C integer, and the clamping of a larger one is the library's own.
    low, high = (max(min(number, sys.maxsize), -sys.maxsize) for number in (pos, endpos))
    found = pattern.match(text, low, high)
    if found is None:
        # ``re`` finds nothing where ``endpos`` is before ``pos``, which is an empty range.
        assert high < max(low, 0)
        start = min(max(low, 0), len(text))
        return start, start
    return found.span()


READS_OF_TEXT: dict[str, Callable[..., Any]] = {
    "code_point_length": units.code_point_length,
    "utf8_length": units.utf8_length,
    "is_longer_than_code_points": lambda text, **range: units.is_longer_than_code_points(
        text, 3, **range
    ),
    "is_shorter_than_code_points": lambda text, **range: units.is_shorter_than_code_points(
        text, 3, **range
    ),
    "is_longer_than_utf8": lambda text, **range: units.is_longer_than_utf8(text, 7, **range),
    "is_shorter_than_utf8": lambda text, **range: units.is_shorter_than_utf8(text, 7, **range),
    "quote": units.quote,
    "escape": units.escape,
}
READS_OF_OCTETS: dict[str, Callable[..., Any]] = {
    "code_point_length": units.code_point_length,
    "utf16_length": units.utf16_length,
    "is_longer_than_code_points": lambda octets, **range: units.is_longer_than_code_points(
        octets, 3, **range
    ),
    "is_shorter_than_code_points": lambda octets, **range: units.is_shorter_than_code_points(
        octets, 3, **range
    ),
    "quote": units.quote,
    "escape": units.escape,
    "is_valid_utf8": units.is_valid_utf8,
    "utf8_refusal": lambda octets, **range: _refusal(units.utf8_refusal(octets, **range)),
}


def _refusal(found: units.Utf8Refusal | None) -> object:
    return None if found is None else (found.reason, found.length)


@pytest.mark.parametrize("name", READS_OF_TEXT)
def test_a_text_is_read_as_the_range_re_gives(name: str) -> None:
    read = READS_OF_TEXT[name]
    for pos in POSITIONS:
        for endpos in POSITIONS:
            start, end = _span(TEXT, pos, endpos)
            expected = read(TEXT[start:end])
            assert read(TEXT, pos=pos, endpos=endpos) == expected, (pos, endpos)


@pytest.mark.parametrize("name", READS_OF_OCTETS)
def test_octets_are_read_as_the_range_re_gives(name: str) -> None:
    read = READS_OF_OCTETS[name]
    for pos in POSITIONS:
        for endpos in POSITIONS:
            start, end = _span(OCTETS, pos, endpos)
            expected = read(OCTETS[start:end])
            assert read(OCTETS, pos=pos, endpos=endpos) == expected, (pos, endpos)
            assert read(bytearray(OCTETS), pos=pos, endpos=endpos) == expected
            assert read(memoryview(OCTETS), pos=pos, endpos=endpos) == expected


def test_a_refusal_indexes_the_whole_octets_and_the_decode_is_the_range() -> None:
    for pos in range(len(OCTETS) + 1):
        for endpos in range(pos, len(OCTETS) + 1):
            part = OCTETS[pos:endpos]
            whole = units.utf8_refusal(OCTETS, pos=pos, endpos=endpos)
            alone = units.utf8_refusal(part)
            if alone is None:
                assert whole is None
                assert units.decode_utf8(OCTETS, pos=pos, endpos=endpos) == part.decode()
            else:
                assert whole == units.utf8_refusal(part) or whole is not None
                assert whole is not None
                assert (whole.reason, whole.index - pos, whole.length) == (
                    alone.reason,
                    alone.index,
                    alone.length,
                )
                with pytest.raises(units.Utf8SyntaxError) as caught:
                    units.decode_utf8(OCTETS, pos=pos, endpos=endpos)
                assert caught.value.index == whole.index
                with pytest.raises(units.Utf8SyntaxError) as caught:
                    units.check_utf8(OCTETS, pos=pos, endpos=endpos)
                assert caught.value.index == whole.index


def test_the_lone_surrogate_found_is_an_index_of_the_whole_text() -> None:
    text = "ab" + LONE + "cd" + LONE_LOW
    assert units.lone_surrogate_index(text) == 2
    assert units.lone_surrogate_index(text, 3) == 5
    assert units.lone_surrogate_index(text, 3, 5) is None
    assert units.lone_surrogate_index(text, endpos=2) is None
    assert units.lone_surrogate_index(text, 6) is None
    assert units.lone_surrogate_index(text, -9, 100) == 2
    assert units.lone_surrogate_index(text, 5, 3) is None


def test_a_position_past_the_end_is_the_end_for_each_conversion() -> None:
    # A clamp without its upper bound answers 10 for the first, where 3 is right.
    for pos in (3, 4, 10, 2**40, sys.maxsize):
        assert units.utf8_index(b"abc", 0, pos) == 3
        assert units.utf16_index("abc", 0, pos) == 3
        assert units.code_point_index_of_utf8(b"abc", 3, pos) == 0
        assert units.code_point_index_of_utf16("abc", 3, pos) == 0
        outsides: list[Callable[[], Any]] = [
            partial(units.utf8_index, b"abc", 1, pos),
            partial(units.utf16_index, "abc", 1, pos),
            partial(units.code_point_index_of_utf8, b"abc", 2, pos),
            partial(units.code_point_index_of_utf16, "abc", 2, pos),
        ]
        for outside in outsides:
            with pytest.raises(IndexError):
                outside()
        # An end past the end is the end as well.
        assert units.utf8_index(b"abc", 3, 0, pos) == 3
        assert units.utf16_index("abc", 3, 0, pos) == 3
        assert units.code_point_index_of_utf8(b"abc", 3, 0, pos) == 3
        assert units.code_point_index_of_utf16("abc", 3, 0, pos) == 3


def test_a_range_is_by_place_or_by_name() -> None:
    assert (
        units.code_point_length("abcdef", 1, 4)
        == units.code_point_length("abcdef", pos=1, endpos=4)
        == 3
    )
    assert units.utf8_length("a\U000000e9z", 1) == 3
    assert units.utf8_length("a\U000000e9z", endpos=2) == 3
    with pytest.raises(TypeError):
        units.utf8_length(text="abc")  # type: ignore[call-arg]


@pytest.mark.parametrize("bad", [1.0, None, "1", b"1", 1.5])
def test_a_position_that_is_no_integer_is_a_type_error(bad: Any) -> None:
    for read in (
        lambda: units.code_point_length("abc", bad),
        lambda: units.code_point_length("abc", 0, bad),
        lambda: units.code_point_length(b"abc", bad),
        lambda: units.utf8_length("abc", bad),
        lambda: units.quote("abc", 0, bad),
        lambda: units.utf8_refusal(b"abc", bad),
        lambda: units.lone_surrogate_index("abc", bad),
        lambda: units.is_longer_than_utf8("abc", 1, bad),
        lambda: units.is_longer_than_code_points(b"abc", 1, 0, bad),
        lambda: units.utf16_index("abc", 1, bad),
        lambda: units.utf8_index(b"abc", 1, 0, bad),
    ):
        with pytest.raises(TypeError):
            read()


@pytest.mark.parametrize("bad", [1.0, None, "1", b"1"])
def test_a_limit_an_index_or_a_code_point_that_is_no_integer_is_a_type_error(bad: Any) -> None:
    for read in (
        lambda: units.is_longer_than_code_points("abc", bad),
        lambda: units.is_shorter_than_code_points(b"abc", bad),
        lambda: units.is_longer_than_utf8("abc", bad),
        lambda: units.is_shorter_than_utf8("abc", bad),
        lambda: units.utf16_index("abc", bad),
        lambda: units.code_point_index_of_utf16("abc", bad),
        lambda: units.utf8_index(b"abc", bad),
        lambda: units.code_point_index_of_utf8(b"abc", bad),
        lambda: units.code_point_name(bad),
    ):
        with pytest.raises(TypeError):
            read()


def test_what_is_not_a_text_or_octets_is_a_type_error() -> None:
    for read in (
        lambda: units.code_point_length(1),  # type: ignore[arg-type]
        lambda: units.code_point_length(None),  # type: ignore[arg-type]
        lambda: units.utf16_length("abc"),  # type: ignore[arg-type]
        lambda: units.utf8_length(b"abc"),  # type: ignore[arg-type]
        lambda: units.utf8_refusal("abc"),  # type: ignore[arg-type]
        lambda: units.decode_utf8("abc"),  # type: ignore[arg-type]
        lambda: units.check_utf8([1]),  # type: ignore[arg-type]
        lambda: units.quote(object()),  # type: ignore[arg-type]
        lambda: units.escape(3),  # type: ignore[arg-type]
        lambda: units.lone_surrogate_index(b"a"),  # type: ignore[arg-type]
        lambda: units.is_longer_than_utf8(b"a", 1),  # type: ignore[arg-type]
        lambda: units.utf16_index(b"a", 0),  # type: ignore[arg-type]
        lambda: units.utf8_index("a", 0),  # type: ignore[arg-type]
    ):
        with pytest.raises(TypeError):
            read()


def test_octets_of_another_shape_are_read_as_bytes_or_refused() -> None:
    shorts = memoryview(array.array("H", [0x4141, 0xA0ED]))
    assert units.code_point_length(shorts) == units.code_point_length(shorts.cast("B"))
    wide = memoryview(bytearray(b"abcdefgh")).cast("B").cast("B", (2, 4))
    assert units.code_point_length(wide) == 8
    stepped = memoryview(bytearray(b"abcdefgh"))[::2]
    with pytest.raises(TypeError):
        units.code_point_length(stepped)
    assert units.code_point_length(memoryview(b"")) == 0


def test_a_bytearray_can_be_resized_after_every_read_and_every_refusal() -> None:
    data = bytearray(b"ab\xe2\x82")
    for read in (
        lambda: units.code_point_length(data),
        lambda: units.utf16_length(data, 1),
        lambda: units.is_valid_utf8(data),
        lambda: units.utf8_refusal(data),
        lambda: units.quote(data),
        lambda: units.utf8_index(data, 1),
        lambda: units.code_point_index_of_utf8(data, 2),
        lambda: units.is_longer_than_code_points(data, 1),
        lambda: units.is_shorter_than_code_points(data, 1),
        lambda: units.escape(data),
        lambda: units.decode_utf8(data, 0, 2),
        lambda: units.check_utf8(data, 0, 2),
    ):
        read()
        data.append(0x41)
        data.pop()
    for refuse in (
        lambda: units.check_utf8(data),
        lambda: units.decode_utf8(data),
        lambda: units.utf8_index(data, 9),
        lambda: units.code_point_index_of_utf8(data, 9),
    ):
        with pytest.raises((units.Utf8SyntaxError, IndexError)) as caught:
            refuse()
        # The error is held, and with it its traceback and the frames of the read.
        data.append(0x41)
        data.pop()
        assert caught.value is not None
