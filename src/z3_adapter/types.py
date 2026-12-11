import z3


_rat = z3.Datatype("AVPRat")

_rat.declare(
    "frac",
    ("num", z3.IntSort()),
    ("denom", z3.IntSort()),
)

RatSort = _rat.create()


def is_rat(value: z3.ExprRef) -> bool:
    """Проверить принадлежность типу rat."""

    return value.sort().eq(RatSort)


def rat_value(
    numerator: z3.ArithRef,
    denominator: z3.ArithRef,
) -> z3.ExprRef:
    """Создать дробь без автоматического сокращения."""

    return RatSort.frac(numerator, denominator)


def rat_num(value: z3.ExprRef) -> z3.ArithRef:
    """Получить числитель дроби."""

    return RatSort.num(value)


def rat_denom(value: z3.ExprRef) -> z3.ArithRef:
    """Получить знаменатель дроби."""

    return RatSort.denom(value)


def to_rat(value: z3.ExprRef) -> z3.ExprRef:
    """Преобразовать целое число в рациональное."""

    if is_rat(value):
        return value

    if z3.is_int(value):
        return rat_value(value, z3.IntVal(1))

    raise TypeError("Integer or rational value expected")


def rat_neg(value: z3.ExprRef) -> z3.ExprRef:
    """Унарный минус."""

    return rat_value(-rat_num(value), rat_denom(value))


def rat_add(left: z3.ExprRef, right: z3.ExprRef) -> z3.ExprRef:
    """Сложение рациональных чисел."""

    a, b = rat_num(left), rat_denom(left)
    c, d = rat_num(right), rat_denom(right)

    return rat_value(a * d + c * b, b * d)


def rat_sub(left: z3.ExprRef, right: z3.ExprRef) -> z3.ExprRef:
    """Вычитание рациональных чисел."""

    return rat_add(left, rat_neg(right))


def rat_mul(left: z3.ExprRef, right: z3.ExprRef) -> z3.ExprRef:
    """Умножение рациональных чисел."""

    return rat_value(
        rat_num(left) * rat_num(right),
        rat_denom(left) * rat_denom(right),
    )


def rat_div(left: z3.ExprRef, right: z3.ExprRef) -> z3.ExprRef:
    """Деление рациональных чисел."""

    numerator = rat_num(left) * rat_denom(right)
    denominator = rat_denom(left) * rat_num(right)

    return rat_value(
        z3.If(denominator < 0, -numerator, numerator),
        z3.If(denominator < 0, -denominator, denominator),
    )


def rat_cross_products(
    left: z3.ExprRef,
    right: z3.ExprRef,
) -> tuple[z3.ArithRef, z3.ArithRef]:
    """Перекрёстные произведения для сравнения дробей."""

    return (
        rat_num(left) * rat_denom(right),
        rat_num(right) * rat_denom(left),
    )


_poly = z3.Datatype("AVPPoly")

_poly.declare(
    "poly",
    ("degree", z3.IntSort()),
    (
        "coefficients",
        z3.ArraySort(z3.IntSort(), RatSort),
    ),
)

PolySort = _poly.create()


def is_poly(value: z3.ExprRef) -> bool:
    """Проверить принадлежность типу poly."""

    return value.sort().eq(PolySort)


def poly_value(
    degree: z3.ArithRef,
    coefficients: z3.ArrayRef,
) -> z3.ExprRef:
    """Создать многочлен."""

    return PolySort.poly(degree, coefficients)


def poly_degree(value: z3.ExprRef) -> z3.ArithRef:
    """Получить степень многочлена."""

    return PolySort.degree(value)


def poly_coefficients(value: z3.ExprRef) -> z3.ArrayRef:
    """Получить массив коэффициентов."""

    return PolySort.coefficients(value)


def zero_rat() -> z3.ExprRef:
    """Нулевой рациональный коэффициент."""

    return rat_value(
        z3.IntVal(0),
        z3.IntVal(1),
    )


def zero_poly() -> z3.ExprRef:
    """Нулевой многочлен."""

    return poly_value(
        z3.IntVal(0),
        z3.K(z3.IntSort(), zero_rat()),
    )


def poly_coeff(
    value: z3.ExprRef,
    index: z3.ArithRef,
) -> z3.ExprRef:
    """Получить коэффициент при указанной степени."""

    return z3.If(
        z3.Or(
            index < 0,
            index > poly_degree(value),
        ),
        zero_rat(),
        z3.Select(poly_coefficients(value), index),
    )


def constant_poly(value: z3.ExprRef) -> z3.ExprRef:
    """Создать постоянный многочлен."""

    coefficients = z3.Store(
        z3.K(z3.IntSort(), zero_rat()),
        0,
        to_rat(value),
    )

    return poly_value(
        z3.IntVal(0),
        coefficients,
    )


