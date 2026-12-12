# Эталонные тесты верификатора

В [каталоге тестов](verdict_cases.json) собраны 11 программ. Для каждой указаны путь к файлу, ожидаемый вердикт и пояснение. Ожидаем 7 `Proved` и 4 `Failed`.

| Программы | Ожидаемый результат |
|---|---|
| [gcd](../examples/gcd/), [derivative](../examples/derivative/), [simplify](../examples/simplify/) | Для каждой пары `correct.avp` — `Proved`, `incorrect.avp` — `Failed` |
| [Пустой цикл](cases/while_false.avp), [вложенные циклы](cases/nested_loops.avp), [недостижимый код](cases/assume_false.avp) | `Proved` |
| [Булево ветвление](cases/boolean_correct.avp) | `Proved` |
| [Ошибочное присваивание](cases/boolean_incorrect.avp) | `Failed` |

## Проверка разбора на main

Выполните команды в PowerShell из корня проекта, где находятся `src`, `examples` и `tests`. Нужен Python 3.11 или новее.

~~~powershell
python -m pip install pytest
$env:PYTHONPATH = 'src'
$env:PYTHONDONTWRITEBYTECODE = '1'
python -m pytest -v -p no:cacheprovider tests/test_parse_examples.py
~~~

Ожидаемый итог — `11 passed`. Это означает, что парсер построил синтаксическое дерево для каждого файла. Правильность программ проверяется отдельно.

## Что осталось проверить

На коммите `main` `e60d21a` в `validator/vc.py` есть только интерфейс генератора условий корректности (VC). Для запуска [тестов вердиктов](test_verdict.py) нужны [Z3-адаптер из PR №5](https://github.com/moevm4388/the-skip-operator/pull/5) и [реализация VCGenerator из PR №6](https://github.com/moevm4388/the-skip-operator/pull/6). Без модуля `z3_adapter` общий запуск pytest остановится при сборе тестов.

После локального объединения PR нужно проверить вердикты всех 11 программ. Для каждого `Failed` повторяем вычисление на входных данных из модели и проверяем нарушение постусловия. Например, для ошибочного `gcd` на входе (0, 0) результат равен нулю, хотя требуется положительное число.

Отдельно проверяем сохранение причины `Unknown` и сравниваем ответы Z3 с полным перебором входов на 100 сгенерированных булевых программах. Сравнение с собственным решателем команды запланировано после его подключения.