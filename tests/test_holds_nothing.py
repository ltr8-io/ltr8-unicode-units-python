"""
A refusal holds nothing of the input, by every path that refuses: no message holds a character or
an octet of what was refused, no refusal has a cause, a context or a note, and no frame of its
traceback holds a copy of the input, as octets, as a text, in a list or as a piece. The caller's
own object is the one thing that a frame may hold, as the argument that it was given.
"""

import re
import tracemalloc
import types
from collections.abc import Callable
from functools import partial
from typing import Any

import pytest

import ltr8.unicode_units as units

# Each input is made of one word, and long enough to be read in more than one piece, so that a
# piece that a frame keeps holds the word.
WORD = "secret"
MARK = WORD[:4]
OCTETS = (WORD.encode() * 4000)[: 16384 * 2 + 100]
TEXT = (WORD * 4000)[: 4096 * 2 + 100]
FAULTED = OCTETS + b"\xff" + OCTETS[:50]
CUT = OCTETS + b"\xe2\x82"
SPLIT_TEXT = TEXT + chr(0xD800) + TEXT[:20]
HOST = "ltr8.unicode_units"

# Each path that refuses, as the call, the kind of error it raises, and the input it is given.
PATHS: list[tuple[str, Callable[[], Any], type[Exception], Any]] = []


def _path(name: str, call: Callable[[], Any], kind: type[Exception], given: Any) -> None:
    PATHS.append((name, call, kind, given))


for _label, _octets in (("faulted", FAULTED), ("cut", CUT)):
    for _make in (bytes, bytearray, memoryview):
        _given = _make(_octets)
        _path(
            f"check_utf8 {_label} {_make.__name__}",
            partial(units.check_utf8, _given),
            units.Utf8SyntaxError,
            _given,
        )
        _path(
            f"decode_utf8 {_label} {_make.__name__}",
            partial(units.decode_utf8, _given),
            units.Utf8SyntaxError,
            _given,
        )
_path(
    "check_utf8 in a range",
    lambda: units.check_utf8(FAULTED, 5, 40000),
    units.Utf8SyntaxError,
    FAULTED,
)
_path(
    "decode_utf8 in a range",
    lambda: units.decode_utf8(FAULTED, 5, 40000),
    units.Utf8SyntaxError,
    FAULTED,
)
for _make in (bytes, bytearray, memoryview):
    _given = _make(OCTETS)
    for _wanted in (-1, 10**9, len(OCTETS) + 1):
        _path(
            f"utf8_index {_make.__name__} {_wanted}",
            partial(units.utf8_index, _given, _wanted),
            IndexError,
            _given,
        )
        _path(
            f"code_point_index_of_utf8 {_make.__name__} {_wanted}",
            partial(units.code_point_index_of_utf8, _given, _wanted),
            IndexError,
            _given,
        )
_path(
    "utf8_index of ill-formed octets", lambda: units.utf8_index(FAULTED, 10**9), IndexError, FAULTED
)
_path(
    "code_point_index_of_utf8 of ill-formed octets",
    lambda: units.code_point_index_of_utf8(FAULTED, -1),
    IndexError,
    FAULTED,
)
for _wanted in (-1, 10**9, 2 * len(TEXT) + 5):
    _path(f"utf16_index {_wanted}", partial(units.utf16_index, TEXT, _wanted), IndexError, TEXT)
    _path(
        f"code_point_index_of_utf16 {_wanted}",
        partial(units.code_point_index_of_utf16, TEXT, _wanted),
        IndexError,
        TEXT,
    )
