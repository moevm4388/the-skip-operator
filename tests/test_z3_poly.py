import z3
import pytest

from parser.ast import Expr, ExprKind
from z3_adapter import Z3Translator, TranslationError, Failed, Proved, Z3Solver
from z3_adapter.types import (
    PolySort,
    RatSort,
    is_poly,
    poly_value,
    poly_degree,
    poly_coeff,
    rat_value,
    rat_num,
    rat_denom,
    zero_poly,
    zero_rat,
    constant_poly,
    poly_set_coeff,
    to_poly,
    poly_equal,
    poly_valid,
)


def make_polynomial():
    coefficients = z3.K(
        z3.IntSort(),
        zero_rat(),
    )

    for index, value in enumerate([1, 2, 3]):
        coefficients = z3.Store(
            coefficients,
            index,
            rat_value(
                z3.IntVal(value),
                z3.IntVal(1),
            ),
        )

    return poly_value(
        z3.IntVal(2),
        coefficients,
    )


def test_poly_variable():
    translator = Z3Translator({"p_0": "poly"})

    result = translator.translate(
        Expr.variable("p_0")
    )

    assert result.sort().eq(PolySort)


def test_is_poly():
    assert is_poly(zero_poly())
    assert not is_poly(z3.IntVal(0))


def test_zero_poly_degree():
    result = poly_degree(zero_poly())

    assert z3.simplify(result).as_long() == 0


def test_zero_poly_coefficient():
    result = poly_coeff(
        zero_poly(),
        z3.IntVal(0),
    )

    assert z3.simplify(rat_num(result)).as_long() == 0


def test_poly_degree():
    p = make_polynomial()

    assert z3.simplify(poly_degree(p)).as_long() == 2


def test_poly_coefficients():
    p = make_polynomial()

    for index, expected in enumerate([1, 2, 3]):
        result = poly_coeff(p, z3.IntVal(index))

        assert result.sort().eq(RatSort)
        assert z3.simplify(rat_num(result)).as_long() == expected
        assert z3.simplify(rat_denom(result)).as_long() == 1


def test_coefficient_outside_degree():
    p = make_polynomial()

    result = poly_coeff(p, z3.IntVal(1000))

    assert z3.simplify(rat_num(result)).as_long() == 0


def test_high_degree_polynomial():
    coefficients = z3.K(
        z3.IntSort(),
        zero_rat(),
    )

    coefficients = z3.Store(
        coefficients,
        1000,
        rat_value(z3.IntVal(1), z3.IntVal(1)),
    )

    p = poly_value(z3.IntVal(1000), coefficients)

    assert z3.simplify(poly_degree(p)).as_long() == 1000

    result = poly_coeff(p, z3.IntVal(1000))

    assert z3.simplify(rat_num(result)).as_long() == 1


@pytest.mark.parametrize(
    "index, value, expected_degree",
    [
        (1, 5, 2),
        (3, 5, 3),
        (2, 0, 1),
        (5, 0, 2),
        (1000, 1, 1000),
    ],
)
def test_set_coeff(index, value, expected_degree):
    p = make_polynomial()

    result = poly_set_coeff(
        p,
        z3.IntVal(index),
        z3.IntVal(value),
    )

    assert z3.simplify(
        poly_degree(result)
    ).as_long() == expected_degree

    assert z3.simplify(
        rat_num(poly_coeff(result, z3.IntVal(index)))
    ).as_long() == value


def test_set_coeff_to_zero_poly():
    p = poly_set_coeff(
        zero_poly(),
        z3.IntVal(5),
        z3.IntVal(3),
    )

    result = poly_set_coeff(
        p,
        z3.IntVal(5),
        z3.IntVal(0),
    )

    assert z3.simplify(poly_degree(result)).as_long() == 0


def test_set_coeff_preserves_other_coefficients():
    p = make_polynomial()

    result = poly_set_coeff(
        p,
        z3.IntVal(1),
        z3.IntVal(10),
    )

    for index, expected in enumerate([1, 10, 3]):
        coefficient = poly_coeff(
            result,
            z3.IntVal(index),
        )

        assert z3.simplify(
            rat_num(coefficient)
        ).as_long() == expected


