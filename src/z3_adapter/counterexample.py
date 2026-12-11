import z3

from .types import is_poly, bounded_polynomial
from .model import (
    collect_free_variables,
    extract_model,
)


def collect_polynomial_variables(
    formula: z3.ExprRef,
) -> list[z3.ExprRef]:
    """Найти свободные переменные типа poly."""

    variables = {}
    visited = set()

    def visit(expr):
        expr_id = expr.get_id()

        if expr_id in visited:
            return

        visited.add(expr_id)

        if z3.is_quantifier(expr):
            visit(expr.body())
            return

        if not z3.is_app(expr):
            return

        if (
            z3.is_const(expr)
            and expr.decl().kind() == z3.Z3_OP_UNINTERPRETED
            and is_poly(expr)
        ):
            variables[expr_id] = expr

        for child in expr.children():
            visit(child)

    visit(formula)

    return list(variables.values())


def find_bounded_counterexample(
    formula: z3.BoolRef,
    lemmas=(),
    max_degree: int = 2,
    timeout_ms: int = 5000,
) -> dict[str, object] | None:
    """Поиск контрпримера среди многочленов малой степени."""

    variables = collect_polynomial_variables(formula)

    if not variables:
        return None

    substitutions = []
    constraints = []

    for variable in variables:
        polynomial, conditions = bounded_polynomial(
            str(variable),
            max_degree,
        )

        substitutions.append((variable, polynomial))
        constraints.extend(conditions)

    bounded_formula = z3.substitute(
        formula,
        *substitutions,
    )

    solver = z3.Solver()
    solver.set(timeout=timeout_ms)

    solver.add(*constraints)

    for lemma in lemmas:
        solver.add(
            z3.substitute(lemma, *substitutions)
        )

    solver.add(z3.Not(z3.simplify(bounded_formula)))

    if solver.check() != z3.sat:
        return None

    model = solver.model()

    variables = collect_free_variables(formula)

    substituted_variables = {
        name: z3.substitute(
            expression,
            *substitutions,
        )
        for name, expression in variables.items()
    }

    return extract_model(
        model,
        substituted_variables,
    )