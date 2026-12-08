from __future__ import annotations

import json
from pathlib import Path

import pytest

from verifier_parser import (
    ParseError,
    ParseIssueCode,
    parse,
    program_to_dict,
)

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
EXAMPLES_DIR = REPO_ROOT / "examples"

EXPECTED_EXAMPLE_FILES = [
    "derivative/correct.avp",
    "derivative/incorrect.avp",
    "gcd/correct.avp",
    "gcd/incorrect.avp",
    "simplify/correct.avp",
    "simplify/incorrect.avp",
]


def test_examples_directory_exists_and_has_avp_files():
    assert EXAMPLES_DIR.exists(), f"Не найдена директория {EXAMPLES_DIR}"
    for rel_path in EXPECTED_EXAMPLE_FILES:
        assert (EXAMPLES_DIR / rel_path).is_file(), f"Не найден файл примера: {rel_path}"


@pytest.mark.parametrize("rel_path", EXPECTED_EXAMPLE_FILES)
def test_example_program_parses_and_serializes(rel_path: str):
    path = EXAMPLES_DIR / rel_path
    source = path.read_text(encoding="utf-8")
    program = parse(source)

    assert len(program.inputs) >= 1
    assert program.input_condition is not None
    assert len(program.body) >= 1
    assert len(program.outputs) == 1
    assert program.output_condition is not None

    serialized = json.dumps(program_to_dict(program), ensure_ascii=False)
    assert serialized


@pytest.mark.parametrize(
    ("bad_source", "expected_code"),
    [
        ("", ParseIssueCode.EMPTY_PROGRAM),
        (
            "input nat x : x > 0\nwhile x > 0:\n    nat x = x - 1\noutput nat x : x = 0",
            ParseIssueCode.MISSING_INVARIANT,
        ),
        (
            "input nat x : x > 0\nnat y = foo(x)\noutput nat y : y > 0",
            ParseIssueCode.UNKNOWN_BUILTIN,
        ),
    ],
)
def test_parse_errors_have_codes_and_spans(bad_source: str, expected_code: ParseIssueCode):
    with pytest.raises(ParseError) as exc_info:
        parse(bad_source)

    codes = {issue.code for issue in exc_info.value.issues}
    assert expected_code in codes
    for issue in exc_info.value.issues:
        assert issue.span.line >= 1
        assert issue.span.column >= 1
        assert issue.span.end >= issue.span.start