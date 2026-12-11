from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Proved:
    """Условие корректности доказано."""


@dataclass(frozen=True)
class Failed:
    """Условие корректности опровергнуто."""

    model: dict[str, Any]


@dataclass(frozen=True)
class Unknown:
    """Не удалось определить корректность."""

    reason: str


VerificationResult = Proved | Failed | Unknown