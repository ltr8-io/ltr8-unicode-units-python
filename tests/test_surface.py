"""The public surface: names, signatures, hints, documentation, and what is imported."""

import ast
import importlib
import inspect
import pkgutil
import re
import sys
import tomllib
from pathlib import Path
from typing import Any, Literal, get_args, get_type_hints

import pytest

import ltr8
import ltr8.unicode_units as library
from ltr8.unicode_units import Utf8Reason, Utf8Refusal, Utf8SyntaxError

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "src" / "ltr8" / "unicode_units"

NAMES = [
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
# Each function: its parameters, by name and kind, and its default. The text or the octets, and
# the one argument that follows, are by place alone, so that their names are no promise.
POSITIONAL = "positional-only"
EITHER = "positional or keyword"
RANGE = [("pos", EITHER, 0), ("endpos", EITHER, sys.maxsize)]
SIGNATURES: dict[str, list[tuple[str, str, Any]]] = {
    "code_point_length": [("text", POSITIONAL, None), *RANGE],
    "utf16_length": [("octets", POSITIONAL, None), *RANGE],
    "utf8_length": [("text", POSITIONAL, None), *RANGE],
    "is_longer_than_code_points": [
        ("text", POSITIONAL, None),
        ("maximum", POSITIONAL, None),
        *RANGE,
    ],
    "is_shorter_than_code_points": [
        ("text", POSITIONAL, None),
        ("minimum", POSITIONAL, None),
        *RANGE,
    ],
    "is_longer_than_utf8": [("text", POSITIONAL, None), ("maximum", POSITIONAL, None), *RANGE],
    "is_shorter_than_utf8": [("text", POSITIONAL, None), ("minimum", POSITIONAL, None), *RANGE],
    "lone_surrogate_index": [("text", POSITIONAL, None), *RANGE],
    "decode_utf8": [("octets", POSITIONAL, None), *RANGE],
    "check_utf8": [("octets", POSITIONAL, None), *RANGE],
    "is_valid_utf8": [("octets", POSITIONAL, None), *RANGE],
    "utf8_refusal": [("octets", POSITIONAL, None), *RANGE],
    "quote": [("text", POSITIONAL, None), *RANGE],
    "escape": [("text", POSITIONAL, None), *RANGE],
    "code_point_name": [("code_point", POSITIONAL, None)],
    "utf16_index": [("text", POSITIONAL, None), ("code_point_index", POSITIONAL, None), *RANGE],
    "code_point_index_of_utf16": [
        ("text", POSITIONAL, None),
        ("utf16_index", POSITIONAL, None),
        *RANGE,
    ],
    "utf8_index": [("octets", POSITIONAL, None), ("code_point_index", POSITIONAL, None), *RANGE],
    "code_point_index_of_utf8": [
        ("octets", POSITIONAL, None),
        ("octet_index", POSITIONAL, None),
        *RANGE,
    ],
}
KINDS: dict[Any, str] = {
    inspect.Parameter.POSITIONAL_ONLY: POSITIONAL,
    inspect.Parameter.POSITIONAL_OR_KEYWORD: EITHER,
}


def test_publishes_these_names() -> None:
    assert sorted(library.__all__) == sorted(NAMES)
    public = sorted(name for name in vars(library) if not name.startswith("_"))
    # The submodules that the package imports are private, and are not among its names.
    assert public == sorted(NAMES)


def test_publishes_these_signatures() -> None:
    assert SIGNATURES.keys() == {name for name in NAMES if name[0].islower()}
    for name, expected in SIGNATURES.items():
        function = getattr(library, name)
        found = [
            (p.name, KINDS[p.kind], None if p.default is p.empty else p.default)
            for p in inspect.signature(function).parameters.values()
        ]
        assert found == expected, name


def test_every_function_is_documented_and_named_by_the_package() -> None:
    for name in NAMES:
        member = getattr(library, name)
        if name == "Utf8Reason":
            continue
        assert member.__module__ == "ltr8.unicode_units", name
        assert member.__doc__ and len(member.__doc__.strip()) > 20, name
        assert member.__name__ == name


def test_the_reasons_are_the_three_strings() -> None:
    assert get_args(Utf8Reason) == ("INVALID_START", "INVALID_CONTINUATION", "TRUNCATED")
    assert Utf8Reason.__origin__ is Literal  # type: ignore[attr-defined]


def test_every_type_hint_resolves() -> None:
    for name in NAMES:
        member = getattr(library, name)
        if not (inspect.isfunction(member) or inspect.isclass(member)):
            continue
        hints = get_type_hints(member)
        if inspect.isfunction(member):
            assert "return" in hints, name
            assert all(p in hints for p in inspect.signature(member).parameters), name
    assert get_type_hints(Utf8SyntaxError) == {
        "reason": Utf8Reason,
        "index": int,
        "length": int,
    }
    assert get_type_hints(Utf8Refusal) == {"reason": Utf8Reason, "index": int, "length": int}
    assert get_type_hints(library.utf8_refusal)["return"] == Utf8Refusal | None
    assert get_type_hints(library.lone_surrogate_index)["return"] == int | None
    assert get_type_hints(library.code_point_length)["text"] == (
        str | bytes | bytearray | memoryview
    )


def test_no_module_postpones_its_annotations() -> None:
    # The suite's reader is the family's, taken as it is, and is no part of the library.
    for path in SOURCE.glob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module == "__future__":
                names = {alias.name for alias in node.names}
                assert "annotations" not in names, path.name


def test_is_published_in_a_namespace_package() -> None:
    assert not (ROOT / "src" / "ltr8" / "__init__.py").exists()
    assert getattr(ltr8, "__file__", None) is None
    assert (SOURCE / "py.typed").is_file()


def test_every_module_but_init_is_private() -> None:
    names = sorted(path.stem for path in SOURCE.glob("*.py"))
    assert [name for name in names if not name.startswith("_")] == []
    assert "__init__" in names
    found = {module.name for module in pkgutil.iter_modules(library.__path__)}
    assert all(name.startswith("_") for name in found)


def test_the_library_imports_the_standard_library_alone_and_has_no_dependency() -> None:
    allowed = set(sys.stdlib_module_names)
    for path in SOURCE.glob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                roots = [alias.name.split(".")[0] for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0:
                roots = [(node.module or "").split(".")[0]]
            else:
                continue
            assert set(roots) <= allowed, (path.name, roots)
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    assert project["dependencies"] == []
    assert re.fullmatch(r"\d+\.\d+\.\d+(rc\d+)?(\.dev\d+)?", project["version"])
    assert "Private :: Do Not Upload" not in project["classifiers"]
    assert project["requires-python"] == ">=3.11"


def test_unicode_data_is_read_by_nothing() -> None:
    for path in SOURCE.glob("*.py"):
        text = path.read_text(encoding="utf-8")
        assert "unicodedata" not in text, path.name
        assert "isprintable" not in text, path.name
        assert "repr(" not in text, path.name
        assert "\\N{" not in text, path.name


def test_no_module_holds_a_mutable_value_that_callers_share() -> None:
    for module_info in pkgutil.iter_modules(library.__path__):
        module = importlib.import_module(f"ltr8.unicode_units.{module_info.name}")
        for name, value in vars(module).items():
            if name.startswith("__"):
                continue
            assert not isinstance(value, list | dict | set | bytearray), (module_info.name, name)


def test_a_documented_claim_about_the_class_is_true() -> None:
    assert Utf8Refusal.__slots__ == ("index", "length", "reason")
    assert not hasattr(Utf8Refusal, "__dict__") or "__dict__" not in Utf8Refusal.__slots__
    assert "Table 3-7" in (Utf8SyntaxError.__doc__ or "")
    with pytest.raises(TypeError):
        Utf8SyntaxError()  # type: ignore[call-arg]
