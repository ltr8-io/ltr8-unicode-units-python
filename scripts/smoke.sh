#!/usr/bin/env bash
# Installs the wheel built into dist/ into a fresh virtual environment and imports it from outside
# the source tree. The tests run against src/, so nothing else finds a module, the type marker or a
# licence file the wheel leaves out.
#
# Build first (python -m build). PYTHON names the interpreter the environment is made with.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PYTHON="${PYTHON:-python3}"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

shopt -s nullglob
wheels=("$ROOT"/dist/ltr8_unicode_units-*.whl)
if [ "${#wheels[@]}" -ne 1 ]; then
  echo "smoke: expected one wheel in dist/, found ${#wheels[@]}; build first" >&2
  exit 1
fi

"$PYTHON" -m venv "$WORK/venv"
VENV_PYTHON="$WORK/venv/bin/python"

packages() {
  "$VENV_PYTHON" -m pip list --format=freeze --disable-pip-version-check
}

echo "==> zero dependencies"
before="$(packages)"
# No index to fetch from, so a dependency the wheel declared fails the install outright.
"$VENV_PYTHON" -m pip install --quiet --disable-pip-version-check --no-index "${wheels[0]}"
added="$(comm -13 <(printf '%s\n' "$before" | sort) <(packages | sort))"
if [[ "$added" != ltr8-unicode-units==* ]] || [ "$(printf '%s\n' "$added" | wc -l)" -ne 1 ]; then
  echo "smoke: the wheel installed more than itself" >&2
  printf '%s\n' "$added" >&2
  exit 1
fi

cat > "$WORK/check.py" <<'PY'
import pathlib
import sys

import ltr8.unicode_units
from ltr8.unicode_units import (
    Utf8SyntaxError,
    check_utf8,
    code_point_length,
    quote,
    utf8_refusal,
    utf16_length,
)

installed = pathlib.Path(ltr8.unicode_units.__file__).resolve()
if not installed.is_relative_to(pathlib.Path(sys.prefix).resolve()):
    sys.exit(f"imported from {installed}, not from the environment")

if code_point_length(b"\xe2\x82A") != 2 or utf16_length(b"\xf0\x9f\x98\x80") != 2:
    sys.exit("wrong count")
if quote("a\x00b") != '"a' + chr(92) + 'u0000b"':
    sys.exit(f"wrong quotation {quote('a' + chr(0) + 'b')!r}")
refusal = utf8_refusal(b"ab\xe2\x82")
if refusal is None or (refusal.reason, refusal.index, refusal.length) != ("TRUNCATED", 2, 2):
    sys.exit(f"wrong refusal {refusal!r}")
try:
    check_utf8(b"\xed\xa0\x80")
except Utf8SyntaxError as error:
    if (error.reason, error.index, error.length) != ("INVALID_CONTINUATION", 0, 1):
        sys.exit(f"refused for {error.reason} at {error.index}")
    if error.__context__ is not None or error.__cause__ is not None:
        sys.exit("a refusal holds the error that it was made from")
else:
    sys.exit("an encoded surrogate was not refused")
PY

cat > "$WORK/package.py" <<'PY'
import importlib.metadata
import pathlib
import sys

import ltr8.unicode_units

if not (pathlib.Path(ltr8.unicode_units.__file__).parent / "py.typed").is_file():
    sys.exit("no py.typed")

distribution = importlib.metadata.distribution("ltr8-unicode-units")
licence_files = distribution.metadata.get_all("License-File") or []
for name in ("LICENSE", "NOTICE"):
    if name not in licence_files:
        sys.exit(f"the metadata names no {name}: {licence_files}")
    if not distribution.read_text(f"licenses/{name}"):
        sys.exit(f"the distribution carries no {name}")
# ltr8 is shared with the other libraries of the family. A file of its own there, ltr8/__init__.py
# above all, would hide ltr8.uuid and the rest.
stray = [
    str(file)
    for file in distribution.files or sys.exit("the distribution lists no files")
    if file.parts[:2] != ("ltr8", "unicode_units") and not file.parts[0].endswith(".dist-info")
]
if stray:
    sys.exit(f"the wheel holds files outside ltr8/unicode_units: {stray}")
if distribution.metadata["License-Expression"] != "Apache-2.0":
    sys.exit(f"licence {distribution.metadata['License-Expression']}")
PY

# Isolated, and from a directory that is not the checkout, so only the environment is importable.
echo "==> imports from outside the source tree, reads and refuses"
(cd "$WORK" && "$VENV_PYTHON" -I check.py)

echo "==> carries its type marker, licence and notice, and nothing outside ltr8/unicode_units"
(cd "$WORK" && "$VENV_PYTHON" -I package.py)

echo "smoke: OK"
