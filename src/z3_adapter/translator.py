import z3

from fractions import Fraction
from .builtins import abs_value, mod_value, div_value, gcd_value
from .types import (
    RatSort,
    is_rat,
    rat_value,
    rat_num,
    rat_denom,
    to_rat,
    rat_neg,
    rat_add,
    rat_sub,
    rat_mul,
    rat_div,
    rat_cross_products,
    PolySort,
    is_poly,
    poly_degree,
    poly_coeff,
    zero_poly,
    constant_poly,
    poly_set_coeff,
    to_poly,
    poly_equal,
    poly_valid,
)
from parser.ast import (
    BinaryOperator,
    Expr,
    ExprKind,
    ParameterType,
    UnaryOperator,
)


class TranslationError(ValueError):
    """Ошибка преобразования выражения в Z3."""

class Z3Translator:
    """Преобразование AST выражений в выражения Z3."""

    def __init__(
        self,
        variable_types: dict[str, str],
    ) -> None:
        self._variable_types = variable_types
        self._variables: dict[str, z3.ExprRef] = {}
        self.bound_variables: dict[str, z3.ExprRef] = {}

    def _translate_number(self, value: str) -> z3.ExprRef:
        """Преобразовать числовой литерал."""

        try:
            return z3.IntVal(int(value))
        except ValueError:
            pass

        try:
            fraction = Fraction(value)

            return rat_value(
                z3.IntVal(fraction.numerator),
                z3.IntVal(fraction.denominator),
            )

        except (ValueError, ZeroDivisionError):
            raise TranslationError(
                f"Unsupported numeric literal: {value}"
            ) from None

    def _translate_variable(self, name: str) -> z3.ExprRef:
        """Создать или получить символьную переменную."""

        if name in self.bound_variables:
            return self.bound_variables[name]

        if name in self._variables:
            return self._variables[name]

        type_name = self._variable_types.get(name)

        if type_name is None:
            raise TranslationError(
                f"Unknown variable type: {name}"
            )

        match type_name:
            case ParameterType.BOOL:
                variable = z3.Bool(name)

            case ParameterType.NAT | ParameterType.INT:
                variable = z3.Int(name)

            case ParameterType.RAT:
                variable = z3.Const(name, RatSort)

            case ParameterType.POLY:
                variable = z3.Const(name, PolySort)

            case _:
                raise TranslationError(
                    f"Unsupported variable type: {type_name}"
                )

        self._variables[name] = variable

        return variable

    def _translate_unary(self, expr: Expr) -> z3.ExprRef:
        """Преобразовать унарную операцию."""

        operand = self.translate(expr.args[0])

        match expr.value:
            case UnaryOperator.NEG:
                if is_rat(operand):
                    return rat_neg(operand)

                return -operand

            case UnaryOperator.NOT:
                return z3.Not(operand)

            case _:
                raise TranslationError(
                    f"Unsupported unary operator: {expr.value}"
                )

    def _translate_rat_binary(
        self,
        operator: str,
        left: z3.ExprRef,
        right: z3.ExprRef,
    ) -> z3.ExprRef:
        """Преобразовать операцию над рациональными числами."""

        left = to_rat(left)
        right = to_rat(right)

        match operator:
            case BinaryOperator.ADD:
                return rat_add(left, right)

            case BinaryOperator.SUB:
                return rat_sub(left, right)

            case BinaryOperator.MUL:
                return rat_mul(left, right)

            case BinaryOperator.DIV:
                return rat_div(left, right)

        a, b = rat_cross_products(left, right)

        match operator:
            case BinaryOperator.EQ:
                return a == b

            case BinaryOperator.NEQ:
                return a != b

            case BinaryOperator.LESS:
                return a < b

            case BinaryOperator.LESS_EQ:
                return a <= b

            case BinaryOperator.GREATER:
                return a > b

            case BinaryOperator.GREATER_EQ:
                return a >= b

            case _:
                raise TranslationError(
                    f"Unsupported rational operator: {operator}"
                )

    def _translate_binary(self, expr: Expr) -> z3.ExprRef:
        """Преобразовать бинарную операцию."""

        left = self.translate(expr.args[0])
        right = self.translate(expr.args[1])

        if is_poly(left) or is_poly(right):
            if expr.value not in (
                BinaryOperator.EQ,
                BinaryOperator.NEQ,
            ):
                raise TranslationError(
                    f"Unsupported polynomial operator: {expr.value}"
                )

            if not all(
                is_poly(arg) or is_rat(arg) or z3.is_int(arg)
                for arg in (left, right)
            ):
                raise TranslationError(
                    "Polynomial or numeric arguments expected"
                )

            equality = poly_equal(
                to_poly(left),
                to_poly(right),
            )

            if expr.value == BinaryOperator.EQ:
                return equality

            return z3.Not(equality)

        if (
            is_rat(left)
            or is_rat(right)
            or expr.value == BinaryOperator.DIV
        ):
            return self._translate_rat_binary(
                expr.value, left, right
            )

        if expr.value == BinaryOperator.MOD:
            if not (z3.is_int(left) and z3.is_int(right)):
                raise TranslationError(
                    "Integer arguments expected: %"
                )
            return mod_value(left, right)

        match expr.value:
            case BinaryOperator.ADD:
                return left + right

            case BinaryOperator.SUB:
                return left - right

            case BinaryOperator.MUL:
                return left * right

            case BinaryOperator.EQ:
                return left == right

            case BinaryOperator.NEQ:
                return left != right

            case BinaryOperator.LESS:
                return left < right

            case BinaryOperator.LESS_EQ:
                return left <= right

            case BinaryOperator.GREATER:
                return left > right

            case BinaryOperator.GREATER_EQ:
                return left >= right

            case BinaryOperator.AND:
                return z3.And(left, right)

            case BinaryOperator.OR:
                return z3.Or(left, right)

            case BinaryOperator.IMPLICATION:
                return z3.Implies(left, right)

            case _:
                raise TranslationError(
                    f"Unsupported binary operator: {expr.value}"
                )

    def _translate_call(self, expr: Expr) -> z3.ExprRef:
        """Преобразовать вызов предопределённой функции."""

        args = [self.translate(arg) for arg in expr.args]

        # ▼▼▼ НОВАЯ ВЕТКА: poly_valid ▼▼▼
        if expr.value == "poly_valid":
            if len(args) != 1:
                raise TranslationError(
                    "poly_valid takes 1 argument"
                )
            if not is_poly(args[0]):
                raise TranslationError(
                    "Polynomial argument expected"
                )
            return poly_valid(args[0])
        # ▲▲▲ КОНЕЦ НОВОЙ ВЕТКИ ▲▲▲


        match expr.value:
            case "abs" | "num" | "denom" | "deg":
                expected_count = 1

            case "mod" | "div" | "gcd" | "frac" | "coeff":
                expected_count = 2

            case "set_coeff" | "set_coef":
                expected_count = 3

            case _:
                raise TranslationError(
                    f"Unsupported function: {expr.value}"
                )

        if len(args) != expected_count:
            raise TranslationError(
                f"Invalid argument count: {expr.value}"
            )

        if expr.value in (
            "deg", "coeff", "set_coeff", "set_coef"
        ):
            if not is_poly(args[0]):
                raise TranslationError(
                    "Polynomial argument expected"
                )

            if expr.value == "deg":
                return poly_degree(args[0])

            if not z3.is_int(args[1]):
                raise TranslationError(
                    "Integer index expected"
                )

            if expr.value == "coeff":
                return poly_coeff(args[0], args[1])

            if not (
                is_rat(args[2]) or z3.is_int(args[2])
            ):
                raise TranslationError(
                    "Rational coefficient expected"
                )

            return poly_set_coeff(
                args[0], args[1], args[2]
            )

        if expr.value in ("num", "denom"):
            if not is_rat(args[0]):
                raise TranslationError(
                    f"Rational argument expected: {expr.value}"
                )

            if expr.value == "num":
                return rat_num(args[0])

            return rat_denom(args[0])

        if not all(z3.is_int(arg) for arg in args):
            raise TranslationError(
                f"Integer arguments expected: {expr.value}"
            )



        match expr.value:
            case "abs":
                return abs_value(args[0])

            case "mod":
                return mod_value(args[0], args[1])

            case "div":
                return div_value(args[0], args[1])

            case "gcd":
                return gcd_value(args[0], args[1])

            case "frac":
                return rat_value(args[0], args[1])

            case _:
                raise TranslationError(
                    f"Unsupported function: {expr.value}"
                )

    def translate(self, expr: Expr) -> z3.ExprRef:
        """Рекурсивно преобразовать выражение AST."""

        match expr.kind:
            case ExprKind.NUMBER:
                return self._translate_number(expr.value)

            case ExprKind.BOOL:
                return z3.BoolVal(expr.value)

            case ExprKind.VARIABLE:
                return self._translate_variable(expr.value)

            case ExprKind.UNARY:
                return self._translate_unary(expr)

            case ExprKind.BINARY:
                return self._translate_binary(expr)

            case ExprKind.CALL:
                return self._translate_call(expr)

            case ExprKind.QUANTIFIER:
                return self._translate_quantifier(expr)

            case _:
                raise TranslationError(
                    f"Unsupported expression: {expr.kind}"
                )

    def _translate_quantifier(
        self,
        expr: Expr,
    ) -> z3.BoolRef:
        """Преобразовать квантор в выражение Z3."""

        if len(expr.args) != 2:
            raise TranslationError(
                "Invalid quantifier arguments"
            )

        declaration, body_expr = expr.args

        if declaration.kind != ExprKind.BOUND_VARIABLE:
            raise TranslationError(
                "Bound variable expected"
            )

        variable_type, name = declaration.value

        match variable_type:
            case ParameterType.NAT:
                variable = z3.FreshInt(name)
                domain = variable >= 0

            case ParameterType.INT:
                variable = z3.FreshInt(name)
                domain = z3.BoolVal(True)

            case ParameterType.BOOL:
                variable = z3.FreshConst(
                    z3.BoolSort(), name
                )
                domain = z3.BoolVal(True)

            case ParameterType.RAT:
                variable = z3.FreshConst(
                    RatSort, name
                )
                domain = rat_denom(variable) > 0

            case ParameterType.POLY:
                variable = z3.FreshConst(
                    PolySort, name
                )
                domain = poly_valid(variable)

            case _:
                raise TranslationError(
                    f"Unsupported quantifier type: "
                    f"{variable_type}"
                )

        previous = self.bound_variables.get(name)

        self.bound_variables[name] = variable

        try:
            body = self.translate(body_expr)
        finally:
            if previous is None:
                del self.bound_variables[name]
            else:
                self.bound_variables[name] = previous

        if not z3.is_bool(body):
            raise TranslationError(
                "Quantifier body must be boolean"
            )

        match expr.value:
            case "forall":
                return z3.ForAll(
                    [variable],
                    z3.Implies(domain, body),
                )

            case "exists":
                return z3.Exists(
                    [variable],
                    z3.And(domain, body),
                )

            case _:
                raise TranslationError(
                    f"Unsupported quantifier: {expr.value}"
                )