_find_degree = z3.RecFunction(
    "avp_find_degree",
    z3.ArraySort(z3.IntSort(), RatSort),
    z3.IntSort(),
    z3.IntSort(),
)

_degree_coeffs = z3.Const(
    "degree_coeffs",
    z3.ArraySort(z3.IntSort(), RatSort),
)

_degree_index = z3.Int("degree_index")

z3.RecAddDefinition(
    _find_degree,
    [_degree_coeffs, _degree_index],
    z3.If(
        _degree_index <= 0,
        z3.IntVal(0),
        z3.If(
            rat_num(
                z3.Select(_degree_coeffs, _degree_index)
            ) != 0,
            _degree_index,
            _find_degree(
                _degree_coeffs,
                _degree_index - 1,
            ),
        ),
    ),
)


def find_degree(
    coefficients: z3.ArrayRef,
    index: z3.ArithRef,
) -> z3.ArithRef:
    """Найти старший ненулевой коэффициент."""

    index = z3.simplify(index)

    if z3.is_int_value(index):
        current = index.as_long()

        while current > 0:
            coefficient = z3.simplify(
                rat_num(
                    z3.Select(coefficients, current)
                )
            )

            if not z3.is_int_value(coefficient):
                break

            if coefficient.as_long() != 0:
                return z3.IntVal(current)

            current -= 1

        if current <= 0:
            return z3.IntVal(0)

        return _find_degree(
            coefficients,
            z3.IntVal(current),
        )

    return _find_degree(coefficients, index)


def poly_set_coeff(
    value: z3.ExprRef,
    index: z3.ArithRef,
    coefficient: z3.ExprRef,
) -> z3.ExprRef:
    """Создать многочлен с изменённым коэффициентом."""

    coefficient = to_rat(coefficient)
    degree = z3.simplify(poly_degree(value))

    coefficients = z3.Store(
        poly_coefficients(value),
        index,
        z3.If(
            rat_num(coefficient) == 0,
            zero_rat(),
            coefficient,
        ),
    )

    coefficients = z3.simplify(coefficients)

    new_degree = z3.If(
        rat_num(coefficient) != 0,
        z3.If(index > degree, index, degree),
        z3.If(
            index == degree,
            find_degree(coefficients, degree - 1),
            degree,
        ),
    )

    return poly_value(new_degree, coefficients)


def to_poly(value: z3.ExprRef) -> z3.ExprRef:
    """Преобразовать число в постоянный многочлен."""

    if is_poly(value):
        return value

    return constant_poly(value)


def poly_equal(
    left: z3.ExprRef,
    right: z3.ExprRef,
) -> z3.BoolRef:
    """Математическое равенство многочленов."""

    k = z3.FreshInt("k")

    a, b = rat_cross_products(
        poly_coeff(left, k),
        poly_coeff(right, k),
    )

    return z3.ForAll(
        [k],
        z3.Implies(k >= 0, a == b),
    )


def poly_valid(value: z3.ExprRef) -> z3.BoolRef:
    """Корректность представления многочлена."""

    degree = poly_degree(value)
    coefficients = poly_coefficients(value)
    k = z3.FreshInt("k")

    return z3.And(
        degree >= 0,

        z3.Implies(
            degree > 0,
            rat_num(poly_coeff(value, degree)) != 0,
        ),

        z3.ForAll(
            [k],
            z3.Implies(
                z3.And(k >= 0, k <= degree),
                rat_denom(
                    z3.Select(coefficients, k)
                ) > 0,
            ),
        ),

        z3.ForAll(
            [k],
            z3.Implies(
                z3.Or(k < 0, k > degree),
                z3.Select(coefficients, k)
                == zero_rat(),
            ),
        ),
    )


def bounded_polynomial(name, max_degree):

    degree = z3.FreshInt(f"{name}_degree")

    coefficients = z3.K(
        z3.IntSort(),
        zero_rat(),
    )

    constraints = [
        degree >= 0,
        degree <= max_degree,
    ]

    for k in range(max_degree + 1):
        numerator = z3.FreshInt(f"{name}_num_{k}")
        denominator = z3.FreshInt(f"{name}_den_{k}")

        coefficient = rat_value(
            numerator,
            denominator,
        )

        coefficients = z3.Store(
            coefficients,
            k,
            z3.If(
                k <= degree,
                coefficient,
                zero_rat(),
            ),
        )

        constraints.append(denominator > 0)

        if k > 0:
            constraints.append(
                z3.Implies(
                    degree == k,
                    numerator != 0,
                )
            )

    return (
        poly_value(degree, coefficients),
        constraints,
    )