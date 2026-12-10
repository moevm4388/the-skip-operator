from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import ParseError, parse, program_to_dict


def main() -> int:
    cli = argparse.ArgumentParser(
        description="Парсер аннотированного алгоритмического языка"
    )
    cli.add_argument(
        "file",
        nargs="?",
        type=Path,
        help="Путь к исходному файлу",
    )
    args = cli.parse_args()

    try:
        if args.file is not None:
            source = args.file.read_text(encoding="utf-8")
        else:
            source = sys.stdin.read()
    except OSError as exc:
        print(f"Не удалось прочитать файл: {exc}", file=sys.stderr)
        return 2

    try:
        ast = parse(source)
    except ParseError as exc:
        print("Обнаружены ошибки парсинга:", file=sys.stderr)
        for issue in exc.issues:
            print(
                f"{issue.code}: {issue.message} "
                f"(строка {issue.span.line}, столбец {issue.span.column}, "
                f"символы [{issue.span.start}, {issue.span.end}))",
                file=sys.stderr,
            )
        return 1

    print(
        json.dumps(
            program_to_dict(ast),
            ensure_ascii=False,
            indent=2,
            default=lambda value: vars(value),
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
