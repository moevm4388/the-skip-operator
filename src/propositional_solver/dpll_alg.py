"""Самостоятельная реализация DPLL."""
from __future__ import annotations

from parser.ast import Expr, UnaryOperator

from .cnf_tseytin_transform import CNFEncoder
from .result import SolveResult, SolverStatus, ValidityResult


class DPLLSolver:
    """
    SAT-решатель DPLL с
    unit propagation (распространение единичных дизъюнктов + ),
    pure literal (чистый литерал - в формуле переменная либо всегда отрицание, либо всегда отрицание),
    эвристика Dynamic Largest Individual Sum
    backtracking (в связке с предыдущими методами, чтобы "отсечь" неудачные решения и вернуться).
    """

    def __init__(self):
        """
        Инициализирует решатель с собственным кодировщиком КНФ.
        """
        self._encoder = CNFEncoder()

    def solve(self, expression: Expr) -> SolveResult:
        """
        Проверяет выполнимость выражения.

        Args:
        expression: Булево выражение на пропозициональном фрагменте.

        Returns:
        Объект :class:SolveResult со статусом SAT/UNSAT,
        моделью (для SAT) и статистикой поиска.

        Raises:
        UnsupportedExpressionError: Если выражение не может быть
        закодировано в КНФ.
        """
        cnf = self._encoder.encode(expression)
        model, decisions, propagations = self._search(cnf.clauses, {}, 0, 0)
        if model is None:
            return SolveResult(SolverStatus.UNSAT, {}, decisions, propagations)
        atom_model = {
            label: model.get(var, False)
            for var, label in cnf.variable_names.items()
        }
        return SolveResult(SolverStatus.SAT, atom_model, decisions, propagations)

    def check_validity(self, expression: Expr) -> ValidityResult:
        """Проверяет общезначимость выражения через UNSAT отрицания.

        Args:
        expression: Булево выражение, общезначимость которого нужно проверить.

        Returns:
        Объект :class:ValidityResult.
        Если выражение общезначимо (valid = True) - counterexample пуст;
        иначе содержит модель, опровергающую выражение.
        """
        negated = Expr.unary(UnaryOperator.NOT, expression)
        result = self.solve(negated)
        valid = result.status is SolverStatus.UNSAT
        return ValidityResult(
            valid=valid,
            counterexample={} if valid else result.model,
            decisions=result.decisions,
            propagations=result.propagations
        )

    def _search(self, clauses, assignment, decisions, propagations):
        """
        Основной рекурсивный цикл DPLL.

        Выполняет unit propagation, pure literal elimination, затем выбирает
        литерал и выполняет ветвление с бэктрекингом.

        Args:
        clauses: Текущий список клауз (список списков литералов).
        assignment: Частичное назначение переменных (id → bool).
        decisions: Накопленное число точек ветвления.
        propagations: Накопленное число присвоений при пропагации.

        Returns:
        Кортеж (model, decisions, propagations).
        model равен None, если найдено противоречие (UNSAT).
        """
        clauses, assignment, conflict, count = (
            self._unit_propagation(
            clauses, assignment
        ))
        propagations += count
        if conflict:
            return None, decisions, propagations

        clauses, assignment, count = self._pure_literal_elimination(
            clauses, assignment
        )
        propagations += count

        if any(not clause for clause in clauses):
            return None, decisions, propagations

        if not clauses:
            return assignment, decisions, propagations

        literal = self._choose_literal(clauses)
        decisions += 1
        for choice in (literal, -literal):
            reduced = self._simplify(clauses, choice)
            if reduced is None:
                continue
            next_assignment = dict(assignment)
            next_assignment[abs(choice)] = choice > 0
            model, decisions, propagations = self._search(
                reduced, next_assignment, decisions, propagations
            )
            if model is not None:
                return model, decisions, propagations
        return None, decisions, propagations

    @staticmethod
    def _simplify(clauses, literal):
        """
        Упрощает КНФ при условии literal=True.

        Удаляет клаузы, содержащие literal, и удаляет -literal из
        остальных клауз.

        Args:
        clauses: Список клауз.
        literal: Литерал, который предполагается истинным.

        Returns:
        Новый список клауз или None, если получена пустая клауза (конфликт).
        """
        result = []
        for clause in clauses:
            if literal in clause:
                continue
            if -literal in clause:
                reduced = [x for x in clause if x != -literal]
                if not reduced:
                    return None
                result.append(reduced)
            else:
                result.append(clause.copy())
        return result

    def _unit_propagation(self, clauses, assignment):
        """
        Применяет единичные клаузы до стабилизации или конфликта.

        Args:
        clauses: Список клауз.
        assignment: Текущее (возможно частичное) назначение.

        Returns:
        Кортеж (clauses, assignment, conflict, added), где
        clauses - cписок клауз,
        conflict — флаг противоречия,
        added — количество новых присвоений.
        """
        clauses = [c.copy() for c in clauses]
        assignment = dict(assignment)
        added = 0
        while True:
            if any(not c for c in clauses):
                return clauses, assignment, True, added
            unit = next((c[0] for c in clauses if len(c) == 1), None)
            if unit is None:
                return clauses, assignment, False, added
            var, value = abs(unit), unit > 0
            previous = assignment.get(var)
            if previous is not None and previous != value:
                return clauses, assignment, True, added
            if previous is None:
                assignment[var] = value
                added += 1
            reduced = self._simplify(clauses, unit)
            if reduced is None:
                return [], assignment, True, added
            clauses = reduced
            if not clauses:
                return clauses, assignment, False, added

    def _pure_literal_elimination(self, clauses, assignment):
        """
        Присваивает переменные, встречающиеся только с одной полярностью.

        Args:
        clauses: Список клауз.
        assignment: Текущее (возможно частичное) назначение.

        Returns:
        Кортеж (clauses, assignment, added), где
        added — количество новых присвоений.
        """
        clauses = [c.copy() for c in clauses]
        assignment = dict(assignment)
        added = 0
        while clauses:
            signs = {}
            for clause in clauses:
                for lit in clause:
                    signs.setdefault(abs(lit), set()).add(lit > 0)
            pure = next(
                (v if True in polarity else -v
                 for v, polarity in signs.items() if len(polarity) == 1),
                None,
            )
            if pure is None:
                break
            var, value = abs(pure), pure > 0
            if var not in assignment:
                assignment[var] = value
                added += 1
            reduced = self._simplify(clauses, pure)
            if reduced is None:  # Для чистого литерала это недостижимо.
                break
            clauses = reduced
        return clauses, assignment, added

    @staticmethod
    def _choose_literal(clauses):
        """
        Выбирает наиболее часто встречающийся литерал для ветвления.
        По сути упрощённый вариант эвристики DLIS (Dynamic Largest Individual Sum):
        счётчики пересчитываются с нуля по текущему списку клауз (без инкрементального поддержания).
        Выбирается литерал с наибольшим числом вхождений.
        ЛИТЕРАЛЫ 1 И -1 СЧИТАЮТСЯ РАЗНЫМИ.

        Args:
        clauses: Непустой список клауз.

        Returns:
        Литерал (целое число), который будет использован для ветвления.

        Raises:
        ValueError: Если список клауз пуст.
        """
        counts = {}
        for clause in clauses:
            for literal in clause:
                counts[literal] = counts.get(literal, 0) + 1
        if not counts:
            raise ValueError("Невозможно выбрать литерал из пустой КНФ")
        return max(counts, key=counts.get)
