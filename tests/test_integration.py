"""Проверка интеграционного слоя и веб-интерфейса."""

from io import BytesIO
from pathlib import Path

import pytest

from integration import verify_source
from z3_adapter import Unknown, Z3Adapter


ROOT = Path(__file__).resolve().parents[1]
UI_ROOT = ROOT / "prog_ui" / "src"


def load_source(path):
    return (ROOT / path).read_text(encoding="utf-8")


@pytest.mark.parametrize(
    "path, z3_status, dpll_status",
    [
        ("tests/cases/boolean_correct.avp", "proved", "unsat"),
        ("tests/cases/boolean_incorrect.avp", "failed", "sat"),
    ],
)
def test_boolean_integration(path, z3_status, dpll_status):
    report = verify_source(load_source(path))

    assert report["vcs"]

    for vc in report["vcs"]:
        assert vc["status"] == z3_status
        assert vc["dpll"]["status"] == dpll_status
        assert vc["formula"]


def test_gcd_correct_integration():
    report = verify_source(
        load_source("examples/gcd/correct.avp")
    )

    assert report["vcs"]
    assert all(
        vc["status"] == "proved"
        for vc in report["vcs"]
    )
    assert all(
        "dpll" not in vc for vc in report["vcs"]
    )


def test_gcd_incorrect_integration():
    report = verify_source(
        load_source("examples/gcd/incorrect.avp")
    )

    failed = [
        vc for vc in report["vcs"]
        if vc["status"] == "failed"
    ]

    assert failed
    assert failed[-1]["counterexample"] == {"a": 0, "b": 0}


def test_unknown_integration(monkeypatch):
    monkeypatch.setattr(
        Z3Adapter,
        "check",
        lambda *args, **kwargs: Unknown("timeout"),
    )

    report = verify_source(
        load_source("tests/cases/boolean_correct.avp")
    )

    assert report["vcs"][0]["status"] == "unknown"
    assert report["vcs"][0]["reason"] == "timeout"
    assert report["vcs"][0]["dpll"]["status"] == "unsat"


@pytest.fixture
def client(monkeypatch):
    monkeypatch.syspath_prepend(str(UI_ROOT))

    from ui.web import create_app

    app = create_app()
    app.config["TESTING"] = True

    return app.test_client()


def test_main_page(client):
    assert client.get("/").status_code == 200


def test_demo_page(client):
    assert client.get("/demo").status_code == 200


@pytest.mark.parametrize(
    "filename, dpll_status",
    [
        ("boolean_correct.avp", "UNSAT"),
        ("boolean_incorrect.avp", "SAT"),
    ],
)
def test_avp_upload(client, filename, dpll_status):
    source = load_source(f"tests/cases/{filename}")

    response = client.post(
        "/report",
        data={
            "report": (
                BytesIO(source.encode("utf-8")),
                filename,
            )
        },
        content_type="multipart/form-data",
    )

    assert response.status_code == 200
    assert "DPLL" in response.get_data(as_text=True)
    assert (
        f"<strong>{dpll_status}</strong>"
        in response.get_data(as_text=True)
    )


def test_json_upload(client):
    path = ROOT / "prog_ui/examples/demo_report.json"

    response = client.post(
        "/report",
        data={
            "report": (
                BytesIO(path.read_bytes()),
                "demo_report.json",
            )
        },
        content_type="multipart/form-data",
    )

    assert response.status_code == 200


def test_invalid_avp_upload(client):
    response = client.post(
        "/report",
        data={
            "report": (
                BytesIO(b"invalid program"),
                "invalid.avp",
            )
        },
        content_type="multipart/form-data",
    )

    assert response.status_code == 400