"""
The library against a reading of the contract's Table 3-7 that shares no code with it, over every
short sequence of octets, and a piece at a time against the whole. The host's decoder judges, and
this holds it to the table on each Python that runs the tests.
"""

import itertools
import random

import pytest

import ltr8.unicode_units as units
from ltr8.unicode_units._host import decoded, first_fault, item_length
from tests import reference

# The octets at each edge of each range of the table, and either side of it, and an ASCII one.
EDGES = bytes(
    sorted(
        {0x00, 0x41, 0x7F, 0x80, 0x8F, 0x90, 0x9F, 0xA0, 0xBF, 0xC0, 0xC1, 0xC2, 0xDF}
        | {0xE0, 0xE1, 0xEC, 0xED, 0xEE, 0xEF, 0xF0, 0xF1, 0xF3, 0xF4, 0xF5, 0xFF}
    )
)


def _agrees(octets: bytes) -> None:
    refusal = units.utf8_refusal(octets)
    expected = reference.refusal(octets)
    if expected is None:
        assert refusal is None
    else:
        assert refusal is not None
        assert (refusal.reason, refusal.index, refusal.length) == expected
    assert units.is_valid_utf8(octets) is (expected is None)
    assert units.code_point_length(octets) == reference.code_points(octets)


def _every(length: int, alphabet: bytes) -> list[bytes]:
    return [bytes(each) for each in itertools.product(alphabet, repeat=length)]


def test_one_and_two_octets_every_one() -> None:
    for length in (0, 1, 2):
        for octets in _every(length, bytes(range(256))):
            _agrees(octets)


def test_three_octets_led_by_80_or_above_with_every_second_and_the_edges_third() -> None:
    for first in range(0x80, 0x100):
        for second in range(256):
            for third in EDGES:
                _agrees(bytes((first, second, third)))


def test_three_and_four_octets_of_the_edges() -> None:
    for length in (3, 4):
        for octets in _every(length, EDGES):
            _agrees(octets)


def test_a_sequence_after_text_is_refused_at_its_first_octet() -> None:
    for prefix in (b"", b"A", "\U000000e9".encode(), "\U000020ac".encode(), "\U0001f600".encode()):
        for tail in _every(3, bytes([0x41, 0x80, 0xBF, 0xE0, 0xE2, 0xED, 0xF0, 0xF4, 0xFF])):
            _agrees(prefix + tail)


def test_the_leading_octet_with_every_second_octet_is_the_tables() -> None:
    # Where a table is written in the code, an input for each of its rows: every first octet from
    # 80, with every second.
    for first in range(0x80, 0x100):
        for second in range(256):
            octets = bytes((first, second))
            assert item_length(memoryview(octets), 0, 2) == reference.item(octets, 0)[0]
            with_third = bytes((first, second, 0x80))
            assert item_length(memoryview(with_third), 0, 3) == reference.item(with_third, 0)[0]


def test_every_code_point_is_refused_or_accepted_as_the_table_says() -> None:
    for code_point in range(0x110000):
        if 0xD800 <= code_point <= 0xDFFF:
            continue
        octets = chr(code_point).encode("utf-8")
        assert reference.refusal(octets) is None
    for code_point in range(0xD800, 0xE000):
        octets = chr(code_point).encode("utf-8", "surrogatepass")
        assert reference.refusal(octets) == ("INVALID_CONTINUATION", 0, 1)
        assert units.utf8_refusal(octets) is not None


@pytest.mark.parametrize("chunk", [4, 5, 6, 7, 8, 11, 16384])
def test_a_piece_at_a_time_is_the_whole(chunk: int) -> None:
    generator = random.Random(chunk)
    inputs = [
        bytes(generator.choice(EDGES) for _ in range(generator.randrange(0, 40)))
        for _ in range(3000)
    ]
    inputs += _every(3, bytes([0x41, 0xE2, 0x82, 0xAC, 0xF0, 0x9F, 0x80, 0xFF]))
    for octets in inputs:
        view = memoryview(octets)
        pieces = list(decoded(view, 0, len(octets), chunk))
        assert sum(len(piece) for piece, _ in pieces) == reference.code_points(octets)
        assert "".join(piece for piece, _ in pieces) == octets.decode("utf-8", "replace")
        assert [place for _, place in pieces] == sorted({place for _, place in pieces})
        assert pieces == [] or pieces[-1][1] == len(octets)
        found = first_fault(view, 0, len(octets), chunk)
        expected = reference.refusal(octets)
        if expected is None:
            assert found is None
        else:
            assert found is not None
            assert (found[1], found[2]) == expected[1:]
        # Every piece ends where a sequence ends: the reference starts a code point there.
        starts = set(reference.starts(octets))
        assert all(place in starts for _, place in pieces)


def test_a_piece_of_less_than_four_octets_is_refused() -> None:
    view = memoryview(b"abcdef")
    with pytest.raises(ValueError, match="piece"):
        list(decoded(view, 0, 6, 3))
    with pytest.raises(ValueError, match="piece"):
        first_fault(view, 0, 6, 3)
