import z3
import pytest

from parser.ast import ParameterType
from z3_adapter import Z3Solver, Failed
from z3_adapter.model import extract_model, collect_free_variables, default_value
from z3_adapter.types import (
    RatSort,
    PolySort,
    rat_value,
    zero_poly,
    poly_set_coeff,
)


def test_extract_integer():
    x = z3.Int("x")

    solver = z3.Solver()
    solver.add(x == -5)

    assert solver.check() == z3.sat

    assert extract_model(
        solver.model(), {"x": x}
    ) == {"x": -5}


def test_extract_boolean():
    b = z3.Bool("b")

    solver = z3.Solver()
    solver.add(b)

    assert solver.check() == z3.sat

    assert extract_model(
        solver.model(), {"b": b}
    ) == {"b": True}


def test_extract_rational():
    r = z3.Const("r", RatSort)

    solver = z3.Solver()
    solver.add(
        r == rat_value(
            z3.IntVal(2),
            z3.IntVal(4),
        )
    )

    assert solver.check() == z3.sat

    assert extract_model(
        solver.model(), {"r": r}
    ) == {"r": "2/4"}


def test_extract_polynomial():
    p = z3.Const("p", PolySort)

    polynomial = poly_set_coeff(
        zero_poly(),
        z3.IntVal(2),
        z3.IntVal(3),
    )

    solver = z3.Solver()
    solver.add(p == polynomial)

    assert solver.check() == z3.sat

    assert extract_model(
        solver.model(), {"p": p}
    ) == {
        "p": {
            "degree": 2,
            "coefficients": [
                "0/1", "0/1", "3/1"
            ],
        }
    }


def test_extract_only_requested_variables():
    x = z3.Int("x")
    auxiliary = z3.Int("auxiliary")

    solver = z3.Solver()
    solver.add(x == 5, auxiliary == 10)

    assert solver.check() == z3.sat

    assert extract_model(
        solver.model(), {"x": x}
    ) == {"x": 5}


def test_extract_unassigned_variable():
    x = z3.Int("x")

    solver = z3.Solver()

    assert solver.check() == z3.sat

    result = extract_model(
        solver.model(), {"x": x}
    )

    assert "x" in result
    assert isinstance(result["x"], int)


def test_collect_free_variables():
    x, y = z3.Ints("x y")

    variables = collect_free_variables(x > y)

    assert set(variables) == {"x", "y"}


def test_collect_quantified_variables():
    x, k = z3.Ints("x k")

    formula = z3.ForAll(
        [k],
        x + k >= k,
    )

    variables = collect_free_variables(formula)

    assert set(variables) == {"x"}


def test_solver_formatted_counterexample():
    x = z3.Int("x")

    vc = z3.Implies(
        x == 5,
        x == 10,
    )

    result = Z3Solver().check(vc)

    assert isinstance(result, Failed)
    assert result.model == {"x": 5}


def test_solver_rational_counterexample():
    r = z3.Const("r", RatSort)

    vc = z3.Not(
        r == rat_value(
            z3.IntVal(2),
            z3.IntVal(4),
        )
    )

    result = Z3Solver().check(vc)

    assert isinstance(result, Failed)
    assert result.model == {"r": "2/4"}


@pytest.mark.parametrize(
    "variable_type, expected",
    [
        (ParameterType.NAT, 0),
        (ParameterType.INT, 0),
        (ParameterType.BOOL, False),
        (ParameterType.RAT, "0/1"),
        (
            ParameterType.POLY,
            {
                "degree": 0,
                "coefficients": ["0/1"],
            },
        ),
    ],
)
def test_default_value(variable_type, expected):
    assert default_value(variable_type) == expected