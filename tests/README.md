# Тесты верификатора

Запускайте команды из корня проекта. Понадобятся Python 3.11+ и `uv`.

## Windows (PowerShell)

~~~powershell
$env:PYTHONPATH = 'src'
uv run --no-project --with pytest --with z3-solver python -m pytest -q -rs
~~~

## Linux (bash)

~~~bash
export PYTHONPATH=src
uv run --no-project --with pytest --with z3-solver python -m pytest -q -rs
~~~

Для проверки вердиктов нужны реализация `VCGenerator` и модуль `src/z3_adapter`. Если адаптера нет, pytest пропускает модуль с тестами вердиктов. Разбор программ можно проверить отдельно.

## Как запустить часть тестов

После настройки `PYTHONPATH` команды одинаковы для обеих систем.

~~~sh
# Разбор всех примеров
uv run --no-project --with pytest python -m pytest -q tests/test_parse_examples.py

# Вердикты и контрпримеры для 11 эталонных программ
uv run --no-project --with pytest --with z3-solver python -m pytest -vs tests/test_verdict.py::test_verdict

# Варианты циклов
uv run --no-project --with pytest --with z3-solver python -m pytest -v tests/test_verdict.py::test_loop_variant
~~~

## Что проверяем

В [каталоге](verdict_cases.json) указаны ожидаемые вердикты для шести программ из [examples](../examples/) и пяти из [cases](cases/). Для `Failed` тест проверяет, что на входных данных из модели нарушается постусловие. Разные контрпримеры допустимы. Обработку `Unknown` проверяем отдельно.

Для 100 сгенерированных булевых программ сравниваем ответ Z3 с полным перебором четырёх комбинаций входов. Номер теста задаёт seed генератора.

### Вариант цикла

В начале каждой итерации вариант должен быть целым и неотрицательным. За итерацию он должен строго уменьшиться.

| Программа | Ожидаем | Почему |
|---|---|---|
| [variant_integer](cases/variant_integer.avp) | Proved | Счётчик `n` уменьшается с 1 до 0. |
| [variant_half](cases/variant_half.avp) | Failed | Цикл тот же, но при `n = 1` вариант `n / 2` равен 1/2. |
| [variant_reciprocal](cases/variant_reciprocal.avp) | Failed | При `n = 2, 3, 4, …` вариант `frac(1, n)` убывает, но условие `n > 0` всегда истинно. |
