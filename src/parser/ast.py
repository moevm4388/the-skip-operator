from __future__ import annotations
from typing import assert_never

from dataclasses import asdict, dataclass, field
from enum import StrEnum
from typing import Any


class BinaryOperator(StrEnum):
    AND = "&&"
    OR = "||"
    IMPLICATION = "->"

    EQ = "="
    NEQ = "!="
    LESS = "<"
    LESS_EQ = "<="
    GREATER = ">"
    GREATER_EQ = ">="

    ADD = "+"
    SUB = "-"
    MUL = "*"
    DIV = "/"
    MOD = "%"
    POW = "^"

    @property
    def precedence(self) -> int:
        """Возвращает приоритет бинарной операции."""
        match self:
            case BinaryOperator.IMPLICATION:
                return 1
            case BinaryOperator.OR:
                return 2
            case BinaryOperator.AND:
                return 3
            case (
                BinaryOperator.EQ |
                BinaryOperator.NEQ |
                BinaryOperator.LESS |
                BinaryOperator.LESS_EQ |
                BinaryOperator.GREATER |
                BinaryOperator.GREATER_EQ
            ):
                return 4
            case BinaryOperator.ADD | BinaryOperator.SUB:
                return 5
            case (
                BinaryOperator.MUL |
                BinaryOperator.DIV |
                BinaryOperator.MOD
            ):
                return 6
            case BinaryOperator.POW:
                return 7
            case _:
                assert_never(self)


class UnaryOperator(StrEnum):
    NEG = "-"
    NOT = "!"

    @property
    def precedence(self) -> int:
        """Возвращает приоритет унарной операции."""
        return 7


class ExprKind(StrEnum):
    NUMBER = "number"
    BOOL = "bool"
    VARIABLE = "variable"
    BOUND_VARIABLE = "bound_variable"
    UNARY = "unary"
    BINARY = "binary"
    CALL = "call"
    QUANTIFIER = "quantifier"
    ERROR = "error"


class ParameterType(StrEnum):
    BOOL = "bool"
    NAT = "nat"
    INT = "int"
    RAT = "rat"
    POLY = "poly"


class StmtKind(StrEnum):
    SKIP = "skip"
    ASSERT = "assert"
    ASSUME = "assume"
    ASSIGN = "assign"
    IF = "if"
    WHILE = "while"


@dataclass(frozen=True)
class Span:
    start: int
    end: int
    line: int
    column: int


@dataclass
class Expr:
    kind: ExprKind
    value: Any = None
    args: list["Expr"] = field(default_factory=list)
    span: Span | None = None

    def __post_init__(self) -> None:
        self.kind = ExprKind(self.kind)

    @classmethod
    def from_kind(
        cls,
        kind: ExprKind,
        value: Any,
        args: list["Expr"] | None = None,
        span: Span | None = None
    ) -> "Expr":

        return cls(
            kind=kind,
            value=value,
            args=args if args is not None else [],
            span=span
        )

    @classmethod
    def number(
        cls,
        number: str,
        span: Span | None = None
    ) -> "Expr":

        return cls.from_kind(
            kind=ExprKind.NUMBER, value=number, span=span
        )

    @classmethod
    def bool(
        cls,
        value: bool,
        span: Span | None = None
    ) -> "Expr":

        return cls.from_kind(
            kind=ExprKind.BOOL, value=value, span=span
        )


    @classmethod
    def variable(
        cls,
        name: str,
        span: Span | None = None
    ) -> "Expr":

        return cls.from_kind(
            kind=ExprKind.VARIABLE, value=name, span=span
        )

    @classmethod
    def binary(
        cls,
        operator: str,
        left: "Expr",
        right: "Expr", 
        span: Span | None = None
    ) -> "Expr":

        return cls.from_kind(
            kind=ExprKind.BINARY, value=operator, args=[left, right], span=span
        )

    @classmethod
    def unary(
        cls,
        operator: str,
        operand: "Expr",
        span: Span | None = None
    ) -> "Expr":

        return cls.from_kind(
            kind=ExprKind.UNARY, value=operator, args=[operand], span=span
        )


@dataclass
class Parameter:
    type_name: ParameterType
    name: str
    span: Span | None = None

    def __post_init__(self) -> None:
        self.type_name = ParameterType(self.type_name)


@dataclass
class Stmt:
    kind: StmtKind
    span: Span | None = None
    data: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.kind = StmtKind(self.kind)


@dataclass
class Program:
    inputs: list[Parameter]
    input_condition: Expr | None
    body: list[Stmt]
    outputs: list[Parameter]
    output_condition: Expr | None
    span: Span | None = None


def program_to_dict(program: Program) -> dict[str, Any]:
    return asdict(program)
