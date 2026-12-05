# ДЗ 6. Статический анализ и CI

## Локальный запуск в WSL

Нужны Python 3.12 и Java 17 для системных тестов. Команды запускаются из корня проекта.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt -r requirements-analysis.txt
python scripts/run_checks.py
```

Скрипт последовательно запускает Black, Flake8, проверку сложности, Pyrefly, Vulture, Bandit и pytest. В папке `checks-ci` он сохраняет Markdown-отчёт и отдельный журнал с командой, выводом и кодом завершения каждой проверки. Другой путь можно задать через `--output-dir`. Если хотя бы одна проверка завершилась с ошибкой, скрипт возвращает код `1` после записи отчёта.

В системных тестах скрипт использует приложенный Java-сервер на `127.0.0.1:7000`. Порт должен быть свободен. Фикстура создаёт временную БД и закрывает свой процесс после тестов.

## GitHub Actions

Файл `.github/workflows/static-analysis.yml` запускает ту же цепочку на `push` и `pull_request`. Отчёт появляется в сводке запуска и в артефакте вместе с отдельными журналами. Ненулевой код проверки отражается в статусе задания. [Синтаксис workflow](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax) · [Сводка запуска](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-commands#adding-a-job-summary)

Для сравнения сохранены [вывод до исправлений](baseline-before/summary.md), [результаты после исправлений](checks-after/results.tsv) и [описание правок](stage2-notes.md). Дополнительные прогоны Vulture и Bandit по тестам записаны отдельно в этих журналах.
