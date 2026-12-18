"""Модели данных пользовательского интерфейса."""

from dataclasses import dataclass, field
from enum import Enum
from typing import Any

class Verdict(str, Enum):
    """Итоговый вердикт проверки функции."""

    PROVED = "proved"
    FAILED = "failed"
    UNKNOWN = "unknown"

class VCStatus(str, Enum):
    """Статус отдельного условия корректности."""

    PROVED = "proved"
    FAILED = "failed"
    UNKNOWN = "unknown"

def normalize_status(value: Any) -> VCStatus:
    """Преобразовать внешний статус в VCStatus.

    Args:
        value: Строка или Enum со статусом.

    Returns:
        Нормализованный статус VC.

    Raises:
        ValueError: Если статус неизвестен.
    """
    raw = str(getattr(value, "value", value)).lower()

    mapping = {
        "proved": VCStatus.PROVED,
        "valid": VCStatus.PROVED,
        "unsat": VCStatus.PROVED,

        "failed": VCStatus.FAILED,
        "invalid": VCStatus.FAILED,
        "sat": VCStatus.FAILED,

        "unknown": VCStatus.UNKNOWN,
        "timeout": VCStatus.UNKNOWN,
    }

    if raw not in mapping:
        raise ValueError(f"Неизвестный статус: {raw}")

    return mapping[raw]

@dataclass
class VCResult:
    """Результат проверки одного условия корректности.

    Attributes:
        name: Название VC.
        status: Статус проверки.
        description: Описание условия.
        formula: Проверяемая формула.
        line: Номер строки программы.
        counterexample: Контрпример.
        reason: Дополнительное пояснение.
    """

    name: str
    status: VCStatus
    description: str = ""
    formula: str = ""
    line: int | None = None
    counterexample: dict[str, Any] = field(default_factory=dict)
    reason: str = ""
    dpll: dict[str, Any] | None = None

    @classmethod
    def from_dict(cls, data: dict) -> "VCResult":
        """Создать VCResult из словаря.

        Args:
            data: Словарь с данными VC.

        Returns:
            Объект VCResult.
        """
        line = data.get("line", data.get("source_line"))

        return cls(
            name=str(data.get("name", data.get("id", "VC"))),
            status=normalize_status(data.get("status", "unknown")),
            description=str(data.get("description", "")),
            formula=str(data.get("formula", "")),
            line=int(line) if line is not None else None,
            counterexample=dict(
                data.get("counterexample") or data.get("model") or {}
            ),
            reason=str(data.get("reason", "")),
            dpll=data.get("dpll"),
        )

def calculate_verdict(vcs: list[VCResult]) -> Verdict:
    """Вычислить общий вердикт функции.

    Args:
        vcs: Список результатов проверки VC.

    Returns:
        FAILED, если хотя бы один VC провален.
        PROVED, если все непустые VC доказаны.
        UNKNOWN в остальных случаях.
    """
    if any(vc.status == VCStatus.FAILED for vc in vcs):
        return Verdict.FAILED

    if vcs and all(
        vc.status == VCStatus.PROVED for vc in vcs
    ):
        return Verdict.PROVED

    return Verdict.UNKNOWN

@dataclass
class FunctionReport:
    """Полный отчёт о проверке функции."""

    function_name: str
    source: str
    vcs: list[VCResult]
    message: str = ""
    verdict: Verdict | None = None

    def __post_init__(self):
        """Автоматически определить итоговый вердикт."""
        if self.verdict is None:
            self.verdict = calculate_verdict(self.vcs)

    @classmethod
    def from_dict(cls, data: dict) -> "FunctionReport":
        """Создать отчёт из словаря.

        Args:
            data: Данные функции и её VC.

        Returns:
            Объект FunctionReport.
        """
        vcs = [
            VCResult.from_dict(item)
            for item in data.get("vcs", [])
        ]

        return cls(
            function_name=data.get(
                "function_name",
                data.get("name", "Без имени")
            ),
            source=data.get("source", ""),
            vcs=vcs,
            message=data.get("message", ""),
        )