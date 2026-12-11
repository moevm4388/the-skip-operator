from parser.ast import Expr, ExprKind
from z3_adapter import Failed, Proved, Z3Adapter


def test_positive_divisor_proved():
    b = Expr.variable("b_0")

    vc = Expr.binary(
        "->",
        Expr.binary(">", b, Expr.number("0")),
        Expr.binary("!=", b, Expr.number("0")),
    )

    result = Z3Adapter().check(vc, {"b_0": "int"})

    assert isinstance(result, Proved)


def test_positive_divisor_failed():
    b = Expr.variable("b_0")

    vc = Expr.binary(
        "->",
        Expr.binary(">=", b, Expr.number("0")),
        Expr.binary(">", b, Expr.number("0")),
    )

    result = Z3Adapter().check(vc, {"b_0": "nat"})

    assert isinstance(result, Failed)
    assert int(result.model["b_0"]) == 0


def test_mod_nonnegative():
    a = Expr.variable("a_0")
    b = Expr.variable("b_0")

    condition = Expr.binary(
        "&&",
        Expr.binary(">=", a, Expr.number("0")),
        Expr.binary(">", b, Expr.number("0")),
    )

    remainder = Expr(
        kind=ExprKind.CALL,
        value="mod",
        args=[a, b],
    )

    vc = Expr.binary(
        "->",
        condition,
        Expr.binary(">=", remainder, Expr.number("0")),
    )

    result = Z3Adapter().check(
        vc,
        {"a_0": "nat", "b_0": "nat"},
    )

    assert isinstance(result, Proved)


def test_mod_less_than_divisor():
    a = Expr.variable("a_0")
    b = Expr.variable("b_0")

    condition = Expr.binary(
        "&&",
        Expr.binary(">=", a, Expr.number("0")),
        Expr.binary(">", b, Expr.number("0")),
    )

    remainder = Expr(
        kind=ExprKind.CALL,
        value="mod",
        args=[a, b],
    )

    vc = Expr.binary(
        "->",
        condition,
        Expr.binary("<", remainder, b),
    )

    result = Z3Adapter().check(
        vc,
        {"a_0": "nat", "b_0": "nat"},
    )

    assert isinstance(result, Proved)


def test_abs_nonnegative():
    a = Expr.variable("a_0")

    absolute = Expr(
        kind=ExprKind.CALL,
        value="abs",
        args=[a],
    )

    vc = Expr.binary(
        ">=",
        absolute,
        Expr.number("0"),
    )

    result = Z3Adapter().check(vc, {"a_0": "int"})

    assert isinstance(result, Proved)


def test_div_nonnegative():
    a = Expr.variable("a_0")
    b = Expr.variable("b_0")

    condition = Expr.binary(
        "&&",
        Expr.binary(">=", a, Expr.number("0")),
        Expr.binary(">", b, Expr.number("0")),
    )

    quotient = Expr(
        kind=ExprKind.CALL,
        value="div",
        args=[a, b],
    )

    vc = Expr.binary(
        "->",
        condition,
        Expr.binary(">=", quotient, Expr.number("0")),
    )

    result = Z3Adapter().check(
        vc,
        {"a_0": "nat", "b_0": "nat"},
    )

    assert isinstance(result, Proved)