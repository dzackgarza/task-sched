
[private]
default:
    @just --list

[private]
setup:
    uv sync

[private]
test:
    pytest tests/ -v

[private]
typecheck:
    mypy src/

[private]
lint:
    ruff check src/

[private]
format:
    ruff format src/

[private]
check: lint typecheck test
    @echo "All checks passed"

[private]
install:
    uv pip install -e .

[private]
test-commit:
    @just -f ~/ai-review-ci/justfiles/python.just -d . test-commit

[private]
test-push:
    @just -f ~/ai-review-ci/justfiles/python.just -d . test-push

[doc("Run one test file or an exact case in that file.")]
test-file file case="":
    @ai-test-focus --runner pytest --file {{quote(file)}} {{if case == "" { "" } else { "--case " + quote(case) }}}

[private]
test-ci: check
