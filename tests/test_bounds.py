"""
The four bounds answer what the length says, at every limit and in every range, whole and in
pieces of every small size. What each reads is held in ``test_costs.py``.
"""

import pytest

import ltr8.unicode_units as units
from ltr8.unicode_units._counts import octet_bound, utf8_bound
from tests import LONE, LONE_LOW
from tests.reference import code_points

TEXTS = [
    "",
    "a",
    "abc",
    "a\U000000e9\U000020ac\U0001f600z",
    "\U0001f600\U0001f600\U0001f600",
    "\U000020ac" * 5,
    "a" + LONE + "b" + LONE_LOW,
    LONE + LONE_LOW,
]
OCTETS = [
    b"",
    b"abc",
    "a\U000000e9\U000020ac\U0001f600z".encode(),
    b"\xf0\x9f\x98\x80" * 3,
    b"\xe2\x82a\xff\xed\xa0\x80",
    b"\xf0\x9f\x98\xf0\x9f\x98\x80\xe1\x80",
    b"\x80" * 7,
]


def _utf8_length(text: str) -> int:
    return len(text.encode("utf-8", "surrogatepass"))


@pytest.mark.parametrize("text", TEXTS)
def test_a_text_bound_is_the_length_compared_at_every_limit_and_in_every_range(text: str) -> None:
    size = len(text)
    for pos in range(size + 1):
        for endpos in range(pos, size + 1):
            part = text[pos:endpos]
            for limit in range(-2, 4 * size + 4):
                where = (text, limit, pos, endpos)
                assert units.is_longer_than_code_points(text, limit, pos, endpos) is (
                    len(part) > limit
                ), where
                assert units.is_shorter_than_code_points(text, limit, pos, endpos) is (
                    len(part) < limit
                ), where
                assert units.is_longer_than_utf8(text, limit, pos, endpos) is (
                    _utf8_length(part) > limit
                ), where
                assert units.is_shorter_than_utf8(text, limit, pos, endpos) is (
                    _utf8_length(part) < limit
                ), where


@pytest.mark.parametrize("text", TEXTS)
def test_the_octets_of_a_text_are_those_of_its_range(text: str) -> None:
    for pos in range(len(text) + 1):
        for endpos in range(pos, len(text) + 1):
            assert units.utf8_length(text, pos, endpos) == _utf8_length(text[pos:endpos])


@pytest.mark.parametrize("text", TEXTS)
def test_a_text_bound_in_pieces_of_each_small_size_answers_alike(text: str) -> None:
    size = len(text)
    for chunk in (1, 2, 3, 5):
        for limit in range(-2, 4 * size + 4):
            longer, _ = utf8_bound(text, 0, size, limit, True, chunk)
            shorter, _ = utf8_bound(text, 0, size, limit, False, chunk)
            assert longer is (_utf8_length(text) > limit), (text, limit, chunk)
            assert shorter is (_utf8_length(text) < limit), (text, limit, chunk)


@pytest.mark.parametrize("octets", OCTETS)
def test_an_octet_bound_is_the_count_compared_at_every_limit_and_in_every_range(
    octets: bytes,
) -> None:
    size = len(octets)
    for pos in range(size + 1):
        for endpos in range(pos, size + 1):
            count = code_points(octets[pos:endpos])
            for limit in range(-2, size + 4):
                where = (octets, limit, pos, endpos)
                assert units.is_longer_than_code_points(octets, limit, pos, endpos) is (
                    count > limit
                ), where
                assert units.is_shorter_than_code_points(octets, limit, pos, endpos) is (
                    count < limit
                ), where


@pytest.mark.parametrize("octets", OCTETS)
def test_an_octet_bound_in_pieces_of_each_small_size_answers_alike(octets: bytes) -> None:
    view = memoryview(octets)
    count = code_points(octets)
    for chunk in (4, 5, 6, 7, 16):
        for limit in range(-2, len(octets) + 4):
            longer, _ = octet_bound(view, 0, len(octets), limit, True, chunk)
            shorter, _ = octet_bound(view, 0, len(octets), limit, False, chunk)
            assert longer is (count > limit), (octets, limit, chunk)
            assert shorter is (count < limit), (octets, limit, chunk)
