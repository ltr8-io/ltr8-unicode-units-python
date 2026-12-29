"""
ltr8-unicode-units' adapter to the reader of its hub's suite (``tests/hub/``): the one place the
library's names meet the suite's. ``tests/test_hub_suite.py`` runs the shared tests through it.

The library has no formats: each of the hub's formats is a question the library answers by a
plain function of the package. The adapter's object of a format holds those functions by their own
names, and binds the one option a case sets, a limit, an index or a code point, since the reader
hands a read nothing of the case (``make``).
"""

from collections.abc import Callable, Mapping
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import ltr8.unicode_units as package
from ltr8.unicode_units import (
    Utf8Refusal,
    Utf8SyntaxError,
    check_utf8,
    code_point_index_of_utf8,
    code_point_index_of_utf16,
    code_point_length,
    code_point_name,
    decode_utf8,
    escape,
    is_longer_than_code_points,
    is_longer_than_utf8,
    is_shorter_than_code_points,
    is_shorter_than_utf8,
    is_valid_utf8,
    lone_surrogate_index,
    quote,
    utf8_index,
    utf8_length,
    utf8_refusal,
    utf16_index,
    utf16_length,
)
from tests.hub.suite import (
    Adapter,
    Calls,
    Case,
    Counts,
    FormatAdapter,
    Json,
    Listing,
    Options,
    PortRefusal,
    Read,
    Shape,
    lacking,
    recorded,
)

ROOT = Path(__file__).resolve().parent.parent
PIN = (ROOT / "SUITE_PIN").read_text(encoding="ascii").strip()
_LARGEST = 2**53 - 1
_INDEX = 2**31


# The shapes of the README.


def _int(value: Any) -> bool:
    return type(value) is int and abs(value) <= _LARGEST


def _index(value: Any) -> bool:
    """An index or a code point: an integer from -(2^31) to 2^31 - 1 (The options)."""
    return type(value) is int and -_INDEX <= value < _INDEX


def _bool(value: Any) -> bool:
    return type(value) is bool


def _text(value: Any) -> bool:
    return isinstance(value, str)


def _position(value: Any) -> bool:
    """``{"index": N}``, or ``{}`` of a text that holds no lone surrogate."""
    return value == {} or (
        isinstance(value, dict) and value.keys() == {"index"} and _int(value["index"])
    )


_UTF8_REASONS = {"INVALID_START": True, "INVALID_CONTINUATION": True, "TRUNCATED": True}
_OUT_OF_RANGE = {"OUT_OF_RANGE": False}
_STEPS = (
    "code-point-at",
    "code-point-before",
    "next-code-point-index",
    "previous-code-point-index",
)


def _listing(
    value: Shape,
    options: Mapping[str, Shape] | None = None,
    reasons: Mapping[str, bool] | None = None,
    **more: Any,
) -> Listing:
    return Listing(
        options=options or {},
        reasons=reasons or {},
        constraints=frozenset(),
        value=value,
        **more,
    )


LISTINGS = {
    "code-points": _listing(_int),
    "utf16-units": _listing(_int),
    "utf8-octets": _listing(_int),
    "code-points-more-than": _listing(_bool, {"max": _int}, answers_whether=True),
    "code-points-fewer-than": _listing(_bool, {"min": _int}, answers_whether=True),
    "utf8-octets-more-than": _listing(_bool, {"max": _int}, answers_whether=True),
    "utf8-octets-fewer-than": _listing(_bool, {"min": _int}, answers_whether=True),
    "first-lone-surrogate": _listing(_position),
    "utf8-text": _listing(_text, reasons=_UTF8_REASONS),
    "utf8-maximal-subpart": _listing(_int),
    "quotation": _listing(_text),
    "escape": _listing(_text),
    "utf16-index-of-code-point": _listing(_int, {"index": _index}, _OUT_OF_RANGE),
    "code-point-index-of-utf16": _listing(_int, {"index": _index}, _OUT_OF_RANGE),
    "octet-index-of-code-point": _listing(_int, {"index": _index}, _OUT_OF_RANGE),
    "code-point-index-of-octet": _listing(_int, {"index": _index}, _OUT_OF_RANGE),
    "code-point-name": _listing(_text, {"code_point": _index}, _OUT_OF_RANGE, reads_text=False),
    **{step: _listing(_int, {"index": _index}, _OUT_OF_RANGE) for step in _STEPS},
}


