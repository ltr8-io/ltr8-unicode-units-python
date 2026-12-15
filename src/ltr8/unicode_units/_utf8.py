"""Reading octets as UTF-8, and refusing them with a reason, an index and a length."""

from codecs import utf_8_decode

from ._errors import Utf8Reason, Utf8Refusal, Utf8SyntaxError, _make, message
from ._host import first_fault
from ._range import END, OCTET_CHUNK, Octets, octets_view


def _reason(name: str) -> Utf8Reason:
    """The decoder's three reasons, by the names its refusal gives them."""
    if name == "invalid start byte":
        return "INVALID_START"
    if name == "invalid continuation byte":
        return "INVALID_CONTINUATION"
    if name == "unexpected end of data":
        return "TRUNCATED"
    raise AssertionError(f"the decoder gave the reason {name!r}")


def utf8_refusal(octets: Octets, /, pos: int = 0, endpos: int = END) -> Utf8Refusal | None:
    """
    Why the range is no UTF-8, answered and not raised: a ``Utf8Refusal`` of the first sequence the
    octets refuse, or None where they are UTF-8. Its index counts from the start of the octets, and
    not from ``pos``. A part is judged alone, so a range that cuts a sequence refuses it.
    """
    with octets_view(octets, pos, endpos) as (view, start, end):
        fault = first_fault(view, start, end)
    if fault is None:
        return None
    name, index, length = fault
    return _make(_reason(name), index, length)


def check_utf8(octets: Octets, /, pos: int = 0, endpos: int = END) -> None:
    """
    Raises a ``Utf8SyntaxError`` where the range is no UTF-8, and makes no text. It is raised
    outside the decoder's own refusal, so that its ``__context__`` holds none of the octets.
    """
    # Raised here, outside any ``except``, so that no ``__context__`` holds the decoder's error and
    # with it the octets.
    refusal = utf8_refusal(octets, pos, endpos)
    if refusal is not None:
        raise Utf8SyntaxError(
            message(refusal.reason, refusal.index), refusal.reason, refusal.index, refusal.length
        )


def is_valid_utf8(octets: Octets, /, pos: int = 0, endpos: int = END) -> bool:
    """Whether the range is UTF-8, as Table 3-7 of the Unicode Standard judges it."""
    with octets_view(octets, pos, endpos) as (view, start, end):
        return first_fault(view, start, end) is None


def decode_utf8(octets: Octets, /, pos: int = 0, endpos: int = END) -> str:
    """
    The text that the range encodes, with a U+FEFF that begins it kept, or a ``Utf8SyntaxError``.
    The octets are read a piece at a time, and a refusal costs what is read to it.
    """
    with octets_view(octets, pos, endpos) as (view, start, end):
        pieces: list[str] = []
        position = start
        while position < end:
            last = min(position + OCTET_CHUNK, end)
            try:
                piece, consumed = utf_8_decode(view[position:last], "strict", last == end)
            except UnicodeDecodeError as error:
                # Numbers alone leave the block. The error holds a copy of the piece, which is
                # let go, and the pieces are not the range: a refusal costs what is read to it.
                name, index, length = error.reason, position + error.start, error.end - error.start
                break
            pieces.append(piece)
            position += consumed
        else:
            return pieces[0] if len(pieces) == 1 else "".join(pieces)
    reason = _reason(name)
    raise Utf8SyntaxError(message(reason, index), reason, index, length)
