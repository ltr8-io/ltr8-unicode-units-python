# Changelog

What each version of `ltr8-unicode-units` changed. Its `MAJOR.MINOR` is the project's, the same in
every port; its patch is this port's own.

## Unreleased

## 1.0.0 - 2026-12-15

The first release.

- The first implementation: the lengths of a text and of UTF-8 octets in code points, UTF-16 units
  and octets, the four bounds and the first lone surrogate, the refusal of octets that are not UTF-8
  as Table 3-7 judges them (`decode_utf8`, `check_utf8`, `is_valid_utf8` and `utf8_refusal`, with
  `Utf8SyntaxError`, `Utf8Refusal` and `Utf8Reason`), the quotation and the escapes of a refused
  text, the name of a code point, and the four conversions of an index. Each read takes a range, as
  `re` does with `pos` and `endpos`. It passes the project's conformance suite and skips the 1,552
  cases of `utf16_steps`, which a Python index has no use for. (ltr8-io/ltr8-unicode-units#16)