# The answers.


def _of(kind: type) -> Callable[[Any, Calls], Json]:
    """The answer as it is, held to be of the type the case states."""

    def answer(result: Any, calls: Calls) -> Json:
        if type(result) is not kind:
            raise AssertionError(f"a {type(result).__name__}, and not a {kind.__name__}")
        return result

    return answer


def _position_of(result: Any, calls: Calls) -> Json:
    """``lone_surrogate_index``'s answer as the case states it: None is ``{}``."""
    if result is None:
        return {}
    if type(result) is not int:
        raise AssertionError(f"a {type(result).__name__}, and not an index or None")
    return {"index": result}


def _subpart_of(result: Any, calls: Calls) -> Json:
    """The length of the maximal subpart ``utf8_refusal`` answers, 0 of octets that are UTF-8."""
    if result is None:
        return 0
    if type(result) is not Utf8Refusal:
        raise AssertionError(f"a {type(result).__name__}, and not a Utf8Refusal or None")
    return result.length


def _nothing(result: Any, calls: Calls) -> Json:
    """``check_utf8`` answers None of octets that are UTF-8, and makes no text."""
    if result is not None:
        raise AssertionError(f"check_utf8 answered a {type(result).__name__}")
    return None


def _no_text(accepted: Json, text: str) -> Json:
    return None


def _refusal_of(answered: Any) -> PortRefusal | None:
    """A ``Utf8Refusal`` as the reader holds a refusal."""
    if type(answered) is not Utf8Refusal:
        return None
    return PortRefusal("syntax", answered.reason, index=answered.index)


def _bound(function: Callable[..., Any], option: str) -> Callable[[Options | None, Any], Any]:
    """The object of a format whose one option, which every case sets, the library takes per
    call: its function by its own name, bound to the option."""

    def make(options: Options | None, callers: Any) -> Any:
        setting = (options or {})[option]
        return SimpleNamespace(
            **{function.__name__: lambda text, *rest: function(text, setting, *rest)}
        )

    return make


def _functions(*functions: Callable[..., Any]) -> Callable[[Options | None, Any], Any]:
    """The object of a format of no option: the functions that answer it, by their own names."""

    def make(options: Options | None, callers: Any) -> Any:
        return SimpleNamespace(**{f.__name__: f for f in functions})

    return make


def _format(
    kind: str,
    factory: str,
    make: Callable[[Options | None, Any], Any],
    reads: tuple[Read, ...],
    **more: Any,
) -> FormatAdapter:
    return FormatAdapter(
        listing=LISTINGS[kind],
        factory=factory,
        make=make,
        reads=reads,
        refusal_class={"syntax": Utf8SyntaxError} if kind == "utf8-text" else {},
        host_refusals={"OUT_OF_RANGE": IndexError}
        if LISTINGS[kind].reasons == _OUT_OF_RANGE
        else {},
        **more,
    )


def _whether(name: str) -> tuple[Read, ...]:
    return (Read(name, "whether"),)


# What the reads do not ask.


def _host_length(case: Case) -> list[str]:
    """The host's own form of the code points of a text, ``len(text)`` (``docs/surface.md``)."""
    if case.input is None:
        return []
    answered = recorded(len, case.input)
    if answered != case.accepted:
        return [f"len answered {answered!a}, and not {case.accepted!a}"]
    return []


def _host_asked(case: Case) -> list[str]:
    return ["len"] if case.input is not None else []


def _octets(case: Case) -> bytes:
    if case.octets is not None:
        return case.octets
    return (case.input or "").encode("utf-8")


def _raised_subpart(case: Case) -> list[str]:
    """The length of the maximal subpart from the refusal of each raising read, ``check_utf8``
    and ``decode_utf8`` (The length of a refusal)."""
    out = []
    octets = _octets(case)
    for function in (check_utf8, decode_utf8):
        try:
            recorded(function, octets)
        except Utf8SyntaxError as error:
            length = error.length
        else:
            length = 0
        if length != case.accepted:
            out.append(f"{function.__name__} gave the length {length}, and not {case.accepted}")
    return out


