"""Проверка исходного кода и подготовка данных для UI."""

from .propositional import check_propositional
from collections.abc import Iterator
from typing import Any

from parser import (
    Expr, ExprKind, ParameterType,
    Program, Stmt, StmtKind, parse,
)
from validator import Semantics, VCGenerator
from z3_adapter import Failed, Proved, Unknown, Z3Adapter


def _declarations(
    block: list[Stmt],
) -> Iterator[tuple[str, ParameterType]]:
    """Собрать объявления переменных, включая вложенные блоки."""

    for stmt in block:
        if stmt.kind == StmtKind.ASSIGN:
            yield (
                stmt.data["name"],
                ParameterType(stmt.data["type_name"]),
            )

        for key in ("body", "then_body", "else_body"):
            yield from _declarations(stmt.data.get(key, []))


def _variables(
    expr: Expr,
    bound: frozenset[str] = frozenset(),
) -> Iterator[str]:
    """Собрать свободные переменные выражения."""

    if expr.kind == ExprKind.QUANTIFIER:
        binder, body = expr.args
        _, name = binder.value
        yield from _variables(body, bound | {name})
        return

    if expr.kind == ExprKind.VARIABLE and expr.value not in bound:
        yield expr.value

    for child in expr.args:
        yield from _variables(child, bound)


def _solver_arguments(
    program: Program,
    conditions: list[Expr],
) -> tuple[dict[str, str], dict[str, str]]:
    """Подготовить типы SSA-переменных и имена исходных входов."""

    types = {p.name: p.type_name for p in program.inputs}

    for name, kind in _declarations(program.body):
        if name in types and types[name] != kind:
            raise ValueError(f"Разные типы переменной {name!r}")

        types[name] = kind

    inputs = {
        p.name: f"{p.name}_0"
        for p in program.inputs
    }

    names = set(inputs.values())

    for vc in conditions:
        names.update(_variables(vc))

    versions = {}

    for name in names:
        base, sep, version = name.rpartition("_")

        if not sep or not version.isdigit() or base not in types:
            raise ValueError(
                f"Неизвестный тип SSA-переменной {name!r}"
            )

        versions[name] = types[base].value

    return versions, inputs


def _format_expr(expr: Expr) -> str:
    """Представить условие корректности в читаемом виде."""

    match expr.kind:
        case ExprKind.BOOL:
            return "true" if expr.value else "false"

        case ExprKind.VARIABLE | ExprKind.NUMBER:
            return str(expr.value)

        case ExprKind.CALL:
            args = ", ".join(
                _format_expr(arg) for arg in expr.args
            )
            return f"{expr.value}({args})"

        case ExprKind.UNARY:
            return f"({expr.value}{_format_expr(expr.args[0])})"

        case ExprKind.BINARY:
            left, right = expr.args
            return (
                f"({_format_expr(left)} "
                f"{expr.value} {_format_expr(right)})"
            )

        case ExprKind.QUANTIFIER:
            binder, body = expr.args
            typ, name = binder.value

            return (
                f"{expr.value} {typ} {name} : "
                f"({_format_expr(body)})"
            )

        case _:
            return str(expr.value)


def verify_source(
    source: str,
    function_name: str = "Программа",
) -> dict[str, Any]:
    """Построить JSON-совместимый отчёт по всем VC программы."""

    program = parse(source)

    generator = VCGenerator()
    Semantics(generator).process_program(program)
    conditions = generator.get_conditions()

    variable_types, input_variables = _solver_arguments(
        program, conditions
    )

    solver = Z3Adapter()
    results = []

    for index, vc in enumerate(conditions, start=1):
        result = solver.check(
            vc, variable_types, input_variables
        )

        record = {
            "name": f"VC{index}",
            "formula": _format_expr(vc),
            "line": vc.span.line if vc.span is not None else None,
        }

        if isinstance(result, Proved):
            record["status"] = "proved"

        elif isinstance(result, Failed):
            record["status"] = "failed"
            record["counterexample"] = result.model

        elif isinstance(result, Unknown):
            record["status"] = "unknown"
            record["reason"] = result.reason

        else:
            raise TypeError(
                f"Неизвестный результат Z3: {type(result).__name__}"
            )

        dpll_result = check_propositional(vc, variable_types)

        if dpll_result is not None:
            record["dpll"] = dpll_result

        results.append(record)

    return {
        "function_name": function_name,
        "source": source,
        "vcs": results,
        "message": (
            "" if results
            else "Условия корректности не сгенерированы."
        ),
    }