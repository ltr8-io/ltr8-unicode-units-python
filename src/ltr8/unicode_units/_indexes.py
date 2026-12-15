"""Converting an index between code points and UTF-16 units, and between code points and octets."""

from operator import index as as_int

from ._counts import Pieces, utf16_units_of
from ._host import decoded, item_length
from ._range import END, OCTET_CHUNK, TEXT_CHUNK, Octets, octets_view, text_span


def _outside(name: str, value: int, low: int, high: int) -> IndexError:
    return IndexError(f"the {name} {value} is outside {low} to {high}")


def utf16_index(text: str, code_point_index: int, /, pos: int = 0, endpos: int = END) -> int:
    """
    The UTF-16 index of the code point at ``code_point_index``, or of the end of the range. The
    code point index counts from ``pos``, and the UTF-16 index from the start of the whole text, so
    the part before ``pos`` is counted too. A code point is one unit, or two beyond U+FFFF; a lone
    surrogate is one. An index below 0 or past the end of the range is an ``IndexError``.
    """
    start, end = text_span(text, pos, endpos)
    wanted = as_int(code_point_index)
    if not 0 <= wanted <= end - start:
        raise _outside("code point index", wanted, 0, end - start)
    pieces = Pieces(text, 0, start + wanted, TEXT_CHUNK)
    units = 0
    while pieces.position < start + wanted:
        units += utf16_units_of(pieces.next())
    return units


def code_point_index_of_utf16(
    text: str, utf16_index: int, /, pos: int = 0, endpos: int = END
) -> int:
    """
    The index of the code point that a UTF-16 index falls in, counted from ``pos``, and the length
    of the range for its end. An index inside a code point of two units answers its start. The
    UTF-16 index counts from the start of the whole text. An index outside the range is an
    ``IndexError``.
    """
    start, end = text_span(text, pos, endpos)
    wanted = as_int(utf16_index)
    before = Pieces(text, 0, start, TEXT_CHUNK)
    units = 0
    while before.position < start:
        units += utf16_units_of(before.next())
    found = _code_point_at(text, start, end, wanted - units)
    if found is not None:
        return found
    # The helper's piece is gone: the frame that raises holds none of the text.
    raise _outside("UTF-16 index", wanted, units, units + _units(text, start, end))


def _code_point_at(text: str, start: int, end: int, target: int) -> int | None:
    """The code point, counted from ``start``, that the unit ``target`` falls in, or None."""
    pieces = Pieces(text, start, end, TEXT_CHUNK)
    seen = 0
    while target >= 0:
        if pieces.position == end:
            return end - start if target == seen else None
        first = pieces.position
        piece = pieces.next()
        size = utf16_units_of(piece)
        if target < seen + size:
            for place, character in enumerate(piece):
                width = 2 if ord(character) > 0xFFFF else 1
                if target < seen + width:
                    return first - start + place
                seen += width
            raise AssertionError("a piece held fewer units than it counted")
        seen += size
    return None


def utf8_index(octets: Octets, code_point_index: int, /, pos: int = 0, endpos: int = END) -> int:
    """
    The index of the first octet of the code point at ``code_point_index``, or of the end of the
    range. The code point index counts from ``pos``, and the octet index from the start of the
    octets. Octets that are not UTF-8 count each maximal subpart one code point. An index below 0
    or past the end of the range is an ``IndexError``.
    """
    with octets_view(octets, pos, endpos) as (view, start, end):
        wanted = as_int(code_point_index)
        found = _octet_of(view, start, end, wanted)
        if found is not None:
            return found
        # The helper's pieces are gone: the frame that raises holds none of the text.
        raise _outside("code point index", wanted, 0, _count(view, start, end))


def _octet_of(view: memoryview, start: int, end: int, wanted: int) -> int | None:
    """The octet index of the code point at ``wanted``, or of the end; None where it is outside."""
    if wanted < 0:
        return None
    position, remaining = start, wanted
    pieces = decoded(view, start, end, OCTET_CHUNK)
    while remaining > 0 and position < end:
        piece, after = next(pieces)
        if len(piece) > remaining:
            # The code point is in this piece: walk its sequences from where it began.
            for _ in range(remaining):
                position += item_length(view, position, end)
            return position
        remaining -= len(piece)
        position = after
    return position if remaining == 0 else None


def code_point_index_of_utf8(
    octets: Octets, octet_index: int, /, pos: int = 0, endpos: int = END
) -> int:
    """
    The index of the code point that an octet index falls in, counted from ``pos``, and the code
    points of the range for its end. An index inside a sequence or a maximal subpart answers its
    start. The octet index counts from the start of the octets. An index outside the range is an
    ``IndexError``.
    """
    with octets_view(octets, pos, endpos) as (view, start, end):
        wanted = as_int(octet_index)
        if not start <= wanted <= end:
            raise _outside("octet index", wanted, start, end)
        if wanted == end:
            return _count(view, start, end)
        # An octet that is no continuation begins a sequence or a subpart, so what is before the
        # nearest one is read apart from what is after it.
        begin = wanted
        # A sequence is of 4 octets at the most, so only the 3 octets before this one can belong to
        # it. Where all 3 are continuations as well, the lead is 4 or more behind, and this octet
        # is a subpart of its own.
        for _ in range(3):
            if begin > start and 0x80 <= view[begin] <= 0xBF:
                begin -= 1
        if begin > start and 0x80 <= view[begin] <= 0xBF:
            begin = wanted
        before = _count(view, start, begin)
        # What follows the sequence at ``begin`` up to the octet is continuation octets, each a
        # subpart of its own.
        length = item_length(view, begin, end)
        return before + (0 if wanted < begin + length else 1 + wanted - begin - length)


def _count(view: memoryview, start: int, end: int) -> int:
    return sum(len(piece) for piece, _ in decoded(view, start, end))


def _units(text: str, start: int, end: int) -> int:
    pieces = Pieces(text, start, end, TEXT_CHUNK)
    total = 0
    while pieces.position < end:
        total += utf16_units_of(pieces.next())
    return total
