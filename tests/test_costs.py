"""
What a read costs, as the README states it. The memory of a read and what it reads are the same on
each run, and are held here. No test reads a clock: the times are the README's own, from
``scripts/measure.py``.
"""

import codecs
import gc
import importlib.util
import sys
import tracemalloc
from collections.abc import Callable
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

import ltr8.unicode_units as units
from ltr8.unicode_units._counts import octet_bound, utf8_bound
from ltr8.unicode_units._range import OCTET_CHUNK, TEXT_CHUNK

ROOT = Path(__file__).resolve().parent.parent


def _measure() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "ltr8_unicode_units_measure", ROOT / "scripts/measure.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


MEASURE = _measure()


def _peak(read: Callable[[Any], Any], subject: Any) -> int:
    return int(MEASURE._peak(read, subject))


def test_nothing_that_the_search_tries_holds_more_than_the_dearest_stated() -> None:
    assert MEASURE.check_memory((4097, 65536)) == []
    assert set(MEASURE.DEAREST_MEMORY) == {entry.name for entry in MEASURE.ENTRIES}


def _given(text: bool, shape: str, n: int) -> Any:
    """``n`` units of a text of supplementary characters, or of octets of the shape."""
    return MEASURE.text_of("U+1F600", n) if text else MEASURE.octets_of(shape, n)


def test_what_a_piecewise_read_holds_does_not_follow_the_length() -> None:
    reads: dict[str, Callable[[Any], Any]] = {
        "code_point_length": units.code_point_length,
        "utf16_length": units.utf16_length,
        "is_valid_utf8": units.is_valid_utf8,
        "utf8_refusal": units.utf8_refusal,
        "lone_surrogate_index": units.lone_surrogate_index,
        "utf8_length": units.utf8_length,
    }
    for name, read in reads.items():
        text = name in ("utf8_length", "lone_surrogate_index")
        for shape in ("100 ASCII, then four octets", "four octets", "FF"):
            small, large = (_peak(read, _given(text, shape, n)) for n in (1 << 17, 1 << 22))
            assert large - small < 1000, (name, shape, small, large)