def _name_of(case: Case) -> list[str]:
    """A code point named, or refused ``OUT_OF_RANGE`` with a ``ValueError`` (``surface.md``)."""
    point = (case.options or {})["code_point"]
    try:
        answered = recorded(code_point_name, point)
    except ValueError as error:
        if type(error) is not ValueError:
            return [f"code_point_name raised a {type(error).__name__}, and not a ValueError"]
        if case.refused != {"reason": "OUT_OF_RANGE"}:
            return [f"code_point_name refused, expected {case.accepted!a}"]
        return []
    if case.refused is not None:
        return [f"code_point_name answered {answered!a}, expected OUT_OF_RANGE"]
    if answered != case.accepted:
        return [f"code_point_name answered {answered!a}, and not {case.accepted!a}"]
    return []


# The formats.


def _step(kind: str) -> FormatAdapter:
    """A step the port has none of, which it declares ``utf16_steps``: no case of it is asked."""
    return _format(kind, kind, lacking, ())


FORMATS = {
    "code-points": _format(
        "code-points",
        "code_point_length",
        _functions(code_point_length),
        (Read("code_point_length", "raising", answer=_of(int)),),
        more=_host_length,
        more_required=_host_asked,
    ),
    "utf16-units": _format(
        "utf16-units",
        "utf16_length",
        _functions(utf16_length),
        (Read("utf16_length", "raising", answer=_of(int)),),
        reads_strings=False,
    ),
    "utf8-octets": _format(
        "utf8-octets",
        "utf8_length",
        _functions(utf8_length),
        (Read("utf8_length", "raising", answer=_of(int)),),
        reads_octets=False,
    ),
    "code-points-more-than": _format(
        "code-points-more-than",
        "is_longer_than_code_points",
        _bound(is_longer_than_code_points, "max"),
        _whether("is_longer_than_code_points"),
    ),
    "code-points-fewer-than": _format(
        "code-points-fewer-than",
        "is_shorter_than_code_points",
        _bound(is_shorter_than_code_points, "min"),
        _whether("is_shorter_than_code_points"),
    ),
    "utf8-octets-more-than": _format(
        "utf8-octets-more-than",
        "is_longer_than_utf8",
        _bound(is_longer_than_utf8, "max"),
        _whether("is_longer_than_utf8"),
        reads_octets=False,
    ),
    "utf8-octets-fewer-than": _format(
        "utf8-octets-fewer-than",
        "is_shorter_than_utf8",
        _bound(is_shorter_than_utf8, "min"),
        _whether("is_shorter_than_utf8"),
        reads_octets=False,
    ),
    # Its index counts from the start of the whole text, and ``{}`` holds none, which
    # ``Read.indexes`` leaves absent: the read is asked of a range too.
    "first-lone-surrogate": _format(
        "first-lone-surrogate",
        "lone_surrogate_index",
        _functions(lone_surrogate_index),
        (Read("lone_surrogate_index", "raising", answer=_position_of, indexes=("index",)),),
        reads_octets=False,
    ),
    "utf8-text": _format(
        "utf8-text",
        "decode_utf8",
        _functions(decode_utf8, check_utf8, is_valid_utf8, utf8_refusal),
        (
            Read("decode_utf8", "raising", answer=_of(str)),
            Read("check_utf8", "raising", answer=_nothing, expected=_no_text),
            Read("is_valid_utf8", "whether"),
            Read("utf8_refusal", "refusal", refusal=_refusal_of),
        ),
        reads_strings=False,
    ),
    "utf8-maximal-subpart": _format(
        "utf8-maximal-subpart",
        "utf8_refusal",
        _functions(utf8_refusal),
        (Read("utf8_refusal", "raising", answer=_subpart_of),),
        reads_strings=False,
        more=_raised_subpart,
        more_required=lambda case: ["check_utf8", "decode_utf8"],
    ),
    "quotation": _format(
        "quotation", "quote", _functions(quote), (Read("quote", "raising", answer=_of(str)),)
    ),
    "escape": _format(
        "escape", "escape", _functions(escape), (Read("escape", "raising", answer=_of(str)),)
    ),
    # Of a range, the index formats' unit index is absolute (Indexes): the reader would add the
    # range's start in UTF-16 units or octets to the option or the answer, and ``Read.indexes``
    # maps an index into the text in code points alone. So each is asked of the whole text, whose
    # answer is the case's. Its refusal, ``OUT_OF_RANGE``, is the host's ``IndexError``
    # (``docs/surface.md``), stated as a host refusal (``_format``).
    "utf16-index-of-code-point": _format(
        "utf16-index-of-code-point",
        "utf16_index",
        _bound(utf16_index, "index"),
        (Read("utf16_index", "raising", answer=_of(int), ranged=False),),
        reads_octets=False,
    ),
    "code-point-index-of-utf16": _format(
        "code-point-index-of-utf16",
        "code_point_index_of_utf16",
        _bound(code_point_index_of_utf16, "index"),
        (Read("code_point_index_of_utf16", "raising", answer=_of(int), ranged=False),),
        reads_octets=False,
    ),
    "octet-index-of-code-point": _format(
        "octet-index-of-code-point",
        "utf8_index",
        _bound(utf8_index, "index"),
        (Read("utf8_index", "raising", answer=_of(int), ranged=False),),
        reads_strings=False,
    ),
    "code-point-index-of-octet": _format(
        "code-point-index-of-octet",
        "code_point_index_of_utf8",
        _bound(code_point_index_of_utf8, "index"),
        (Read("code_point_index_of_utf8", "raising", answer=_of(int), ranged=False),),
        reads_strings=False,
    ),
    "code-point-name": _format(
        "code-point-name",
        "code_point_name",
        lambda options, callers: SimpleNamespace(),
        (),
        reads_octets=False,
        more=_name_of,
        more_required=lambda case: ["code_point_name"],
    ),
    **{step: _step(step) for step in _STEPS},
}


