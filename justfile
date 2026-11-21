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

# Run the fast commit check; the commit hook runs this
test-commit:
    @just -f ~/ai-review-ci/justfiles/python.just -d . test-commit

# Run the fast push check; the push hook runs this
test-push:
    @just -f ~/ai-review-ci/justfiles/python.just -d . test-push
