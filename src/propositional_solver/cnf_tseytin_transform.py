"""Преобразование Expr в КНФ с помощью преобразования Цейтина."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Hashable

from parser.ast import BinaryOperator, Expr, ExprKind, UnaryOperator


class UnsupportedExpressionError(ValueError):
    """Выражение не относится к поддерживаемому пропозициональному фрагменту."""

@dataclass(slots=True)
class CNF:
    """
    Attributes:

    clauses: Список клауз, где каждая клауза — список целых чисел.
    Положительное число означает переменную, отрицательное — её
    отрицание.

    variable_names: Словарь, сопоставляющий числовому идентификатору
    переменной её текстовое имя (для отображения в модели).
    """
    clauses: list[list[int]]
    variable_names: dict[int, str]

    @property
    def variable_count(self) -> int:
        """
        Возвращает максимальный числовой идентификатор переменной.
        Returns:
        Максимальный ключ из ``variable_names`` или 0, если словарь пуст.
        """
        return max(self.variable_names, default=0)


def _enum_value(value):
    """
    Извлекает значение из Enum-объекта или возвращает сам объект.
    Args:
    value: Любое значение, возможно экземпляр Enum.

    Returns:
    Значение атрибута ``value``, если оно есть,
    иначе исходный объект.
    """
    return getattr(value, "value", value)


def _key(expr: Expr) -> Hashable:
    """
    Строит хэшируемый ключ для узла AST.

    Используется для дедупликации атомов: одинаковые подвыражения получают
    одну и ту же Tseytin-переменную.

    Args:
    expr: Узел синтаксического дерева.

    Returns:
    Хэшируемый кортеж, однозначно идентифицирующий выражение.
    """
    value = _enum_value(expr.value)
    try:
        hash(value)
    except TypeError:
        value = repr(value)
    return (_enum_value(expr.kind), value, tuple(_key(a) for a in expr.args))


def _label(expr: Expr) -> str:

    """
    Строит понятную для человека метку для выражения.

    Используется в модели результата, чтобы вернуть пользователю исходные
    имена переменных, а не числовые идентификаторы.

    Args:
    expr: Узел абстрактного синтаксического дерева.

    Returns:
    Строковое представление выражения.
    """
    value = _enum_value(expr.value)
    if expr.kind is ExprKind.BOOL:
        return "true" if expr.value else "false"

    if expr.kind in (ExprKind.VARIABLE, ExprKind.BOUND_VARIABLE, ExprKind.NUMBER):
        return str(value)

    if expr.kind is ExprKind.CALL:
        return f"{value}({', '.join(_label(a) for a in expr.args)})"

    if expr.kind is ExprKind.UNARY and len(expr.args) == 1:
        return f"({_enum_value(expr.value)}{_label(expr.args[0])})"

    if expr.kind is ExprKind.BINARY and len(expr.args) == 2:
        return f"({_label(expr.args[0])} {_enum_value(expr.value)} {_label(expr.args[1])})"

    return f"<{expr.kind}:{value}>"


class CNFEncoder:
    """
    Кодирует булевую переменную Expr в равновыполнимую КНФ (Tseitin).
    """

    COMPARISONS = {
        BinaryOperator.EQ, BinaryOperator.NEQ, BinaryOperator.LESS,
        BinaryOperator.LESS_EQ, BinaryOperator.GREATER,
        BinaryOperator.GREATER_EQ,
    }

    def __init__(self):
        """
        Инициализирует пустой кодировщик.
        """
        self._clauses = []
        self._next = 1
        self._atoms = {}
        self._names = {}
        self._labels = {}

    def encode(self, expr: Expr) -> CNF:
        """
        Кодирует булево выражение в КНФ.

        Args:
        expr: Булево выражение, поддерживаемое пропозициональным
        фрагментом (без кванторов и арифметики).

        Returns:
        Объект ``CNF`` с клаузами и словарём имён переменных.

        Raises:
        UnsupportedExpressionError: Если выражение содержит
        неподдерживаемую конструкцию.
        """
        self._clauses, self._next = [], 1
        self._atoms, self._names, self._labels = {}, {}, {}
        root = self._encode(expr)
        self._clauses.append([root])
        return CNF([c.copy() for c in self._clauses], dict(self._names))

    def _new_var(self) -> int:
        """
        Выделяет новый уникальный идентификатор переменной.

        Returns:
        Следующий свободный целочисленный идентификатор.
        """
        result = self._next
        self._next += 1
        return result

    def _atom(self, expr: Expr) -> int:
        """
        Возвращает Tseytin-переменную для атомарного выражения.
        Если выражение уже встречалось, возвращается существующая переменная.

        Args:
        expr: Атомарное выражение (переменная, вызов функции, сравнение).

        Returns:
        Числовой идентификатор Tseytin-переменной.
        """
        key = _key(expr)
        if key in self._atoms:
            return self._atoms[key]
        var = self._new_var()
        label = _label(expr)
        count = self._labels.get(label, 0)
        self._labels[label] = count + 1
        if count:
            label = f"{label}#{count + 1}"
        self._atoms[key] = var
        self._names[var] = label
        return var

    def _constant(self, value: bool) -> int:
        """
        Кодирует булеву константу через новую переменную.

        Args:
        value: Значение константы (True или False).

        Returns:
        Идентификатор переменной, жёстко зафиксированной в данном значении.
        """
        var = self._new_var()
        self._clauses.append([var if value else -var])
        return var

    def _encode(self, expr: Expr) -> int:
        """
        Рекурсивно кодирует выражение, возвращая его литерал.

        Для сложных подвыражений создаёт Tseytin-переменные и добавляет
        соответствующие клаузы в self._clauses.

        Args:
        expr: Узел абстрактного синтаксического дерева.

        Returns:
        Числовой литерал, представляющий значение выражения.

        Raises:
        UnsupportedExpressionError: Если узел не относится к
        поддерживаемому пропозициональному фрагменту.
        """
        if expr.kind is ExprKind.ERROR:
            raise UnsupportedExpressionError("ExprKind.ERROR нельзя решать")

        if expr.kind is ExprKind.BOOL:
            return self._constant(bool(expr.value))

        if expr.kind is ExprKind.VARIABLE:
            return self._atom(expr)

        if expr.kind is ExprKind.CALL:
            return self._atom(expr)

        if expr.kind is ExprKind.QUANTIFIER:
            raise UnsupportedExpressionError("Кванторы forall/exists не поддерживаются")

        if expr.kind is ExprKind.BOUND_VARIABLE:
            raise UnsupportedExpressionError("BOUND_VARIABLE вне квантора не поддерживается")

        if expr.kind is ExprKind.NUMBER:
            raise UnsupportedExpressionError("Число само по себе не является булевой формулой")

        if expr.kind is ExprKind.UNARY:
            if len(expr.args) != 1:
                raise UnsupportedExpressionError("Унарный узел должен иметь один аргумент")
            op = UnaryOperator(_enum_value(expr.value))
            if op is UnaryOperator.NOT:
                return -self._encode(expr.args[0])
            raise UnsupportedExpressionError("Арифметический унарный минус не поддерживается")

        if expr.kind is ExprKind.BINARY:
            if len(expr.args) != 2:
                raise UnsupportedExpressionError("Бинарный узел должен иметь два аргумента")

            op = BinaryOperator(_enum_value(expr.value))
            if op in self.COMPARISONS:
                # Сравнение целиком — атом; арифметика внутри не интерпретируется.
                return self._atom(expr)

            left, right = (self._encode(a) for a in expr.args)
            z = self._new_var()

            if op is BinaryOperator.AND:
                # z <-> (left AND right)
                self._clauses.extend([[-z, left], [-z, right], [z, -left, -right]])
                return z

            if op is BinaryOperator.OR:
                # z <-> (left OR right)
                self._clauses.extend([[z, -left], [z, -right], [-z, left, right]])
                return z

            if op is BinaryOperator.IMPLICATION:
                # z <-> (!left OR right)
                self._clauses.extend([[z, left], [z, -right], [-z, -left, right]])
                return z
            
            raise UnsupportedExpressionError(f"Операция {op.value!r} не поддерживается")

        raise UnsupportedExpressionError(f"Неподдерживаемый тип Expr: {expr.kind!r}")