"""
A reading of UTF-8 written from the contract's Table 3-7 alone, one octet at a time and from the
left, which shares no code with the library or with the host's decoder. The library is held to it
over every short sequence, so the decoder it asks is held to the table and not to itself.
"""

# The first octet, and the range of each octet after it. A first octet in none of these begins no
# sequence. The widths are the table's rows.
_ROWS = (
    (range(0xC2, 0xE0), [range(0x80, 0xC0)]),
    (range(0xE0, 0xE1), [range(0xA0, 0xC0), range(0x80, 0xC0)]),
    (range(0xE1, 0xED), [range(0x80, 0xC0), range(0x80, 0xC0)]),
    (range(0xED, 0xEE), [range(0x80, 0xA0), range(0x80, 0xC0)]),
    (range(0xEE, 0xF0), [range(0x80, 0xC0), range(0x80, 0xC0)]),
    (range(0xF0, 0xF1), [range(0x90, 0xC0), range(0x80, 0xC0), range(0x80, 0xC0)]),
    (range(0xF1, 0xF4), [range(0x80, 0xC0), range(0x80, 0xC0), range(0x80, 0xC0)]),
    (range(0xF4, 0xF5), [range(0x80, 0x90), range(0x80, 0xC0), range(0x80, 0xC0)]),
)


def item(octets: bytes, start: int) -> tuple[int, str | None]:
    """
    The octets of the sequence that begins at ``start``, or of its maximal subpart, and the reason
    it is refused for, or None where it is well formed.
    """
    first = octets[start]
    if first < 0x80:
        return 1, None
    for leads, later in _ROWS:
        if first in leads:
            length = 1
            for allowed in later:
                if start + length >= len(octets):
                    return length, "TRUNCATED"
                if octets[start + length] not in allowed:
                    return length, "INVALID_CONTINUATION"
                length += 1
            return length, None
    return 1, "INVALID_START"


def items(octets: bytes) -> list[tuple[int, int, str | None]]:
    """Each sequence or subpart as its start, its octets and its reason, None where well formed."""
    found = []
    position = 0
    while position < len(octets):
        length, reason = item(octets, position)
        found.append((position, length, reason))
        position += length
    return found


def code_points(octets: bytes) -> int:
    """Each well-formed sequence and each maximal subpart is one."""
    return len(items(octets))


def utf16_units(octets: bytes) -> int:
    """Two for a well-formed sequence of four octets, one for every other."""
    return sum(2 if length == 4 and reason is None else 1 for _, length, reason in items(octets))


def refusal(octets: bytes) -> tuple[str, int, int] | None:
    """The reason, the index and the length of the first sequence refused, or None."""
    for start, length, reason in items(octets):
        if reason is not None:
            return reason, start, length
    return None


def starts(octets: bytes) -> list[int]:
    """The place of each code point, and the end."""
    return [start for start, _, _ in items(octets)] + [len(octets)]