_path(
    "utf16_index of a lone surrogate",
    lambda: units.utf16_index(SPLIT_TEXT, 10**9),
    IndexError,
    SPLIT_TEXT,
)
_path(
    "code_point_index_of_utf16 in a range",
    lambda: units.code_point_index_of_utf16(TEXT, 10**9, 7, 5000),
    IndexError,
    TEXT,
)
_path("utf8_index in a range", lambda: units.utf8_index(OCTETS, 10**9, 7, 5000), IndexError, OCTETS)
# The kinds of the arguments that a read is not given.
_path("decode_utf8 of a text", lambda: units.decode_utf8(TEXT), TypeError, TEXT)  # type: ignore[arg-type]
_path("check_utf8 of a text", lambda: units.check_utf8(TEXT), TypeError, TEXT)  # type: ignore[arg-type]
_path("utf8_length of octets", lambda: units.utf8_length(OCTETS), TypeError, OCTETS)  # type: ignore[arg-type]
_LIST = [TEXT]
_path("escape of a list", lambda: units.escape(_LIST), TypeError, _LIST)  # type: ignore[arg-type]
_path("quote of an int", lambda: units.quote(5), TypeError, 5)  # type: ignore[arg-type]
_path("an index that is no int", lambda: units.utf8_index(OCTETS, "x"), TypeError, OCTETS)  # type: ignore[arg-type]
_path("a position that is no int", lambda: units.decode_utf8(OCTETS, "x"), TypeError, OCTETS)  # type: ignore[arg-type]
_path(
    "a text with a position that is no int",
    lambda: units.utf8_length(TEXT, "x"),  # type: ignore[arg-type]
    TypeError,
    TEXT,
)
_path("code_point_name below 0", lambda: units.code_point_name(-1), ValueError, None)
_path("code_point_name past U+10FFFF", lambda: units.code_point_name(0x110000), ValueError, None)
_released = memoryview(bytearray(OCTETS))
_released.release()
_path("a released memoryview", lambda: units.decode_utf8(_released), ValueError, _released)


def _raised(call: Callable[[], Any], kind: type[Exception]) -> Exception:
    with pytest.raises(kind) as caught:
        call()
    return caught.value


def _words(error: BaseException) -> list[str]:
    parts = [str(error), repr(error)]
    for argument in error.args:
        parts.append(argument.decode("latin-1") if isinstance(argument, bytes) else str(argument))
    return parts


@pytest.mark.parametrize(("name", "call", "kind", "given"), PATHS, ids=[p[0] for p in PATHS])
def test_no_message_holds_a_character_or_an_octet_of_the_input(
    name: str, call: Callable[[], Any], kind: type[Exception], given: Any
) -> None:
    error = _raised(call, kind)
    for words in _words(error):
        assert MARK not in words, name
        assert "73 65" not in words and "x73" not in words, name
    for argument in error.args:
        assert not isinstance(argument, bytes | bytearray | memoryview), name
        assert not (isinstance(argument, str) and len(argument) > 400), name


@pytest.mark.parametrize(("name", "call", "kind", "given"), PATHS, ids=[p[0] for p in PATHS])
def test_no_refusal_has_a_cause_a_context_or_a_note(
    name: str, call: Callable[[], Any], kind: type[Exception], given: Any
) -> None:
    error = _raised(call, kind)
    assert error.__cause__ is None, name
    assert error.__context__ is None, name
    assert not getattr(error, "__notes__", []), name
    assert not any(isinstance(each, UnicodeError) for each in error.args), name


def _holds_a_copy(value: Any, given: Any, seen: set[int], depth: int = 0) -> bool:
    """Whether ``value`` is, or holds, a copy of the word that the input is made of."""
    if value is given or id(value) in seen or depth > 3:
        return False
    seen.add(id(value))
    if isinstance(value, bytes | bytearray):
        return WORD.encode()[:4] in value
    if isinstance(value, str):
        return MARK in value
    if isinstance(value, list | tuple | set | frozenset):
        return any(_holds_a_copy(each, given, seen, depth + 1) for each in value)
    if isinstance(value, dict):
        return any(_holds_a_copy(each, given, seen, depth + 1) for each in value.values())
    if isinstance(value, BaseException):
        return any(
            _holds_a_copy(each, given, seen, depth + 1) for each in value.args
        ) or isinstance(value, UnicodeError)
    return False


@pytest.mark.parametrize(("name", "call", "kind", "given"), PATHS, ids=[p[0] for p in PATHS])
def test_no_frame_of_a_refusal_holds_a_copy_of_the_input(
    name: str, call: Callable[[], Any], kind: type[Exception], given: Any
) -> None:
    error = _raised(call, kind)
    trace = error.__traceback__
    walked: list[types.FrameType] = []
    while trace is not None:
        walked.append(trace.tb_frame)
        trace = trace.tb_next
    library = [frame for frame in walked if frame.f_globals.get("__name__", "").startswith(HOST)]
    assert library or kind is not units.Utf8SyntaxError, name
    for frame in library:
        for local, value in frame.f_locals.items():
            held = _holds_a_copy(value, given, set())
            assert not held, f"{name}: {frame.f_code.co_name} holds {local}"
    # The test of the test: a frame that kept a piece would be found.
    assert _holds_a_copy(OCTETS[:20].decode(), given, set())
    assert _holds_a_copy([OCTETS[:20]], given, set())
    assert not _holds_a_copy(given, given, set())


