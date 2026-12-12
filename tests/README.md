# Тестирование верификатора

В [verdict_cases.json](verdict_cases.json) собраны 11 программ с ожидаемыми вердиктами (7 `Proved`, 4 `Failed`). Шесть примеров взяты из [examples](../examples/). В [cases](cases/) лежат тесты на циклы, `assume false` и булевы выражения.

## Запуск

Команды для PowerShell выполняются из корня проекта. Нужен Python 3.11 или новее.

На `main` (`e60d21a`) можно проверить, что парсер разбирает все 11 программ.

~~~powershell
python -m pip install pytest
$env:PYTHONPATH = 'src'
$env:PYTHONDONTWRITEBYTECODE = '1'
python -m pytest -v -p no:cacheprovider tests/test_parse_examples.py
~~~

Для проверки вердиктов нужны [Z3-адаптер из PR №5](https://github.com/moevm4388/the-skip-operator/pull/5) и [генератор условий корректности из PR №6](https://github.com/moevm4388/the-skip-operator/pull/6). Пока оба PR открыты, их можно объединить в отдельной ветке. Начните с ветки, в которой уже закоммичены тесты.

~~~powershell
git fetch origin refs/pull/5/head:refs/remotes/pr/5 refs/pull/6/head:refs/remotes/pr/6
git switch -c local/integration-tests
git merge --no-edit 26b08ed
git merge --no-edit b8e30e2
~~~

Если ветка уже готова, перейдите в неё командой `git switch local/integration-tests`. Для полного прогона выполните следующие команды.

~~~powershell
python -m pip install pytest==9.2.0 z3-solver==5.5.0.0
$env:PYTHONPATH = 'src'
$env:PYTHONDONTWRITEBYTECODE = '1'
python -m pytest -p no:cacheprovider -q -s --tb=line
~~~

Чтобы увидеть только вердикты и контрпримеры для 11 программ, запустите один тест.

~~~powershell
python -m pytest -v -s -p no:cacheprovider tests/test_verdict.py::test_verdict
~~~

## Результаты 12 декабря 2026 года

Полный прогон на Windows с Python 3.14.2 дал **319 passed, 8 failed**. Все 11 программ прошли разбор. Проверку вердикта прошли три программы. Для двух из них тест подтвердил контрпример.

| Программа | Ожидали | Получили | Что показал тест |
|---|---|---|---|
| gcd, корректная | Proved | Unknown | Адаптер не поддерживает `is_int` |
| gcd, ошибочная | Failed | Failed | При `a = b = 0` результат равен нулю, хотя требуется `result > 0` |
| derivative, корректная | Proved | SemanticError | Валидатор не распознал `k` в `forall` |
| derivative, ошибочная | Failed | SemanticError | Та же ошибка до вызова Z3 |
| simplify, корректная | Proved | Failed | Контрпример не подтвердился на входе `-1/1` |
| simplify, ошибочная | Failed | Failed | Контрпример не подтвердился на входе `-2/1` |
| while false | Proved | AttributeError | Валидатор попытался обработать отсутствующий `variant` |
| Вложенные циклы | Proved | AttributeError | Та же ошибка при отсутствии `variant` |
| assume false | Proved | Unknown | Адаптер не поддерживает `is_int` |
| Булева, корректная | Proved | Proved | Результат совпал с `flag1 && flag2` |
| Булева, ошибочная | Failed | Failed | Оба флага ложны, программа вернула `true` |

## Почему тест может упасть при ожидаемом Failed

В [test_verdict.py](test_verdict.py) функция `refutes` повторяет вычисления на входных данных из модели Z3. Подходит любой вход, на котором программа нарушает постусловие.

Например, ошибочная версия `simplify` сокращает только числитель. Из `2/4` получается `1/4`, и значение дроби меняется. На входе `-2/1`, который вернул Z3, НОД равен единице. Дробь остаётся прежней и удовлетворяет постусловию. Поэтому тест отклонил контрпример.

В отдельном прогоне корректной версии на входе `-2/1` модель содержала `new_n_0 = -2`, `new_d_0 = 1` и `result_0 = 0/0`. Стоит проверить, как адаптер кодирует присваивание дроби и ограничения на знаменатель.

## Особенности примеров

Для `gcd` вход `(0, 0)` допустим в ошибочной версии. Валидатор задаёт для `nat` ограничение `>= 0`. Для `derivative` проверили оба написания функции. Парсер и адаптер принимают и `set_coeff` из примеров, и `set_coef` из ADR 02.

## Дополнительные проверки

Адаптер сохраняет причину `Unknown`. Если хотя бы одно условие опровергнуто, итоговый вердикт будет `Failed`, даже если для другого условия получен `Unknown`.

На всех 100 сгенерированных булевых программах ответы Z3 совпали с полным перебором четырёх комбинаций входов. Номер теста задаёт seed генератора. Сравнение с собственным решателем команды пока не проводилось.
