import json
from pathlib import Path

import pytest
from parser import Program, parse


ROOT = Path(__file__).resolve().parents[1]
CATALOG = Path(__file__).with_name("verdict_cases.json")
CASE_PATHS = [case["path"] for case in json.loads(CATALOG.read_text(encoding="utf-8"))]


@pytest.mark.parametrize("relative_path", CASE_PATHS)
def test_verdict_case_parses(relative_path: str) -> None:
    source = (ROOT / relative_path).read_text(encoding="utf-8")
    assert isinstance(parse(source), Program)


@pytest.mark.parametrize("case", ["integer", "half", "reciprocal"])
def test_variant_parses(case):
    path = ROOT / f"tests/cases/variant_{case}.avp"
    loop = parse(path.read_text(encoding="utf-8")).body[0]
    assert loop.kind == "while" and loop.data["variant"] is not None
