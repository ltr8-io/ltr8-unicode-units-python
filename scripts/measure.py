#!/usr/bin/env python3
"""
Measures what each entry point costs, and searches for the text that costs it most.

    python scripts/measure.py            the time and the memory of each row, and the search by time
    python scripts/measure.py --memory   the memory alone, and the search by memory: what CI runs

Each row of the README's tables is a text built here. Its time is the best of five runs of the call
alone, its answer checked before the clock starts; its memory is the most that ``tracemalloc`` saw
allocated beyond the text given. The search tries every shape of text for each entry point, at each
size, and fails where one costs more than the dearest that the README states. No test of the
library holds a clock: ``tests/test_costs.py`` holds the memory and the reads, which do not vary.
"""

import gc
import sys
import time
import tracemalloc
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import ltr8.unicode_units as units

LONE = chr(0xD800)
SIZES = (16, 4096, 4097, 65536, 1_048_576)
# The time of a call is a fixed cost and a cost a unit. The second is the one that a size past a
# piece shows.
TIMED = (65536, 1_048_576)


@dataclass(frozen=True)
class Row:
    """One read of one text, for the README's table: what it is, what it is given and answers."""

    label: str
    subject: Any
    read: Callable[[Any], Any]
    result: Any
    # What the subject is counted in, for the time of each: octets of octets, code points of a text.
    size: int


def _repeat(unit: bytes | str, n: int) -> Any:
    """``n`` units of the repeated shape: ``unit`` is one repeat of it."""
    return (unit * n)[:n]


# The shapes of octets, one repeated: what each costs differs by the kind of string the decoder
# makes (one byte, two or four a code point), by how many octets are a code point, and by whether
# one is a replacement.
OCTET_SHAPES: dict[str, bytes] = {
    "ASCII": b"a",
    "two octets": b"\xc3\xa9",
    "three octets": b"\xe2\x82\xac",
    "four octets": b"\xf0\x9f\x98\x80",
    "FF": b"\xff",
    "a cut sequence of two, E2 82": b"\xe2\x82",
    "a cut sequence of three, F0 9F 98": b"\xf0\x9f\x98",
    "ED A0 80, an encoded surrogate": b"\xed\xa0\x80",
    "F4 90 80 80, past U+10FFFF": b"\xf4\x90\x80\x80",
    "FF, then four octets": b"\xff\xf0\x9f\x98\x80",
    "U+E0020, four octets": b"\xf3\xa0\x80\xa0",
    "100 ASCII, then four octets": b"a" * 100 + b"\xf0\x9f\x98\x80",
    "100 ASCII, then FF": b"a" * 100 + b"\xff",
    "U+0000": b"\x00",
    "U+200B, three octets": b"\xe2\x80\x8b",
    "80, continuation octets": b"\x80",
    "16,380 ASCII, then four octets": b"a" * 16380 + b"\xf0\x9f\x98\x80",
}
TEXT_SHAPES: dict[str, str] = {
    "ASCII": "a",
    "U+00E9": "\U000000e9",
    "U+20AC": "\U000020ac",
    "U+1F600": "\U0001f600",
    "a lone surrogate": LONE,
    "U+0000": "\x00",
    "U+200B": "\U0000200b",
    "U+E0020": "\U000e0020",
    "3 ASCII, then U+1F600": "a" * 3 + "\U0001f600",
    "100 ASCII, then U+1F600": "a" * 100 + "\U0001f600",
}


