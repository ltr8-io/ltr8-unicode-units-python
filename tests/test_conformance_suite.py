"""
The project's conformance suite, the hub's ``conformance/cases/`` at the commit ``HUB_PIN`` of
``scripts/fetch-references.sh`` names, which that script brings into ``.references/``.

``run_suite`` asks every case of a suite of the library and reports what it asked and what failed.
The test of the real suite and the tests that plant a wrong answer both go through it. A suite that
is not fetched, or is of another commit, fails. ``LTR8_HUB_UNICODE_UNITS`` names a checkout of the
hub to read in place of ``.references/``, so that a change of the suite is tried before the pin
moves, and a copy with wrong answers planted in it is shown to fail.
"""

import ast
import os
import re
import subprocess
import sys
from array import array
from collections import Counter
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field, replace
from functools import cache
from pathlib import Path
from typing import Any

import pytest

import ltr8.unicode_units as units
from ltr8.unicode_units._counts import octet_bound, utf8_bound
from tests import LONE, LONE_LOW
from tests.suite_reader import (
    Accepted,
    Case,
    Family,
    Format,
    Refused,
    Shape,
    read_suite,
)

ROOT = Path(__file__).resolve().parent.parent
HUB = "LTR8_HUB_UNICODE_UNITS"

# The cases of each file at the commit pinned, from the hub's table of the families, so that a
# moved pin shows what it brings.
FAMILIES = {
    "bounds.json": 1050,
    "choice-byte-order-mark.json": 35,
    "choice-escape.json": 280,
    "choice-inside-character.json": 195,
    "choice-lone-surrogate-octets.json": 228,
    "choice-negative-limit.json": 110,
    "choice-quotation.json": 306,
    "choice-step-inside-pair.json": 232,
    "code-point-names.json": 33,
    "f5-ff.json": 276,
    "lengths.json": 92,
    "lone-surrogates.json": 224,
    "octet-indexes.json": 192,
    "out-of-range-indexes.json": 88,
    "out-of-range-steps.json": 180,
    "overlong.json": 216,
    "past-last.json": 96,
    "positions.json": 380,
    "replacement-character.json": 100,
    "sampled-indexes.json": 592,
    "sampled-steps.json": 836,
    "sampled.json": 2320,
    "steps.json": 304,
    "surrogates.json": 128,
    "table-3-7.json": 2180,
    "truncation.json": 700,
    "utf16-indexes.json": 162,
}
TOTAL = 11_535
FORMATS_OF_THE_SUITE = {
    "code-points": 1437,
    "utf16-units": 1298,
    "utf8-octets": 123,
    "code-points-more-than": 825,
    "code-points-fewer-than": 825,
    "utf8-octets-more-than": 434,
    "utf8-octets-fewer-than": 434,
    "first-lone-surrogate": 243,
    "utf8-text": 1322,
    "utf8-maximal-subpart": 1194,
    "quotation": 306,
    "escape": 280,
    "utf16-index-of-code-point": 245,
    "code-point-index-of-utf16": 279,
    "octet-index-of-code-point": 272,
    "code-point-index-of-octet": 433,
    "code-point-name": 33,
    "code-point-at": 388,
    "code-point-before": 388,
    "next-code-point-index": 388,
    "previous-code-point-index": 388,
}
STEPS = frozenset(
    {"code-point-at", "code-point-before", "next-code-point-index", "previous-code-point-index"}
)
# What the hub's README lists under The capabilities, by the number of cases that mark each.
CAPABILITIES = {
    "octets": 4_539,
    "lone_surrogates": 2_342,
    "utf16_steps": 1_552,
    "first_lone_surrogate": 243,
    "negative_options": 229,
}
# A ``str`` holds every code point, a lone surrogate among them, so there is none to find in vain;
# octets are read; an ``int`` holds each limit and index of the suite. The index of a UTF-16 unit is
# no index of a ``str``, whose index is a code point's, so the four steps over one are not asked.
DECLARED: frozenset[str] = frozenset({"utf16_steps"})
SKIPPED = {"utf16_steps": 1_552}
RUN = TOTAL - 1_552

_LARGEST = 2**53 - 1
_INDEX_LARGEST = 2**31
_UTF8_REASONS = {"INVALID_START": True, "INVALID_CONTINUATION": True, "TRUNCATED": True}
_OUT_OF_RANGE = {"OUT_OF_RANGE": False}


