import pytest
import z3

from parser.ast import Expr, ExprKind
from z3_adapter import (
    Failed,
    Proved,
    TranslationError,
    Z3Solver,
    Z3Translator,
)


@pytest.mark.parametrize(
    "value, expected",
    [
        (5, 5),
        (-5, 5),
        (0, 0),
    ],
)
def test_abs(value, expected):
    expr = Expr(
        kind=ExprKind.CALL,
        value="abs",
        args=[Expr.number(str(value))],
    )

    result = Z3Translator({}).translate(expr)

    assert z3.simplify(result).as_long() == expected


@pytest.mark.parametrize(
    "left, right, expected",
    [
        (7, 3, 1),
        (6, 3, 0),
        (0, 3, 0),
        (3, 7, 3),
    ],
)
def test_mod(left, right, expected):
    expr = Expr(
        kind=ExprKind.CALL,
        value="mod",
        args=[
            Expr.number(str(left)),
            Expr.number(str(right)),
        ],
    )

    result = Z3Translator({}).translate(expr)

    assert z3.simplify(result).as_long() == expected


@pytest.mark.parametrize(
    "left, right, expected",
    [
        (7, 3, 2),
        (-7, 3, -2),
        (6, 3, 2),
        (-6, 3, -2),
        (0, 3, 0),
        (2, 5, 0),
        (-2, 5, 0),
    ],
)
def test_div(left, right, expected):
    expr = Expr(
        kind=ExprKind.CALL,
        value="div",
        args=[
            Expr.number(str(left)),
            Expr.number(str(right)),
        ],
    )

    result = Z3Translator({}).translate(expr)

    assert z3.simplify(result).as_long() == expected


def test_unknown_function():
    expr = Expr(
        kind=ExprKind.CALL,
        value="unknown_function",
        args=[],
    )

    with pytest.raises(TranslationError):
        Z3Translator({}).translate(expr)


def test_invalid_argument_count():
    expr = Expr(
        kind=ExprKind.CALL,
        value="abs",
        args=[],
    )

    with pytest.raises(TranslationError):
        Z3Translator({}).translate(expr)


def test_invalid_argument_type():
    expr = Expr(
        kind=ExprKind.CALL,
        value="abs",
        args=[Expr.bool(True)],
    )

    with pytest.raises(TranslationError):
        Z3Translator({}).translate(expr)


@pytest.mark.parametrize(
    "left, right, expected",
    [
        (48, 18, 6),
        (18, 48, 6),
        (7, 3, 1),
        (12, 12, 12),
        (0, 5, 5),
        (5, 0, 5),
        (0, 0, 0),
        (100, 25, 25),
    ],
)
def test_gcd(left, right, expected):
    expr = Expr(
        kind=ExprKind.CALL,
        value="gcd",
        args=[
            Expr.number(str(left)),
            Expr.number(str(right)),
        ],
    )

    result = Z3Translator({}).translate(expr)

    assert z3.simplify(result).as_long() == expected


def test_gcd_symbolic_base_case():
    a = z3.Int("a")

    from z3_adapter.builtins import gcd_value

    vc = z3.Implies(
        a >= 0,
        gcd_value(a, z3.IntVal(0)) == a,
    )

    result = Z3Solver().check(vc)

    assert isinstance(result, Proved)


def test_gcd_symbolic_invariant():
    a, b = z3.Ints("a b")

    from z3_adapter.builtins import gcd_value

    vc = z3.Implies(
        z3.And(a >= 0, b > 0),
        gcd_value(a, b) == gcd_value(b, a % b),
    )

    result = Z3Solver().check(vc)

    assert isinstance(result, Proved)


def test_gcd_incorrect_postcondition():
    from z3_adapter.builtins import gcd_value

    a, b = z3.Ints("a b")

    vc = z3.Implies(
        z3.And(a == 0, b == 0),
        gcd_value(a, b) > 0,
    )

    result = Z3Solver().check(vc)

    assert isinstance(result, Failed)