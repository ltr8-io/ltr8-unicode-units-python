#!/usr/bin/env bash
# Brings what this port reads of the hub into .references/, at the one commit HUB_PIN names:
#
#   .references/conformance/cases/       the stated cases, which the tests read, and the contract
#                                        whose table of escapes the table in the code is made from
#   .references/conformance/tools/       ltr8cases.py, which plants wrong answers in a copy of them
#   .references/PIN                      the commit, which the tests hold to HUB_PIN
#
# The files come from the sibling checkout ../ltr8-unicode-units, or from the checkout that
# LTR8_HUB_UNICODE_IDENTIFIER names, where that holds the commit, read from the commit and never
# from its working tree, and otherwise from GitHub, with no token. A .references/ already at the
# pin is left alone, and --force fetches it again. On failure the one there was stays as it was, and
# nothing half-fetched is left.
set -euo pipefail

HUB_PIN="6d6c18096e3c05f16afe2b6e6abf5cbf45077342"

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
REFERENCES="$ROOT/.references"
HUB="${LTR8_HUB_UNICODE_UNITS:-$ROOT/../ltr8-unicode-units}"
WANTED=(conformance/cases conformance/tools)

fail() {
  echo "fetch-references: $*" >&2
  exit 1
}

force=0
case "${1:-}" in
  "") ;;
  --force) force=1 ;;
  *) fail "usage: fetch-references.sh [--force]" ;;
esac

if [ "$force" = 0 ] && [ -f "$REFERENCES/PIN" ] && [ "$(cat "$REFERENCES/PIN")" = "$HUB_PIN" ] \
  && [ -d "$REFERENCES/conformance/cases" ]; then
  echo "fetch-references: .references/ is already at $HUB_PIN"
  exit 0
fi

# Staged beside .references/, on the same file system, so that the new one takes its place by a
# rename.
stage="$(mktemp -d "$ROOT/.references.XXXXXX")"
trap 'rm -rf "$stage"' EXIT
mkdir "$stage/tree"

# The archive is written to a file and unpacked from it. In a pipe, macOS's tar stops reading at the
# end of the archive, and a writer that is not done with its padding is then ended by SIGPIPE.
archive="$stage/archive"

if git -C "$HUB" cat-file -e "$HUB_PIN^{commit}" 2>/dev/null; then
  echo "fetch-references: taking $HUB_PIN from $HUB"
  git -C "$HUB" archive --format=tar --output="$archive" "$HUB_PIN" "${WANTED[@]}" \
    && tar -xf "$archive" -C "$stage/tree" \
    || fail "could not read ${WANTED[*]} at $HUB_PIN from $HUB"
  source_tree="$stage/tree"
else
  url="https://codeload.github.com/ltr8-io/ltr8-unicode-units/tar.gz/$HUB_PIN"
  echo "fetch-references: taking $HUB_PIN from $url"
  curl --fail --silent --show-error --location --retry 3 --output "$archive" "$url" \
    || fail "could not fetch $HUB_PIN from GitHub"
  # macOS's tar unpacks an archive that lacks its last few octets, and gzip refuses it.
  members=()
  for wanted in "${WANTED[@]}"; do
    members+=("ltr8-unicode-units-$HUB_PIN/$wanted")
  done
  gzip -t "$archive" \
    && tar -xzf "$archive" -C "$stage/tree" "${members[@]}" \
    || fail "the archive of $HUB_PIN from GitHub is cut short, or lacks ${WANTED[*]}"
  source_tree="$stage/tree/ltr8-unicode-units-$HUB_PIN"
fi

shopt -s nullglob
files=("$source_tree"/conformance/cases/*.json)
[ "${#files[@]}" -gt 0 ] || fail "conformance/cases at $HUB_PIN holds no .json file"

mkdir "$stage/new"
mkdir "$stage/new/conformance"
mv "$source_tree/conformance/cases" "$stage/new/conformance/cases"
mv "$source_tree/conformance/tools" "$stage/new/conformance/tools"
printf '%s\n' "$HUB_PIN" > "$stage/new/PIN"
chmod 755 "$stage/new"

rm -rf "$REFERENCES"
mv "$stage/new" "$REFERENCES"
echo "fetch-references: .references/ is at $HUB_PIN, ${#files[@]} files of cases"