def _is_int(value: Any) -> bool:
    return type(value) is int and abs(value) <= _LARGEST


def _is_index(value: Any) -> bool:
    return type(value) is int and -_INDEX_LARGEST <= value < _INDEX_LARGEST


def _is_text(value: Any) -> bool:
    return isinstance(value, str)


def _is_bool(value: Any) -> bool:
    return type(value) is bool


def _is_position(value: Any) -> bool:
    return value == {} or (
        isinstance(value, dict) and value.keys() == {"index"} and _is_int(value["index"])
    )


def _format(value: Shape, options: Mapping[str, Shape] | None = None, **kind: Any) -> Format:
    return Format(value=value, options=options or {}, **kind)


FORMATS = {
    "code-points": _format(_is_int),
    "utf16-units": _format(_is_int),
    "utf8-octets": _format(_is_int),
    "code-points-more-than": _format(_is_bool, {"max": _is_int}),
    "code-points-fewer-than": _format(_is_bool, {"min": _is_int}),
    "utf8-octets-more-than": _format(_is_bool, {"max": _is_int}),
    "utf8-octets-fewer-than": _format(_is_bool, {"min": _is_int}),
    "first-lone-surrogate": _format(_is_position),
    "utf8-text": _format(_is_text, reasons=_UTF8_REASONS),
    "utf8-maximal-subpart": _format(_is_int),
    "quotation": _format(_is_text),
    "escape": _format(_is_text),
    "utf16-index-of-code-point": _format(_is_int, {"index": _is_index}, reasons=_OUT_OF_RANGE),
    "code-point-index-of-utf16": _format(_is_int, {"index": _is_index}, reasons=_OUT_OF_RANGE),
    "octet-index-of-code-point": _format(_is_int, {"index": _is_index}, reasons=_OUT_OF_RANGE),
    "code-point-index-of-octet": _format(_is_int, {"index": _is_index}, reasons=_OUT_OF_RANGE),
    "code-point-name": _format(_is_text, {"code_point": _is_index}, reasons=_OUT_OF_RANGE),
    **{
        name: _format(_is_int, {"index": _is_index}, reasons=_OUT_OF_RANGE)
        for name in sorted(STEPS)
    },
}


def marks_of(case: Case) -> frozenset[str]:
    """
    What the case asks that a port may be unable to: the contract's two, and the hub's three, which
    its README states by what in a case marks each.
    """
    marks = {mark for mark in case.capabilities if mark in {"octets", "lone_surrogates"}}
    if case.format in STEPS:
        marks.add("utf16_steps")
    if case.format == "first-lone-surrogate":
        marks.add("first_lone_surrogate")
    if any(type(number) is int and number < 0 for number in case.options.values()):
        marks.add("negative_options")
    return frozenset(marks)


# What is asked of a case, and how the library answers.

# Beside the text of a case: what a larger text may hold before and after it, which a range read
# leaves out. The hostile ones would join the text to what is beside it, were it not cut.
SURROUNDINGS = (
    ("", ""),
    ("\U000000e9\U0001f600", "\U0001f600\U000000e9"),
    (LONE, LONE_LOW),
)
OCTET_SURROUNDINGS = (
    (b"", b""),
    (b"\xc3\xa9\xf0\x9f\x98\x80", b"\xf0\x9f\x98\x80\xc3\xa9"),
    (b"\xe2\x82", b"\x82\xe2"),
    (b"\xff\xf0", b"\x80\xed"),
)


class Loud(str):
    """A ``str`` whose every method lies, which the library reads as the ``str`` it holds."""

    def __len__(self) -> int:
        return 0

    def __getitem__(self, key: Any) -> Any:
        raise AssertionError("a method of a subclass ran")

    def isascii(self) -> bool:
        raise AssertionError("a method of a subclass ran")

    def encode(self, *args: Any, **named: Any) -> bytes:
        raise AssertionError("a method of a subclass ran")

    def __iter__(self) -> Any:
        raise AssertionError("a method of a subclass ran")

    def __eq__(self, other: object) -> bool:
        raise AssertionError("a method of a subclass ran")

    def __hash__(self) -> int:
        raise AssertionError("a method of a subclass ran")

    def __contains__(self, item: object) -> bool:
        raise AssertionError("a method of a subclass ran")

    def __str__(self) -> str:
        raise AssertionError("a method of a subclass ran")


