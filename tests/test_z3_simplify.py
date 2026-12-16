import z3

from z3_adapter import Failed, Proved, Z3Solver
from z3_adapter.builtins import abs_value, div_value, gcd_value
from z3_adapter.types import rat_value, rat_num, rat_denom


def simplify_fraction(r):
    n = rat_num(r)
    d = rat_denom(r)

    g = gcd_value(abs_value(n), d)

    new_n = div_value(n, g)
    new_d = div_value(d, g)

    return rat_value(new_n, new_d)


def test_simplify_preserves_value():
    n, d = z3.Ints("n d")

    r = rat_value(n, d)
    result = simplify_fraction(r)

    vc = z3.Implies(
        d > 0,
        rat_num(result) * d == n * rat_denom(result),
    )

    assert isinstance(Z3Solver().check(vc), Proved)


def test_simplify_coprime():
    n, d = z3.Ints("n d")

    r = rat_value(n, d)
    result = simplify_fraction(r)

    vc = z3.Implies(
        d > 0,
        gcd_value(
            abs_value(rat_num(result)),
            rat_denom(result),
        ) == 1,
    )

    assert isinstance(Z3Solver().check(vc), Proved)


def test_simplify_positive_denominator():
    n, d = z3.Ints("n d")

    r = rat_value(n, d)
    result = simplify_fraction(r)

    vc = z3.Implies(
        d > 0,
        rat_denom(result) > 0,
    )

    assert isinstance(Z3Solver().check(vc), Proved)


def test_incorrect_simplify():
    n, d = z3.Ints("n d")

    g = gcd_value(abs_value(n), d)

    result = rat_value(div_value(n, g), d)

    vc = z3.Implies(
        d > 0,
        rat_num(result) * d == n * rat_denom(result),
    )

    assert isinstance(Z3Solver().check(vc), Failed)


def test_incorrect_simplify_concrete():
    n = z3.IntVal(2)
    d = z3.IntVal(4)

    g = gcd_value(abs_value(n), d)

    result = rat_value(div_value(n, g), d)

    vc = rat_num(result) * d == n * rat_denom(result)

    assert isinstance(Z3Solver().check(vc), Failed)


def test_gcd_lemmas_consistency():
    n, d = z3.Ints("n d")

    g = gcd_value(abs_value(n), d)

    vc = z3.Not(
        z3.And(n == -6, d == 8, g == 2)
    )

    assert isinstance(Z3Solver().check(vc), Failed)


def test_gcd_wrong_value():
    a, b = z3.Ints("a b")

    vc = z3.Implies(
        z3.And(a == 12, b == 8),
        gcd_value(a, b) == 5,
    )

    assert isinstance(Z3Solver().check(vc), Failed)