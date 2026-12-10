from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from .ast import Span


class ParseIssueCode(StrEnum):
    EMPTY_PROGRAM = "PARSE_EMPTY_PROGRAM"
    HEADER_COLON = "PARSE_HEADER_COLON"
    PARAMETER = "PARSE_PARAMETER"
    INDENT = "PARSE_INDENT"
    IF_COLON = "PARSE_IF_COLON"
    WHILE_COLON = "PARSE_WHILE_COLON"
    MISSING_INVARIANT = "PARSE_MISSING_INVARIANT"
    UNKNOWN_STATEMENT = "PARSE_UNKNOWN_STATEMENT"
    AFTER_OUTPUT = "PARSE_AFTER_OUTPUT"
    EXPECTED_TOKEN = "PARSE_EXPECTED_TOKEN"
    TRAILING_EXPRESSION = "PARSE_TRAILING_EXPRESSION"
    QUANTIFIER_TYPE = "PARSE_QUANTIFIER_TYPE"
    EXPECTED_EXPRESSION = "PARSE_EXPECTED_EXPRESSION"
    UNKNOWN_BUILTIN = "PARSE_UNKNOWN_BUILTIN"
    DUPLICATE_INPUT = "PARSE_DUPLICATE_INPUT"
    DUPLICATE_OUTPUT = "PARSE_DUPLICATE_OUTPUT"
    HEADER_ORDER = "PARSE_HEADER_ORDER"
    LEX_INVALID_NUMBER = "LEX_INVALID_NUMBER"
    LEX_UNEXPECTED_CHAR = "LEX_UNEXPECTED_CHAR"


@dataclass
class ParseIssue:
    code: ParseIssueCode | str
    message: str
    span: Span

    def __post_init__(self) -> None:
        self.code = ParseIssueCode(self.code)


class ParseError(Exception):
    def __init__(self, issues: list[ParseIssue]):
        self.issues = issues
        super().__init__(
            "\n".join(
                f"{issue.code}: {issue.message} "
                f"(строка {issue.span.line}, столбец {issue.span.column})"
                for issue in issues
            )
        )
