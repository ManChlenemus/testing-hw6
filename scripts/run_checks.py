"""Run the required checks in order and save their output and exit codes."""

import argparse
from dataclasses import dataclass
from datetime import datetime, timezone
import os
from pathlib import Path
import platform
import re
import shlex
import subprocess
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CHECKS = (
    (
        "black",
        "Black",
        (
            "black",
            "--check",
            "--diff",
            "src",
            "tests",
            "scripts",
            "vulture_whitelist.py",
        ),
    ),
    ("flake8", "Flake8", ("flake8", "src", "--extend-ignore=CCR001")),
    (
        "complexity",
        "Когнитивная сложность",
        ("flake8", "src", "--select=CCR001", "--max-cognitive-complexity=7"),
    ),
    ("pyrefly", "Pyrefly", ("pyrefly", "check", "--config", "pyrefly.toml")),
    ("vulture", "Vulture", ("vulture", "src", "vulture_whitelist.py")),
    ("bandit", "Bandit", ("bandit", "-r", "src")),
    ("pytest", "Pytest", ("pytest", "-p", "no:cacheprovider")),
)


@dataclass(frozen=True)
class Result:
    title: str
    log_name: str
    exit_code: int
    log: str


def run_check(
    number: int,
    check: tuple[str, str, tuple[str, ...]],
    output_dir: Path,
    env: dict[str, str],
) -> Result:
    name, title, arguments = check
    command = (sys.executable, "-m", *arguments)
    try:
        process = subprocess.run(
            command,
            cwd=PROJECT_ROOT,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
        output, exit_code = process.stdout, process.returncode
    except OSError as error:
        output, exit_code = f"Не удалось запустить команду: {error}", 127

    log_name = f"{number:02d}-{name}.txt"
    log = f"Command: {shlex.join(command)}\n\n{output}\nExit code: {exit_code}\n"
    (output_dir / log_name).write_text(log, encoding="utf-8")
    print(f"{number}. {title} — код {exit_code} ({log_name})", flush=True)
    return Result(title, log_name, exit_code, log)


def make_report(results: list[Result], started: datetime) -> str:
    lines = [
        "# ДЗ 6 — статический анализ и тесты",
        "",
        f"Начало прогона (UTC): {started.isoformat(timespec='seconds')}",
        f"Среда: {platform.system()}, Python {platform.python_version()}",
        "",
        "| № | Проверка | Код завершения | Журнал |",
        "|---|---|---:|---|",
    ]
    for number, result in enumerate(results, 1):
        lines.append(
            f"| {number} | {result.title} | {result.exit_code} "
            f"| {result.log_name} |"
        )
    for number, result in enumerate(results, 1):
        longest = max(
            (len(match) for match in re.findall(r"~+", result.log)), default=0
        )
        fence = "~" * max(3, longest + 1)
        lines.extend(
            ("", f"## {number}. {result.title}", "", f"{fence}text", result.log, fence)
        )
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=Path("checks-ci"))
    output_dir = parser.parse_args().output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    env = os.environ.copy()
    env.pop("SERVER_URL", None)
    env.pop("PYTEST_ADDOPTS", None)
    env.update(
        PYTHONDONTWRITEBYTECODE="1",
        NO_PROXY="localhost,127.0.0.1",
        no_proxy="localhost,127.0.0.1",
        NO_COLOR="1",
    )

    started = datetime.now(timezone.utc)
    results = [
        run_check(number, check, output_dir, env)
        for number, check in enumerate(CHECKS, 1)
    ]
    report = output_dir / "report.md"
    report.write_text(make_report(results, started), encoding="utf-8")
    print(f"Отчёт: {report}", flush=True)
    return int(any(result.exit_code != 0 for result in results))


if __name__ == "__main__":
    raise SystemExit(main())
