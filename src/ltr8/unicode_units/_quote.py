"""The quotation of a refused text, with one frozen set of escapes, and a code point's name."""

import re
from operator import index

from ._counts import Pieces
from ._escaped import ESCAPED
from ._host import decoded
from ._range import END, TEXT_CHUNK, Octets, octets_view, text_span

# A quotation shows this many code points of a text, and ``...`` where more follow.
SHOWN = 40
_LAST = 0x10FFFF


def _class() -> str:
    """The pattern of one escaped code point, written with escapes and holding no surrogate."""

    def one(code_point: int) -> str:
        return f"\\U{code_point:08x}"

    return (
        "["
        + "".join(
            one(first) if first == last else f"{one(first)}-{one(last)}" for first, last in ESCAPED
        )
        + "]"
    )


_ESCAPED = re.compile(_class())


def _escape_one(found: re.Match[str]) -> str:
    code_point = ord(found[0])
    if code_point <= 0xFFFF:
        return f"\\u{code_point:04X}"
    return f"\\u{{{code_point:X}}}"


def escape_piece(piece: str) -> str:
    """The piece with each escaped code point as its escape, and every other as itself."""
    return _ESCAPED.sub(_escape_one, piece)


def escape(text: str | Octets, /, pos: int = 0, endpos: int = END) -> str:
    """
    The escapes a quotation writes of the whole range of a text or of octets: each code point of the
    frozen set as ``\\u`` and four upper-case hexadecimal digits, or ``\\u{`` and its digits and
    ``}`` beyond U+FFFF, and every other as itself. Octets that are not UTF-8 are escaped as the
    text they decode to, each maximal subpart one U+FFFD.
    """
    if isinstance(text, str):
        start, end = text_span(text, pos, endpos)
        pieces = Pieces(text, start, end, TEXT_CHUNK)
        written = []
        while pieces.position < end:
            written.append(escape_piece(pieces.next()))
        return "".join(written)
    with octets_view(text, pos, endpos) as (view, start, end):
        return "".join(escape_piece(piece) for piece, _ in decoded(view, start, end))


def quote(text: str | Octets, /, pos: int = 0, endpos: int = END) -> str:
    """
    The quotation that a message gives a refused text or octets: ``"``, the first 40 code points
    each escaped as ``escape`` does or written as itself, ``...`` where more follow, and ``"``.
    The set of escapes is frozen, and does not follow the host's version of Unicode.
    """
    if isinstance(text, str):
        start, end = text_span(text, pos, endpos)
        shown = str.__getitem__(text, slice(start, min(end, start + SHOWN + 1)))
    else:
        with octets_view(text, pos, endpos) as (view, start, end):
            # A window of 164 octets holds 41 whole code points at the least, where the octets go
            # on past it, and the one that it may cut is a 42nd.
            window = min(end, start + 4 * (SHOWN + 1))
            shown = next(decoded(view, start, window), ("", 0))[0]
    more = str.__len__(shown) > SHOWN
    return f'"{escape_piece(shown[:SHOWN])}{"..." if more else ""}"'


def code_point_name(code_point: int, /) -> str:
    """
    The name that the Unicode Standard writes a code point by: ``U+`` and its upper-case
    hexadecimal digits, with leading zeros to four. A surrogate is named as any other. A value
    below 0 or past U+10FFFF is a ``ValueError``.
    """
    value = index(code_point)
    if not 0 <= value <= _LAST:
        raise ValueError(f"{value} is no code point: it is not from 0 to {_LAST}")
    return f"U+{value:04X}"
