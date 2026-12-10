from dataclasses import dataclass
from enum import StrEnum

from parser.ast import Span


class SemanticIssueCode(StrEnum):
    UNDEFINED_VARIABLE = "SEMANTIC_UNDEFINED_VARIABLE"
    OUTPUT_TYPE_MISMATCH = "SEMANTIC_OUTPUT_TYPE_MISMATCH"
    BRANCH_TYPE_MISMATCH = "SEMANTIC_BRANCH_TYPE_MISMATCH"


@dataclass
class SemanticIssue:
    code: SemanticIssueCode | str
    message: str
    span: Span | None = None

    def __post_init__(self) -> None:
        self.code = SemanticIssueCode(self.code)


class SemanticError(Exception):
    def __init__(self, issue: SemanticIssue) -> None:
        self.issue = issue
        super().__init__(
            f"{issue.code}: {issue.message} "
            + (
                f"(строка {issue.span.line}, столбец {issue.span.column})"
                if issue.span is not None else ""
            )
        )
