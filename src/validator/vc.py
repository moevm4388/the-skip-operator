"""Интерфейс VC-генератора"""
from parser.ast import Expr
from validator.state import State


class VCGenerator:
    """
    P.S. Все передаваемые выражения уже содержат версии переменных
    (индексы: например, x_1 или y_3). Условия состояния State объединяются
    через логическое "И".
    """

    def __init__(self) -> None:
        self._verification_conditions: list[Expr] = []

    def _add_vc(self, state: State, predicate: Expr) -> None:
        """Сформировать и сохранить VC на основе состояния и предиката."""

        # Сформировать выражение (state => predicate)
        # и сохранить его. Использовать как общий метод.
        # В специальных методах ниже можно формировать `predicate`
        # и передавать его вместе с состоянием state, а здесь
        # выполнять всю общую работу.
        ...

    def get_conditions(self) -> list[Expr]:
        """Вернуть список сформированных VC."""
        ...

    def clear(self) -> None:
        """Очистить список сформированных VC."""
        # TODO: Раскомментировать этот метод в semantics.py::process_program()
        ...

    def check_assignment(
        self, state: State, value: Expr, type_name: str
    ) -> None:
        """Проверить соответствие присваиваемого значения типу."""

        # Сформировать выражение:
        #
        # state   =>   (value имеет тип type_name)
        ...

    def check_assert(self, state: State, condition: Expr) -> None:
        """Проверить выполнение утверждения `assert`."""

        # Сформировать выражение:
        #
        # state   =>   condition
        ...

    def check_invariant(self, state: State, invariant: Expr) -> None:
        """Проверить выполнение инварианта в состоянии `state`."""

        # Сформировать выражение:
        #
        # state   =>   invariant
        ...

    def check_variant(self, state: State, variant: Expr) -> None:
        """Проверить, что вариант является целым неотрицательным числом."""

        # Сформировать выражение:
        #
        # state   =>   (variant - неотрицательное И variant - целое число)
        ...

    def check_variant_decrease(
        self, state: State, variant_before: Expr, variant_after: Expr
    ) -> None:
        """Проверить, что вариант строго уменьшается."""

        # Сформировать выражение:
        #
        # state   =>  (вариант строго уменьшается)
        ...

    def check_output(self, state: State, condition: Expr) -> None:
        """Проверить выполнение выходного условия программы."""

        # Сформировать выражение:
        #
        # state   =>   condition
        ...
