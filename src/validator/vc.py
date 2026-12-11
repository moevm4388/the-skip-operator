from parser.ast import Expr, ExprKind
from validator.state import State
IS_INT = "is_int"

class VCGenerator:
    """Генератор условий корректности."""

    def __init__(self) -> None:
        #Список уже построенных vc
        self._verification_conditions: list[Expr] = []

    @staticmethod
    def _conjoin(conditions: list[Expr]) -> Expr | None:
        """Соединение списка через &&"""
        if not conditions:
            return None

        result = conditions[0]

        for condition in conditions[1:]:
            result = Expr.binary(operator="&&", left=result, right=condition)

        return result

    @staticmethod
    def _is_int(value: Expr) -> Expr:
        """Построение узела CALL, значение - целое число"""
        return Expr(kind=ExprKind.CALL, value=IS_INT, args=[value])

    @classmethod
    def _non_negative_integer(cls, value: Expr) -> Expr:
        """Построение предиката, значение - целое неотрицательное число"""

        return Expr.binary(
            operator="&&",
            left=Expr.binary(
                operator=">=", left=value, right=Expr.number(number="0")
            ),
            right=cls._is_int(value)
        )

    @classmethod
    def _type_predicate(cls, value: Expr, type_name: str) -> Expr | None:
        """Построение предиката, значение - type_name"""
        if type_name == "nat":
            return cls._non_negative_integer(value)

        if type_name == "int":
            return cls._is_int(value)

        return None

    def _add_vc(self, state: State, predicate: Expr) -> None:
        """Построить и сохранить VC на основе состояния и предиката"""

        premise = self._conjoin(state.conditions)

        if premise is None:
            vc = predicate
        else:
            vc = Expr.binary(operator="->", left=premise, right=predicate)

        self._verification_conditions.append(vc)

    def get_conditions(self) -> list[Expr]:
        """Вернуть копию списка"""

        return list(self._verification_conditions)

    def clear(self) -> None:
        """Отчистить список"""

        self._verification_conditions.clear()

    def check_assignment(self, state: State, value: Expr, type_name: str) -> None:
        """Проверить, что присваемое значение, соответсвует типу"""

        predicate = self._type_predicate(value, type_name)

        if predicate is not None:
            self._add_vc(state, predicate)

    def check_assert(self, state: State, condition: Expr) -> None:
        """Проверить, что assert выполняется"""

        self._add_vc(state, condition)

    def check_invariant(self, state: State, invariant: Expr) -> None:
        """Проверить, что инвариант выполняется в состоянии state"""
        #Вызывается до входа в цикл и после тела

        self._add_vc(state, invariant)

    def check_variant(self, state: State, variant: Expr) -> None:
        """Проверить, что вариант цикла это целое неотрицательное число"""
        self._add_vc(state, self._non_negative_integer(variant))

    def check_variant_decrease(
        self, state: State, variant_before: Expr, variant_after: Expr
    ) -> None:
        """Проверить, что вариант строго уменьшается за одну итерацию"""

        self._add_vc(
            state,
            Expr.binary(
                operator="<", left=variant_after, right=variant_before
            )
        )

    def check_output(self, state: State, condition: Expr) -> None:
        """Проверить, что выходное условие программы выполняется"""

        self._add_vc(state, condition)