@dataclass(frozen=True)
class Subject:
    """What a read is given, and by what name the read is told apart."""

    label: str
    value: Any
    named: Mapping[str, int]
    # The code points or octets before the range, which an absolute index counts.
    shift: int = 0
    units: int = 0


def u16(text: str) -> int:
    """The UTF-16 units of a text, by the host's encoder, which counts each code point."""
    return len(text.encode("utf-16-le", "surrogatepass")) // 2


def text_subjects(text: str) -> list[Subject]:
    found = [Subject("str", text, {}), Subject("subclass", Loud(text), {})]
    for before, after in SURROUNDINGS:
        start = len(before)
        found.append(
            Subject(
                f"range-{start}",
                before + text + after,
                {"pos": start, "endpos": start + len(text)},
                start,
                u16(before),
            )
        )
        found.append(
            Subject(
                f"subclass-range-{start}",
                Loud(before + text + after),
                {"pos": start, "endpos": start + len(text)},
                start,
                u16(before),
            )
        )
    return found


def octet_subjects(octets: bytes) -> list[Subject]:
    found = [
        Subject("bytes", octets, {}),
        Subject("bytearray", bytearray(octets), {}),
        Subject("memoryview", memoryview(octets), {}),
        Subject("bytes-array", memoryview(array("B", octets)), {}),
    ]
    if len(octets) % 2 == 0:
        found.append(Subject("memoryview-of-shorts", memoryview(array("H", octets)), {}))
    for before, after in OCTET_SURROUNDINGS:
        start = len(before)
        named = {"pos": start, "endpos": start + len(octets)}
        large = before + octets + after
        found.append(Subject(f"bytes-range-{start}", large, named, start))
        found.append(Subject(f"bytearray-range-{start}", bytearray(large), named, start))
        found.append(Subject(f"memoryview-range-{start}", memoryview(large), named, start))
    return found


Answer = tuple[Any, ...]
Read = tuple[str, Callable[[], Answer]]


def _ask(call: Callable[[], Any], shift: int = 0, *, out_of_range: type[Exception]) -> Answer:
    """What a read answers, a refusal of the kind that its format has among them."""
    try:
        return ("ok", call())
    except units.Utf8SyntaxError as error:
        return ("refused", error.reason, error.index - shift)
    except out_of_range:
        return ("refused", "OUT_OF_RANGE", None)


def _text_of(case: Case) -> str:
    assert case.text is not None
    return case.text


def _octets_of(case: Case) -> bytes:
    """The octets that a format of octets reads: a text's UTF-8, or the case's own."""
    if case.octets is not None:
        return case.octets
    return _text_of(case).encode("utf-8")


def _has_octets(case: Case) -> bool:
    return case.octets is not None or not any(0xD800 <= ord(c) < 0xE000 for c in case.text or "")


def _expected(case: Case) -> Answer:
    outcome = case.outcome
    if isinstance(outcome, Accepted):
        value = outcome.value
        if case.format == "first-lone-surrogate":
            return ("ok", value.get("index"))
        return ("ok", value)
    assert isinstance(outcome, Refused)
    return ("refused", outcome.reason, outcome.index)


def _limit(case: Case) -> int:
    (limit,) = case.options.values()
    assert type(limit) is int
    return limit