def _refusal(thrown: BaseException) -> PortRefusal | None:
    """The library's refusal as the reader holds it."""
    if type(thrown) is Utf8SyntaxError:
        return PortRefusal("syntax", thrown.reason, index=thrown.index)
    return None


def _negative(case: Case) -> bool:
    return any(type(n) is int and n < 0 for n in (case.options or {}).values())


ADAPTER = Adapter(
    hub="ltr8-unicode-units",
    pin=PIN,
    root=ROOT,
    formats=FORMATS,
    counts=Counts(
        run=9983,
        skipped={"utf16_steps": 1552},
        asked={
            "by code_point_index_of_utf16": 558,
            "by code_point_index_of_utf8": 2_165,
            "by code_point_length": 14_244,
            "by decode_utf8": 47_488,
            "by escape": 3_273,
            "by is_longer_than_code_points": 8_311,
            "by is_longer_than_utf8": 2_138,
            "by is_shorter_than_code_points": 8_311,
            "by is_shorter_than_utf8": 2_138,
            "by lone_surrogate_index": 1_194,
            "by quote": 3_542,
            "by utf16_index": 490,
            "by utf16_length": 11_635,
            "by utf8_index": 1_360,
            "by utf8_length": 594,
            "by utf8_refusal": 10_720,
            "check_utf8": 1_194,
            "check_utf8(a bytes whose methods lie)": 1_322,
            "check_utf8(a memoryview of a part)": 1_322,
            "check_utf8(a range of a bytearray)": 1_322,
            "check_utf8(a range of a memoryview)": 1_322,
            "check_utf8(a range of bytes in its own characters)": 1_296,
            "check_utf8(a range of bytes)": 1_322,
            "check_utf8(bytearray)": 1_322,
            "check_utf8(bytes)": 1_322,
            "check_utf8(memoryview)": 1_322,
            "code_point_index_of_utf16(str)": 279,
            "code_point_index_of_utf16(a str whose methods lie)": 279,
            "code_point_index_of_utf8(a bytes whose methods lie)": 433,
            "code_point_index_of_utf8(a memoryview of a part)": 433,
            "code_point_index_of_utf8(bytearray)": 433,
            "code_point_index_of_utf8(bytes)": 433,
            "code_point_index_of_utf8(memoryview)": 433,
            "code_point_length(a bytes whose methods lie)": 1_297,
            "code_point_length(a memoryview of a part)": 1_297,
            "code_point_length(a range of a bytearray)": 1_297,
            "code_point_length(a range of a memoryview)": 1_297,
            "code_point_length(a range of a str in its own characters)": 486,
            "code_point_length(a range of a str)": 533,
            "code_point_length(a range of a str beside lone surrogates)": 533,
            "code_point_length(a range of bytes in its own characters)": 1_250,
            "code_point_length(a range of bytes)": 1_297,
            "code_point_length(bytearray)": 1_297,
            "code_point_length(bytes)": 1_297,
            "code_point_length(memoryview)": 1_297,
            "code_point_length(str)": 533,
            "code_point_length(a str whose methods lie)": 533,
            "code_point_name": 33,
            "decode_utf8": 1_194,
            "decode_utf8(a bytes whose methods lie)": 1_322,
            "decode_utf8(a memoryview of a part)": 1_322,
            "decode_utf8(a range of a bytearray)": 1_322,
            "decode_utf8(a range of a memoryview)": 1_322,
            "decode_utf8(a range of bytes in its own characters)": 1_296,
            "decode_utf8(a range of bytes)": 1_322,
            "decode_utf8(bytearray)": 1_322,
            "decode_utf8(bytes)": 1_322,
            "decode_utf8(memoryview)": 1_322,
            "escape(a bytes whose methods lie)": 234,
            "escape(a memoryview of a part)": 234,
            "escape(a range of a bytearray)": 234,
            "escape(a range of a memoryview)": 234,
            "escape(a range of a str in its own characters)": 231,
            "escape(a range of a str)": 235,
            "escape(a range of a str beside lone surrogates)": 235,
            "escape(a range of bytes in its own characters)": 230,
            "escape(a range of bytes)": 234,
            "escape(bytearray)": 234,
            "escape(bytes)": 234,
            "escape(memoryview)": 234,
            "escape(str)": 235,
            "escape(a str whose methods lie)": 235,
            "is_longer_than_code_points(a bytes whose methods lie)": 608,
            "is_longer_than_code_points(a memoryview of a part)": 608,
            "is_longer_than_code_points(a range of a bytearray)": 608,
            "is_longer_than_code_points(a range of a memoryview)": 608,
            "is_longer_than_code_points(a range of a str in its own characters)": 533,
            "is_longer_than_code_points(a range of a str)": 591,
            "is_longer_than_code_points(a range of a str beside lone surrogates)": 591,
            "is_longer_than_code_points(a range of bytes in its own characters)": 550,
            "is_longer_than_code_points(a range of bytes)": 608,
            "is_longer_than_code_points(bytearray)": 608,
            "is_longer_than_code_points(bytes)": 608,
            "is_longer_than_code_points(memoryview)": 608,
            "is_longer_than_code_points(str)": 591,
            "is_longer_than_code_points(a str whose methods lie)": 591,
            "is_longer_than_utf8(a range of a str in its own characters)": 402,
            "is_longer_than_utf8(a range of a str)": 434,
            "is_longer_than_utf8(a range of a str beside lone surrogates)": 434,
            "is_longer_than_utf8(str)": 434,
            "is_longer_than_utf8(a str whose methods lie)": 434,
            "is_shorter_than_code_points(a bytes whose methods lie)": 608,
            "is_shorter_than_code_points(a memoryview of a part)": 608,
            "is_shorter_than_code_points(a range of a bytearray)": 608,
            "is_shorter_than_code_points(a range of a memoryview)": 608,
            "is_shorter_than_code_points(a range of a str in its own characters)": 533,
            "is_shorter_than_code_points(a range of a str)": 591,
            "is_shorter_than_code_points(a range of a str beside lone surrogates)": 591,
            "is_shorter_than_code_points(a range of bytes in its own characters)": 550,
            "is_shorter_than_code_points(a range of bytes)": 608,
            "is_shorter_than_code_points(bytearray)": 608,
            "is_shorter_than_code_points(bytes)": 608,
            "is_shorter_than_code_points(memoryview)": 608,
            "is_shorter_than_code_points(str)": 591,
            "is_shorter_than_code_points(a str whose methods lie)": 591,
            "is_shorter_than_utf8(a range of a str in its own characters)": 402,
            "is_shorter_than_utf8(a range of a str)": 434,
            "is_shorter_than_utf8(a range of a str beside lone surrogates)": 434,
            "is_shorter_than_utf8(str)": 434,
            "is_shorter_than_utf8(a str whose methods lie)": 434,
            "is_valid_utf8(a bytes whose methods lie)": 1_322,
            "is_valid_utf8(a memoryview of a part)": 1_322,
            "is_valid_utf8(a range of a bytearray)": 1_322,
            "is_valid_utf8(a range of a memoryview)": 1_322,
            "is_valid_utf8(a range of bytes in its own characters)": 1_296,
            "is_valid_utf8(a range of bytes)": 1_322,
            "is_valid_utf8(bytearray)": 1_322,
            "is_valid_utf8(bytes)": 1_322,
            "is_valid_utf8(memoryview)": 1_322,
            "len": 533,
            "lone_surrogate_index(a range of a str beside lone surrogates)": 243,
            "lone_surrogate_index(a range of a str in its own characters)": 222,
            "lone_surrogate_index(a range of a str)": 243,
            "lone_surrogate_index(str)": 243,
            "lone_surrogate_index(a str whose methods lie)": 243,
            "quote(a bytes whose methods lie)": 251,
            "quote(a memoryview of a part)": 251,
            "quote(a range of a bytearray)": 251,
            "quote(a range of a memoryview)": 251,
            "quote(a range of a str in its own characters)": 253,
            "quote(a range of a str)": 259,
            "quote(a range of a str beside lone surrogates)": 259,
            "quote(a range of bytes in its own characters)": 245,
            "quote(a range of bytes)": 251,
            "quote(bytearray)": 251,
            "quote(bytes)": 251,
            "quote(memoryview)": 251,
            "quote(str)": 259,
            "quote(a str whose methods lie)": 259,
            "utf16_index(str)": 245,
            "utf16_index(a str whose methods lie)": 245,
            "utf16_length(a bytes whose methods lie)": 1_298,
            "utf16_length(a memoryview of a part)": 1_298,
            "utf16_length(a range of a bytearray)": 1_298,
            "utf16_length(a range of a memoryview)": 1_298,
            "utf16_length(a range of bytes in its own characters)": 1_251,
            "utf16_length(a range of bytes)": 1_298,
            "utf16_length(bytearray)": 1_298,
            "utf16_length(bytes)": 1_298,
            "utf16_length(memoryview)": 1_298,
            "utf8_index(a bytes whose methods lie)": 272,
            "utf8_index(a memoryview of a part)": 272,
            "utf8_index(bytearray)": 272,
            "utf8_index(bytes)": 272,
            "utf8_index(memoryview)": 272,
            "utf8_length(a range of a str in its own characters)": 102,
            "utf8_length(a range of a str)": 123,
            "utf8_length(a range of a str beside lone surrogates)": 123,
            "utf8_length(str)": 123,
            "utf8_length(a str whose methods lie)": 123,
            "utf8_refusal(a bytes whose methods lie)": 2_516,
            "utf8_refusal(a memoryview of a part)": 2_516,
            "utf8_refusal(a range of a bytearray)": 2_516,
            "utf8_refusal(a range of a memoryview)": 2_516,
            "utf8_refusal(a range of bytes in its own characters)": 2_464,
            "utf8_refusal(a range of bytes)": 2_516,
            "utf8_refusal(bytearray)": 2_516,
            "utf8_refusal(bytes)": 2_516,
            "utf8_refusal(memoryview)": 2_516,
        },
    ),
    package=package,
    set_aside={
        "Utf8Reason": "a type of the names a syntax refusal holds",
        "Utf8Refusal": "the refusal answered as data, which utf8_refusal answers and is asked",
    },
    refusal_classes={"syntax": (Utf8SyntaxError,)},
    refusal=_refusal,
    refusal_fields={"reason": "name", "index": "figure", "length": "figure"},
    declared={
        "utf16_steps": (
            "a str's index counts code points, so the port has no step over a UTF-16 index"
        ),
    },
    own={
        "utf16_steps": lambda case: case.format in _STEPS,
        "first_lone_surrogate": lambda case: case.format == "first-lone-surrogate",
        "negative_options": _negative,
    },
    # The README's sections the reader does not read by their headings: what each asks.
    sections={
        "The formats": {
            "len": 533,
            "check_utf8": 1_194,
            "decode_utf8": 1_194,
            "code_point_name": 33,
        },
        "The reasons": "the reasons, read and held to the listing",
        "What a refusal holds": (
            "the contract's rule, held of every refusal a read raises or answers"
        ),
        "The options": "its table of the options, read and held to the listing",
        "The tools": "the hub's tools, of which the shared tests run the plants",
    },
)
