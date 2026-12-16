from unittest.mock import patch

import z3

from z3_adapter import Failed, Proved, Unknown, Z3Solver


def test_proved():
    x = z3.Int("x")

    result = Z3Solver().check(x + 1 > x)

    assert isinstance(result, Proved)


def test_failed():
    x = z3.Int("x")

    result = Z3Solver().check(x > 0)

    assert isinstance(result, Failed)
    assert int(result.model["x"]) <= 0


def test_implication_proved():
    x = z3.Int("x")
    vc = z3.Implies(x >= 0, x + 1 > 0)

    result = Z3Solver().check(vc)

    assert isinstance(result, Proved)


def test_implication_failed():
    x = z3.Int("x")
    vc = z3.Implies(x >= 0, x > 0)

    result = Z3Solver().check(vc)

    assert isinstance(result, Failed)
    assert int(result.model["x"]) == 0


def test_true():
    result = Z3Solver().check(z3.BoolVal(True))

    assert isinstance(result, Proved)


def test_false():
    result = Z3Solver().check(z3.BoolVal(False))

    assert isinstance(result, Failed)


def test_unknown():
    with patch("z3_adapter.solver.z3.Solver") as mock_solver:
        solver = mock_solver.return_value
        solver.check.return_value = z3.unknown
        solver.reason_unknown.return_value = "timeout"

        result = Z3Solver(timeout_ms=100).check(
            z3.BoolVal(True)
        )

        assert isinstance(result, Unknown)
        assert result.reason == "timeout"
        solver.set.assert_called_once_with(timeout=100)


def test_independent_checks():
    solver = Z3Solver()
    x = z3.Int("x")

    assert isinstance(solver.check(x + 1 > x), Proved)
    assert isinstance(solver.check(x > 0), Failed)