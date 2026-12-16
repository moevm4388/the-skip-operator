import z3

from collections.abc import Iterable
from parser.ast import Expr, ParameterType
from .result import Failed, Proved, Unknown, VerificationResult
from .solver import Z3Solver
from .translator import TranslationError, Z3Translator
from .model import default_value


class Z3Adapter:
    """Адаптер между VC-генератором и решателем Z3."""

    def __init__(
            self,
            timeout_ms: int = 5000,
            solver: Z3Solver | None = None,
    ) -> None:
        self._solver = (
            solver
            if solver is not None
            else Z3Solver(timeout_ms=timeout_ms)
        )

    def check(
        self,
        vc: Expr,
        variable_types: dict[str, str],
        input_variables: dict[str, str] | None = None,
    ) -> VerificationResult:
        """Проверить отдельное условие корректности."""

        translator = Z3Translator(variable_types)

        try:
            formula = translator.translate(vc)

            if not z3.is_bool(formula):
                return Unknown(
                    reason="Verification condition must be boolean"
                )

            result = self._solver.check(formula)

            if (
                isinstance(result, Failed)
                and input_variables is not None
            ):
                model = {}

                for name, versioned_name in input_variables.items():
                    if versioned_name not in variable_types:
                        return Unknown(
                            reason=(
                                f"Missing type for input variable: "
                                f"{versioned_name}"
                            )
                        )

                    if versioned_name in result.model:
                        model[name] = result.model[versioned_name]
                    else:
                        model[name] = default_value(
                            ParameterType(variable_types[versioned_name])
                        )

                return Failed(model=model)

            return result


        except (ValueError, TypeError, z3.Z3Exception) as error:
            return Unknown(reason=str(error))

    def verify(
        self,
        conditions: Iterable[Expr],
        variable_types: dict[str, str],
        input_variables: dict[str, str] | None = None,
    ) -> VerificationResult:
        """Проверить набор условий корректности."""

        unknown_reasons: list[str] = []
        has_conditions = False

        for vc in conditions:
            has_conditions = True

            result = self.check(
                vc,
                variable_types,
                input_variables,
            )

            if isinstance(result, Failed):
                return result

            if isinstance(result, Unknown):
                unknown_reasons.append(result.reason)

        if not has_conditions:
            return Unknown(
                reason="No verification conditions provided"
            )

        if unknown_reasons:
            return Unknown(
                reason="; ".join(unknown_reasons)
            )

        return Proved()