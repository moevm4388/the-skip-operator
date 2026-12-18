from copy import deepcopy
from dataclasses import replace
from typing import assert_never

from parser.ast import (
    BinaryOperator,
    Expr,
    ExprKind,
    Program,
    Stmt,
    StmtKind,
    UnaryOperator,
)
from parser.parser import TYPES
from validator.errors import SemanticError, SemanticIssue, SemanticIssueCode
from validator.state import State
from validator.vc import VCGenerator


class Semantics:
    """Обработчик инструкций."""

    def __init__(self, vc_generator: VCGenerator) -> None:
        self._version_counters: dict[str, int] = {}
        self._vc_generator = vc_generator

    def _next_version(self, name: str) -> int:
        """Выдать новую уникальную версию переменной."""

        next_version = self._version_counters.get(name, -1) + 1
        self._version_counters[name] = next_version

        return next_version

    @staticmethod
    def _versioned_name(name: str, version: int) -> str:
        return f"{name}_{version}"

    def _versionize_variables(
        self,
        expr: Expr,
        state: State,
        bound: frozenset[str] = frozenset(),
    ) -> Expr:
        """Версионизировать переменные выражения в соответствии со `State`."""

        if expr.kind == ExprKind.VARIABLE:
            if expr.value in bound:                       # ← связанная переменная
                return expr
            if expr.value not in state.versions:
                raise SemanticError(
                    SemanticIssue(
                        code=SemanticIssueCode.UNDEFINED_VARIABLE,
                        message=f"Variable '{expr.value}' is not defined!",
                        span=expr.span
                    )
                )
            version = state.versions[expr.value]
            new_name = self._versioned_name(expr.value, version)
            return replace(expr, value=new_name)

        if expr.kind == ExprKind.QUANTIFIER and len(expr.args) == 2:
            declaration, body = expr.args
            new_bound = bound
            if declaration.kind == ExprKind.BOUND_VARIABLE:
                val = declaration.value
                if isinstance(val, (tuple, list)) and len(val) == 2:
                    new_bound = bound | {val[1]}
            new_body = self._versionize_variables(body, state, new_bound)
            return replace(expr, args=[declaration, new_body])

        new_args = [
            self._versionize_variables(e, state, bound)
            for e in expr.args
        ]
        return replace(expr, args=new_args)

    def _type_conditions(self, name: str, type_name: str) -> list[Expr]:
        """Сформировать ограничения, накладываемые типом переменной."""

        if type_name not in TYPES:
            raise TypeError(f"Unknown type: {type_name}")

        if type_name == "nat":
            return [
                Expr.binary(
                    operator=BinaryOperator.GREATER_EQ,
                    left=Expr.variable(name=name),
                    right=Expr.number(number="0")
                )
            ]

        if type_name == "poly":
            return [
                Expr.from_kind(
                    kind=ExprKind.CALL,
                    value="poly_valid",
                    args=[Expr.variable(name=name)],
                )
            ]

        return []

    def initialize_state(self, program: Program) -> State:
        """Создать начальное состояние программы на основе `input`."""

        initial_state = State()

        # Сначала регистрация переменных, типов и условий ограничения типов.
        for inp in program.inputs:
            initial_state.versions[inp.name] = self._next_version(inp.name)
            initial_state.types[inp.name] = inp.type_name

            initial_state.conditions.extend(
                self._type_conditions(inp.name, inp.type_name)
            )

        # Затем регистрация входного условия из `Program`.
        if program.input_condition is not None:
            initial_state.conditions.append(program.input_condition)

        # Добавление версий переменных после их регистрации.
        initial_state.conditions = [
            self._versionize_variables(condition, initial_state)
            for condition in initial_state.conditions
        ]

        return initial_state

    def process_program(self, program: Program) -> State:
        """
            Запустить обработку программы целиком,
            включая итоговую проверку `output`.
        """

        # Очистка счетчиков версий и VC-генератора
        self._version_counters.clear()
        self._vc_generator.clear()

        # Начальное состояние программы
        initial_state = self.initialize_state(program)

        # Конечное состояние программы после полного выполнения
        exit_state = self.process_block(program.body, initial_state)

        # Проверка выходных переменных
        for output in program.outputs:
            if output.name not in exit_state.versions:
                raise SemanticError(
                    SemanticIssue(
                        code=SemanticIssueCode.UNDEFINED_VARIABLE,
                        message=(
                            f"Output variable '{output.name}' "
                            "is not defined!"
                        ),
                        span=output.span
                    )
                )

            if exit_state.types[output.name] != output.type_name:
                raise SemanticError(
                    SemanticIssue(
                        code=SemanticIssueCode.OUTPUT_TYPE_MISMATCH,
                        message=(
                            f"Output variable '{output.name}' "
                            "has incorrect type!\n"
                            f"Actually: {exit_state.types[output.name]}\n"
                            f"Expected: {output.type_name}"
                        ),
                        span=output.span
                    )
                )

        if program.output_condition is not None:
            output_condition = self._versionize_variables(
                program.output_condition, exit_state
            )
            #Проверка, что выходное условие выполнеятся при итоговом состоянии
            self._vc_generator.check_output(
                exit_state, output_condition
            )

        return exit_state

    def process_block(self, statements: list[Stmt], state: State) -> State:
        """
        Запустить последовательную обработку блока инструкций `statements`.
        """

        for stmt in statements:
            state = self.process_statement(stmt=stmt, state=state)

        return state

    def process_statement(self, stmt: Stmt, state: State) -> State:
        """Определить тип инструкции и вызвать соответствующий метод."""

        match stmt.kind:
            case StmtKind.ASSIGN:
                return self.process_assignment(stmt, state)

            case StmtKind.ASSUME:
                return self.process_assume(stmt, state)

            case StmtKind.ASSERT:
                return self.process_assert(stmt, state)

            case StmtKind.IF:
                return self.process_if(stmt, state)

            case StmtKind.WHILE:
                return self.process_while(stmt, state)

            case StmtKind.SKIP:
                return state

            case _:
                assert_never(stmt.kind)

    def process_assignment(self, stmt: Stmt, state: State) -> State:
        """Обработать инструкцию присваивания переменной (с учетом версий)."""

        assert stmt.kind == StmtKind.ASSIGN

        # Добавление версий переменных к правой части присваивания
        versioned_value = self._versionize_variables(stmt.data["value"], state)

        # Добавление версии к переменной левой части
        name      = stmt.data["name"]
        type_name = stmt.data["type_name"]
        version   = self._next_version(name)

        state.versions[name] = version
        versioned_name = self._versioned_name(name, version)

        assignment_condition = Expr.binary(
            operator=BinaryOperator.EQ,
            left=Expr.variable(name=versioned_name),
            right=versioned_value
        )

        state.conditions.append(assignment_condition)
        state.types[name] = type_name

        #Проверка соответствует ли правая часть левой
        self._vc_generator.check_assignment(
            state, versioned_value, type_name
        )

        return state

    def process_assume(self, stmt: Stmt, state: State) -> State:
        """Добавить условие `assume` в состояние."""

        assert stmt.kind == StmtKind.ASSUME

        # Добавление версий переменных в условие `assume`
        condition = stmt.data["condition"]
        versioned_condition = self._versionize_variables(condition, state)

        # Добавление обработанного условия в `state`
        state.conditions.append(versioned_condition)

        return state

    def process_assert(self, stmt: Stmt, state: State) -> State:
        """Добавить необходимую проверку корректности `assert`."""

        assert stmt.kind == StmtKind.ASSERT

        # Добавление версий переменных в условие `assert`
        condition = stmt.data["condition"]
        versioned_condition = self._versionize_variables(condition, state)
        #Проверка того, что условие 'assert' выполняется
        self._vc_generator.check_assert(state, versioned_condition)

        state.conditions.append(versioned_condition)

        return state

    def _conjoin_conditions(self, conditions: list[Expr]) -> Expr:
        """Объединить список условий через логическое И."""
        if not conditions:
            return Expr.bool(value=True)

        result = conditions[0]

        for condition in conditions[1:]:
            result = Expr.binary(
                operator=BinaryOperator.AND, left=result, right=condition
            )

        return result

    def _reconcile_version(
        self, state: State, name: str, in_branch_ver: int, common_ver: int
    ) -> None:
        """Связать итоговую версию переменной с ее версией в ветке if-else.

        Добавляет равенство common_ver = in_branch_ver в условия состояния,
        не изменяя словарь актуальных версий.
        """

        state.conditions.append(
            Expr.binary(
                operator=BinaryOperator.EQ,
                left=Expr.variable(
                    name=self._versioned_name(name, in_branch_ver)
                ),
                right=Expr.variable(
                    name=self._versioned_name(name, common_ver)
                )
            )
        )

    def _merge_versions(
        self, then_state: State, else_state: State
    ) -> dict[str, int]:
        """Согласовать версии переменных двух веток if."""

        merged_versions = {}

        variable_names = (
            then_state.versions.keys() &
            else_state.versions.keys()
        )

        # Получение финальной согласованной версии
        for name in sorted(variable_names):
            then_version = then_state.versions[name]
            else_version = else_state.versions[name]

            common_version = then_version

            # Если версии в ветках if-else различаются, создаем
            # новую общую версию и связываем ее с результатом каждой ветки
            if then_version != else_version:
                common_version = self._next_version(name)

                self._reconcile_version(
                    then_state, name, then_version, common_version
                )
                self._reconcile_version(
                    else_state, name, else_version, common_version
                )

            merged_versions[name] = common_version

        return merged_versions

    def process_if(self, stmt: Stmt, state: State) -> State:
        """Обработать обе ветки `if`-условия и объединить состояния."""

        assert stmt.kind == StmtKind.IF

        # Создание двух состояний относительно ветвления
        then_state = deepcopy(state)
        else_state = deepcopy(state)

        # Обработка условия ветвления
        condition = stmt.data["condition"]

        versioned_condition = self._versionize_variables(condition, state)
        negated_condition = Expr.unary(
            operator=UnaryOperator.NOT, operand=versioned_condition
        )

        # Формирование двух состояний ветвления
        then_state.conditions.append(versioned_condition)
        else_state.conditions.append(negated_condition)

        # Обработка тел ветвления и обновление состояний ветвления
        then_body = stmt.data["then_body"]
        else_body = stmt.data["else_body"]

        then_state = self.process_block(then_body, then_state)
        else_state = self.process_block(else_body, else_state)

        # Согласование версий переменных из разных веток if-else
        merged_versions = self._merge_versions(then_state, else_state)
        merged_types: dict[str, str] = {}

        for name in merged_versions:
            then_type = then_state.types[name]
            else_type = else_state.types[name]

            if then_type != else_type:
                raise SemanticError(
                    SemanticIssue(
                        code=SemanticIssueCode.BRANCH_TYPE_MISMATCH,
                        message=(
                            f"Variable {name} has diff types "
                            "in if-else branches:\n"
                            f"\t{then_type} in THEN\n"
                            f"\t{else_type} in ELSE"
                        ),
                        span=stmt.span
                    )
                )

            merged_types[name] = then_type

        # Преобразование списков условий в каждой ветке (присоединение через И)
        then_condition = self._conjoin_conditions(then_state.conditions)
        else_condition = self._conjoin_conditions(else_state.conditions)

        #! Возможно, необходим XOR
        merged_condition = Expr.binary(
            operator=BinaryOperator.OR, left=then_condition, right=else_condition
        )

        return State(
            conditions=[merged_condition],
            versions=merged_versions,
            types=merged_types
        )

    def _collect_modified_variables(self, statements: list[Stmt]) -> set[str]:
        """Собрать имена переменных, изменяемых внутри блока инструкций."""
        variables = set()

        for stmt in statements:
            kind = stmt.kind

            if kind == StmtKind.ASSIGN:
                variable_name = stmt.data["name"]
                variables.add(variable_name)

            elif kind == StmtKind.IF:
                bodies = stmt.data["then_body"] + stmt.data["else_body"]
                variables.update(
                    self._collect_modified_variables(bodies)
                )

            elif kind == StmtKind.WHILE:
                variables.update(
                    self._collect_modified_variables(stmt.data["body"])
                )

        return variables

    def _refresh_versions(self, state: State, variables: set[str]) -> State:
        """Создать копию состояния с новыми версиями указанных переменных и
        ограничениями типов."""

        new_state = deepcopy(state)

        for var in variables:
            new_state.versions[var] = self._next_version(var)
            var_type = new_state.types[var]

            for cond in self._type_conditions(var, var_type):
                new_state.conditions.append(
                    self._versionize_variables(cond, new_state)
                )

        return new_state

    def process_while(self, stmt: Stmt, state: State) -> State:
        """Обработкать цикл `while` через инвариант и вариант."""

        assert stmt.kind == StmtKind.WHILE

        condition = stmt.data["condition"]
        invariant = stmt.data["invariant"]
        variant   = stmt.data["variant"]

        # Проверка того, что инвариант выполняется до входа в цикл
        invariant_entry = self._versionize_variables(invariant, state)
        self._vc_generator.check_invariant(state, invariant_entry)

        body = stmt.data["body"]
        modified_variables = (
            self._collect_modified_variables(body) &
            state.versions.keys()
        )

        # Состояние произвольной итерации
        iteration_state = self._refresh_versions(state, modified_variables)

        invariant_iteration = self._versionize_variables(
            invariant, iteration_state
        )
        condition_iteration = self._versionize_variables(
            condition, iteration_state
        )

        iteration_state.conditions.extend(
            [condition_iteration, invariant_iteration]
        )

        variant_before = None

        if variant is not None:
            variant_before = self._versionize_variables(
                variant, iteration_state
            )

            # Проверка того, что вариант цикла является целым неотрицательным
            # числом в начале итерации
            self._vc_generator.check_variant(iteration_state, variant_before)

        iteration_state = self.process_block(body, iteration_state)

        # Проверка того, что инвариант сохраняется после тела цикла
        invariant_after = self._versionize_variables(invariant, iteration_state)
        self._vc_generator.check_invariant(iteration_state, invariant_after)

        # Проверка того, что значение варианта строго уменьшается, после
        # выполнения цикла
        if variant is not None:
            variant_after = self._versionize_variables(
                variant, iteration_state
            )

            self._vc_generator.check_variant_decrease(
                iteration_state, variant_before, variant_after
            )

        # Формируем конечное состояние после выхода из цикла
        exit_state = self._refresh_versions(state, modified_variables)

        exit_state.conditions.extend(
            [
                self._versionize_variables(invariant, exit_state),
                Expr.unary(
                    operator=UnaryOperator.NOT,
                    operand=self._versionize_variables(condition, exit_state)
                )
            ]
        )

        return exit_state