def test_a_refused_decode_costs_no_more_than_an_accepted_one() -> None:
    # In memory, which is the same on each run; what it reads is held below.
    for shape in (
        "ASCII",
        "two octets",
        "three octets",
        "four octets",
        "100 ASCII, then four octets",
    ):
        unit = MEASURE.OCTET_SHAPES[shape]
        accepted = unit * ((1 << 20) // len(unit))
        refused = accepted[:-1] + b"\xff"
        assert units.is_valid_utf8(accepted)
        assert _peak(MEASURE._refused(units.decode_utf8), refused) <= _peak(
            units.decode_utf8, accepted
        ), shape
        # A check keeps no text, and the decoder's error holds a copy of the piece it refused.
        assert _peak(MEASURE._refused(units.check_utf8), refused) <= (
            _peak(units.check_utf8, accepted) + 16384 + 1024
        ), shape


class _Counting:
    """The host's decoder, counting the octets that it is given."""

    def __init__(self, real: Callable[..., Any]) -> None:
        self.real = real
        self.octets = 0

    def __call__(self, data: Any, errors: str, final: bool) -> Any:
        self.octets += len(data)
        return self.real(data, errors, final)


def _counted(monkeypatch: pytest.MonkeyPatch) -> _Counting:
    counting = _Counting(codecs.utf_8_decode)
    monkeypatch.setattr("ltr8.unicode_units._host.utf_8_decode", counting)
    return counting


def test_a_refusal_reads_to_its_fault_and_no_further(monkeypatch: pytest.MonkeyPatch) -> None:
    counting = _counted(monkeypatch)
    big = b"a" * 100 + b"\xff" + b"a" * (1 << 24)
    assert units.utf8_refusal(big) is not None
    assert counting.octets == 16384  # one piece is given to the decoder, which stops at the fault
    counting.octets = 0
    far = b"a" * 100_000 + b"\xff" + b"b" * (1 << 24)
    refusal = units.utf8_refusal(far)
    assert refusal is not None and refusal.index == 100_000
    assert counting.octets <= 100_000 + 2 * 16384 + 1
    counting.octets = 0
    assert units.is_valid_utf8(far) is False
    assert counting.octets <= 100_000 + 2 * 16384 + 1
    counting.octets = 0
    with pytest.raises(units.Utf8SyntaxError):
        units.check_utf8(far)
    assert counting.octets <= 100_000 + 2 * 16384 + 1


def test_a_refused_decode_reads_the_octets_to_its_fault_alone(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    counting = _Counting(codecs.utf_8_decode)
    monkeypatch.setattr("ltr8.unicode_units._utf8.utf_8_decode", counting)
    far = b"a" * 100_000 + b"\xff" + b"b" * (1 << 24)
    with pytest.raises(units.Utf8SyntaxError) as caught:
        units.decode_utf8(far)
    assert caught.value.index == 100_000
    assert counting.octets <= 100_000 + 2 * 16384 + 1
    counting.octets = 0
    assert units.decode_utf8(far[:100_000]) == "a" * 100_000
    assert counting.octets == 100_000


def test_a_bound_that_the_length_settles_reads_nothing() -> None:
    text = "a" * 1000
    assert utf8_bound(text, 0, 1000, 999, True, 7) == (True, 0)
    assert utf8_bound(text, 0, 1000, 4000, True, 7) == (False, 0)
    assert utf8_bound(text, 0, 1000, 4001, False, 7) == (True, 0)
    assert utf8_bound(text, 0, 1000, 1000, False, 7) == (False, 0)
    assert utf8_bound(text, 0, 1000, -1, True, 7) == (True, 0)
    assert utf8_bound(text, 0, 1000, 0, False, 7) == (False, 0)
    octets = memoryview(b"a" * 1000)
    assert octet_bound(octets, 0, 1000, 249, True, 8) == (True, 0)
    assert octet_bound(octets, 0, 1000, 1000, True, 8) == (False, 0)
    assert octet_bound(octets, 0, 1000, 1001, False, 8) == (True, 0)
    assert octet_bound(octets, 0, 1000, 250, False, 8) == (False, 0)
    assert octet_bound(octets, 0, 1000, -(2**53), True, 8) == (True, 0)
    assert octet_bound(octets, 0, 1000, 2**53 - 1, True, 8) == (False, 0)


def test_a_bound_reads_no_further_than_the_answer_needs() -> None:
    chunk = 16
    # 1000 code points of 3 octets each: 3000 octets. "More than 2000" is known when 2000 octets
    # and what could still come are over it: the pieces read until the rest cannot change it.
    text = "\U000020ac" * 1000
    answer, read = utf8_bound(text, 0, 1000, 2000, True, chunk)
    assert answer is True
    # total + remaining > 2000 where total = 3 * read: 2 * read + 1000 > 2000, so read > 500.
    assert read == 512
    answer, read = utf8_bound(text, 0, 1000, 2999, True, chunk)
    assert answer is True
    assert read == 1000
    answer, read = utf8_bound(text, 0, 1000, 3000, True, chunk)
    assert (answer, read) == (False, 1000)
    # "Fewer than 2500": total + 4 * remaining < 2500 fails to settle until 3 * read + ... all read.
    answer, read = utf8_bound(text, 0, 1000, 2500, False, chunk)
    assert answer is False
    # total + remaining >= 2500: 3 * read + (1000 - read) >= 2500, so read >= 750.
    assert read == 752
    # A range of a larger text is read within itself.
    answer, read = utf8_bound(text, 100, 600, 1000, True, chunk)
    assert answer is True
    assert read == 256
    # Octets: 4000 of four octets are 1000 code points; "more than 500" is known after reading.
    octets = memoryview(b"\xf0\x9f\x98\x80" * 1000)
    answer, read = octet_bound(octets, 0, 4000, 500, True, 16)
    # count + ceil(remaining / 4) > 500: (read + (4000 - read)) / 4 ... with 4 octets a code point
    # the count is read / 4 and what is left is (4000 - read) / 4: the sum is 1000, so it is known
    # at once, from the length alone: 1000 is more than 500.
    assert (answer, read) == (True, 0)
    assert octet_bound(octets, 0, 4000, 999, True, 16) == (True, 0)
    assert octet_bound(octets, 0, 4000, 1000, True, 16) == (False, 4000)
    # Octets of ASCII, each a code point, are counted until the rest cannot reach the limit.
    ascii_octets = memoryview(b"a" * 4000)
    answer, read = octet_bound(ascii_octets, 0, 4000, 3000, True, 16)
    assert answer is True
    # count + ceil(remaining / 4) > 3000: read + (4000 - read) / 4 > 3000, so read > 2666.
    assert read == 2672
    answer, read = octet_bound(ascii_octets, 0, 4000, 1000, False, 16)
    assert answer is False
    # count + ceil(remaining / 4) >= 1000: read + (4000 - read) / 4 >= 1000 holds from the start.
    assert read == 0


def test_a_bound_of_octets_stops_at_the_first_piece_that_settles_it() -> None:
    # The fewest code points that the rest can be is its octets over four, rounded up. Pieces of 4
    # octets of ASCII, so that the rounding decides: 4001 octets leave 1 octet after the last piece.
    n, chunk = 4001, 4
    octets = memoryview(b"a" * n)
    for limit in range(2990, 3010):
        longer = octet_bound(octets, 0, n, limit, True, chunk)
        stop = next(
            p
            for p in range(0, n + chunk, chunk)
            if p + -(-(n - min(p, n)) // 4) > limit or n <= limit
        )
        assert longer == (n > limit, min(stop, n)), limit
    for limit in range(1000, 1010):
        shorter = octet_bound(octets, 0, n, limit, False, chunk)
        stop = next(
            p
            for p in range(0, n + chunk, chunk)
            if n - min(p, n) + min(p, n) < limit or p + -(-(n - min(p, n)) // 4) >= limit
        )
        assert shorter == (n < limit, min(stop, n)), limit


def test_a_bound_of_octets_through_the_public_name_reads_as_little(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    counting = _counted(monkeypatch)
    octets = b"a" * (1 << 24)
    assert units.is_longer_than_code_points(octets, 100) is True
    assert counting.octets == 0
    assert units.is_longer_than_code_points(octets, 1 << 24) is False
    assert counting.octets == 0
    assert units.is_shorter_than_code_points(octets, 1 << 25) is True
    assert counting.octets == 0
    assert units.is_shorter_than_code_points(octets, 1 << 20) is False
    assert counting.octets == 0
    # Between a quarter and the whole, the pieces are read until the rest cannot change the answer:
    # read + (16 Mi - read) / 4 passes 12 Mi after 11,184,811 octets: a piece ends at 683 * 16 Ki.
    mid = 3 * (1 << 22)
    assert units.is_longer_than_code_points(octets, mid) is True
    assert counting.octets == 683 * 16384
    counting.octets = 0
    four = b"\xf0\x9f\x98\x80" * (1 << 22)
    assert units.is_longer_than_code_points(four, 1 << 21) is True
    assert counting.octets == 0
    assert units.is_longer_than_code_points(four, 1 << 22) is False
    assert counting.octets == len(four)


def test_a_text_that_its_length_settles_is_not_copied() -> None:
    text = "\U000020ac" * (1 << 22)
    for read in (
        lambda t: units.is_longer_than_utf8(t, 100),
        lambda t: units.is_longer_than_utf8(t, 1 << 30),
        lambda t: units.is_shorter_than_utf8(t, 1 << 30),
        lambda t: units.is_shorter_than_utf8(t, 0),
        lambda t: units.is_longer_than_code_points(t, 100),
        lambda t: units.is_shorter_than_code_points(t, 1 << 30),
        units.code_point_length,
    ):
        assert _peak(read, text) < 1000


def test_a_part_of_a_large_text_is_read_in_pieces_and_never_cut_from_it() -> None:
    text = "\U000020ac" * (1 << 22)
    assert _peak(lambda t: units.utf8_length(t, 10, (1 << 22) - 10), text) < 40_000
    big = b"\xe2\x82\xac" * (1 << 21)
    assert _peak(lambda t: units.code_point_length(t, 7), big) < 150_000
    assert _peak(lambda t: units.is_valid_utf8(t, 9, len(t) - 9), big) < 150_000


def test_the_pieces_are_the_size_the_readme_states() -> None:
    assert (TEXT_CHUNK, OCTET_CHUNK) == (4096, 16384)


def test_a_read_leaves_nothing_behind() -> None:
    gc.collect()
    tracemalloc.start()
    try:
        for _ in range(3):
            units.code_point_length(b"\xe2\x82\xac" * 100_000)
            units.escape("\x00" * 10_000)
        gc.collect()
        before, _ = tracemalloc.get_traced_memory()
        for _ in range(20):
            units.code_point_length(b"\xe2\x82\xac" * 100_000)
            units.escape("\x00" * 10_000)
            units.quote(b"\xff" * 100)
        gc.collect()
        after, _ = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    assert after - before < 2000


README = (ROOT / "README.md").read_text(encoding="utf-8")
# The column of the Python that runs: the 3.11 column for 3.11 and the 3.15 column for the rest.
COLUMN = 0 if sys.version_info < (3, 12) else 1


def _table(header: str) -> list[list[str]]:
    """The cells of each row of the README's table whose header row begins with ``header``."""
    lines = README.splitlines()
    start = next(i for i, line in enumerate(lines) if line.startswith(header))
    found = []
    for line in lines[start + 2 :]:
        if not line.startswith("|"):
            break
        found.append([cell.strip().strip("`") for cell in line.strip("|").split("|")])
    return found


def _within(measured: int, stated: str) -> bool:
    kilobytes = float(stated.removesuffix(" KB"))
    return abs(measured / 1000 - kilobytes) <= max(0.4, kilobytes * 0.05)


def test_the_readmes_rows_hold_the_memory_of_the_read() -> None:
    rows = {row.label: row for row in MEASURE.rows()}
    stated = _table("| One read |")
    assert [cells[0] for cells in stated] == list(rows)
    for cells in stated:
        row = rows[cells[0]]
        assert _within(_peak(row.read, row.subject), cells[3 + COLUMN]), cells[0]


def test_the_readmes_dearest_inputs_hold_the_memory_of_the_read() -> None:
    entries = {entry.name: entry for entry in MEASURE.ENTRIES}
    stated = _table("| Entry point |")
    assert [cells[0] for cells in stated] == list(entries) == list(MEASURE.DEAREST_MEMORY)
    for cells in stated:
        shape, size = MEASURE.DEAREST_MEMORY[cells[0]]
        assert (cells[1], cells[2]) == (shape, f"{size:,}")
        assert _within(MEASURE.memory_of(entries[cells[0]], shape, size), cells[3 + COLUMN]), cells[
            0
        ]
