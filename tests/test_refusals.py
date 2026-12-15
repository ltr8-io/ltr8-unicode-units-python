"""What a refusal of octets holds, says and costs: its reason, index and length, and no octet."""

import copy
import gc
import pickle
import weakref
from typing import Any

import pytest

import ltr8.unicode_units as units
from ltr8.unicode_units import Utf8Refusal, Utf8SyntaxError

SECRET = b"secret\xe2\x82"

MESSAGES = {
    "INVALID_START": "the octet at index {i} begins no sequence of UTF-8",
    "INVALID_CONTINUATION": (
        "an octet cannot continue the sequence of UTF-8 that begins at index {i}"
    ),
    "TRUNCATED": "the octets end inside the sequence of UTF-8 that begins at index {i}",
}
# One input of each reason, with a character beyond ASCII before the fault, at an index past 0.
BY_REASON = {
    "INVALID_START": (b"\xc3\xa9\xf0\x9f\x98\x80\xff", 6, 1),
    "INVALID_CONTINUATION": (b"\xc3\xa9\xe2\x82\x41", 2, 2),
    "TRUNCATED": (b"\xc3\xa9\xf0\x9f\x98", 2, 3),
}


def _raised(read: Any, *arguments: Any) -> Utf8SyntaxError:
    with pytest.raises(Utf8SyntaxError) as caught:
        read(*arguments)
    return caught.value


@pytest.mark.parametrize("reason", BY_REASON)
def test_the_reason_the_index_the_length_and_the_message_are_these(reason: str) -> None:
    octets, index, length = BY_REASON[reason]
    for read in (units.check_utf8, units.decode_utf8):
        for subject in (octets, bytearray(octets), memoryview(octets)):
            error = _raised(read, subject)
            assert (error.reason, error.index, error.length) == (reason, index, length)
            assert str(error) == MESSAGES[reason].format(i=index)
            assert error.args == (MESSAGES[reason].format(i=index), reason, index, length)
    # A range: the index is of the whole octets, and the message names it.
    padded = b"\xff\xff" + octets
    error = _raised(units.check_utf8, padded, 2)
    assert (error.reason, error.index, error.length) == (reason, index + 2, length)
    assert str(error) == MESSAGES[reason].format(i=index + 2)
    refusal = units.utf8_refusal(padded, pos=2)
    assert refusal == units.utf8_refusal(padded, 2)
    assert refusal is not None
    assert (refusal.reason, refusal.index, refusal.length) == (reason, index + 2, length)
    assert repr(refusal) == f"Utf8Refusal(reason='{reason}', index={index + 2}, length={length})"


def test_the_error_is_a_value_error_and_no_unicode_decode_error() -> None:
    error = _raised(units.check_utf8, b"\xff")
    assert type(error) is Utf8SyntaxError
    assert isinstance(error, ValueError)
    assert not isinstance(error, UnicodeError)
    assert Utf8SyntaxError.__mro__[1] is ValueError
    assert Utf8SyntaxError.__module__ == "ltr8.unicode_units"


@pytest.mark.parametrize("read", [units.check_utf8, units.decode_utf8])
def test_no_attribute_holds_the_octets_and_the_context_and_cause_are_empty(read: Any) -> None:
    error = _raised(read, SECRET)
    assert error.__context__ is None
    assert error.__cause__ is None
    assert error.__suppress_context__ is False
    for name in dir(error):
        if name.startswith("__") and name not in ("__dict__", "__traceback__"):
            continue
        value = getattr(error, name, None)
        assert not isinstance(value, bytes | bytearray | memoryview), name
        assert SECRET not in repr(value).encode(), name
    assert vars(error) == {
        "reason": "TRUNCATED",
        "index": 6,
        "length": 2,
    }
    assert b"secret" not in repr(error).encode()
    assert b"secret" not in str(error).encode()
    assert "secret" not in repr(error.args)


def test_the_error_is_raised_outside_the_except_that_caught_the_decoder() -> None:
    # Were it raised inside, ``__context__`` would hold the decoder's error and its ``object``,
    # which is the octets.
    for read in (units.check_utf8, units.decode_utf8):
        error = _raised(read, SECRET)
        seen = []
        link: BaseException | None = error
        while link is not None:
            seen.append(link)
            link = link.__context__ or link.__cause__
        assert seen == [error]
        assert not any(isinstance(each, UnicodeError) for each in seen)


def test_a_refusal_raised_while_another_error_is_handled_has_that_one_as_its_context() -> None:
    # The context is the caller's own error and nothing of the library's.
    try:
        raise KeyError("caller's")
    except KeyError:
        error = _raised(units.check_utf8, SECRET)
    assert isinstance(error.__context__, KeyError)
    assert error.__context__.__context__ is None


