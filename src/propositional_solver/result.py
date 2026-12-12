"""Типы результатов пропозиционального решателя."""
from dataclasses import dataclass, field
from enum import Enum

class SolverStatus(str, Enum):
    """
    Статус работы SAT-решателя.

    Attributes:
    SAT: Формула выполнима.
    UNSAT: Формула невыполнима.
    """
    SAT = "sat"
    UNSAT = "unsat"


@dataclass(slots=True)
class SolveResult:
    """
    Результат проверки выполнимости.

    Attributes:
    status: Статус SAT или UNSAT.
    model: Словарь [имя_атома → bool]. Для UNSA` пуст.
    decisions: Количество принятых решений (точек ветвления).
    propagations: Количество присвоений при unit/pure-пропагации.
    """
    status: SolverStatus
    model: dict[str, bool] = field(default_factory=dict)
    decisions: int = 0
    propagations: int = 0

    @property
    def satisfiable(self) -> bool:
        """
        Returns:
        True при статусе SAT, иначе ``False``.
        """
        return self.status is SolverStatus.SAT


@dataclass(slots=True)
class ValidityResult:
    """
    Результат проверки общезначимости и контрмодель при её отсутствии.

    Attributes:
    valid: ``True``, если формула общезначима.
    counterexample: Модель, опровергающая формулу (пуста, если valid = True).
    decisions: Количество принятых решений в процессе проверки.
    propagations: Количество присвоений при пропагации.
    """
    valid: bool
    counterexample: dict[str, bool] = field(default_factory=dict)
    decisions: int = 0
    propagations: int = 0
