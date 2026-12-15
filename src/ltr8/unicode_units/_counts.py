"""Counting and bounding a text or octets in code points, UTF-8 octets and UTF-16 units."""

import re
from operator import index

from ._host import decoded
from ._range import END, OCTET_CHUNK, TEXT_CHUNK, Octets, octets_view, text_span

# A lone surrogate is written by its code points, never in the source.
_SURROGATE = re.compile("[\\ud800-\\udfff]")


def utf8_octets_of(piece: str) -> int:
    """The octets of a piece's UTF-8, where a lone surrogate, which UTF-8 lacks, is three."""
    if str.isascii(piece):
        return str.__len__(piece)
    return len(str.encode(piece, "utf-8", "surrogatepass"))


def utf16_units_of(piece: str) -> int:
    """The UTF-16 units of a piece: one a code point, and two beyond U+FFFF."""
    if str.isascii(piece):
        return str.__len__(piece)
    return len(str.encode(piece, "utf-16-le", "surrogatepass")) // 2


class Pieces:
    """The pieces of a text's range. ``read`` is the code points taken so far."""

    def __init__(self, text: str, start: int, end: int, chunk: int) -> None:
        self._text = text
        self._start = start
        self._end = end
        self._chunk = chunk
        self.position = start

    @property
    def read(self) -> int:
        return self.position - self._start

    def next(self) -> str:
        last = min(self.position + self._chunk, self._end)
        piece = str.__getitem__(self._text, slice(self.position, last))
        self.position = last
        return piece


def code_point_length(text: str | Octets, /, pos: int = 0, endpos: int = END) -> int:
    """
    The code points of a text, or of the text that UTF-8 octets decode to. Octets that are not UTF-8
    count each maximal subpart of a sequence as one code point, as Unicode section 3.9 replaces it
    with one U+FFFD: ``E2 82 41`` is two, and ``ED A0 80`` three. A ``str`` holds its code points,
    a lone surrogate among them, and ``len(text)`` answers the same.
    ``pos`` and ``endpos`` read a part of a larger one, as ``re`` takes them: below 0 is 0, past the
    end is the end, and an ``endpos`` before ``pos`` is an empty range. Nothing is cut from the
    rest.
    """
    if isinstance(text, str):
        start, end = text_span(text, pos, endpos)
        return end - start
    with octets_view(text, pos, endpos) as (view, start, end):
        return sum(len(piece) for piece, _ in decoded(view, start, end))


def utf16_length(octets: Octets, /, pos: int = 0, endpos: int = END) -> int:
    """
    The UTF-16 units of the text that UTF-8 octets decode to: two for a sequence of four octets,
    and one for each other sequence and each maximal subpart. The range is read as ``pos`` and
    ``endpos`` give it, as ``code_point_length`` reads it.
    """
    with octets_view(octets, pos, endpos) as (view, start, end):
        return sum(utf16_units_of(piece) for piece, _ in decoded(view, start, end))


def utf8_length(text: str, /, pos: int = 0, endpos: int = END) -> int:
    """
    The octets of a text's UTF-8. A lone surrogate, which no UTF-8 encodes, counts three, the octets
    of the U+FFFD that an encoder writes in its place; a high surrogate and a low one after it are
    two lone surrogates in a ``str``, and six octets. The range is read as ``code_point_length``
    reads it.
    """
    start, end = text_span(text, pos, endpos)
    # A whole ``str`` is asked once: it knows whether it is ASCII, and is not copied.
    if start == 0 and end == str.__len__(text) and str.isascii(text):
        return end
    pieces = Pieces(text, start, end, TEXT_CHUNK)
    total = 0
    while pieces.position < end:
        total += utf8_octets_of(pieces.next())
    return total