def _reads(case: Case) -> list[Read]:  # noqa: PLR0915
    """Every read of the library that asks the case's question, and the host's, where it has one."""
    reads: list[Read] = []
    form = case.format
    expected = _expected(case)
    out = IndexError

    def add(label: str, call: Callable[[], Any], shift: int = 0, **kind: Any) -> None:
        reads.append((label, lambda: _ask(call, shift, out_of_range=kind.get("out", out))))

    if form in ("code-points", "utf16-units") or form.startswith("code-points-"):
        pass
    if form == "code-points":
        if case.text is not None:
            add("host-len", lambda: len(_text_of(case)))
            for s in text_subjects(_text_of(case)):
                add(s.label, lambda s=s: units.code_point_length(s.value, **s.named))
        if _has_octets(case):
            for s in octet_subjects(_octets_of(case)):
                add(s.label, lambda s=s: units.code_point_length(s.value, **s.named))
    elif form == "utf16-units":
        for s in octet_subjects(_octets_of(case)):
            add(s.label, lambda s=s: units.utf16_length(s.value, **s.named))
    elif form == "utf8-octets":
        for s in text_subjects(_text_of(case)):
            add(s.label, lambda s=s: units.utf8_length(s.value, **s.named))
        add("host", lambda: len(_text_of(case).encode("utf-8", "surrogatepass")))
    elif form in ("code-points-more-than", "code-points-fewer-than"):
        longer = form.endswith("more-than")
        function = units.is_longer_than_code_points if longer else units.is_shorter_than_code_points
        limit = _limit(case)
        if case.text is not None:
            text = _text_of(case)
            add("host-len", lambda: len(text) > limit if longer else len(text) < limit)
            for s in text_subjects(text):
                add(s.label, lambda s=s: function(s.value, limit, **s.named))
        if _has_octets(case):
            for s in octet_subjects(_octets_of(case)):
                add(s.label, lambda s=s: function(s.value, limit, **s.named))
            for chunk in (4, 5, 7, 4096):
                octets = memoryview(_octets_of(case))
                add(
                    f"chunk-{chunk}",
                    lambda chunk=chunk, octets=octets: octet_bound(
                        octets, 0, len(octets), limit, longer, chunk
                    )[0],
                )
    elif form in ("utf8-octets-more-than", "utf8-octets-fewer-than"):
        longer = form.endswith("more-than")
        bound = units.is_longer_than_utf8 if longer else units.is_shorter_than_utf8
        limit = _limit(case)
        text = _text_of(case)
        size = len(text.encode("utf-8", "surrogatepass"))
        add("host", lambda: size > limit if longer else size < limit)
        for s in text_subjects(text):
            add(s.label, lambda s=s: bound(s.value, limit, **s.named))
        for chunk in (1, 2, 3, 4096):
            add(
                f"chunk-{chunk}",
                lambda chunk=chunk: utf8_bound(text, 0, len(text), limit, longer, chunk)[0],
            )
    elif form == "first-lone-surrogate":
        for s in text_subjects(_text_of(case)):
            add(
                s.label,
                lambda s=s: _shifted(units.lone_surrogate_index(s.value, **s.named), s.shift),
            )
    elif form == "utf8-text":
        _utf8_reads(case, expected, add, reads)
    elif form == "utf8-maximal-subpart":
        for s in octet_subjects(_octets_of(case)):
            add(s.label, lambda s=s: _length_of(s))
    elif form in ("quotation", "escape"):
        quoting = units.quote if form == "quotation" else units.escape
        if case.text is not None:
            for s in text_subjects(_text_of(case)):
                add(s.label, lambda s=s: quoting(s.value, **s.named))
        if _has_octets(case):
            for s in octet_subjects(_octets_of(case)):
                add(s.label, lambda s=s: quoting(s.value, **s.named))
    elif form == "utf16-index-of-code-point":
        index = _limit(case)
        for s in text_subjects(_text_of(case)):
            add(
                s.label,
                lambda s=s: units.utf16_index(s.value, index, **s.named) - s.units,
            )
    elif form == "code-point-index-of-utf16":
        index = _limit(case)
        for s in text_subjects(_text_of(case)):
            add(
                s.label,
                lambda s=s: units.code_point_index_of_utf16(s.value, index + s.units, **s.named),
            )
    elif form == "octet-index-of-code-point":
        index = _limit(case)
        for s in octet_subjects(_octets_of(case)):
            add(s.label, lambda s=s: units.utf8_index(s.value, index, **s.named) - s.shift)
    elif form == "code-point-index-of-octet":
        index = _limit(case)
        for s in octet_subjects(_octets_of(case)):
            add(
                s.label,
                lambda s=s: units.code_point_index_of_utf8(s.value, index + s.shift, **s.named),
            )
    elif form == "code-point-name":
        point = _limit(case)
        reads.append(
            (
                "name",
                lambda: _ask(lambda: units.code_point_name(point), out_of_range=ValueError),
            )
        )
    else:
        raise AssertionError(f"no read of {form}")
    return reads


def _shifted(index: int | None, shift: int) -> int | None:
    return None if index is None else index - shift


def _length_of(s: Subject) -> int:
    refusal = units.utf8_refusal(s.value, **s.named)
    try:
        units.check_utf8(s.value, **s.named)
    except units.Utf8SyntaxError as error:
        raised: tuple[str, int, int] | None = (error.reason, error.index, error.length)
    else:
        raised = None
    # The raised refusal and the answered one are the same, or neither is.
    assert raised == (None if refusal is None else (refusal.reason, refusal.index, refusal.length))
    return 0 if raised is None else raised[2]


def _checked(s: "Subject", text: str | None) -> str | None:
    """What a check answers: it makes no text, so it answers the one the case states."""
    units.check_utf8(s.value, **s.named)
    return text


