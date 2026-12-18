import z3

from .result import Failed, Proved, Unknown, VerificationResult
from .builtins import collect_gcd_lemmas
from .counterexample import find_bounded_counterexample
from .model import (
    collect_free_variables,
    extract_model,
)

def _contains_var(expr: z3.ExprRef, var: z3.ExprRef) -> bool:
    """Проверить, содержит ли выражение данную переменную (без обхода
    через z3.z3util.get_vars, который падает на datatype)."""
    visited: set[int] = set()

    def visit(e: z3.ExprRef) -> bool:
        if e.get_id() in visited:
            return False
        visited.add(e.get_id())

        if e.eq(var):
            return True

        if z3.is_quantifier(e):
            return False

        if z3.is_app(e):
            for child in e.children():
                if visit(child):
                    return True

        return False

    return visit(expr)

class Z3Solver:
    """Проверка условий корректности с помощью Z3."""

    def __init__(self, timeout_ms: int = 5000) -> None:
        self._timeout_ms = timeout_ms

    def check(self, vc: z3.BoolRef) -> VerificationResult:
        solver = z3.Solver()
        solver.set(timeout=self._timeout_ms)
        simplified_vc = z3.simplify(vc)

        lemmas = (
                collect_gcd_lemmas(vc)
                + collect_gcd_lemmas(simplified_vc)
        )
        unique_lemmas = {}
        for lemma in lemmas:
            simplified = z3.simplify(lemma)
            unique_lemmas[simplified.sexpr()] = simplified

        solver.add(*unique_lemmas.values())
        solver.add(z3.Not(simplified_vc))
        result = solver.check()

        if result == z3.unsat:
            return Proved()
        if result == z3.sat:
            variables = collect_free_variables(vc)
            return Failed(model=extract_model(solver.model(), variables))

        reason = solver.reason_unknown()
        counterexample = find_bounded_counterexample(
            vc, lemmas=unique_lemmas.values(), timeout_ms=self._timeout_ms,
        )
        if counterexample is not None:
            return Failed(counterexample)
        return Unknown(reason)