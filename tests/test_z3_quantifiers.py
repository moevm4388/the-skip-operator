import pytest
import z3

from parser.ast import Expr, ExprKind

from z3_adapter import (
    Z3Translator,
    Z3Solver,
    TranslationError,
    Proved,
    Failed,
)


def quantifier(kind, variable_type, name, body):
    return Expr(
        kind=ExprKind.QUANTIFIER,
        value=kind,
        args=[
            Expr(
                kind=ExprKind.BOUND_VARIABLE,
                value=(variable_type, name),
                args=[],
            ),
            body,
        ],
    )


def verify(expr, variable_types=None):
    translator = Z3Translator(
        variable_types or {}
    )

    formula = translator.translate(expr)

    return Z3Solver().check(formula)


def test_forall_nat():
    expr = quantifier(
        "forall",
        "nat",
        "k",
        Expr.binary(
            ">=",
            Expr.variable("k"),
            Expr.number("0"),
        ),
    )

    assert isinstance(verify(expr), Proved)


def test_forall_nat_false():
    expr = quantifier(
        "forall",
        "nat",
        "k",
        Expr.binary(
            ">",
            Expr.variable("k"),
            Expr.number("0"),
        ),
    )

    assert isinstance(verify(expr), Failed)


def test_exists_nat():
    expr = quantifier(
        "exists",
        "nat",
        "k",
        Expr.binary(
            "=",
            Expr.variable("k"),
            Expr.number("5"),
        ),
    )

    assert isinstance(verify(expr), Proved)


def test_exists_negative_nat():
    expr = quantifier(
        "exists",
        "nat",
        "k",
        Expr.binary(
            "<",
            Expr.variable("k"),
            Expr.number("0"),
        ),
    )

    assert isinstance(verify(expr), Failed)


def test_forall_int():
    expr = quantifier(
        "forall",
        "int",
        "k",
        Expr.binary(
            ">=",
            Expr.variable("k"),
            Expr.number("0"),
        ),
    )

    assert isinstance(verify(expr), Failed)


def test_exists_negative_int():
    expr = quantifier(
        "exists",
        "int",
        "k",
        Expr.binary(
            "<",
            Expr.variable("k"),
            Expr.number("0"),
        ),
    )

    assert isinstance(verify(expr), Proved)


def test_nested_quantifiers():
    body = Expr.binary(
        ">",
        Expr.variable("j"),
        Expr.variable("i"),
    )

    inner = quantifier(
        "exists", "nat", "j", body
    )

    outer = quantifier(
        "forall", "nat", "i", inner
    )

    assert isinstance(verify(outer), Proved)


def test_quantifier_with_free_variable():
    expr = quantifier(
        "exists",
        "int",
        "k",
        Expr.binary(
            "=",
            Expr.variable("k"),
            Expr.variable("x_0"),
        ),
    )

    assert isinstance(
        verify(expr, {"x_0": "int"}),
        Proved,
    )


def test_quantifier_shadowing():
    inner = quantifier(
        "exists",
        "nat",
        "k",
        Expr.binary(
            "=",
            Expr.variable("k"),
            Expr.number("0"),
        ),
    )

    body = Expr.binary(
        "&&",
        inner,
        Expr.binary(
            ">=",
            Expr.variable("k"),
            Expr.number("0"),
        ),
    )

    outer = quantifier(
        "forall", "nat", "k", body
    )

    assert isinstance(verify(outer), Proved)


def test_bound_variable_does_not_escape():
    translator = Z3Translator({})

    expr = quantifier(
        "forall",
        "nat",
        "k",
        Expr.binary(
            ">=",
            Expr.variable("k"),
            Expr.number("0"),
        ),
    )

    translator.translate(expr)

    with pytest.raises(TranslationError):
        translator.translate(
            Expr.variable("k")
        )


def test_non_boolean_quantifier_body():
    expr = quantifier(
        "forall",
        "nat",
        "k",
        Expr.variable("k"),
    )

    with pytest.raises(TranslationError):
        Z3Translator({}).translate(expr)


def test_forall_rat():
    body = Expr.binary(
        ">",
        Expr(
            kind=ExprKind.CALL,
            value="denom",
            args=[Expr.variable("r")],
        ),
        Expr.number("0"),
    )

    expr = quantifier(
        "forall", "rat", "r", body
    )

    assert isinstance(verify(expr), Proved)


def test_forall_poly():
    body = Expr.binary(
        ">=",
        Expr(
            kind=ExprKind.CALL,
            value="deg",
            args=[Expr.variable("p")],
        ),
        Expr.number("0"),
    )

    expr = quantifier(
        "forall", "poly", "p", body
    )

    assert isinstance(verify(expr), Proved)


def test_exists_bool():
    expr = quantifier(
        "exists",
        "bool",
        "b",
        Expr.variable("b"),
    )

    assert isinstance(verify(expr), Proved)


def test_z3_quantifier_type():
    expr = quantifier(
        "forall",
        "nat",
        "k",
        Expr.binary(
            ">=",
            Expr.variable("k"),
            Expr.number("0"),
        ),
    )

    result = Z3Translator({}).translate(expr)

    assert z3.is_quantifier(result)
    assert result.is_forall()