def _utf8_reads(case: Case, expected: Answer, add: Callable[..., None], reads: list[Read]) -> None:
    octets = _octets_of(case)
    text = case.text
    for s in octet_subjects(octets):
        add("decode-" + s.label, lambda s=s: units.decode_utf8(s.value, **s.named), s.shift)

        def check(s: Subject = s) -> Answer:
            return _ask(
                lambda: _checked(s, text),
                s.shift,
                out_of_range=IndexError,
            )

        def valid(s: Subject = s) -> Answer:
            if units.is_valid_utf8(s.value, **s.named):
                return ("ok", text)
            return ("refused", *expected[1:])

        def refusal(s: Subject = s) -> Answer:
            found = units.utf8_refusal(s.value, **s.named)
            if found is None:
                return ("ok", text)
            return ("refused", found.reason, found.index - s.shift)

        reads += [("check-" + s.label, check), ("valid-" + s.label, valid)]
        reads.append(("refusal-" + s.label, refusal))
    if text is not None:
        # The host's own decoder reads the same text, and holds the octets as the suite does.
        reads.append(("host", lambda: ("ok", octets.decode("utf-8"))))


@dataclass
class Report:
    """What ``run_suite`` asked of a suite, and what it found."""

    files: int = 0
    cases: int = 0
    run: int = 0
    skipped: Counter[str] = field(default_factory=Counter)
    # The failures of each case that failed, by its id, and the faults of the suite.
    failed: dict[str, list[str]] = field(default_factory=dict)
    faults: list[str] = field(default_factory=list)
    by_file: dict[str, int] = field(default_factory=dict)
    marked: Counter[str] = field(default_factory=Counter)

    @property
    def passed(self) -> int:
        return self.run - len(self.failed)


def judge(case: Case) -> list[str]:
    """Each read of the case that does not answer as the case states, by its name."""
    expected = _expected(case)
    failures = []
    for label, read in _reads(case):
        answer = read()
        if answer != expected or type(answer[1]) is not type(expected[1]):
            failures.append(f"{label}: expected {expected!r}, got {answer!r}")
    return failures


def run_suite(suite: Mapping[str, Family], declared: frozenset[str] = DECLARED) -> Report:
    """Asks every case of the suite that is not skipped, and reports. It raises nothing."""
    report = Report()
    for name, family in suite.items():
        report.faults += [f"{name or 'suite'}: {fault}" for fault in family.faults]
        if name:
            report.files += 1
            report.by_file[name] = len(family.cases)
        for case in family.cases:
            report.cases += 1
            report.marked.update(marks_of(case))
            marks = marks_of(case) & declared
            if marks:
                report.skipped.update(marks)
                continue
            report.run += 1
            failures = _judge_case(case)
            if failures:
                report.failed[case.id] = failures
    # A declaration that marks no case is a declaration of something the suite does not ask.
    if report.cases:
        report.faults += [
            f"the declaration of {name} marks no case of the suite"
            for name in sorted(declared - report.marked.keys())
        ]
    return report


def _judge_case(case: Case) -> list[str]:
    try:
        return judge(case)
    except Exception as error:  # a case that raises fails, and the others are asked
        return [f"raised {error!r}"]


def load_suite(root: Path) -> dict[str, Family]:
    """The suite of the checkout at ``root``: fetched, and fetched at the commit it pins."""
    other = os.environ.get(HUB)
    if other is not None:
        return read_suite(Path(other) / "conformance" / "cases", FORMATS)
    fetched = root / ".references" / "PIN"
    pin = _pin(root)
    if not fetched.is_file() or fetched.read_text(encoding="ascii").strip() != pin:
        missing = "the suite is not fetched at HUB_PIN: run scripts/fetch-references.sh"
        return {"": Family(faults=[missing])}
    return read_suite(root / ".references" / "conformance" / "cases", FORMATS)


def _pin(root: Path) -> str:
    found = re.findall(
        r'^HUB_PIN="([0-9a-f]{40})"$',
        (root / "scripts" / "fetch-references.sh").read_text(encoding="utf-8"),
        flags=re.MULTILINE,
    )
    assert len(found) == 1, "scripts/fetch-references.sh holds no one HUB_PIN"
    return str(found[0])


@cache
def _suite() -> dict[str, Family]:
    return load_suite(ROOT)


