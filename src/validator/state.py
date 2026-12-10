from dataclasses import dataclass, field

from parser.ast import Expr


@dataclass
class State:
    """Состояние программы.

    Attributes:
        conditions: Накопленные логические условия состояния
        versions: Актуальные версии переменных
        types: Типы переменных
    """
    conditions: list[Expr]   = field(default_factory=list)
    versions: dict[str, int] = field(default_factory=dict)
    types: dict[str, str]    = field(default_factory=dict)