def octets_of(shape: str, n: int) -> bytes:
    unit = OCTET_SHAPES[shape]
    return (unit * (n // len(unit) + 1))[:n]


def text_of(shape: str, n: int) -> str:
    unit = TEXT_SHAPES[shape]
    return (unit * (n // len(unit) + 1))[:n]


def _last_octet_faulted(shape: str, n: int) -> bytes:
    """The shape, cut to whole repeats less one, and then 0xFF: a fault at the end."""
    unit = OCTET_SHAPES[shape]
    whole = (n // len(unit)) * len(unit)
    return (unit * (n // len(unit)))[: whole - 1] + b"\xff" if whole else b"\xff"


def _fault_at_the_end(octets: bytes) -> bytes:
    return octets[:-1] + b"\xff"


# The entry points, each as a read of a text or of octets that costs what it can: the whole of
# the text read, or the fault at its end.
@dataclass(frozen=True)
class Entry:
    name: str
    kind: str  # "octets" or "text"
    ask: Callable[[Any], Any]


def _refused(read: Callable[[Any], Any]) -> Callable[[Any], Any]:
    def ask(subject: Any) -> Any:
        try:
            return read(subject)
        except units.Utf8SyntaxError as error:
            return (error.reason, error.index, error.length)

    return ask


def _longer_than_all(subject: Any) -> Any:
    return units.is_longer_than_utf8(subject, units.utf8_length(subject))


ENTRIES = (
    Entry("code_point_length", "octets", units.code_point_length),
    Entry("utf16_length", "octets", units.utf16_length),
    Entry("utf8_length", "text", units.utf8_length),
    Entry("is_longer_than_utf8", "text", _longer_than_all),
    Entry(
        "is_shorter_than_utf8",
        "text",
        lambda text: units.is_shorter_than_utf8(text, units.utf8_length(text) + 1),
    ),
    Entry(
        "is_longer_than_code_points",
        "octets",
        lambda octets: units.is_longer_than_code_points(octets, units.code_point_length(octets)),
    ),
    Entry(
        "is_shorter_than_code_points",
        "octets",
        lambda octets: units.is_shorter_than_code_points(
            octets, units.code_point_length(octets) + 1
        ),
    ),
    Entry("decode_utf8", "octets", _refused(units.decode_utf8)),
    Entry("decode_utf8 of accepted octets", "octets", _refused(units.decode_utf8)),
    Entry("check_utf8", "octets", _refused(units.check_utf8)),
    Entry("utf8_refusal", "octets", units.utf8_refusal),
    Entry("is_valid_utf8", "octets", units.is_valid_utf8),
    Entry("quote of a text", "text", units.quote),
    Entry("quote of octets", "octets", units.quote),
    Entry("escape of a text", "text", units.escape),
    Entry("escape of octets", "octets", units.escape),
    Entry("lone_surrogate_index", "text", units.lone_surrogate_index),
    Entry("utf16_index at the end", "text", lambda text: units.utf16_index(text, len(text))),
    Entry(
        "code_point_index_of_utf16 at the end",
        "text",
        lambda text: units.code_point_index_of_utf16(text, units.utf16_index(text, len(text))),
    ),
    Entry(
        "utf8_index at the end",
        "octets",
        lambda octets: units.utf8_index(octets, units.code_point_length(octets)),
    ),
    Entry(
        "code_point_index_of_utf8 at the last octet",
        "octets",
        lambda octets: units.code_point_index_of_utf8(octets, len(octets) - 1),
    ),
)


def _peak(read: Callable[[Any], Any], subject: Any) -> int:
    """The most that a read allocates beyond what it is given, in bytes."""
    gc.collect()
    tracemalloc.start()
    try:
        tracemalloc.reset_peak()
        before, _ = tracemalloc.get_traced_memory()
        read(subject)
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    return peak - before


def _time(read: Callable[[Any], Any], subject: Any, runs: int = 5) -> float:
    """The best of ``runs`` of the call alone, in seconds."""
    best = float("inf")
    for _ in range(runs):
        start = time.perf_counter_ns()
        read(subject)
        best = min(best, (time.perf_counter_ns() - start) / 1e9)
    return best


def subject_of(entry: Entry, shape: str, n: int) -> Any:
    if entry.kind == "text":
        return text_of(shape, n)
    octets = octets_of(shape, n)
    return _fault_at_the_end(octets) if entry.name in FAULTED else octets


# The entries whose dearest read is a fault in the last octet.
FAULTED = frozenset({"decode_utf8", "check_utf8", "utf8_refusal"})


def shapes_of(entry: Entry) -> list[str]:
    return list(TEXT_SHAPES) if entry.kind == "text" else list(OCTET_SHAPES)


def rows() -> list[Row]:
    """The rows of the README's table of what a read costs."""
    result: list[Row] = []

    def add(label: str, subject: Any, read: Callable[[Any], Any], size: int) -> None:
        result.append(Row(label, subject, read, read(subject), size))

    add(
        "code_point_length of 1,048,576 octets of ASCII",
        octets_of("ASCII", 1 << 20),
        units.code_point_length,
        1 << 20,
    )
    add(
        "code_point_length of 1,048,576 octets of FF",
        octets_of("FF", 1 << 20),
        units.code_point_length,
        1 << 20,
    )
    add(
        "utf16_length of 1,048,576 octets of four",
        octets_of("four octets", 1 << 20),
        units.utf16_length,
        1 << 20,
    )
    add(
        "utf8_length of 1,048,576 code points of U+20AC",
        text_of("U+20AC", 1 << 20),
        units.utf8_length,
        1 << 20,
    )
    add(
        "utf8_length of 1,048,576 code points of ASCII",
        text_of("ASCII", 1 << 20),
        units.utf8_length,
        1 << 20,
    )
    add(
        "check_utf8 of 1,048,576 octets of ASCII, then FF",
        b"a" * ((1 << 20) - 1) + b"\xff",
        _refused(units.check_utf8),
        1 << 20,
    )
    add(
        "decode_utf8 of 1,048,576 octets of ASCII, then FF",
        b"a" * ((1 << 20) - 1) + b"\xff",
        _refused(units.decode_utf8),
        1 << 20,
    )
    add("decode_utf8 of 1,048,576 octets of ASCII", b"a" * (1 << 20), units.decode_utf8, 1 << 20)
    add(
        "decode_utf8 of 262,144 supplementary characters",
        octets_of("four octets", 1 << 20),
        units.decode_utf8,
        1 << 20,
    )
    add(
        "escape of 262,144 octets of U+E0020",
        octets_of("U+E0020, four octets", 1 << 20),
        units.escape,
        1 << 20,
    )
    add(
        "code_point_index_of_utf16 of 524,288 code points of U+1F600, from 524,288",
        text_of("U+1F600", 1 << 20),
        lambda text: units.code_point_index_of_utf16(text, (1 << 20) * 2 - 1, 1 << 19),
        1 << 19,
    )
    add(
        "quote of 1,048,576 code points of U+E0020",
        text_of("U+E0020", 1 << 20),
        units.quote,
        1 << 20,
    )
    return result


# The dearest input of each entry point by memory, as the README states it: the shape and the size
# in units. ``check_memory`` fails where a shape or a size that is tried costs more.
DEAREST_MEMORY: dict[str, tuple[str, int]] = {
    "code_point_length": ("16,380 ASCII, then four octets", 65536),
    "utf16_length": ("16,380 ASCII, then four octets", 65536),
    "utf8_length": ("U+1F600", 65536),
    "is_longer_than_utf8": ("3 ASCII, then U+1F600", 65536),
    "is_shorter_than_utf8": ("3 ASCII, then U+1F600", 65536),
    "is_longer_than_code_points": ("16,380 ASCII, then four octets", 65536),
    "is_shorter_than_code_points": ("16,380 ASCII, then four octets", 65536),
    "decode_utf8": ("16,380 ASCII, then four octets", 65536),
    "decode_utf8 of accepted octets": ("16,380 ASCII, then four octets", 1048576),
    "check_utf8": ("16,380 ASCII, then four octets", 65536),
    "utf8_refusal": ("16,380 ASCII, then four octets", 65536),
    "is_valid_utf8": ("16,380 ASCII, then four octets", 65536),
    "quote of a text": ("U+E0020", 4096),
    "quote of octets": ("U+E0020, four octets", 4096),
    "escape of a text": ("U+E0020", 1048576),
    "escape of octets": ("U+0000", 1048576),
    "lone_surrogate_index": ("a lone surrogate", 4096),
    "utf16_index at the end": ("U+1F600", 65536),
    "code_point_index_of_utf16 at the end": ("U+1F600", 65536),
    "utf8_index at the end": ("16,380 ASCII, then four octets", 65536),
    "code_point_index_of_utf8 at the last octet": ("16,380 ASCII, then four octets", 65536),
}


def memory_of(entry: Entry, shape: str, n: int) -> int:
    subject = subject_of(entry, shape, n)
    entry.ask(subject)
    return _peak(entry.ask, subject)


def check_memory(sizes: tuple[int, ...] = SIZES) -> list[str]:
    """What is dearer in memory than the stated dearest of its entry point, and by how much."""
    dearer = []
    for entry in ENTRIES:
        shape, size = DEAREST_MEMORY[entry.name]
        stated = memory_of(entry, shape, size)
        for other in shapes_of(entry):
            for n in sizes:
                peak = memory_of(entry, other, n)
                if peak > stated * 1.01:
                    dearer.append(f"{entry.name}: {other} of {n} holds {peak}, over {stated}")
    return dearer


def search(by: str) -> list[tuple[str, str, int, float]]:
    """
    For each entry point, the dearest shape and size by ``by`` (``memory`` or ``time``) of all that
    it tries, as the entry's name, the shape, the size and the cost.
    """
    found = []
    for entry in ENTRIES:
        best = ("", 0, -1.0)
        for shape in shapes_of(entry):
            for n in SIZES if by == "memory" else TIMED:
                subject = subject_of(entry, shape, n)
                entry.ask(subject)
                cost = (
                    float(_peak(entry.ask, subject))
                    if by == "memory"
                    else _time(entry.ask, subject) / n
                )
                if cost > best[2]:
                    best = (shape, n, cost)
        found.append((entry.name, *best))
    return found


def main() -> int:
    memory_only = sys.argv[1:] == ["--memory"]
    if sys.argv[1:] not in ([], ["--memory"]):
        print(__doc__)
        return 2
    print(f"Python {sys.version.split()[0]}")
    for row in rows():
        peak = _peak(row.read, row.subject)
        line = f"{row.label}: memory {peak / 1000:.1f} KB"
        if not memory_only:
            seconds = _time(row.read, row.subject)
            line += f", time {seconds * 1e9 / row.size:.2f} ns a unit, {seconds * 1e3:.2f} ms"
        print(line)
    dearer = check_memory()
    if dearer:
        print("\n".join(dearer))
        return 1
    print("-- nothing that was tried holds more than the dearest stated for its entry point")
    for by in ("memory",) if memory_only else ("memory", "time"):
        print(f"-- the dearest of each entry point, by {by}")
        for name, shape, n, cost in search(by):
            cost_text = f"{cost / 1000:.1f} KB" if by == "memory" else f"{cost * 1e9:.2f} ns a unit"
            print(f"{name}: {shape}, {n} units, {cost_text}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
