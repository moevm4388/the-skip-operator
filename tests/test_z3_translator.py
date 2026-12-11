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


def test_number():
    result = Z3Translator({}).translate(Expr.number("42"))

    assert z3.is_int_value(result)
    assert result.as_long() == 42


@pytest.mark.parametrize("value", [True, False])
def test_bool(value):
    result = Z3Translator({}).translate(Expr.bool(value))

    assert result.eq(z3.BoolVal(value))


@pytest.mark.parametrize("type_name", ["int", "nat"])
def test_integer_variable(type_name):
    translator = Z3Translator({"x_0": type_name})
    result = translator.translate(Expr.variable("x_0"))

    assert result.eq(z3.Int("x_0"))


def test_boolean_variable():
    translator = Z3Translator({"flag_0": "bool"})
    result = translator.translate(Expr.variable("flag_0"))

    assert result.eq(z3.Bool("flag_0"))


def test_variable_versions():
    translator = Z3Translator({
        "x_0": "int",
        "x_1": "int",
    })

    first = translator.translate(Expr.variable("x_0"))
    second = translator.translate(Expr.variable("x_1"))

    assert not first.eq(second)


def test_unknown_variable():
    with pytest.raises(TranslationError):
        Z3Translator({}).translate(Expr.variable("x_0"))


@pytest.mark.parametrize(
    "operator, expected",
    [
        ("+", 8),
        ("-", 2),
        ("*", 15),
    ],
)
def test_arithmetic(operator, expected):
    expr = Expr.binary(
        operator,
        Expr.number("5"),
        Expr.number("3"),
    )

    result = Z3Translator({}).translate(expr)

    assert z3.simplify(result).as_long() == expected


@pytest.mark.parametrize(
    "operator, expected",
    [
        ("=", False),
        ("!=", True),
        ("<", False),
        ("<=", False),
        (">", True),
        (">=", True),
    ],
)
def test_comparison(operator, expected):
    expr = Expr.binary(
        operator,
        Expr.number("5"),
        Expr.number("3"),
    )

    result = Z3Translator({}).translate(expr)

    assert z3.simplify(result).eq(z3.BoolVal(expected))


@pytest.mark.parametrize(
    "operator, expected",
    [
        ("&&", False),
        ("||", True),
        ("->", False),
    ],
)
def test_logical_operators(operator, expected):
    expr = Expr.binary(
        operator,
        Expr.bool(True),
        Expr.bool(False),
    )

    result = Z3Translator({}).translate(expr)

    assert z3.simplify(result).eq(z3.BoolVal(expected))


def test_unary_negation():
    expr = Expr.unary("-", Expr.number("5"))
    result = Z3Translator({}).translate(expr)

    assert z3.simplify(result).as_long() == -5


def test_logical_not():
    expr = Expr.unary("!", Expr.bool(True))
    result = Z3Translator({}).translate(expr)

    assert z3.is_false(z3.simplify(result))


def test_unsupported_expression():
    expr = Expr(kind=ExprKind.ERROR)

    with pytest.raises(TranslationError):
        Z3Translator({}).translate(expr)


def test_translated_vc_proved():
    x = Expr.variable("x_0")

    vc = Expr.binary(
        ">",
        Expr.binary("+", x, Expr.number("1")),
        x,
    )

    translator = Z3Translator({"x_0": "int"})
    result = Z3Solver().check(translator.translate(vc))

    assert isinstance(result, Proved)


def test_translated_vc_failed():
    vc = Expr.binary(
        ">",
        Expr.variable("x_0"),
        Expr.number("0"),
    )

    translator = Z3Translator({"x_0": "int"})
    result = Z3Solver().check(translator.translate(vc))

    assert isinstance(result, Failed)
    assert int(result.model["x_0"]) <= 0