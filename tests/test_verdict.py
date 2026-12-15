"""Сквозная проверка программ с аннотациями"""
import json
from fractions import Fraction
from itertools import product
from math import gcd
from pathlib import Path
from random import Random

import pytest
from parser import Expr, parse
from validator import Semantics, VCGenerator
pytest.importorskip("z3_adapter", reason="Verdict tests require the Z3 adapter", exc_type=ModuleNotFoundError)
from z3_adapter import Failed, Proved, Unknown, Z3Adapter

ROOT = Path(__file__).resolve().parents[1]
CASES = json.loads((ROOT / "tests/verdict_cases.json").read_text(encoding="utf-8"))


def declarations(block):
    for stmt in block:
        if stmt.kind == "assign":
            yield stmt.data["name"], stmt.data["type_name"]
        for key in ("body", "then_body", "else_body"):
            yield from declarations(stmt.data.get(key, []))


def variables(expr):
    if expr.kind == "variable":
        yield expr.value
    for child in expr.args:
        yield from variables(child)


def verify(source):
    program = parse(source)
    generator = VCGenerator()
    Semantics(generator).process_program(program)
    vcs = generator.get_conditions()
    assert vcs, "No VCs generated"
    # При выходе из состояния теряются локальные переменные цикла. В фиксаторах используется по одному типу на каждое базовое имя.
    types = {p.name: p.type_name for p in program.inputs}
    for name, kind in declarations(program.body):
        assert types.setdefault(name, kind) == kind
    inputs = {p.name: p.name + "_0" for p in program.inputs}
    names = set(inputs.values())
    for vc in vcs:
        names.update(v for v in variables(vc) if v.rpartition("_")[2].isdigit())
    versions = {v: types[v.rsplit("_", 1)[0]] for v in names}
    return Z3Adapter().verify(vcs, versions, inputs)


def refutes(path, model):
    """Повторить выполнение алгоритма задачи только для входных данных, игнорируя результаты работы решателя"""
    if path.startswith("examples/gcd/"):
        a, b = model["a"], model["b"]
        assert type(a) is type(b) is int and min(a, b) >= 0
        if path.endswith("/correct.avp"):
            assert a or b
        x, y = a, b
        while y:
            x, y = y, x % y
        return not (x == gcd(a, b) and x > 0)
    if path.startswith("examples/simplify/"):
        n, d = map(int, model["r"].split("/"))
        assert d > 0
        g = gcd(abs(n), d)
        num = n // g
        den = d // g if path.endswith("/correct.avp") else d
        return not (num * d == n * den and gcd(abs(num), den) == 1 and den > 0)
    if path == "examples/derivative/incorrect.avp":
        p = model["p"]
        coeff = list(map(Fraction, p["coefficients"]))
        assert len(coeff) == p["degree"] + 1 and (len(coeff) == 1 or coeff[-1])
        return any(i*c != (i+1)*c for i, c in enumerate(coeff[1:]))
    if path == "tests/cases/boolean_incorrect.avp":
        a, b = model["flag1"], model["flag2"]
        assert type(a) is type(b) is bool
        return True != (a and b)
    raise AssertionError(f"Unexpected failure for {path}: {model}")


@pytest.mark.parametrize("case", CASES, ids=lambda c: c["path"])
def test_verdict(case):
    path = case["path"]
    result = verify((ROOT / path).read_text(encoding="utf-8"))
    print(path, result)
    if isinstance(result, Failed):
        assert refutes(path, result.model), f"Invalid counterexample: {result}"
    if isinstance(result, Unknown):
        assert result.reason.strip()
        pytest.fail(result.reason)
    assert isinstance(result, {"Proved": Proved, "Failed": Failed}[case["expected_verdict"]])


def test_unknown_preserves_reason():
    adapter = Z3Adapter()
    bad = Expr.variable("undeclared")
    single = adapter.check(bad, {})
    assert isinstance(single, Unknown) and single.reason.strip()
    assert adapter.verify([bad, Expr.bool(True)], {}) == single
    assert isinstance(adapter.verify([bad, Expr.bool(False)], {}), Failed)


@pytest.mark.parametrize("seed", range(100))
def test_boolean_program(seed):
    """Сгенерировать вложенные ветви и сравнить их с исчерпывающими таблицами истинности"""
    rng = Random(seed)

    def tree(depth):
        if not depth:
            value = rng.choice([True, False])
            return ["bool result = " + str(value).lower()], lambda a, b: value
        condition, predicate = rng.choice([
            ("a && b", lambda a, b: a and b),
            ("a || b", lambda a, b: a or b),
            ("!a", lambda a, b: not a),
            ("!b", lambda a, b: not b),
        ])
        yes, left = tree(depth - 1)
        no, right = tree(depth - 1)
        lines = [f"if {condition}:", *["    " + s for s in yes],
                 "else:", *["    " + s for s in no]]
        return lines, lambda a, b: (left if predicate(a, b) else right)(a, b)

    lines, evaluate = tree(rng.randint(1, 3))
    source = "\n".join(["input bool a, bool b : true", "bool result = false",
                        *lines, "output bool result : result = (a && b)"])
    failures = {(a, b) for a, b in product([False, True], repeat=2)
                if evaluate(a, b) != (a and b)}
    result = verify(source)
    assert isinstance(result, Failed if failures else Proved), (source, result)
    if failures:
        pair = result.model["a"], result.model["b"]
        assert all(type(v) is bool for v in pair) and pair in failures, (source, result)


@pytest.mark.parametrize("path, witness, valid", [
    ("examples/gcd/incorrect.avp", {"a": 0, "b": 0}, {"a": 0, "b": 2}),
    ("examples/simplify/incorrect.avp", {"r": "2/4"}, {"r": "2/1"}),
    ("examples/derivative/incorrect.avp",
     {"p": {"degree": 2, "coefficients": ["1/1", "2/1", "3/1"]}},
     {"p": {"degree": 0, "coefficients": ["1/1"]}}),
    ("tests/cases/boolean_incorrect.avp",
     {"flag1": False, "flag2": True}, {"flag1": True, "flag2": True}),
])
def test_counterexample_oracle(path, witness, valid):
    assert refutes(path, witness)
    assert not refutes(path, valid)


@pytest.mark.parametrize("name", ["set_coeff", "set_coef"])
def test_coefficient_spelling(name):
    program = parse(f"""input poly p : true
poly q = {name}(p, 0, 1)
output poly q : coeff(q, 0) = 1""")
    call = program.body[0].data["value"]
    coefficient = Expr(kind="call", value="coeff", args=[call, Expr.number("0")])
    vc = Expr.binary("=", coefficient, Expr.number("1"))
    assert isinstance(Z3Adapter().check(vc, {"p": "poly"}), Proved)


@pytest.mark.parametrize("case, initial, expected", [
    ("integer", 1, Proved),
    ("half", 1, Failed),
    ("reciprocal", 2, Failed),
])
def test_loop_variant(case, initial, expected):
    """Убывающая неотрицательная дробь не обязательно должна стремиться к нулю"""
    source = (ROOT / f"tests/cases/variant_{case}.avp").read_text(encoding="utf-8")
    result = verify(source)
    assert isinstance(result, expected), result
    if isinstance(result, Failed):
        n = result.model["n"]
        assert n == initial
        value = Fraction(n, 2) if case == "half" else Fraction(1, n)
        assert value > 0 and value.denominator != 1