def utf8_bound(
    text: str, start: int, end: int, limit: int, longer: bool, chunk: int = TEXT_CHUNK
) -> tuple[bool, int]:
    """
    Whether the range's UTF-8 is more than ``limit`` octets, or with ``longer`` false fewer than
    it, and the code points that were read to say so. A code point is one octet at least and four
    at most, so the range answers as soon as what is left cannot change it, and a text that its
    length settles is read not at all.
    """
    pieces = Pieces(text, start, end, chunk)
    total = 0
    while True:
        remaining = end - pieces.position
        if remaining == 0:
            return (total > limit if longer else total < limit), pieces.read
        # Every octet counted so far, and from one to four of each code point left.
        least, most = total + remaining, total + 4 * remaining
        if longer:
            if least > limit:
                return True, pieces.read
            if most <= limit:
                return False, pieces.read
        else:
            if most < limit:
                return True, pieces.read
            if least >= limit:
                return False, pieces.read
        total += utf8_octets_of(pieces.next())


def octet_bound(
    view: memoryview, start: int, end: int, limit: int, longer: bool, chunk: int = OCTET_CHUNK
) -> tuple[bool, int]:
    """
    Whether the text that the octets of the range decode to is of more than ``limit`` code points,
    or with ``longer`` false fewer than it, and the octets that were read to say so. Each sequence
    and each maximal subpart is one code point of one to four octets: three at most for a subpart.
    """
    pieces = decoded(view, start, end, chunk)
    position = start
    count = 0
    while True:
        remaining = end - position
        if remaining == 0:
            return (count > limit if longer else count < limit), position - start
        least, most = count + (remaining + 3) // 4, count + remaining
        if longer:
            if least > limit:
                return True, position - start
            if most <= limit:
                return False, position - start
        else:
            if most < limit:
                return True, position - start
            if least >= limit:
                return False, position - start
        piece, position = next(pieces)
        count += len(piece)


def is_longer_than_code_points(
    text: str | Octets, maximum: int, /, pos: int = 0, endpos: int = END
) -> bool:
    """
    Whether a text, or the text that UTF-8 octets decode to, holds more than ``maximum`` code
    points. A limit below 0 is answered: every text is longer than it. Octets are read only as far
    as the answer needs: what their length settles is not read at all.
    """
    return _code_point_bound(text, index(maximum), True, pos, endpos)


def is_shorter_than_code_points(
    text: str | Octets, minimum: int, /, pos: int = 0, endpos: int = END
) -> bool:
    """
    Whether a text, or the text that UTF-8 octets decode to, holds fewer than ``minimum`` code
    points. A limit below 0 is answered: no text is shorter than it. Octets are read only as far
    as the answer needs.
    """
    return _code_point_bound(text, index(minimum), False, pos, endpos)


def _code_point_bound(text: str | Octets, limit: int, longer: bool, pos: int, endpos: int) -> bool:
    if isinstance(text, str):
        start, end = text_span(text, pos, endpos)
        return end - start > limit if longer else end - start < limit
    with octets_view(text, pos, endpos) as (view, start, end):
        return octet_bound(view, start, end, limit, longer)[0]


def is_longer_than_utf8(text: str, maximum: int, /, pos: int = 0, endpos: int = END) -> bool:
    """
    Whether a text's UTF-8 is more than ``maximum`` octets, a lone surrogate counting three. A
    limit below 0 is answered: every text is longer than it. A code point is one octet to four, so
    what the length of the range settles is not read, and the rest is read only as far as the answer
    needs.
    """
    start, end = text_span(text, pos, endpos)
    return utf8_bound(text, start, end, index(maximum), True)[0]


def is_shorter_than_utf8(text: str, minimum: int, /, pos: int = 0, endpos: int = END) -> bool:
    """
    Whether a text's UTF-8 is fewer than ``minimum`` octets, a lone surrogate counting three. A
    limit below 0 is answered: no text is shorter than it. What the length of the range settles is
    not read.
    """
    start, end = text_span(text, pos, endpos)
    return utf8_bound(text, start, end, index(minimum), False)[0]


def lone_surrogate_index(text: str, /, pos: int = 0, endpos: int = END) -> int | None:
    """
    The index of the first lone surrogate of the range, counted in code points from the start of
    the whole text, or None. A high surrogate followed by a low one is two lone surrogates in a
    ``str``, and the first is found.
    """
    start, end = text_span(text, pos, endpos)
    found = _SURROGATE.search(text, start, end)
    return None if found is None else found.start()
