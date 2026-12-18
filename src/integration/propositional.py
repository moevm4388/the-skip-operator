"""Дополнительная SAT-проверка пропозициональных условий."""

from typing import Any

from parser.ast import (
    BinaryOperator,
    Expr,
    ExprKind,
    ParameterType,
    UnaryOperator,
)
from propositional_solver import (
    DPLLSolver,
    UnsupportedExpressionError,
)


def _to_propositional(
    expr: Expr,
    variable_types: dict[str, str],
) -> Expr | None:
    """Преобразовать чисто булево VC."""

    if expr.kind == ExprKind.BOOL:
        return expr

    if expr.kind == ExprKind.VARIABLE:
        if variable_types.get(expr.value) == ParameterType.BOOL:
            return expr
        return None

    if expr.kind == ExprKind.UNARY and expr.value == UnaryOperator.NOT:
        operand = _to_propositional(expr.args[0], variable_types)

        if operand is not None:
            return Expr.unary(UnaryOperator.NOT, operand)

        return None

    if expr.kind != ExprKind.BINARY:
        return None

    operator = expr.value

    if operator not in (
        BinaryOperator.AND,
        BinaryOperator.OR,
        BinaryOperator.IMPLICATION,
        BinaryOperator.EQ,
        BinaryOperator.NEQ,
    ):
        return None

    left = _to_propositional(expr.args[0], variable_types)
    right = _to_propositional(expr.args[1], variable_types)

    if left is None or right is None:
        return None

    if operator in (BinaryOperator.EQ, BinaryOperator.NEQ):
        equivalent = Expr.binary(
            BinaryOperator.AND,
            Expr.binary(
                BinaryOperator.IMPLICATION, left, right
            ),
            Expr.binary(
                BinaryOperator.IMPLICATION, right, left
            ),
        )

        if operator == BinaryOperator.NEQ:
            return Expr.unary(
                UnaryOperator.NOT, equivalent
            )

        return equivalent

    return Expr.binary(operator, left, right)


def check_propositional(
    vc: Expr,
    variable_types: dict[str, str],
) -> dict[str, Any] | None:
    """Проверить выполнимость отрицания VC отдельно от Z3."""

    try:
        expression = _to_propositional(vc, variable_types)

        if expression is None:
            return None

        negated = Expr.unary(
            UnaryOperator.NOT, expression
        )

        result = DPLLSolver().solve(negated)

        return {
            "status": result.status.value,
            "model": result.model,
            "decisions": result.decisions,
            "propagations": result.propagations,
        }

    except (UnsupportedExpressionError, RecursionError) as error:
        return {"error": str(error)}