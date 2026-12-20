$ErrorActionPreference = "Stop"
# Preserve the archived advisor-report script as historical evidence.
uv run ruff check --extend-exclude reports/advisor_2026-11-26/build_charts.py .
uv run ruff format --check --extend-exclude reports/advisor_2026-11-26/build_charts.py .
uv run mypy src/adaptive_lad
uv run adaptive-lad validate-configs
uv run pytest --cov=adaptive_lad --cov-report=term-missing
