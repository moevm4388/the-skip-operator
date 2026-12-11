import pytest
import z3

from parser.ast import Expr, ExprKind
from z3_adapter import (
    Proved,
    TranslationError,
    Z3Adapter,
    Z3Translator,
)
from z3_adapter.types import (
    RatSort,
    rat_value,
    rat_num,
    rat_denom,
)


def call(name, *args):
    return Expr(
        kind=ExprKind.CALL,
        value=name,
        args=list(args),
    )


def test_rat_variable():
    translator = Z3Translator({"r_0": "rat"})

    result = translator.translate(
        Expr.variable("r_0")
    )

    assert result.sort().eq(RatSort)


def test_frac():
    expr = call(
        "frac",
        Expr.number("2"),
        Expr.number("4"),
    )

    result = Z3Translator({}).translate(expr)

    assert z3.simplify(rat_num(result)).as_long() == 2
    assert z3.simplify(rat_denom(result)).as_long() == 4


def test_num():
    expr = call(
        "num",
        call("frac", Expr.number("2"), Expr.number("4")),
    )

    result = Z3Translator({}).translate(expr)

    assert z3.simplify(result).as_long() == 2


def test_denom():
    expr = call(
        "denom",
        call("frac", Expr.number("2"), Expr.number("4")),
    )

    result = Z3Translator({}).translate(expr)

    assert z3.simplify(result).as_long() == 4


def test_frac_not_reduced():
    first = rat_value(z3.IntVal(2), z3.IntVal(4))
    second = rat_value(z3.IntVal(1), z3.IntVal(2))

    assert z3.is_false(z3.simplify(first == second))


def test_negative_numerator():
    expr = call(
        "num",
        call("frac", Expr.number("-3"), Expr.number("5")),
    )

    result = Z3Translator({}).translate(expr)

    assert z3.simplify(result).as_long() == -3


@pytest.mark.parametrize("name", ["num", "denom"])
def test_invalid_rat_argument(name):
    expr = call(name, Expr.number("5"))

    with pytest.raises(TranslationError):
        Z3Translator({}).translate(expr)


def test_symbolic_fraction():
    n = Expr.variable("n_0")
    d = Expr.variable("d_0")

    fraction = call("frac", n, d)

    vc = Expr.binary(
        "->",
        Expr.binary(">", d, Expr.number("0")),
        Expr.binary("=", call("num", fraction), n),
    )

    result = Z3Adapter().check(
        vc,
        {"n_0": "int", "d_0": "nat"},
    )

    assert isinstance(result, Proved)


@pytest.mark.parametrize(
    "literal, numerator, denominator",
    [
        ("0.5", 1, 2),
        ("1.25", 5, 4),
        ("-0.75", -3, 4),
        ("0.1", 1, 10),
    ],
)
def test_rational_literal(literal, numerator, denominator):
    result = Z3Translator({}).translate(
        Expr.number(literal)
    )

    assert z3.simplify(rat_num(result)).as_long() == numerator
    assert z3.simplify(rat_denom(result)).as_long() == denominator


@pytest.mark.parametrize(
    "operator, numerator, denominator",
    [
        ("+", 5, 6),
        ("-", 1, 6),
        ("*", 1, 6),
        ("/", 3, 2),
    ],
)
def test_rational_arithmetic(operator, numerator, denominator):
    left = call("frac", Expr.number("1"), Expr.number("2"))
    right = call("frac", Expr.number("1"), Expr.number("3"))

    expr = Expr.binary(operator, left, right)
    result = Z3Translator({}).translate(expr)

    assert z3.simplify(rat_num(result)).as_long() == numerator
    assert z3.simplify(rat_denom(result)).as_long() == denominator


@pytest.mark.parametrize(
    "operator, expected",
    [
        ("=", True),
        ("!=", False),
        ("<", False),
        ("<=", True),
        (">", False),
        (">=", True),
    ],
)
def test_rational_comparison(operator, expected):
    left = call("frac", Expr.number("2"), Expr.number("4"))
    right = call("frac", Expr.number("1"), Expr.number("2"))

    expr = Expr.binary(operator, left, right)
    result = Z3Translator({}).translate(expr)

    assert z3.simplify(result).eq(z3.BoolVal(expected))


def test_integer_to_rational():
    expr = Expr.binary(
        "+",
        Expr.number("2"),
        call("frac", Expr.number("1"), Expr.number("3")),
    )

    result = Z3Translator({}).translate(expr)

    assert z3.simplify(rat_num(result)).as_long() == 7
    assert z3.simplify(rat_denom(result)).as_long() == 3


def test_rational_division_of_integers():
    expr = Expr.binary(
        "/",
        Expr.number("1"),
        Expr.number("2"),
    )

    result = Z3Translator({}).translate(expr)

    assert z3.simplify(rat_num(result)).as_long() == 1
    assert z3.simplify(rat_denom(result)).as_long() == 2


def test_negative_rational_division():
    expr = Expr.binary(
        "/",
        Expr.number("1"),
        Expr.number("-2"),
    )

    result = Z3Translator({}).translate(expr)

    assert z3.simplify(rat_num(result)).as_long() == -1
    assert z3.simplify(rat_denom(result)).as_long() == 2


def test_rational_negation():
    expr = Expr.unary(
        "-",
        call("frac", Expr.number("2"), Expr.number("3")),
    )

    result = Z3Translator({}).translate(expr)

    assert z3.simplify(rat_num(result)).as_long() == -2
    assert z3.simplify(rat_denom(result)).as_long() == 3


def test_rational_arithmetic_not_reduced():
    expr = Expr.binary(
        "+",
        call("frac", Expr.number("1"), Expr.number("2")),
        call("frac", Expr.number("1"), Expr.number("2")),
    )

    result = Z3Translator({}).translate(expr)

    assert z3.simplify(rat_num(result)).as_long() == 4
    assert z3.simplify(rat_denom(result)).as_long() == 4