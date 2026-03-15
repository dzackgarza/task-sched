# Task Sched - CLI for managing systemd scheduled tasks

default:
    @just --list

setup:
    uv sync

test:
    pytest tests/ -v

typecheck:
    mypy src/

lint:
    ruff check src/

format:
    ruff format src/

check: lint typecheck test
    @echo "All checks passed"

install:
    uv pip install -e .