def test_the_frames_of_a_refusal_hold_no_decoder_error_and_no_copy_of_the_octets() -> None:
    # The traceback holds the caller's own octets, as the argument of the frame that raised, and
    # the docstring says so. It holds no error of the decoder, whose object is a copy of them.
    error = _raised(units.decode_utf8, SECRET)
    walked: list[Any] = []
    trace = error.__traceback__
    while trace is not None:
        walked.append(trace.tb_frame)
        trace = trace.tb_next
    for frame in walked:
        for value in frame.f_locals.values():
            assert not isinstance(value, UnicodeError)
            assert not (isinstance(value, bytes) and b"secret" in value and value is not SECRET)


def test_a_refusal_pickles_and_copies_whole() -> None:
    error = _raised(units.check_utf8, *BY_REASON["TRUNCATED"][:1])
    for made in (pickle.loads(pickle.dumps(error)), copy.copy(error), copy.deepcopy(error)):
        assert type(made) is Utf8SyntaxError
        assert (made.reason, made.index, made.length, str(made)) == (
            error.reason,
            error.index,
            error.length,
            str(error),
        )
    refusal = units.utf8_refusal(b"A\xff")
    assert refusal is not None
    for made in (pickle.loads(pickle.dumps(refusal)), copy.copy(refusal), copy.deepcopy(refusal)):
        assert made == refusal
        assert type(made) is Utf8Refusal
        assert hash(made) == hash(refusal)


def test_a_refusal_leaves_no_cycle_for_the_collector() -> None:
    gc.collect()
    gc.disable()
    try:
        for read in (units.check_utf8, units.decode_utf8):
            for _ in range(3):
                try:
                    read(SECRET)
                except Utf8SyntaxError as error:
                    holder = weakref.ref(error)
                    del error
                assert holder() is None
    finally:
        gc.enable()


def test_the_answer_without_raising_is_a_value_of_the_library_alone() -> None:
    refusal = units.utf8_refusal(b"A\xff")
    assert refusal is not None
    with pytest.raises(TypeError, match="a Utf8Refusal is made by utf8_refusal alone"):
        Utf8Refusal("INVALID_START", 1, 1)
    with pytest.raises(TypeError, match="a Utf8Refusal is made by utf8_refusal alone"):
        Utf8Refusal()
    with pytest.raises(TypeError, match="a Utf8Refusal cannot be subclassed"):

        class Sub(Utf8Refusal):  # type: ignore[misc]
            pass

    for name in ("reason", "index", "length", "other"):
        with pytest.raises(AttributeError, match="a Utf8Refusal is immutable"):
            setattr(refusal, name, 1)
        with pytest.raises(AttributeError, match="a Utf8Refusal is immutable"):
            delattr(refusal, name)
    assert not hasattr(refusal, "__dict__")
    assert refusal != (refusal.reason, refusal.index, refusal.length)
    assert refusal == units.utf8_refusal(b"A\xff")
    assert refusal != units.utf8_refusal(b"AB\xff")
    assert len({refusal, units.utf8_refusal(b"A\xff")}) == 1


def test_a_valid_octets_refuses_nothing_and_an_empty_one_is_valid() -> None:
    for octets in (b"", b"abc", "\U000000e9\U000020ac".encode(), b"\xef\xbb\xbf"):
        assert units.utf8_refusal(octets) is None
        units.check_utf8(octets)
        assert units.is_valid_utf8(octets) is True
    assert units.decode_utf8(b"\xef\xbb\xbfA") == "\U0000feffA"
    assert units.decode_utf8(b"") == ""


def test_a_part_that_cuts_a_sequence_is_judged_alone() -> None:
    euro = b"\xe2\x82\xac"
    assert units.utf8_refusal(euro, pos=0, endpos=2) is not None
    refusal = units.utf8_refusal(euro, endpos=2)
    assert refusal is not None
    assert (refusal.reason, refusal.index, refusal.length) == ("TRUNCATED", 0, 2)
    refusal = units.utf8_refusal(euro, pos=1)
    assert refusal is not None
    assert (refusal.reason, refusal.index, refusal.length) == ("INVALID_START", 1, 1)
    assert units.utf8_refusal(b"x" + euro + b"y", pos=1, endpos=4) is None


def test_the_error_types_are_those_the_surface_names() -> None:
    with pytest.raises(IndexError):
        units.utf16_index("a", 5)
    with pytest.raises(
        ValueError, match=r"^1114112 is no code point: it is not from 0 to 1114111$"
    ):
        units.code_point_name(0x110000)
    with pytest.raises(ValueError, match=r"^-1 is no code point: it is not from 0 to 1114111$"):
        units.code_point_name(-1)
    assert issubclass(IndexError, LookupError)
    assert not issubclass(IndexError, ValueError)
