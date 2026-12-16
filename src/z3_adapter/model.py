import z3

from parser.ast import ParameterType
from .types import (
    is_rat,
    is_poly,
    rat_num,
    rat_denom,
    poly_degree,
    poly_coeff,
)


def format_value(model, expression):
    """Преобразовать значение Z3 в читаемый формат."""

    value = model.eval(
        expression,
        model_completion=True,
    )

    if z3.is_true(value):
        return True

    if z3.is_false(value):
        return False

    if z3.is_int_value(value):
        return value.as_long()

    if is_rat(value):
        numerator = model.eval(
            rat_num(value),
            model_completion=True,
        ).as_long()

        denominator = model.eval(
            rat_denom(value),
            model_completion=True,
        ).as_long()

        return f"{numerator}/{denominator}"

    if is_poly(value):
        degree = model.eval(
            poly_degree(value),
            model_completion=True,
        ).as_long()

        return {
            "degree": degree,
            "coefficients": [
                format_value(
                    model,
                    poly_coeff(value, z3.IntVal(k)),
                )
                for k in range(degree + 1)
            ],
        }

    return str(value)


def extract_model(model, variables):
    """Извлечь значения указанных переменных."""

    return {
        name: format_value(model, expression)
        for name, expression in variables.items()
    }


def collect_free_variables(formula):
    """Собрать свободные переменные формулы."""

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
            and expr.decl().kind()
            == z3.Z3_OP_UNINTERPRETED
        ):
            variables[str(expr)] = expr

        for child in expr.children():
            visit(child)

    visit(formula)

    return variables


def default_value(variable_type: ParameterType):
    """Допустимое значение переменной заданного типа."""

    match variable_type:
        case ParameterType.NAT | ParameterType.INT:
            return 0

        case ParameterType.BOOL:
            return False

        case ParameterType.RAT:
            return "0/1"

        case ParameterType.POLY:
            return {
                "degree": 0,
                "coefficients": ["0/1"],
            }

        case _:
            raise ValueError(
                f"Unsupported variable type: {variable_type}"
            )