import z3

def abs_value(value: z3.ArithRef) -> z3.ArithRef:
    """Абсолютное значение целого числа."""

    return z3.If(value >= 0, value, -value)


def mod_value(
    left: z3.ArithRef,
    right: z3.ArithRef,
) -> z3.ArithRef:
    """Остаток от деления натуральных чисел."""

    return left % right


def div_value(
    left: z3.ArithRef,
    right: z3.ArithRef,
) -> z3.ArithRef:
    """Целочисленное деление с округлением к нулю."""

    return z3.If(
        left >= 0,
        left / right,
        -((-left) / right),
    )

_gcd = z3.RecFunction(
    "avp_gcd",
    z3.IntSort(),
    z3.IntSort(),
    z3.IntSort(),
)

_gcd_a, _gcd_b = z3.Ints("gcd_a gcd_b")

z3.RecAddDefinition(
    _gcd,
    [_gcd_a, _gcd_b],
    z3.If(
        _gcd_a < 0,
        _gcd(-_gcd_a, _gcd_b),
        z3.If(
            _gcd_b < 0,
            _gcd(_gcd_a, -_gcd_b),
            z3.If(
                _gcd_b == 0,
                _gcd_a,
                _gcd(_gcd_b, _gcd_a % _gcd_b),
            ),
        ),
    ),
)


def gcd_value(
    left: z3.ArithRef,
    right: z3.ArithRef,
) -> z3.ArithRef:
    """Наибольший общий делитель натуральных чисел."""

    return _gcd(left, right)


def gcd_lemmas(
    left: z3.ArithRef,
    right: z3.ArithRef,
) -> z3.BoolRef:
    """Математические свойства НОД натуральных чисел."""

    g = gcd_value(left, right)

    return z3.Implies(
        z3.And(left >= 0, right > 0),
        z3.And(
            g > 0,
            g <= right,
            left % g == 0,
            right % g == 0,
            (left / g) * g == left,
            (right / g) * g == right,
            (left / g) * right == left * (right / g),
            gcd_value(left / g, right / g) == 1,

            # НОВОЕ: прямые леммы
            z3.Implies(left % right == 0, g == right),
            z3.Implies(left == 0, g == right),
            # gcd(a, b) = gcd(b, a)
            gcd_value(right, left) == g,
            # gcd(a, b) = gcd(a % b, b)
            gcd_value(left % right, right) == g,
            # gcd(a, 0) = a (для a >= 0)
            z3.Implies(right == 0, g == left),
        ),
    )


def collect_gcd_lemmas(
    formula: z3.ExprRef,
) -> list[z3.BoolRef]:
    """Собрать леммы для вызовов gcd в формуле."""

    lemmas = []
    visited = set()

    def visit(expr: z3.ExprRef) -> None:
        expr_id = expr.get_id()

        if expr_id in visited:
            return

        visited.add(expr_id)

        if z3.is_quantifier(expr):
            return

        if z3.is_app(expr):
            if expr.decl().eq(_gcd):
                left, right = expr.children()
                lemmas.append(gcd_lemmas(left, right))
                print(f"[DEBUG] gcd lemma for {left}, {right}")

                # Дополнительное свойство для знакового
                # числителя, если аргумент gcd — abs(n).
                if z3.is_app_of(left, z3.Z3_OP_ITE):
                    condition, positive, negative = (
                        left.children()
                    )

                    original = positive

                    if (
                        condition.eq(original >= 0)
                        and negative.eq(-original)
                    ):
                        g = gcd_value(left, right)

                        lemmas.append(
                            z3.Implies(
                                right > 0,
                                z3.And(
                                    div_value(original, g) * g == original,
                                    div_value(original, g) * right
                                    == original * div_value(right, g),
                                ),
                            )
                        )

            for child in expr.children():
                visit(child)

    visit(formula)

    return lemmas