def test_a_kept_error_holds_no_more_than_the_caller_gave() -> None:
    big = b"a" * (8 << 20) + b"\xff"
    tracemalloc.start()
    try:
        error = _raised(lambda: units.decode_utf8(big), units.Utf8SyntaxError)
        kept, _ = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    assert error.__traceback__ is not None
    assert kept < 1 << 20


def _twin(word: str) -> tuple[bytes, str]:
    """An input of the same length and shape as OCTETS and TEXT, made of another word."""
    return (word.encode() * 4000)[: len(OCTETS)], (word * 4000)[: len(TEXT)]


def _calls(
    octets: bytes, text: str, fault: bytes, cut_at_end: bytes
) -> list[tuple[Callable[[], Any], type[Exception]]]:
    faulted = octets + fault + octets[:50]
    cut = octets + cut_at_end
    return [
        (partial(units.check_utf8, faulted), units.Utf8SyntaxError),
        (partial(units.decode_utf8, faulted), units.Utf8SyntaxError),
        (partial(units.check_utf8, bytearray(cut)), units.Utf8SyntaxError),
        (partial(units.decode_utf8, memoryview(cut), 3), units.Utf8SyntaxError),
        (partial(units.utf8_index, octets, 10**9), IndexError),
        (partial(units.code_point_index_of_utf8, octets, -1), IndexError),
        (partial(units.utf16_index, text, 10**9), IndexError),
        (partial(units.code_point_index_of_utf16, text, -1), IndexError),
        (partial(units.decode_utf8, text), TypeError),  # type: ignore[arg-type]
        (partial(units.utf8_length, octets), TypeError),  # type: ignore[arg-type]
        (partial(units.code_point_name, -1), ValueError),
    ]


def test_a_refusal_of_one_input_and_of_another_differ_in_nothing_but_the_input() -> None:
    # Two inputs that differ outside the fault give refusals that are equal, in their messages,
    # their arguments and their attributes: the messages are fixed words and integers alone.
    # The twins differ at the fault too: FF and C0 both begin no sequence, and E2 82 and F0 9F are
    # both a sequence cut after two octets, so each pair has one reason, one index and one length.
    first = _calls(*_twin("secret"), b"\xff", b"\xe2\x82")
    second = _calls(*_twin("zqxjwv"), b"\xc0", b"\xf0\x9f")
    for (one, kind), (other, _) in zip(first, second, strict=True):
        a, b = _raised(one, kind), _raised(other, kind)
        assert str(a) == str(b) and repr(a) == repr(b) and a.args == b.args
        assert vars(a) == vars(b)
        allowed = {"reason", "index", "length"} if kind is units.Utf8SyntaxError else set()
        assert set(vars(a)) == allowed, str(a)
        assert all(isinstance(each, str | int) for each in a.args)
        # What is not the fixed words is an integer.
        assert re.sub(r"\d+", "N", str(a)) == re.sub(r"\d+", "N", str(b))
        assert not re.search(r"secr|zqxj|xff|xc0|FF|C0|E2|F0", str(a))
    # The test of the test: a message that quoted an octet before the fault would differ.
    assert str(units.Utf8SyntaxError("x secr", "TRUNCATED", 1, 1)) != "x zqxj"


@pytest.mark.parametrize("pos", [0, 5, 40000])
def test_a_refusal_raced_by_a_changed_bytearray_holds_nothing(
    monkeypatch: pytest.MonkeyPatch, pos: int
) -> None:
    # The octets are judged well-formed, and are changed before they are decoded: the decoder
    # then refuses, and what leaves is the library's refusal and none of its error. Its index is
    # of the whole octets, whatever the range began at.
    fault = 60000
    data = bytearray((WORD.encode() * 20000)[:fault] + b"\xff" + OCTETS[:50])
    monkeypatch.setattr("ltr8.unicode_units._utf8.first_fault", lambda view, start, end: None)
    error = _raised(partial(units.decode_utf8, data, pos), units.Utf8SyntaxError)
    assert isinstance(error, units.Utf8SyntaxError)
    assert (error.reason, error.index, error.length) == ("INVALID_START", fault, 1)
    assert str(error) == f"the octet at index {fault} begins no sequence of UTF-8"
    assert error.__cause__ is None and error.__context__ is None
    assert MARK not in str(error) and set(vars(error)) == {"reason", "index", "length"}
    trace = error.__traceback__
    while trace is not None:
        for value in trace.tb_frame.f_locals.values():
            assert not isinstance(value, UnicodeError)
        trace = trace.tb_next
