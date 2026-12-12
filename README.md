# Static analysis assignment

Репозиторий содержит клиент для учебного сервиса счетов, его тесты и набор
проверок качества кода. Цель работы — найти проблемы статическими
анализаторами, исправить их и сделать проверку воспроизводимой в GitHub
Actions.

## Требования

- Python 3.12;
- Java 17 для двух системных тестов: приложенный `HomeTask04Java.jar`
  скомпилирован для Java 17;
- `pip`.

## Локальный запуск

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt -r requirements-dev.txt

black --check --diff --no-cache src tests
flake8 src tests --extend-ignore=CCR001
flake8 src --max-cognitive-complexity=7 --select=CCR001
pyrefly check
vulture src vulture_whitelist.py
bandit -r src
pytest -q
```

Набор unit/regression-тестов без Java-сервера можно запустить отдельно:

```bash
pytest -q -m "not system"
```

Системные тесты помечены `system`; для них требуется Java 17:

```bash
pytest -q -m system
```

## Что проверяет CI

Workflow `.github/workflows/static-analysis.yml` запускает Black, Flake8,
проверку когнитивной сложности, Pyrefly, Vulture, Bandit, unit/regression
тесты и оба системных теста с приложенным Java-сервером. Java 17 задаётся в
workflow; те же версии указаны в `.python-version` и `.java-version`. Вывод
каждой команды записывается в artifact `static-analysis-report`, в том числе
если одна из проверок завершилась ошибкой. Job завершается ошибкой, если
завершилась ошибкой хотя бы одна проверка.

## Транспортная политика

Внешние API-адреса должны использовать HTTPS. `ApiClient` отклоняет
`http://` для внешних хостов; HTTP разрешён только для loopback-адресов
`localhost`, `127.0.0.1` и `::1`. Это исключение нужно приложенному
Java-серверу, который системные тесты запускают локально. Код не заявляет,
что TLS используется для такого локального HTTP-соединения.

Black и обычный Flake8 проверяют и `src`, и `tests`. Проверка когнитивной
сложности, Pyrefly, Vulture и Bandit анализируют только `src`: их цель в этой
работе — поставляемый клиентский код; тесты дополнительно исполняет pytest.
Flake8 игнорирует `E203` и `E501`, так как они конфликтуют с форматированием
Black. Для исторических тестовых фикстур игнорируются только `F401`, `F541` и
`F841`; остальные правила Flake8 применяются к тестам.

## Содержимое

- `src/` — исходный код клиента;
- `tests/` — unit- и системные тесты;
- `ANALYTICAL_REPORT.md` — анализ найденных проблем и принятых исправлений;
- `vulture_whitelist.py` — публичные элементы API, используемые динамически.
