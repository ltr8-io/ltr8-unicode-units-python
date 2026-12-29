# ltr8-unicode-units — text in Unicode's units, and the quotation of refused text

A Python library, `ltr8.unicode_units`. It depends on nothing, and holds no Unicode data that
changes between versions. Every module but `__init__.py` is private:

| File | What it holds |
|---|---|
| `_range.py` | The range that `pos` and `endpos` give, clamped as `re` clamps it, the sizes of a piece (`TEXT_CHUNK`, `OCTET_CHUNK`), and `octets_view`, which takes `bytes`, `bytearray` and a one-run `memoryview` and lets go of the view on leaving |
| `_host.py` | The host's decoder, asked a piece at a time: the pieces decoded with a replacement for each maximal subpart, the first fault of strict decoding, and the length of one item |
| `_counts.py` | The lengths in code points, UTF-16 units and octets of UTF-8, the four bounds and the two functions beneath them that also answer what they read, and the first lone surrogate |
| `_errors.py` | `Utf8Reason`, `Utf8SyntaxError`, `Utf8Refusal` and the messages, which hold numbers alone |
| `_utf8.py` | The refusal answered, raised and checked, and `decode_utf8` |
| `_quote.py` | The quotation, the escapes and the name of a code point |
| `_escaped.py` | The frozen set of escapes, **generated** by `scripts/generate_table.py` from the hub's own table; never edited by hand |
| `_indexes.py` | The four conversions of an index between code points, UTF-16 units and octets |

**A `str` is code points, and the host's decoder is used where it answers alike.** `str` has `len`,
so the library exports no count of a text's code points. Octets are asked of
`codecs.utf_8_decode`, a piece at a time, with `errors="replace"` for a count and strict for a
refusal. The host's refusal is read for its reason and its place and never raised: the library's
own is raised outside the `except` that caught it. The escape set is a table checked in, and never
taken from `unicodedata`, `str.isprintable` or `repr`, whose answers follow the host's version.

`README.md` is the account a consumer reads. Outstanding work is the hub's issues, and this
repository keeps no list of its own.

