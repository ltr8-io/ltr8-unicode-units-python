"""
Text counted and judged in Unicode's units, and quoted for a message.

A ``str`` is a sequence of code points, so its length in code points is ``len(text)``, and the
library holds no function for it. It counts and judges what a ``str`` cannot: the code points and
UTF-16 units of UTF-8 octets, with each maximal subpart of a sequence that is not UTF-8 one code
point; the octets of a text's UTF-8; whether a text or octets are longer or shorter than a limit
in each unit; the refusal of octets that are not UTF-8, with its reason, its index and the length
of its subpart; and the quotation of a text or of octets that a message gives, with one frozen set
of escapes. It holds no Unicode data that changes between versions.

A text is a ``str``, and octets are ``bytes``, a ``bytearray`` or a ``memoryview``. The text or
octets are the first argument, by place alone; ``pos`` and ``endpos`` read a part of a larger text
as ``re`` does. A code-point index counts from ``pos``; the index of ``lone_surrogate_index``,
a UTF-16 index, an octet index and a refusal's index count from the start of the whole text.
"""

from ._counts import (
    code_point_length,
    is_longer_than_code_points,
    is_longer_than_utf8,
    is_shorter_than_code_points,
    is_shorter_than_utf8,
    lone_surrogate_index,
    utf8_length,
    utf16_length,
)
from ._errors import Utf8Reason, Utf8Refusal, Utf8SyntaxError
from ._indexes import (
    code_point_index_of_utf8,
    code_point_index_of_utf16,
    utf8_index,
    utf16_index,
)
from ._quote import code_point_name, escape, quote
from ._utf8 import check_utf8, decode_utf8, is_valid_utf8, utf8_refusal

__all__ = [
    "Utf8Reason",
    "Utf8Refusal",
    "Utf8SyntaxError",
    "check_utf8",
    "code_point_index_of_utf8",
    "code_point_index_of_utf16",
    "code_point_length",
    "code_point_name",
    "decode_utf8",
    "escape",
    "is_longer_than_code_points",
    "is_longer_than_utf8",
    "is_shorter_than_code_points",
    "is_shorter_than_utf8",
    "is_valid_utf8",
    "lone_surrogate_index",
    "quote",
    "utf8_index",
    "utf8_length",
    "utf8_refusal",
    "utf16_index",
    "utf16_length",
]

# Shown, and pickled, by the name a caller imports it by.
for _public in (Utf8Refusal, Utf8SyntaxError):
    _public.__module__ = __name__
for _function in (
    check_utf8,
    code_point_index_of_utf8,
    code_point_index_of_utf16,
    code_point_length,
    code_point_name,
    decode_utf8,
    escape,
    is_longer_than_code_points,
    is_longer_than_utf8,
    is_shorter_than_code_points,
    is_shorter_than_utf8,
    is_valid_utf8,
    lone_surrogate_index,
    quote,
    utf8_index,
    utf8_length,
    utf8_refusal,
    utf16_index,
    utf16_length,
):
    _function.__module__ = __name__
del _public, _function
