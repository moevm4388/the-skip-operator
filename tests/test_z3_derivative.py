import z3

from z3_adapter import Z3Solver, Proved, Failed

from z3_adapter.types import (
    PolySort,
    poly_valid,
    poly_degree,
    poly_coeff,
    poly_set_coeff,
    zero_poly,
    rat_num,
    rat_mul,
    to_rat,
    rat_cross_products,
    bounded_polynomial
)


def rat_equal(left, right):
    a, b = rat_cross_products(
        to_rat(left),
        to_rat(right),
    )

    return a == b


def derivative_coefficient(p, i):
    return rat_mul(
        to_rat(i + 1),
        poly_coeff(p, i + 1),
    )


def test_derivative_initialization():
    p = z3.Const("p", PolySort)
    i = z3.IntVal(0)
    d = poly_degree(p)
    result = zero_poly()

    vc = z3.Implies(
        poly_valid(p),
        z3.And(
            i <= d,
            poly_degree(result) <= i,
        ),
    )

    assert isinstance(Z3Solver().check(vc), Proved)


def test_derivative_initial_coefficients():
    k = z3.Int("k")
    result = zero_poly()

    vc = z3.ForAll(
        [k],
        z3.Implies(
            k >= 0,
            rat_num(poly_coeff(result, k)) == 0,
        ),
    )

    assert isinstance(Z3Solver().check(vc), Proved)


def test_derivative_new_coefficient():
    p = z3.Const("p", PolySort)
    i = z3.Int("i")

    coefficient = derivative_coefficient(p, i)

    result = poly_set_coeff(
        zero_poly(),
        i,
        coefficient,
    )

    vc = z3.Implies(
        z3.And(
            poly_valid(p),
            i >= 0,
            i < poly_degree(p),
        ),
        rat_equal(
            poly_coeff(result, i),
            coefficient,
        ),
    )

    assert isinstance(Z3Solver().check(vc), Proved)


def test_derivative_variant_positive():
    i, d = z3.Ints("i d")

    vc = z3.Implies(
        z3.And(i >= 0, i < d),
        d - i > 0,
    )

    assert isinstance(Z3Solver().check(vc), Proved)


def test_derivative_variant_decreases():
    i, d = z3.Ints("i d")

    vc = z3.Implies(
        z3.And(i >= 0, i < d),
        z3.And(
            d - (i + 1) < d - i,
            d - (i + 1) >= 0,
        ),
    )

    assert isinstance(Z3Solver().check(vc), Proved)


def test_incorrect_derivative_coefficient():
    p = poly_set_coeff(
        zero_poly(),
        z3.IntVal(2),
        z3.IntVal(3),
    )

    i = z3.IntVal(1)

    correct = derivative_coefficient(p, i)

    incorrect = rat_mul(
        to_rat(i),
        poly_coeff(p, i + 1),
    )

    vc = rat_equal(correct, incorrect)

    assert isinstance(Z3Solver().check(vc), Failed)


def derivative_invariant(p, result, i, d):
    k = z3.FreshInt("k")

    return z3.And(
        i >= 0,
        i <= d,
        poly_degree(result) <= i,

        z3.ForAll(
            [k],
            z3.Implies(
                z3.And(k >= 0, k < i),
                rat_equal(
                    poly_coeff(result, k),
                    derivative_coefficient(p, k),
                ),
            ),
        ),

        z3.ForAll(
            [k],
            z3.Implies(
                z3.And(k >= 0, k >= i),
                rat_num(poly_coeff(result, k)) == 0,
            ),
        ),
    )


def test_derivative_full_invariant_initialization():
    p = z3.Const("p", PolySort)

    vc = z3.Implies(
        poly_valid(p),
        derivative_invariant(
            p,
            zero_poly(),
            z3.IntVal(0),
            poly_degree(p),
        ),
    )

    assert isinstance(Z3Solver().check(vc), Proved)


def test_derivative_invariant_preservation():
    p = z3.Const("p", PolySort)
    result = z3.Const("result", PolySort)

    i = z3.Int("i")
    d = poly_degree(p)

    new_result = poly_set_coeff(
        result,
        i,
        derivative_coefficient(p, i),
    )

    vc = z3.Implies(
        z3.And(
            poly_valid(p),
            poly_valid(result),
            derivative_invariant(p, result, i, d),
            i < d,
        ),
        derivative_invariant(
            p,
            new_result,
            i + 1,
            d,
        ),
    )

    assert isinstance(Z3Solver().check(vc), Proved)


def derivative_postcondition(p, result):
    k = z3.FreshInt("k")
    d = poly_degree(p)

    return z3.And(
        z3.Or(
            d == 0,
            poly_degree(result) + 1 == d,
        ),

        z3.ForAll(
            [k],
            z3.Implies(
                k >= 0,
                rat_equal(
                    poly_coeff(result, k),
                    derivative_coefficient(p, k),
                ),
            ),
        ),
    )


def test_derivative_postcondition():
    p = z3.Const("p", PolySort)
    result = z3.Const("result", PolySort)

    i = z3.Int("i")
    d = poly_degree(p)

    vc = z3.Implies(
        z3.And(
            poly_valid(p),
            poly_valid(result),
            derivative_invariant(p, result, i, d),
            i >= d,
        ),
        derivative_postcondition(p, result),
    )

    assert isinstance(Z3Solver().check(vc), Proved)


def test_incorrect_derivative_invariant():
    p = z3.Const("p", PolySort)
    result = z3.Const("result", PolySort)

    i = z3.Int("i")
    d = poly_degree(p)

    incorrect_coefficient = rat_mul(
        to_rat(i),
        poly_coeff(p, i + 1),
    )

    new_result = poly_set_coeff(
        result,
        i,
        incorrect_coefficient,
    )

    vc = z3.Implies(
        z3.And(
            poly_valid(p),
            poly_valid(result),
            derivative_invariant(p, result, i, d),
            i < d,
        ),
        derivative_invariant(
            p,
            new_result,
            i + 1,
            d,
        ),
    )

    assert isinstance(Z3Solver().check(vc), Failed)


def test_bounded_derivative_counterexample():
    p, p_constraints = bounded_polynomial("p", 2)

    result, result_constraints = bounded_polynomial(
        "result", 2
    )

    i = z3.Int("i")
    d = poly_degree(p)

    incorrect_coefficient = rat_mul(
        to_rat(i),
        poly_coeff(p, i + 1),
    )

    new_result = poly_set_coeff(
        result,
        i,
        incorrect_coefficient,
    )

    vc = z3.Implies(
        z3.And(
            poly_valid(p),
            poly_valid(result),
            derivative_invariant(p, result, i, d),
            i < d,
        ),
        derivative_invariant(
            p,
            new_result,
            i + 1,
            d,
        ),
    )

    solver = z3.Solver()
    solver.set(timeout=5000)

    solver.add(*p_constraints)
    solver.add(*result_constraints)

    solver.add(z3.Not(z3.simplify(vc)))

    status = solver.check()

    print("Status:", status)

    if status == z3.sat:
        print("Model:", solver.model())
        print("Polynomial:", solver.model().eval(p))
        print("Result:", solver.model().eval(result))
        print("i:", solver.model().eval(i))

    if status == z3.unknown:
        print("Reason:", solver.reason_unknown())

    assert status == z3.sat