"""The refusal of octets that are not UTF-8, and the value that answers one without raising."""

from typing import Final, Literal, TypeAlias, final

# A minor version may add a reason; a caller that matches every reason keeps a default arm.
Utf8Reason: TypeAlias = Literal["INVALID_START", "INVALID_CONTINUATION", "TRUNCATED"]

_REASONS: Final = ("INVALID_START", "INVALID_CONTINUATION", "TRUNCATED")


def message(reason: Utf8Reason, index: int, length: int) -> str:
    """The words of a refusal: the reason, the index and the length, and nothing of the octets."""
    if reason == "INVALID_START":
        return f"the octet at index {index} begins no sequence of UTF-8"
    sequence = "an octet" if length == 1 else f"{length} octets"
    if reason == "INVALID_CONTINUATION":
        return (
            f"the sequence of UTF-8 of {sequence} at index {index} "
            f"is not continued at index {index + length}"
        )
    return f"the octets end inside the sequence of UTF-8 of {sequence} at index {index}"


class Utf8SyntaxError(ValueError):
    """
    Raised when octets are not UTF-8, as Table 3-7 of the Unicode Standard judges them. It is a
    ``ValueError`` and no ``UnicodeDecodeError``, whose ``object`` would hold the octets.

    ``str(error)``, the message, is for reading and may be logged whatever the octets: it holds
    numbers alone. No attribute holds the octets, and ``__context__`` and ``__cause__`` are empty.
    A minor version may add a reason; a caller that matches every reason keeps a default arm.
    The traceback of an error that was caught holds the frames that raised it, as any exception's
    does: ``error.with_traceback(None)`` lets go of it.

    Attributes:
        reason: Which check of Table 3-7 the first sequence refused fails first, its octets read in
            order.

            - ``'INVALID_START'``: the octet begins no sequence: 80 to BF, which only continue
              one, C0, C1, or F5 to FF.
            - ``'INVALID_CONTINUATION'``: an octet after the first is outside the range the table
              gives it there.
            - ``'TRUNCATED'``: the octets end inside a sequence whose octets so far the table
              admits.
        index: The first octet of that sequence, counted from the start of the octets passed, and
            not from the ``pos`` that was given.
        length: The octets of the sequence's maximal subpart, 1 to 3: section 3.9's run of octets
            that Unicode replaces with one U+FFFD.
    """

    reason: Utf8Reason
    index: int
    length: int

    def __init__(self, message: str, reason: Utf8Reason, index: int, length: int) -> None:
        # All four are the exception's args, so that it pickles and copies as any exception does.
        super().__init__(message, reason, index, length)
        self.reason = reason
        self.index = index
        self.length = length

    def __str__(self) -> str:
        return str(self.args[0])


@final
class Utf8Refusal:
    """
    Why octets are not UTF-8, answered by ``utf8_refusal`` and not raised. ``reason``, ``index`` and
    ``length`` are those of a ``Utf8SyntaxError``. It is immutable, and only the library makes one.
    A minor version may add a reason; a caller that matches every reason keeps a default arm.
    """

    __slots__ = ("index", "length", "reason")

    reason: Utf8Reason
    index: int
    length: int

    def __init__(self, *args: object, **named: object) -> None:
        raise TypeError("a Utf8Refusal is made by utf8_refusal alone")

    def __init_subclass__(cls, **named: object) -> None:
        raise TypeError("a Utf8Refusal cannot be subclassed")

    def __setattr__(self, name: str, value: object) -> None:
        raise AttributeError("a Utf8Refusal is immutable")

    def __delattr__(self, name: str) -> None:
        raise AttributeError("a Utf8Refusal is immutable")

    def __eq__(self, other: object) -> bool:
        if type(other) is not Utf8Refusal:
            return NotImplemented
        return (self.reason, self.index, self.length) == (other.reason, other.index, other.length)

    def __hash__(self) -> int:
        return hash((self.reason, self.index, self.length))

    def __repr__(self) -> str:
        return f"Utf8Refusal(reason={self.reason!r}, index={self.index}, length={self.length})"

    def __reduce__(self) -> tuple[object, tuple[Utf8Reason, int, int]]:
        return _make, (self.reason, self.index, self.length)


def _make(reason: Utf8Reason, index: int, length: int) -> Utf8Refusal:
    if reason not in _REASONS or type(index) is not int or type(length) is not int:
        raise ValueError("not a refusal")
    made = object.__new__(Utf8Refusal)
    object.__setattr__(made, "reason", reason)
    object.__setattr__(made, "index", index)
    object.__setattr__(made, "length", length)
    return made
