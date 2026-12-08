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

black --check --diff --no-cache src
flake8 src --extend-ignore=CCR001
flake8 src --max-cognitive-complexity=7 --select=CCR001
pyrefly check
vulture src vulture_whitelist.py
bandit -r src
pytest -q
```

Основной набор CI не зависит от Java-сервера и запускается так:

```bash
pytest -q -m "not system"
```

Системные тесты помечены `system`; запускайте их отдельно только при доступной
Java 17:

```bash
pytest -q -m system
```

## Что проверяет CI

Workflow `.github/workflows/static-analysis.yml` запускает Black, Flake8,
проверку когнитивной сложности, Pyrefly, Vulture, Bandit и unit/regression
тесты. Системные тесты с Java-сервером отделены маркером `system`, поскольку
они проверяют внешний процесс, а не статический анализ. Вывод всех команд
записывается в artifact `static-analysis-report`, в том числе если одна из
проверок завершилась ошибкой.

## Содержимое

- `src/` — исходный код клиента;
- `tests/` — unit- и системные тесты;
- `ANALYTICAL_REPORT.md` — анализ найденных проблем и принятых исправлений;
- `vulture_whitelist.py` — публичные элементы API, используемые динамически.
