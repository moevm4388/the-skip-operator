"""Flask-приложение для визуализации результатов верификации."""

import json
from pathlib import Path

from flask import (
    Flask,
    abort,
    redirect,
    render_template,
    request,
    url_for,
)

from .models import FunctionReport


def create_app() -> Flask:
    """Создать и настроить Flask-приложение.

    Returns:
        Настроенный экземпляр Flask.
    """
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 2 * 1024 * 1024

    def prepare_report(report):
        """Подготовить отчёт для передачи HTML-шаблону.

        Args:
            report: Объект FunctionReport.

        Returns:
            Словарь с данными для отображения.
        """
        verdict = report.verdict.value

        verdict_info = {
            "proved": ("Доказано", "success"),
            "failed": ("Опровергнуто", "danger"),
            "unknown": ("Неизвестно", "warning"),
        }

        label, color = verdict_info[verdict]

        vcs = []
        for vc in report.vcs:
            vcs.append({
                "name": vc.name,
                "description": vc.description,
                "formula": vc.formula,
                "line": vc.line,
                "status": vc.status.value,
                "status_label": {
                    "proved": "Доказано",
                    "failed": "Провалено",
                    "unknown": "Неизвестно",
                }[vc.status.value],
                "counterexample": vc.counterexample,
                "reason": vc.reason,
            })

        failed_lines = {
            vc["line"]
            for vc in vcs
            if vc["status"] == "failed"
            and vc["line"] is not None
        }

        source_lines = [
            {
                "number": number,
                "code": line,
                "failed": number in failed_lines,
            }
            for number, line in enumerate(
                report.source.splitlines(), start=1
            )
        ]

        return {
            "function_name": report.function_name,
            "verdict": verdict,
            "verdict_label": label,
            "verdict_color": color,
            "vcs": vcs,
            "source_lines": source_lines,
            "message": report.message,
        }

    def parse_reports(data):
        """Преобразовать JSON-данные в список отчётов.

        Args:
            data: Словарь или список отчётов.

        Returns:
            Список подготовленных отчётов.
        """
        if isinstance(data, dict):
            functions = data.get("functions", [data])
        elif isinstance(data, list):
            functions = data
        else:
            raise ValueError("Неподдерживаемый формат JSON.")

        return [
            prepare_report(FunctionReport.from_dict(item))
            for item in functions
        ]

    @app.route("/")
    def index():
        """Отобразить главную страницу со списком функций."""
        return render_template("index.html", reports=[])

    @app.route("/report", methods=["POST"])
    def upload_report():
        """Загрузить JSON-отчёт и отобразить результаты."""
        uploaded_file = request.files.get("report")

        if not uploaded_file or not uploaded_file.filename:
            abort(400, description="Файл не выбран.")

        if not uploaded_file.filename.lower().endswith(".json"):
            abort(400, description="Поддерживаются только JSON-файлы.")

        try:
            data = json.loads(uploaded_file.read().decode("utf-8"))
            reports = parse_reports(data)
        except (UnicodeDecodeError, json.JSONDecodeError,
                ValueError, TypeError, KeyError) as error:
            abort(400, description=f"Ошибка обработки отчёта: {error}")

        return render_template("index.html", reports=reports)

    @app.route("/demo")
    def demo():
        """Показать демонстрационные результаты."""
        demo_path = (
            Path(__file__).resolve().parents[2]
            / "examples"
            / "demo_report.json"
        )

        if not demo_path.exists():
            abort(404, description="Демонстрационный отчёт не найден.")

        data = json.loads(demo_path.read_text(encoding="utf-8"))
        reports = parse_reports(data)

        return render_template("index.html", reports=reports)

    @app.route("/function/<int:function_id>")
    def function_details(function_id):
        """Открыть подробный отчёт по выбранной функции.

        Args:
            function_id: Индекс функции в демонстрационном отчёте.

        Returns:
            HTML-страницу с подробным результатом.
        """
        return redirect(url_for("demo"))

    return app