def _cases() -> list[Case]:
    return [case for family in _suite().values() for case in family.cases]


@cache
def _report() -> Report:
    return run_suite(_suite())


@pytest.mark.parametrize("file", [*FAMILIES, ""], ids=lambda file: file or "suite")
def test_answers_every_case(file: str) -> None:
    family = _suite().get(file)
    assert family is not None, f"{file} is not in the suite"
    prefix = f"{file or 'suite'}: "
    failures = [fault for fault in _report().faults if fault.startswith(prefix)]
    for case in family.cases:
        if case.id in _report().failed:
            failures += [f"{case.id}: {failure}" for failure in _report().failed[case.id]]
    if failures:
        pytest.fail(f"{file}\n" + "\n".join(failures[:50]), pytrace=False)


def test_asks_every_case_there_is() -> None:
    report = _report()
    assert report.faults == []
    assert report.failed == {}
    assert report.by_file == FAMILIES
    assert report.files == len(FAMILIES) == 27
    assert report.cases == TOTAL == sum(FAMILIES.values())
    cases = _cases()
    assert Counter(case.format for case in cases) == FORMATS_OF_THE_SUITE
    # The hub's README lists the same capabilities, each with the cases that mark it.
    assert report.marked == Counter(CAPABILITIES)
    assert report.marked.keys() >= DECLARED
    # The cases that mark a capability the port lacks are skipped, and no others.
    assert report.skipped == Counter(SKIPPED)
    skipped = sum(1 for case in cases if marks_of(case) & DECLARED)
    assert skipped == 1_552
    assert report.run == RUN == 9_983
    assert report.passed == report.run
    # Octets are read, a lone surrogate is held, and a negative limit is answered: each is run.
    run = [case for case in cases if not marks_of(case) & DECLARED]
    assert sum("octets" in case.capabilities for case in run) == 4_539 - sum(
        "octets" in case.capabilities for case in cases if marks_of(case) & DECLARED
    )
    assert sum("lone_surrogates" in marks_of(case) for case in run) == 2_342 - sum(
        "lone_surrogates" in marks_of(case) for case in cases if marks_of(case) & DECLARED
    )
    assert sum("first_lone_surrogate" in marks_of(case) for case in run) == 243
    assert sum("negative_options" in marks_of(case) for case in run) == 229 - sum(
        "negative_options" in marks_of(case) for case in cases if marks_of(case) & DECLARED
    )


def test_the_capabilities_are_those_the_hubs_readme_lists() -> None:
    if HUB in os.environ:
        readme = Path(os.environ[HUB]) / "conformance" / "cases" / "README.md"
    else:
        readme = ROOT / ".references" / "conformance" / "cases" / "README.md"
    rows = re.findall(r"^\| `([a-z_0-9]+)` \| ([0-9,]+) \|", readme.read_text("utf-8"), re.M)
    assert {name: int(count.replace(",", "")) for name, count in rows} == CAPABILITIES


def test_the_skips_are_exactly_the_four_steps() -> None:
    cases = _cases()
    skipped = {case.format for case in cases if marks_of(case) & DECLARED}
    assert skipped == STEPS
    assert all(case.format in STEPS for case in cases if "utf16_steps" in marks_of(case))
    assert Counter(case.format for case in cases if marks_of(case) & DECLARED) == dict.fromkeys(
        STEPS, 388
    )


def test_a_declaration_that_marks_no_case_is_a_fault_of_the_reader() -> None:
    family = next(f for f in _suite().values() if f.cases)
    case = next(c for c in family.cases if not marks_of(c))
    small = {"one": Family(cases=[case])}
    assert run_suite(small, frozenset()).faults == []
    report = run_suite(small, frozenset({"utf16_steps"}))
    assert report.faults == ["the declaration of utf16_steps marks no case of the suite"]
    assert report.run == 1 and report.skipped == Counter()


