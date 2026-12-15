"""
What the host answers of UTF-8: its decoder, called a piece at a time, and the length of the one
sequence that begins where it is told. Python's decoder judges Table 3-7 exactly, writes one U+FFFD
for each maximal subpart under ``errors="replace"``, and gives a refusal's reason and its first and
last octet. ``tests/test_host.py`` holds it to a reading of the contract's table that shares no
code with it, on every Python of the build.
"""

from codecs import utf_8_decode
from collections.abc import Iterator

from ._range import OCTET_CHUNK


def decoded(
    view: memoryview, start: int, end: int, chunk: int = OCTET_CHUNK
) -> Iterator[tuple[str, int]]:
    """
    The text that the octets of the range decode to, one piece at a time, with U+FFFD for each
    maximal subpart, and with each piece the place that it ends at. A piece ends between two
    sequences, so a sequence cut by the end of a piece is read whole in the next. No piece is of
    more than ``chunk`` octets: the memory of a read follows ``chunk`` and not the range.
    """
    if chunk < 4:
        raise ValueError("a piece must hold a sequence of UTF-8, of up to 4 octets")
    position = start
    while position < end:
        last = min(position + chunk, end)
        piece, consumed = utf_8_decode(view[position:last], "replace", last == end)
        if consumed == 0:
            raise AssertionError("the decoder consumed no octet of a piece of 4 or more")
        position += consumed
        yield piece, position


def first_fault(
    view: memoryview, start: int, end: int, chunk: int = OCTET_CHUNK
) -> tuple[str, int, int] | None:
    """
    The decoder's reason, and the index and length of its refusal, of the first sequence of the
    range that is not UTF-8, or None. The index is of the whole view. It decodes a piece at a time,
    and holds none.
    """
    if chunk < 4:
        raise ValueError("a piece must hold a sequence of UTF-8, of up to 4 octets")
    position = start
    while position < end:
        last = min(position + chunk, end)
        try:
            _, consumed = utf_8_decode(view[position:last], "strict", last == end)
        except UnicodeDecodeError as error:
            # Numbers alone leave: the error holds the piece, and is not raised on.
            reason, first, length = error.reason, error.start, error.end - error.start
        else:
            position += consumed
            continue
        return reason, position + first, length
    return None


def item_length(view: memoryview, position: int, end: int) -> int:
    """
    The octets of the one sequence that begins at ``position``, or of its maximal subpart where it
    is not UTF-8: 1 to 4. The lead octet says how many the sequence is to have, and the decoder
    judges those and no more.
    """
    lead = view[position]
    if lead < 0x80:
        return 1
    if 0xC2 <= lead <= 0xDF:
        width = 2
    elif 0xE0 <= lead <= 0xEF:
        width = 3
    elif 0xF0 <= lead <= 0xF4:
        width = 4
    else:
        return 1
    try:
        utf_8_decode(view[position : min(position + width, end)], "strict", True)
    except UnicodeDecodeError as error:
        return int(error.end - error.start)
    return width
