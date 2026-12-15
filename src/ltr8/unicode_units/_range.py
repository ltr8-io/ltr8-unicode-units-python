"""What a read is given: a text or octets, and the range of it that ``pos`` and ``endpos`` name."""

import sys
from collections.abc import Iterator
from contextlib import contextmanager
from operator import index
from typing import TypeAlias

Octets: TypeAlias = bytes | bytearray | memoryview

# Where a read has no ``endpos``. ``re`` takes the same.
END = sys.maxsize

# The code points of a text that are read at a time, and the octets of UTF-8. A read holds a piece
# of this size, and no more of a longer text, so that what it holds does not follow the text.
TEXT_CHUNK = 4096
OCTET_CHUNK = 16384


def clamp(size: int, pos: int, endpos: int) -> tuple[int, int]:
    """
    The range of a text or octets of ``size`` that ``pos`` and ``endpos`` give, each held to it as
    ``re`` holds them: below 0 is 0 and past the end is the end, and where ``endpos`` is before
    ``pos`` the range is empty, at ``pos``.
    """
    start = min(max(index(pos), 0), size)
    return start, max(min(index(endpos), size), start)


def text_span(text: str, pos: int, endpos: int) -> tuple[int, int]:
    """The range of a ``str``, whose length is asked of ``str`` and not of a subclass."""
    if not isinstance(text, str):
        raise TypeError(f"the text must be a str, not {type(text).__name__}")
    return clamp(str.__len__(text), pos, endpos)


@contextmanager
def octets_view(octets: object, pos: int, endpos: int) -> Iterator[tuple[memoryview, int, int]]:
    """
    The octets as one view of bytes, and the range of them that ``pos`` and ``endpos`` give. The
    view is let go on leaving, so that a ``bytearray`` can be resized after a read, a refusal
    among them. A ``str`` is no octets.
    """
    if not isinstance(octets, bytes | bytearray | memoryview):
        raise TypeError(
            f"the octets must be bytes, a bytearray or a memoryview, not {type(octets).__name__}"
        )
    whole = memoryview(octets)
    view = whole
    try:
        if not whole.c_contiguous:
            raise TypeError("the octets must be one run of bytes")
        if whole.format != "B" or whole.ndim != 1:
            view = whole.cast("B")
        start, end = clamp(view.nbytes, pos, endpos)
        yield view, start, end
    finally:
        if view is not whole:
            view.release()
        whole.release()