def test_constant_poly():
    p = constant_poly(z3.IntVal(7))

    assert z3.simplify(poly_degree(p)).as_long() == 0

    assert z3.simplify(
        rat_num(poly_coeff(p, z3.IntVal(0)))
    ).as_long() == 7


def test_set_rational_coefficient():
    p = poly_set_coeff(
        zero_poly(),
        z3.IntVal(2),
        rat_value(z3.IntVal(1), z3.IntVal(3)),
    )

    coefficient = poly_coeff(p, z3.IntVal(2))

    assert z3.simplify(rat_num(coefficient)).as_long() == 1
    assert z3.simplify(rat_denom(coefficient)).as_long() == 3


def test_translate_deg():
    expr = Expr(
        kind=ExprKind.CALL,
        value="deg",
        args=[Expr.variable("p_0")],
    )

    result = Z3Translator(
        {"p_0": "poly"}
    ).translate(expr)

    assert z3.is_int(result)


def test_translate_coeff():
    expr = Expr(
        kind=ExprKind.CALL,
        value="coeff",
        args=[
            Expr.variable("p_0"),
            Expr.number("2"),
        ],
    )

    result = Z3Translator(
        {"p_0": "poly"}
    ).translate(expr)

    assert result.sort().eq(RatSort)


@pytest.mark.parametrize("name", ["set_coeff", "set_coef"])
def test_translate_set_coeff(name):
    expr = Expr(
        kind=ExprKind.CALL,
        value=name,
        args=[
            Expr.variable("p_0"),
            Expr.number("2"),
            Expr.number("5"),
        ],
    )

    result = Z3Translator(
        {"p_0": "poly"}
    ).translate(expr)

    assert result.sort().eq(PolySort)


def test_invalid_poly_argument():
    expr = Expr(
        kind=ExprKind.CALL,
        value="deg",
        args=[Expr.number("5")],
    )

    with pytest.raises(TranslationError):
        Z3Translator({}).translate(expr)


def test_integer_to_poly():
    p = to_poly(z3.IntVal(5))

    assert z3.simplify(poly_degree(p)).as_long() == 0

    assert z3.simplify(
        rat_num(poly_coeff(p, z3.IntVal(0)))
    ).as_long() == 5


def test_equal_polynomials():
    first = make_polynomial()
    second = make_polynomial()

    result = Z3Solver().check(
        poly_equal(first, second)
    )

    assert isinstance(result, Proved)


def test_different_polynomials():
    first = make_polynomial()

    second = poly_set_coeff(
        first,
        z3.IntVal(1),
        z3.IntVal(10),
    )

    result = Z3Solver().check(
        poly_equal(first, second)
    )

    assert isinstance(result, Failed)


def test_equal_rational_coefficients():
    first = constant_poly(
        rat_value(z3.IntVal(1), z3.IntVal(2))
    )

    second = constant_poly(
        rat_value(z3.IntVal(2), z3.IntVal(4))
    )

    result = Z3Solver().check(
        poly_equal(first, second)
    )

    assert isinstance(result, Proved)


def test_valid_polynomial():
    result = Z3Solver().check(
        poly_valid(make_polynomial())
    )

    assert isinstance(result, Proved)


def test_valid_zero_polynomial():
    result = Z3Solver().check(
        poly_valid(zero_poly())
    )

    assert isinstance(result, Proved)


def test_invalid_polynomial_degree():
    p = poly_value(
        z3.IntVal(-1),
        z3.K(z3.IntSort(), zero_rat()),
    )

    result = Z3Solver().check(poly_valid(p))

    assert isinstance(result, Failed)


def test_invalid_leading_coefficient():
    p = poly_value(
        z3.IntVal(5),
        z3.K(z3.IntSort(), zero_rat()),
    )

    result = Z3Solver().check(poly_valid(p))

    assert isinstance(result, Failed)


def test_translate_poly_equality():
    p = Expr.variable("p_0")

    expr = Expr.binary("=", p, p)

    formula = Z3Translator(
        {"p_0": "poly"}
    ).translate(expr)

    assert isinstance(
        Z3Solver().check(formula),
        Proved,
    )


def test_translate_poly_equal_zero():
    expr = Expr.binary(
        "=",
        Expr.variable("p_0"),
        Expr.number("0"),
    )

    formula = Z3Translator(
        {"p_0": "poly"}
    ).translate(expr)

    assert z3.is_bool(formula)