def test_no_test_skips_and_one_that_does_fails(pytester: pytest.Pytester) -> None:
    # A check that the suite was fetched, made a skip, would pass where the suite is not there. The
    # conftest of the tests turns a skip into a failure, and this is seen in a run of its own.
    pytester.makeconftest((Path(__file__).parent / "conftest.py").read_text(encoding="utf-8"))
    pytester.makepyfile(
        """
        import pytest

        def test_skips():
            pytest.skip("not fetched")

        @pytest.mark.skip
        def test_is_marked():
            pass

        def test_passes():
            pass
        """
    )
    result = pytester.runpytest_inprocess()
    result.assert_outcomes(passed=1, failed=1, errors=1)
    assert "no test of this library is" in result.stdout.str()
    # And nothing in these tests asks for a skip.
    for path in sorted(Path(__file__).parent.glob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        asked = {
            node.attr if isinstance(node, ast.Attribute) else node.id
            for node in ast.walk(tree)
            if isinstance(node, ast.Attribute | ast.Name)
        }
        assert not asked & {"skip", "skipif", "importorskip", "xfail"}, path.name


def test_the_pin_is_one_commit_and_the_suite_is_that_commit() -> None:
    pin = _pin(ROOT)
    assert re.fullmatch(r"[0-9a-f]{40}", pin)
    script = (ROOT / "scripts" / "fetch-references.sh").read_text(encoding="utf-8")
    assert script.count("HUB_PIN=") == 1
    fetched = ROOT / ".references" / "PIN"
    assert fetched.read_text(encoding="ascii").strip() == pin


def test_a_suite_that_is_not_fetched_fails(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / "fetch-references.sh").write_text(
        f'HUB_PIN="{"a" * 40}"\n', encoding="utf-8"
    )
    monkeypatch.delenv(HUB, raising=False)
    missing = run_suite(load_suite(tmp_path))
    assert missing.cases == 0
    assert missing.faults == [
        "suite: the suite is not fetched at HUB_PIN: run scripts/fetch-references.sh"
    ]
    (tmp_path / ".references").mkdir()
    (tmp_path / ".references" / "PIN").write_text("b" * 40 + "\n", encoding="ascii")
    other = run_suite(load_suite(tmp_path))
    assert other.cases == 0
    assert other.faults == [
        "suite: the suite is not fetched at HUB_PIN: run scripts/fetch-references.sh"
    ]


# Wrong answers planted in the cases that the real suite holds, and asked through ``run_suite``.


def _planted(case: Case) -> Report:
    """The case that is changed, run as the real suite is: by ``run_suite``, and alone."""
    return run_suite({"planted.json": Family(cases=[case])})


def _first_and_last(select: Callable[[Case], bool]) -> list[Case]:
    chosen = [case for case in _cases() if not marks_of(case) & DECLARED and select(case)]
    assert chosen, "no case is of the kind"
    return [chosen[0], chosen[-1]]


def _fails(case: Case, wrong: Case) -> None:
    """The wrong case alone fails, and the true one passes."""
    assert _report().failed.get(case.id) is None
    report = _planted(wrong)
    assert list(report.failed) == [case.id], (case.id, report.failed)
    assert not any(line.startswith("raised") for line in report.failed[case.id]), report.failed


def _of(form: str) -> Callable[[Case], bool]:
    return lambda case: case.format == form


def _changed(value: Any) -> Any:
    if isinstance(value, bool):
        return not value
    if isinstance(value, int):
        return value + 1
    if isinstance(value, str):
        return value + "a"
    if value == {}:
        return {"index": 0}
    return {}


def test_finds_a_wrong_answer_of_each_format_first_and_last() -> None:
    for form in FORMATS_OF_THE_SUITE:
        if form in STEPS:
            continue
        for case in _first_and_last(lambda case, form=form: case.format == form):
            if isinstance(case.outcome, Accepted):
                wrong = replace(case, outcome=Accepted(_changed(case.outcome.value), None))
                _fails(case, wrong)
                if case.format != "first-lone-surrogate" and isinstance(case.outcome.value, int):
                    below = case.outcome.value - 1
                    if below >= 0 and not isinstance(case.outcome.value, bool):
                        _fails(case, replace(case, outcome=Accepted(below, None)))
            else:
                assert isinstance(case.outcome, Refused)
                _fails(
                    case,
                    replace(case, outcome=Accepted(0 if "index" in case.options else "", None)),
                )


def test_finds_a_wrong_reason_and_a_wrong_index_of_each_reason() -> None:
    reasons = list(_UTF8_REASONS)
    for reason in reasons:
        for case in _first_and_last(
            lambda case, reason=reason: (
                isinstance(case.outcome, Refused) and case.outcome.reason == reason
            )
        ):
            assert isinstance(case.outcome, Refused)
            index = case.outcome.index
            assert index is not None
            other = reasons[(reasons.index(reason) + 1) % len(reasons)]
            for wrong in (
                replace(case, outcome=replace(case.outcome, reason=other)),
                replace(case, outcome=replace(case.outcome, index=index + 1)),
                *([replace(case, outcome=replace(case.outcome, index=index - 1))] if index else []),
            ):
                _fails(case, wrong)


def test_finds_a_refusal_that_is_a_read_and_a_read_that_is_a_refusal() -> None:
    for case in _first_and_last(lambda case: isinstance(case.outcome, Refused)):
        assert isinstance(case.outcome, Refused)
        if case.format == "utf8-text":
            wrong = replace(case, outcome=Accepted("", None))
        else:
            wrong = replace(case, outcome=Accepted(0, None))
        _fails(case, wrong)
    for case in _first_and_last(_of("utf8-text")):
        if isinstance(case.outcome, Accepted):
            _fails(case, replace(case, outcome=Refused("INVALID_START", 0)))


def test_finds_a_wrong_out_of_range() -> None:
    for form in (
        "utf16-index-of-code-point",
        "code-point-index-of-utf16",
        "octet-index-of-code-point",
        "code-point-index-of-octet",
        "code-point-name",
    ):
        for case in _first_and_last(
            lambda case, form=form: case.format == form and isinstance(case.outcome, Refused)
        ):
            assert isinstance(case.outcome, Refused)
            _fails(case, replace(case, outcome=Refused("OUT_OF_RANGE", 0)))
            _fails(case, replace(case, outcome=Refused("INVALID_START", None)))


def test_finds_a_wrong_answer_in_the_last_member_of_a_text_and_of_a_list() -> None:
    # The last case of each file, whatever its format: a wrong answer in it is found.
    suite = _suite()
    for name in FAMILIES:
        run = [c for c in suite[name].cases if not marks_of(c) & DECLARED]
        if not run:
            assert name.startswith(("sampled-steps", "steps", "out-of-range-steps")) or name in {
                "choice-step-inside-pair.json"
            }
            continue
        case = run[-1]
        wrong = _wrong(case)
        changed = {
            file: replace(family, cases=[wrong if c.id == case.id else c for c in family.cases])
            for file, family in suite.items()
        }
        assert list(run_suite(changed).failed) == [case.id], name


def _wrong(case: Case) -> Case:
    outcome = case.outcome
    if isinstance(outcome, Refused):
        if outcome.index is None:
            return replace(case, outcome=Refused("INVALID_START", 0))
        return replace(case, outcome=replace(outcome, index=outcome.index + 1))
    assert isinstance(outcome, Accepted)
    return replace(case, outcome=Accepted(_changed(outcome.value), None))


def _planted_suite(kind: str, tmp_path: Path) -> tuple[Path, list[str]]:
    base = (
        Path(os.environ[HUB]) / "conformance"
        if HUB in os.environ
        else ROOT / ".references" / "conformance"
    )
    out = tmp_path / "cases"
    done = subprocess.run(
        [
            sys.executable,
            "-I",
            str(base / "tools" / "ltr8cases.py"),
            "plant",
            "--kind",
            kind,
            "--cases",
            str(base / "cases"),
            "--out",
            str(out),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert done.returncode == 0, done.stderr
    return out, done.stdout.splitlines()


def test_the_hubs_tool_plants_wrong_answers_and_each_is_found(tmp_path: Path) -> None:
    out, changed = _planted_suite("answer", tmp_path)
    assert len(changed) >= 3
    report = run_suite(read_suite(out, FORMATS))
    # A plant that no case of the contract can hold is a fault of the reader, and the rest fail.
    refused_by_reader = {i for i in changed for fault in report.faults if f"case {i}:" in fault}
    # Each plant fails, and nothing that was not planted does. A plant of a step is not run.
    found = set(report.failed) | refused_by_reader
    assert found <= set(changed), (changed, report.failed)
    assert found >= {i for i in changed if "step" not in i}, (changed, report.failed)
    assert set(report.failed).isdisjoint(refused_by_reader)


def test_the_hubs_tool_plants_faults_of_layout_and_the_reader_finds_those_it_reads(
    tmp_path: Path,
) -> None:
    # Keys out of order and a second space are the hub's check.py's to find: this reader takes the
    # values, and not the layout. It finds a repeated id and a byte beyond ASCII.
    out, notes = _planted_suite("layout", tmp_path)
    assert len(notes) == 4
    report = run_suite(read_suite(out, FORMATS))
    assert report.faults, (notes, report.faults)
    assert any(fault.split(":")[0] == "suite" for fault in report.faults), report.faults
