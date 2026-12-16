from parser.ast import Expr
from z3_adapter import Failed, Proved, Unknown, Z3Adapter, Z3Solver
from unittest.mock import Mock


def test_check_proved():
    x = Expr.variable("x_0")

    vc = Expr.binary(
        ">",
        Expr.binary("+", x, Expr.number("1")),
        x,
    )

    result = Z3Adapter().check(vc, {"x_0": "int"})

    assert isinstance(result, Proved)


def test_check_failed():
    vc = Expr.binary(
        ">",
        Expr.variable("x_0"),
        Expr.number("0"),
    )

    result = Z3Adapter().check(vc, {"x_0": "int"})

    assert isinstance(result, Failed)


def test_check_unknown_variable():
    result = Z3Adapter().check(
        Expr.variable("x_0"),
        {},
    )

    assert isinstance(result, Unknown)


def test_check_non_boolean():
    result = Z3Adapter().check(
        Expr.number("42"),
        {},
    )

    assert isinstance(result, Unknown)


def test_verify_all_proved():
    conditions = [
        Expr.bool(True),
        Expr.bool(True),
    ]

    result = Z3Adapter().verify(conditions, {})

    assert isinstance(result, Proved)


def test_verify_failed():
    conditions = [
        Expr.bool(True),
        Expr.bool(False),
    ]

    result = Z3Adapter().verify(conditions, {})

    assert isinstance(result, Failed)


def test_verify_unknown():
    conditions = [
        Expr.bool(True),
        Expr.variable("unknown"),
    ]

    result = Z3Adapter().verify(conditions, {})

    assert isinstance(result, Unknown)


def test_failed_has_priority():
    conditions = [
        Expr.variable("unknown"),
        Expr.bool(False),
    ]

    result = Z3Adapter().verify(conditions, {})

    assert isinstance(result, Failed)


def test_empty_conditions():
    result = Z3Adapter().verify([], {})

    assert isinstance(result, Unknown)


def test_nat_with_explicit_constraint():
    x = Expr.variable("x_0")

    vc = Expr.binary(
        "->",
        Expr.binary(">=", x, Expr.number("0")),
        Expr.binary(">", x, Expr.number("-1")),
    )

    result = Z3Adapter().check(vc, {"x_0": "nat"})

    assert isinstance(result, Proved)


def test_invalid_nat_assignment():
    x = Expr.variable("x_1")

    vc = Expr.binary(
        "->",
        Expr.binary("=", x, Expr.number("-1")),
        Expr.binary(">=", x, Expr.number("0")),
    )

    result = Z3Adapter().check(vc, {"x_1": "nat"})

    assert isinstance(result, Failed)


def test_check_input_variables():
    vc = Expr.binary(
        "->",
        Expr.binary(
            "=",
            Expr.variable("a_0"),
            Expr.number("5"),
        ),
        Expr.binary(
            "=",
            Expr.variable("a_0"),
            Expr.number("10"),
        ),
    )

    result = Z3Adapter().check(
        vc,
        {"a_0": "int"},
        input_variables={"a": "a_0"},
    )

    assert isinstance(result, Failed)
    assert result.model == {"a": 5}


def test_filter_intermediate_variables():
    vc = Expr.binary(
        "->",
        Expr.binary(
            "&&",
            Expr.binary(
                "=",
                Expr.variable("a_0"),
                Expr.number("5"),
            ),
            Expr.binary(
                "=",
                Expr.variable("x_1"),
                Expr.number("10"),
            ),
        ),
        Expr.bool(False),
    )

    result = Z3Adapter().check(
        vc,
        {"a_0": "int", "x_1": "int"},
        input_variables={"a": "a_0"},
    )

    assert isinstance(result, Failed)
    assert result.model == {"a": 5}


def test_verify_input_variables():
    vc = Expr.binary(
        "->",
        Expr.binary(
            "=",
            Expr.variable("a_0"),
            Expr.number("3"),
        ),
        Expr.bool(False),
    )

    result = Z3Adapter().verify(
        [Expr.bool(True), vc],
        {"a_0": "int"},
        input_variables={"a": "a_0"},
    )

    assert isinstance(result, Failed)
    assert result.model == {"a": 3}


def test_check_without_input_variables():
    vc = Expr.binary(
        "->",
        Expr.binary(
            "=",
            Expr.variable("a_0"),
            Expr.number("5"),
        ),
        Expr.bool(False),
    )

    result = Z3Adapter().check(
        vc,
        {"a_0": "int"},
    )

    assert isinstance(result, Failed)
    assert result.model == {"a_0": 5}


def test_complete_input_model():
    vc = Expr.binary(
        "->",
        Expr.binary(
            "=",
            Expr.variable("a_0"),
            Expr.number("5"),
        ),
        Expr.bool(False),
    )

    result = Z3Adapter().check(
        vc,
        {
            "a_0": "int",
            "b_0": "nat",
            "flag_0": "bool",
            "r_0": "rat",
            "p_0": "poly",
        },
        input_variables={
            "a": "a_0",
            "b": "b_0",
            "flag": "flag_0",
            "r": "r_0",
            "p": "p_0",
        },
    )

    assert isinstance(result, Failed)

    assert result.model == {
        "a": 5,
        "b": 0,
        "flag": False,
        "r": "0/1",
        "p": {
            "degree": 0,
            "coefficients": ["0/1"],
        },
    }


def test_missing_input_variable_type():
    result = Z3Adapter().check(
        Expr.bool(False),
        {},
        input_variables={"a": "a_0"},
    )

    assert isinstance(result, Unknown)


def test_empty_input_variables():
    result = Z3Adapter().check(
        Expr.bool(False),
        {},
        input_variables={},
    )

    assert isinstance(result, Failed)
    assert result.model == {}


def test_adapter_dependency_injection():
    solver = Mock(spec=Z3Solver)
    solver.check.return_value = Proved()

    adapter = Z3Adapter(solver=solver)

    result = adapter.check(
        Expr.bool(True),
        {},
    )

    assert isinstance(result, Proved)
    solver.check.assert_called_once()


def test_adapter_default_solver():
    adapter = Z3Adapter()

    assert isinstance(adapter._solver, Z3Solver)


def test_adapter_custom_timeout():
    adapter = Z3Adapter(timeout_ms=10000)

    assert adapter._solver._timeout_ms == 10000