# ltr8-unicode-units-python

`ltr8-unicode-units` counts and judges text in Unicode's units: code points, UTF-8 octets and UTF-16
units. It tells UTF-8 octets from what is not, with the reason, the index and the length of the
refusal. It converts an index between code points and each of the other two units. And it quotes a
refused text for a message, with one frozen set of escapes that is the same in every port of the
project at one version. It holds no Unicode data that changes between versions.

A `str` is a sequence of code points, so its length in code points is `len(text)`, and a text in a
range of a larger one is `endpos - pos`: the library holds no function for them. What a `str` cannot
tell is the code points and UTF-16 units of UTF-8 octets, with each maximal subpart of a sequence
that is not UTF-8 counted as one; the octets of a text's UTF-8, a lone surrogate counting three;
whether a text or octets are longer or shorter than a limit, read no further than the answer needs;
and the quotation, which Python's `repr` is not.

It is the Python port of the ltr8-unicode-units project, whose hub is
[ltr8-io/ltr8-unicode-units](https://github.com/ltr8-io/ltr8-unicode-units). Every port answers
alike, by the project's conformance suite. The documentation of the ltr8 libraries is published at
https://ltr8.io.

## Requirements

- Python 3.11 or later. The library holds no Unicode data, so no version of Python's tables bears
  on it, and it keeps the oldest line that is still supported: CI runs 3.11.0 and 3.15.
- No dependencies: the library imports nothing outside the standard library.
- Typed: the package carries `py.typed`, and its own types pass `mypy --strict`.

```
pip install ltr8-unicode-units
```

It is imported as `ltr8.unicode_units`, and `ltr8` is a namespace package that other ltr8
libraries share.

## A first look

```python
from ltr8.unicode_units import (
    check_utf8,
    code_point_length,
    escape,
    is_longer_than_code_points,
    quote,
    utf8_length,
    utf16_length,
)

# Octets that are not UTF-8: each maximal subpart of a sequence is one code point.
code_point_length(b"\xe2\x82A")  # 2
code_point_length(b"\xed\xa0\x80")  # 3
utf16_length("\U0001f600".encode())  # 2
utf8_length("\U000020ac" + chr(0xD800))  # 6
is_longer_than_code_points(b"\xf0\x9f\x98\x80" * 1000, 999)  # True
```

A refusal is a `ValueError`, and no `UnicodeDecodeError`, whose `object` would hold the octets. It
says why and where, and its message holds numbers alone:

```python
from ltr8.unicode_units import Utf8SyntaxError

try:
    check_utf8(b"ab\xe2\x82")
except Utf8SyntaxError as error:
    error.reason  # 'TRUNCATED'
    error.index  # 2
    error.length  # 2
    str(error)  # 'the octets end inside the sequence of UTF-8 of 2 octets at index 2'
```

The same refusal answered without raising, and the quotation that a message gives a refused text:

```python
from ltr8.unicode_units import utf8_refusal

utf8_refusal(b"ab\xff")  # Utf8Refusal(reason='INVALID_START', index=2, length=1)
utf8_refusal(b"ab")  # None
quote("a\x00b\U0000200bc") == r'"a\u0000b\u200Bc"'  # True
quote("x" * 50)  # '"xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx..."'
quote(b"\xe2\x82A") == '"\U0000fffdA"'  # True
escape("\U000e0020") == r"\u{E0020}"  # True
```

A part of a larger text or of octets is read where it stands, with `pos` and `endpos` as `re` takes
them. An index counts from the start of the whole, and nothing is cut from the rest:

```python
from ltr8.unicode_units import (
    code_point_index_of_utf8,
    code_point_index_of_utf16,
    utf8_index,
    utf16_index,
)

line = b"name=\xe2\x82\xac;next=\xff"
utf8_refusal(line, 5, 8)  # None
utf8_refusal(line, 5)  # Utf8Refusal(reason='INVALID_START', index=14, length=1)
utf8_index(line, 1, 5, 8)  # 8
code_point_index_of_utf8(line, 7, 5, 8)  # 0
text = "a\U0001f600b"
utf16_index(text, 2)  # 3
code_point_index_of_utf16(text, 2)  # 1
```

## The public surface

The text or the octets of a read, and the one argument that follows it, are by place alone, so that
their names are no promise. `pos` and `endpos` are by place or by name. A text is a `str`, and
octets are `bytes`, a `bytearray` or a `memoryview` of one run of bytes.

| Name | What it answers |
|---|---|
| `code_point_length(text_or_octets, /, pos, endpos)` | The code points of a text, or of the text that octets decode to, each maximal subpart one. For a `str`, `len(text)` answers the same |
| `utf16_length(octets, /, pos, endpos)` | The UTF-16 units of the text that octets decode to |
| `utf8_length(text, /, pos, endpos)` | The octets of a text's UTF-8, a lone surrogate counting three |
| `is_longer_than_code_points(text_or_octets, maximum, /, pos, endpos)`, `is_shorter_than_code_points(..., minimum, ...)` | Whether a text, or octets decoded, hold more than `maximum` code points, or fewer than `minimum`. A limit below 0 is answered |
| `is_longer_than_utf8(text, maximum, /, pos, endpos)`, `is_shorter_than_utf8(..., minimum, ...)` | The same of a text's UTF-8 in octets |
| `lone_surrogate_index(text, /, pos, endpos)` | The index of the first lone surrogate, or `None` |
| `decode_utf8(octets, /, pos, endpos)` | The text, or a `Utf8SyntaxError` |
| `check_utf8(octets, /, pos, endpos)` | `None`, or a `Utf8SyntaxError`; no text is made |
| `is_valid_utf8(octets, /, pos, endpos)` | Whether octets are UTF-8 |
| `utf8_refusal(octets, /, pos, endpos)` | The refusal answered and not raised: a `Utf8Refusal`, or `None` |
| `Utf8SyntaxError` | A `ValueError`: `reason`, `index` and `length` |
| `Utf8Refusal` | The value of `utf8_refusal`: `reason`, `index` and `length`. Immutable, and only the library makes one |
| `Utf8Reason` | The type of a reason, for a caller to annotate: `'INVALID_START'`, `'INVALID_CONTINUATION'` or `'TRUNCATED'` |
| `quote(text_or_octets, /, pos, endpos)` | The quotation: `"`, the first 40 code points, `...` where more follow, `"` |
| `escape(text_or_octets, /, pos, endpos)` | The escapes of the whole range, with no quotes and no bound |
| `code_point_name(code_point, /)` | `U+` and at least four upper-case hexadecimal digits. A value that is no code point is a `ValueError` |
| `utf16_index(text, code_point_index, /, pos, endpos)` | The UTF-16 index of a code point, or of the end |
| `code_point_index_of_utf16(text, utf16_index, /, pos, endpos)` | The code point that a UTF-16 index falls in |
| `utf8_index(octets, code_point_index, /, pos, endpos)` | The octet index of a code point, or of the end |
| `code_point_index_of_utf8(octets, octet_index, /, pos, endpos)` | The code point that an octet index falls in |

An index that cannot be converted, below 0 or past the end of the range, is an `IndexError`. An
index inside a character answers the start of the character it falls in. In a range, the code point
index counts from `pos` and the UTF-16 or octet index from the start of the whole, so the part of a
`str` before `pos` is counted for a UTF-16 index. The refusal's `index` counts octets from the start
of the octets and not from `pos`. A range that cuts a sequence is judged as the octets within it
alone, so what stands outside it changes no answer.

The steps over UTF-16 indexes that the hub's other ports have are not here: a Python index counts
code points, so a loop over a `str` is already the step.

## Conformance

The tests read the project's conformance suite at the hub commit that `SUITE_PIN` names: 11,535
cases of 27 files, written to version 3 of the case format. The port lacks one capability,
`utf16_steps`, and skips the 1,552 cases of the four steps over UTF-16 indexes. It runs 9,983. The
suite marks 4,539 `octets`, 2,342 `lone_surrogates`, 1,552 `utf16_steps`, 243 `first_lone_surrogate`
and 229 `negative_options`; the port reads octets, holds a lone surrogate in a `str`, finds the
first one, and holds an `int`, so it runs all but the steps. Each case is asked of every read the
port has: of a `str`, of `bytes`, a `bytearray` and a `memoryview`, whole and of a part of a larger
buffer, and of subclasses of `str` and `bytes` whose own methods lie; raising, answering whether,
and answered without raising; and of the host's own expression where the library exports none
(`len(text)`). Each read is asked of a range of a larger text too, with characters on each side of
it that would join or break the text and with the text's own characters, but the four
conversions of an index, which are asked of the whole text alone. The first lone surrogate is
asked of a range too, and an answer of none is left absent. Of the 9,983, the 88 that refuse an
index outside the text pass: the library refuses them with the host's `IndexError`, as the hub's
surface states, and the suite's reader holds that class as the host's refusal. A wrong answer
planted in a copy of the cases, or in the library, is shown to fail the reader.

## What a read costs

Measured by `scripts/measure.py`, on one machine that was not idle, so each time is a rough figure:
the best of five runs of the call alone, its answer checked before the clock starts. The memory is
the most that `tracemalloc` saw allocated beyond the text given, answer included. Python 3.11 is
3.11.18, and the 3.15 is 3.15.3. No test holds a clock, and `tests/test_costs.py` holds each figure
of memory to its row, within 5% or 0.4 KB, on the Python it runs on: the 3.11 column for 3.11, and
the 3.15 column for the Pythons after it.

Every read of a text or of octets works a piece at a time: 4,096 code points of a text and 16,384
octets, so what a read holds follows the size of a piece and not the size of what it reads. Beyond
the first piece, time is linear and memory does not grow, but for the three that keep a text: a
`decode_utf8` that is accepted, an `escape`, and a `quote`, which keeps 41 code points.

| One read | Time, 3.11 | Time, 3.15 | Memory, 3.11 | Memory, 3.15 |
|---|---:|---:|---:|---:|
| code_point_length of 1,048,576 octets of ASCII | 0.07 ms | 0.06 ms | 35.1 KB | 35.3 KB |
| code_point_length of 1,048,576 octets of FF | 4.96 ms | 4.08 ms | 84.3 KB | 84.4 KB |
| utf16_length of 1,048,576 octets of four | 0.72 ms | 0.72 ms | 100.7 KB | 101.1 KB |
| utf8_length of 1,048,576 code points of U+20AC | 0.86 ms | 0.90 ms | 21.2 KB | 21.5 KB |
| utf8_length of 1,048,576 code points of ASCII | 0.00 ms | 0.00 ms | 0.2 KB | 0.2 KB |
| check_utf8 of 1,048,576 octets of ASCII, then FF | 0.06 ms | 0.06 ms | 51.1 KB | 51.2 KB |
| decode_utf8 of 1,048,576 octets of ASCII, then FF | 0.06 ms | 0.06 ms | 51.1 KB | 51.2 KB |
| decode_utf8 of 1,048,576 octets of ASCII | 0.11 ms | 0.11 ms | 1050.1 KB | 1050.4 KB |
| decode_utf8 of 262,144 supplementary characters | 0.85 ms | 0.85 ms | 5244.3 KB | 5244.5 KB |
| escape of 262,144 octets of U+E0020 | 55.23 ms | 62.09 ms | 4723.8 KB | 4723.5 KB |
| code_point_index_of_utf16 of 524,288 code points of U+1F600, from 524,288 | 1.41 ms | 1.38 ms | 33.9 KB | 34.2 KB |
| quote of 1,048,576 code points of U+E0020 | 0.01 ms | 0.01 ms | 4.7 KB | 4.4 KB |

The dearest input of each entry point is searched for by `scripts/measure.py`, over 17 shapes of
octets and 10 of text, at 16, 4,096, 4,097, 65,536 and 1,048,576 units, and CI fails where one
holds more memory than the one stated here by more than 1%. The time is the dearest a unit that the
search finds at 65,536 and 1,048,576 units, and a shape of one entry point is dear for another
reason than another's.

| Entry point | Dearest by memory | Units | Memory, 3.11 | Memory, 3.15 | Time a unit, 3.11 | Time a unit, 3.15 |
|---|---|---:|---:|---:|---:|---:|
| `code_point_length` | 16,380 ASCII, then four octets | 65,536 | 149.7 KB | 149.8 KB | 5.5 ns | 4.9 ns |
| `utf16_length` | 16,380 ASCII, then four octets | 65,536 | 149.8 KB | 150.2 KB | 5.0 ns | 4.9 ns |
| `utf8_length` | U+1F600 | 65,536 | 33.3 KB | 33.6 KB | 0.9 ns | 0.9 ns |
| `is_longer_than_utf8` | 3 ASCII, then U+1F600 | 65,536 | 33.4 KB | 33.7 KB | 1.9 ns | 1.7 ns |
| `is_shorter_than_utf8` | 3 ASCII, then U+1F600 | 65,536 | 33.4 KB | 33.7 KB | 1.9 ns | 1.7 ns |
| `is_longer_than_code_points` | 16,380 ASCII, then four octets | 65,536 | 149.7 KB | 149.8 KB | 4.9 ns | 4.8 ns |
| `is_shorter_than_code_points` | 16,380 ASCII, then four octets | 65,536 | 149.7 KB | 149.8 KB | 5.0 ns | 4.7 ns |
| `decode_utf8` | 16,380 ASCII, then four octets | 65,536 | 149.1 KB | 149.1 KB | 0.5 ns | 0.6 ns |
| `decode_utf8 of accepted octets` | 16,380 ASCII, then four octets | 1,048,576 | 5244.3 KB | 5244.5 KB | 1.0 ns | 1.0 ns |
| `check_utf8` | 16,380 ASCII, then four octets | 65,536 | 149.1 KB | 149.1 KB | 0.6 ns | 0.6 ns |
| `utf8_refusal` | 16,380 ASCII, then four octets | 65,536 | 149.1 KB | 149.1 KB | 0.5 ns | 0.5 ns |
| `is_valid_utf8` | 16,380 ASCII, then four octets | 65,536 | 149.1 KB | 149.1 KB | 0.5 ns | 0.5 ns |
| `quote of a text` | U+E0020 | 4,096 | 4.7 KB | 4.4 KB | 0.1 ns | 0.1 ns |
| `quote of octets` | U+E0020, four octets | 4,096 | 5.2 KB | 5.0 KB | 0.2 ns | 0.2 ns |
| `escape of a text` | U+E0020 | 1,048,576 | 18889.6 KB | 18887.6 KB | 203.8 ns | 222.2 ns |
| `escape of octets` | U+0000 | 1,048,576 | 12588.1 KB | 12587.8 KB | 169.6 ns | 185.7 ns |
| `lone_surrogate_index` | a lone surrogate | 4,096 | 1.3 KB | 1.4 KB | 3.9 ns | 5.2 ns |
| `utf16_index at the end` | U+1F600 | 65,536 | 33.5 KB | 33.8 KB | 73.7 ns | 79.6 ns |
| `code_point_index_of_utf16 at the end` | U+1F600 | 65,536 | 33.6 KB | 33.9 KB | 147.8 ns | 157.3 ns |
| `utf8_index at the end` | 16,380 ASCII, then four octets | 65,536 | 149.7 KB | 149.8 KB | 9.7 ns | 10.3 ns |
| `code_point_index_of_utf8 at the last octet` | 16,380 ASCII, then four octets | 65,536 | 149.8 KB | 150.0 KB | 5.2 ns | 4.9 ns |

- **Octets are read a piece at a time by the host's decoder**, with `errors="replace"` for a count,
  which writes one U+FFFD for each maximal subpart, and strict for a refusal. The dearest octets are
  those that the decoder makes a replacement of for each octet or two: 5 ns an octet, where ASCII
  takes 0.06 ns.
- **A refusal costs what is read to it.** A fault at the 100,000th octet of 16 million reads 100,000
  octets and not more than two pieces beyond them, and a decode that is refused holds less than one
  that is accepted. A refused check holds one piece more than an accepted one, which is the
  decoder's own copy of the piece it refused.
- **A bound reads no further than its answer needs.** A text whose length settles it is not read:
  a text of n code points is n to 4n octets of UTF-8, and n octets decode to n/4 to n code points.
  The rest is read a piece at a time until what is left cannot change the answer, and
  `tests/test_costs.py` counts the octets that the decoder is given.
- **`decode_utf8` of an accepted text holds up to 5.0 times the octets**: it judges the range a
  piece at a time, which holds a piece, and then decodes it whole once. The answer is four bytes a
  code point where it holds a supplementary character, and the host's own decoder first makes room
  for four bytes an octet and then gives back what it did not use. The host's `codecs.utf_8_decode`
  holds the same, 5.0 times on every Python from 3.11 to 3.15, and 1 for ASCII, where this holds 1.
  On 3.14 and later `bytes.decode` holds less than that: 1.0 times for four-octet text, 4.0 times
  for mixed text and 0.5 times for U+00E9, and the library does not use it.
- **`escape` holds twice its answer**, which is up to 9 characters for each code point: the escaped
  pieces, and what they are joined into. It takes 0.2 us a code point that is escaped, since each
  one is a call of a Python function.
- **A conversion of a UTF-16 index** is dearest over lone surrogates, 72 to 183 ns a code point:
  Python's encoder takes each by its error handler.
- **A part is not cut from a larger text.** `pos` and `endpos` bound a read, and a piece is the
  only copy.

## Rules a newcomer meets

- **A `str` is code points.** A lone surrogate is one, and each of a high surrogate and a low one
  after it is its own: `chr(0xD83D) + chr(0xDE00)` is two code points in Python, six octets of
  `utf8_length`, and two lone surrogates for `lone_surrogate_index` and for a quotation. Java and
  JavaScript hold the same two units as one pair. A literal of a source file, `"\ud83d\ude00"`, is
  two as well.
- **Octets are UTF-8 as Table 3-7 of the Unicode Standard judges them**, one octet at a time. An
  overlong form, an encoded surrogate and a value past U+10FFFF are refused for the first octet the
  table refuses: `C0 AF` and `F5 80 80 80` for their first, `INVALID_START`; `E0 80 AF`, `ED A0 80`
  and `F4 90 80 80` for their second, `INVALID_CONTINUATION`. The index is the first octet of the
  sequence, and the length that of its maximal subpart, 1 to 3.
- **A byte order mark is kept**: `decode_utf8(b"\xef\xbb\xbfA")` is `'\ufeffA'`, and the codec
  `"utf-8-sig"`, which strips it, is not used.
- **A limit below zero is answered**: every text is longer than it, and none is shorter.
- **A quotation escapes a frozen set**: the controls, the quotation mark and the backslash, U+2028
  and U+2029, the surrogates, the format characters of Unicode 16.0, the other default ignorables
  and the ranges Unicode reserves for them. It is a table of 30 ranges, 6,323 code points, written
  by `scripts/generate_table.py` from the table of the hub's contract, and CI fails where the file
  is not what it writes. An escape is `\u` and four upper-case hexadecimal digits up to U+FFFF, and
  `\u{`, the digits with no leading zero, and `}` beyond. Every other code point is written as
  itself: U+FFFD, the noncharacters and every unassigned code point outside the ranges. A quotation
  is of 40 code points, and `...` follows where more do.
- **The quotation is Python's own to the letter, and no host's.** `repr` escapes every unassigned
  code point and leaves a combining grapheme joiner as it is; `str.isprintable` is false for 954,499
  to 969,596 code points; `unicodedata.category` on 3.11, which is Unicode 14.0, takes the 7 code
  points of U+13439 to U+1343F for unassigned, where they are format characters from 15.0. The set
  here does not follow the host, so every Python and every port quotes a text alike.
- **A refusal holds nothing of the octets.** It is raised outside the `except` that catches the
  decoder's `UnicodeDecodeError`, so that its `__context__` and `__cause__` are empty and no
  attribute holds the octets. The traceback of an error that was caught holds the frames that raised
  it, and the octets that were given: `error.with_traceback(None)` lets go of it.
- **A `str` subclass is read as the `str` it is.** Its own methods are not run.
- **A text that is not a `str` or octets that are not bytes** is a `TypeError`: a `str` is no
  octets, and octets are no text. A `memoryview` of a format other than bytes is read as bytes, and
  one that is not one run is a `TypeError`. A `memoryview` that has been released is a `ValueError`,
  as the host raises it. A `bytearray` is not held locked after a read.
- **A refusal of an index is an `IndexError`**, and of a code point's name a `ValueError`. Their
  messages hold numbers alone.

The three reasons are those of Table 3-7. A minor version may add a reason; a caller that matches
every reason keeps a default arm.

## Why the standard library's answers differ

- `bytes.decode("utf-8")` refuses what the table refuses and names the same three reasons, but its
  error holds the octets in `object`, and gives no index in the contract's terms for a range. The
  library asks it a piece at a time and raises its own refusal outside the `except`.
  `tests/test_differential.py` holds the decoder to a reading of the contract's table that shares no
  code with it, over every sequence of one and two octets and of the edges of every range of three
  and four, on each Python.
- `"utf-8-sig"` strips a byte order mark, which the contract keeps.
- `str.encode("utf-8")` refuses a lone surrogate. `"surrogatepass"` writes it as three octets, which
  is what `utf8_length` counts, and the encoder's own `surrogateescape` and `replace` count another.
- `len(octets.decode("utf-8", "replace"))` counts each maximal subpart one, and is what
  `code_point_length` answers, without a text of the octets made.
- `repr`, `str.isprintable` and `unicodedata` are none of the quotation, as above.

CPython 3.11.0 to 3.11.4 has a fault in `re`: a possessive or atomic group whose body fails
part-way does not go back. The two patterns of the library are each one class of characters with no
group, which `tests/test_host.py` checks, and CI runs Python 3.11.0.

## Building

```
python -m pip install --group dev    # pip 25.1 or later
ruff check
ruff format --check
mypy
scripts/fetch-suite.sh               # fetches the hub's cases into .suite/
python scripts/generate_table.py --check
pytest
python scripts/measure.py --memory   # the dearest inputs; without --memory, the times too
python -m build
twine check --strict dist/*
scripts/smoke.sh                     # installs the wheel into a fresh environment and imports it
```

The tests include the conformance suite, and fail where it is not fetched. They also run the
examples of this page, set the library against a reading of Table 3-7 that shares no code with it,
and read texts of tens of millions of characters to show that a bound is answered without a look at
what its length settles.

## Issues and contributions

This library is the Python port of the ltr8-unicode-units project, whose hub is
[ltr8-io/ltr8-unicode-units](https://github.com/ltr8-io/ltr8-unicode-units). Every port at the same
`MAJOR.MINOR` has the same surface and gives the same answers; the patch is each port's own. The
project's documentation is published at https://ltr8.io.

A problem with this library is reported at the hub's
[issues](https://github.com/ltr8-io/ltr8-unicode-units/issues). Pull requests are not accepted here:
the ports must stay in conformance, so a change is made by the project across every port at once,
from an issue at the hub, which a pull request to one port cannot do. The hub's
[CONTRIBUTING.md](https://github.com/ltr8-io/ltr8-unicode-units/blob/main/CONTRIBUTING.md) gives the
policy in full.

## Origin

The TSON implementations prepared the family of ltr8 libraries this one belongs to:
[TSON](https://tson.io) (Typed Schema Object Notation) is where their first implementations were
written. This port was written from the hub's documents, its conformance suite, and Table 3-7 and
section 3.9 of the Unicode Standard as the hub's contract states them, and from no other port's
code. Like every port of the project, it knows nothing of TSON and is useful without it.

## Licence

Copyright (c) 2026, [Litterat Pty Ltd](https://litterat.io).

Apache License 2.0; see [LICENSE](LICENSE).