This repository is the Python port of the ltr8-unicode-units project, one library in several
languages, managed from its hub, `../ltr8-unicode-units`
([ltr8-io/ltr8-unicode-units](https://github.com/ltr8-io/ltr8-unicode-units)), whose `CLAUDE.md`
describes the flow across repositories. The hub holds what every port shares:

- the issues, for every port: this repository takes none;
- `conformance/cases/`, the conformance suite, whose `README.md` is the contract of what every port
  answers. The tests here read it at the hub commit `SUITE_PIN` names;
- `docs/surface.md`, each public name in each language;
- `docs/differences.md`, the differences between ports that are deliberate, and the capabilities a
  port lacks. This port lacks `utf16_steps`, and 1,552 cases are skipped.

Three of the project's rules bear on every change here:

- **No port is the reference.** Unicode's Table 3-7 and section 3.9 and the hub's contract are.
  What another port answers settles nothing.
- **A change starts from an issue at the hub**, which a commit and a pull request name as
  `Refs ltr8-io/ltr8-unicode-units#N` and never close. Issues are off in this repository, and third
  parties cannot open pull requests here (`CONTRIBUTING.md`).
- **The ports agree on `MAJOR.MINOR`, and the patch is this port's own.** A minor or major
  version is released in every port together, on the owner's word, and this port with nothing to
  change still releases the number. A patch is this port's alone: a fix to a defect against the
  suite, to the cost or to the build, or packaging Python alone needs. It changes no surface and
  no answer the suite asks for, and moves no other port's number. A prerelease is this port's own
  and claims no alignment.

## Provenance

Written from the hub's documents, its conformance suite, and Table 3-7 and section 3.9 of the
Unicode Standard as the hub's contract states them, and from no other port's code. The hub's oracle
for the table is Python's own codec; the library is held to a reading of the table that shares no
code with it (`tests/reference.py`), over every sequence of one and two octets and the edges of
three and four. The tests that are not the suite's are this port's own. The first implementation
was written for the hub's issue #16.

## Build

**This list is the CI job, in order** (`.github/workflows/ci.yml`).

```bash
python -m pip install --upgrade pip  # a dependency group needs pip 25.1 or later
python -m pip install --group dev
ruff check
ruff format --check
mypy                                 # --strict, over src and tests
scripts/fetch-suite.sh               # the conformance suite, into .suite/, at SUITE_PIN
python scripts/generate_table.py --check   # _escaped.py is what the hub's statement makes
pytest
python scripts/measure.py --memory   # the dearest input of each entry point, asserted
python -m build
twine check --strict dist/*
scripts/smoke.sh                     # installs the wheel into a fresh environment, imports it
```

CI runs the job on Python 3.11.0, the oldest `pyproject.toml` admits, on `ubuntu-24.04`, and on
the newest released line, 3.15, on `ubuntu-26.04`. The names of the two jobs, `Python 3.11` and
`Python 3.15`, are what `main`'s protection asks for. CPython 3.11.0 to 3.11.4 has a fault in
`re`: nothing in the body of a possessive or atomic group may fail at or after a repeat. The two
patterns of this library are one class of characters each, which `tests/test_host.py` holds.

- The tests run against `src/`, with nothing installed. `scripts/smoke.sh` takes the one wheel in
  `dist/`.
- `scripts/fetch-suite.sh` takes the hub's `conformance/` from the sibling checkout
  `../ltr8-unicode-units` where that holds the commit, and otherwise from GitHub, with no token. A
  suite that is not fetched, or is of another commit, fails the tests and is never skipped.
  `scripts/generate_table.py` reads the table of escapes from the same `.suite/`.
- `LTR8_HUB_UNICODE_UNITS` names another directory of the hub's suite to read the cases of. A git
  checkout of the hub is held by its own commit: its `HEAD` must be `SUITE_PIN`, nothing under its
  `conformance/` may differ from that commit, each file compared with the commit's blob so that no
  index flag or ignore hides a change, and a `PIN` in it is not read. Any other directory is held by
  its `PIN`, as `.suite/` is. To try a change to the suite before the pin moves, commit it in a
  clone of the hub, set `SUITE_PIN` to that commit in the working tree alone, uncommitted, and name
  the clone. With it, the hub's `ltr8cases.py plant` shows that the reader finds a fault: give
  `--out` a directory `conformance/cases` within one that holds a `PIN` of the pin, and name that
  directory.
- `python scripts/measure.py` prints the time and the memory of a read of the dearest inputs, which
  the README's What a read costs states. No test holds a clock.

## Shipping a change

Every change reaches `main` through a pull request, prose included.

1. The change serves an issue at the hub, unless it is of prose alone. It is made on a branch from
   an up-to-date `main`.
2. A fix starts from its test, seen to fail without it.
3. The whole of Build passes on Python 3.11 and on 3.15, each in an environment of its own.
4. `README.md` and the Invariants below are true of the branch, and `CHANGELOG.md` has what a user
   sees, under `## Unreleased`.
5. Each commit and the pull request name the issue as `Refs ltr8-io/ltr8-unicode-units#N`, never
   with a closing keyword.
6. A CI result is believed only once its run is matched to the head commit by its SHA
   (`gh run list --commit <sha>`).
7. A pull request of code is read by someone who did not write it. The manager merges it, with a
   merge commit, and deletes its branch.

## Releasing

A release goes to PyPI, and once published a version is permanent: PyPI never takes a file name
twice, not even after the file or the project is deleted, and the sdist's and the wheel's names are
the version's, so a version published cannot be published anew. The tag waits for the owner's word
for that version, and the publishing is the owner's own act. The ports agree on `MAJOR.MINOR`
and the patch is this port's own: a minor or major version is released in every port together, a
patch in this port alone, and the owner releases each when it is ready. A prerelease is this
port's own.
No PyPI token is stored anywhere: `.github/workflows/release.yml` is the project's trusted publisher
on PyPI, through the `pypi` environment of `ltr8-io/ltr8-unicode-units-python`, which the owner has
made, with the owner as required reviewer and the tags `v*` alone admitted.

1. A pull request (Shipping a change) sets `version` in `pyproject.toml` to the release, in PEP
   440's normal spelling (a release candidate is `1.0.0rc1`), and gives the changelog's section its
   version and day. On the owner's word, the pull request's merge commit on `main` is tagged
   `v<version>`.
2. Pushing the tag runs the release workflow. It refuses a tag that is not `v` and the version
   `pyproject.toml` states, or whose commit is not on `main`, runs the steps of the CI job on
   Python 3.11, keeps the sdist and the wheel as the run's `dist` artifact, and then waits at the
   `pypi` environment. A prerelease needs nothing more: PyPI has no tag to put it under, and pip
   prefers any final release that satisfies a requirement to a prerelease.
3. The owner looks at what was built (the `dist` artifact, on the run's page) and approves the
   deployment there. Nothing else publishes it. The upload carries an attestation of each file,
   signed with the workflow's identity. Rejecting the deployment publishes nothing, and the version
   stays free. Pushing the tag again as it stands starts nothing, GitHub already holding it: a
   fault in the repository is fixed by a change on `main`, and the tag is moved to that commit and
   pushed with `--force`, which runs the workflow afresh. A fault outside the repository, in the
   publisher or the environment, is mended there and the run re-run from its page.
4. A pull request sets `version` to the next development version: after `1.0.0rc1`,
   `1.0.0rc2.dev0`, not `1.0.0.dev0`, which PEP 440 sorts before every release candidate of 1.0.0.

The trusted publisher is in the project's Publishing settings on PyPI: GitHub, owner `ltr8-io`,
repository `ltr8-unicode-units-python`, workflow `release.yml`, environment `pypi`. It is made
again there from those four. Before the project's first upload it is a *pending* publisher, on the
Publishing page of the owner's account (https://pypi.org/manage/account/publishing/), which the
owner makes before the tag; the first upload through it creates the project and makes it the
project's own publisher. A pending publisher reserves no name: another account registering
`ltr8-unicode-units` first voids it. A workflow with no matching publisher, a renamed repository,
workflow file or environment among them, builds as usual and fails at the upload: PyPI refuses to
exchange the job's token, answering `invalid-publisher` or `invalid-pending-publisher`, and nothing
is published.

`pyproject.toml` names the author the owner chose, David Ryan, by the owner's GitHub no-reply address.

## Conventions

- Python 3.11, and no runtime dependency. The dev tools are the `dev` dependency group, each pinned
  exactly. 3.11 is kept because the library holds no Unicode data, so no version of the host's
  tables bears on it.
- `ltr8` is a namespace package, with no `src/ltr8/__init__.py`.
- **A comment says why, never what.** The public surface is the one place a docstring says what.
- A behaviour is pinned by a test that asserts results exactly. A message is compared whole.
- No character beyond ASCII in source or tests: an escape, written `\U000000e9`. A lone surrogate
  is `chr(0xD800)`, since a literal of a high surrogate and a low one is joined into one character
  by the compiler.
- An internal contradiction is an explicit `raise AssertionError(...)`, never an `assert` statement
  in `src/`.
- A refusal is raised where it is made, never held by a name of the frame that raises it, and
  outside any `except` block, so that no `__context__` holds the octets.
- No module holds a mutable value that a caller could reach.
- 100 columns, prose and code, tables and URLs excepted.
- **No test reads a clock.** A rule that a read looks no further is held by what it reads, counted
  at the decoder, or by the memory it holds.

## Invariants

Each is easy to break silently; the test that holds it is named, and was seen to fail with the rule
broken (the pull request lists each break).

- **Every case of the suite is asked**: 11,535 at the pin, of version 3 of the case format, of
  which 9,983 are run and 1,552 skipped, those of `utf16_steps`, the one capability declared. The
  suite's reader is `tests/hub/`, the same bytes in every Python port, and `tests/hub_adapter.py` is
  this port's adapter of it, the one file that names the library. The library has no formats: each
  of the hub's formats is asked of the library's functions by their own names, through an object of
  the adapter's that binds the one option each case sets. The count of each file and each
  capability is asserted, and the capabilities, the README's tables and its own sections are held
  to the adapter's listing both ways (`test_hub_suite.py::test_the_suite_passes`). Each case is
  asked of every function that answers its question, raising, answering whether and answered
  without raising, in each form of a text and of octets, and of the host's `len(text)`; each figure
  of the run is the adapter's exactly, and held to a count of the case files
  (`::test_the_figures_are_counted_from_the_cases`). A case is never changed to fit the port.
  The four index formats are asked of the whole text and not of a range: the reader maps an index
  of a range only where it is in the text's code points. `first-lone-surrogate` is asked of a
  range too, and an answer of none is left absent. The 88 cases of `out-of-range-indexes` are
  refused `OUT_OF_RANGE` with the host's `IndexError`, as the hub's `docs/surface.md` states, and
  the adapter states it as a host refusal (`host_refusals`). The run's notes list first, under
  `NOT HELD:`, what the adapter claims and no reader can hold: the sections stated as asking a
  port nothing, and each format that names no part of the input a refusal must not hold. No write
  declines a value, since there is no write.
- **A suite that is not fetched, or is of another commit, fails** and never skips
  (`::test_a_checkout_at_another_commit_or_none_is_a_fault` and
  `::test_the_environment_names_a_checkout_held_to_the_pin`). Each plant the hub's tool makes, and
  each table of the README planted, fails the reader alone by the hold it names
  (`::test_each_plant_of_the_hub_fails_by_its_hold`,
  `::test_each_table_of_the_readme_is_held_both_ways`). So does an answer planted in the library:
  each entry point answered wrong, or left out, fails the first case that asks it
  (`::test_each_entry_planted_wrong_fails`, `::test_each_entry_left_out_fails`).
- **The suite's reader passes over nothing it does not know**: `tests/hub/test_reader.py` runs it
  over a made-up library and hub (`tests/hub/made_up.py`), each of whose plants fails by the hold
  that catches it.
- **No test is skipped**: a skip would pass where the suite is not fetched (`tests/conftest.py`,
  `tests/hub/test_reader.py::test_no_test_is_skipped`).
- **The library agrees with Table 3-7 read a second time**, over every sequence of one and two
  octets, three led by 80 or above, and the edges of three and four, and every code point
  (`test_differential.py`, each test). Read in pieces of 4 to 16,384 octets it agrees with the
  whole (`::test_a_piece_at_a_time_is_the_whole`).
- **The reason, the index and the subpart's length are the contract's**, the index the first octet
  of the sequence and the length of its maximal subpart
  (`test_refusals.py::test_the_reason_the_index_the_length_and_the_message_are_these`).
- **A refusal holds nothing of the octets**: its `__context__` and `__cause__` are None, it is
  raised outside the decoder's `except`, and no frame of it holds the decoder's error
  (`test_refusals.py::test_no_attribute_holds_the_octets_and_the_context_and_cause_are_empty`,
  `::test_the_error_is_raised_outside_the_except_that_caught_the_decoder`,
  `::test_the_frames_of_a_refusal_hold_no_decoder_error_and_no_copy_of_the_octets`). It pickles and
  copies whole and leaves no cycle (`::test_a_refusal_pickles_and_copies_whole`,
  `::test_a_refusal_leaves_no_cycle_for_the_collector`). A `Utf8Refusal` is made by the library
  alone, final and immutable (`::test_the_answer_without_raising_is_a_value_of_the_library_alone`).
- **A range is read as `re` reads it**, `pos` and `endpos` clamped, the code-point index counted
  from `pos`, the UTF-16 and octet indexes from the start, a refusal's index from the start of the
  octets (`test_ranges.py`, `test_indexes.py::
  test_the_range_forms_count_the_code_point_from_pos_and_the_unit_from_the_start`). A part that cuts
  a sequence is judged alone (`test_refusals.py::test_a_part_that_cuts_a_sequence_is_judged_alone`).
- **A `bytearray` can be resized after any read or refusal**, the view being let go
  (`test_ranges.py::test_a_bytearray_can_be_resized_after_every_read_and_every_refusal`).
- **The escape set is the hub's table**: 30 ranges, 6,323 code points, generated and checked
  (`test_quote.py::test_the_table_is_what_the_hubs_statement_makes`,
  `::test_the_table_is_30_ranges_in_order_and_none_touches_another`,
  `::test_each_code_point_is_escaped_exactly_where_the_table_says`,
  `::test_the_set_does_not_follow_the_host`). Its digits are four up to U+FFFF and as many as there
  are beyond (`::test_the_digits_of_an_escape`), and a quotation is 40 code points with `...` where
  more follow (`::test_a_quotation_shows_40_code_points_and_dots_where_more_follow`). The name of
  a code point is refused outside 0 to 10FFFF
  (`::test_the_range_of_the_name_is_checked_at_each_edge`).
- **A read holds the memory its README row states**, the same for 16 units as for 10 million, and
  nothing that `scripts/measure.py` searches for holds more than its dearest input; each figure is
  held within 5% or 0.4 KB (`test_costs.py::test_the_readmes_rows_hold_the_memory_of_the_read`,
  `::test_the_readmes_dearest_inputs_hold_the_memory_of_the_read`,
  `::test_nothing_that_the_search_tries_holds_more_than_the_dearest_stated`,
  `::test_what_a_piecewise_read_holds_does_not_follow_the_length`).
- **A bound reads no further than its answer needs**, counted at the decoder
  (`test_costs.py::test_a_bound_reads_no_further_than_the_answer_needs`,
  `::test_a_bound_that_the_length_settles_reads_nothing`,
  `::test_a_bound_of_octets_through_the_public_name_reads_as_little`), and a refusal reads to its
  fault and no further (`::test_a_refusal_reads_to_its_fault_and_no_further`,
  `::test_a_refused_decode_reads_the_octets_to_its_fault_alone`). A refused decode costs no more
  than an accepted one (`::test_a_refused_decode_costs_no_more_than_an_accepted_one`).
- **What the host reads loosely is stated, and each claim is run** (`test_host.py`). No pattern has
  a group, a look or a possessive run (`::test_no_pattern_has_a_group_a_look_or_a_possessive_run`).
- **The surface is the names, signatures and hints that README states, and the library imports the
  standard library alone** (`test_surface.py`, each test; `test_readme.py`).

## Its design in Python

- **Pieces.** A read goes over 4,096 code points of a text or 16,384 octets at a time, so what it
  holds is the size of a piece. Only `decode_utf8`, `escape` and `quote` keep a text.
- **A bound** uses that a code point is one to four octets and that n octets are ceil(n/4) to n
  code points, so a length that settles it reads nothing. The two internal functions beneath the
  four bounds answer what they read, so a test counts it.
- **A `str` subclass** is read through `str.__len__`, `str.__getitem__`, `str.isascii` and
  `str.encode`, so a subclass cannot change an answer.
- **The `Utf8Reason`** is a `Literal` of the three strings, as the sibling ports' reasons are.
