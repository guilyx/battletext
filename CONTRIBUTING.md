# Contributing

Thanks for looking. Small, focused PRs are easiest to review.

## Setup

```bash
uv sync          # Python 3.12+, installs the dev tools too
uv run fray      # play
```

## Before you open a PR

```bash
uv run ruff check . && uv run ruff format --check .
uv run mypy
uv run pytest
uv run python -m fray.balance --games 400   # if you touched numbers in content.py
```

## Where things go

- Rules and numbers: `src/fray/engine/` (no I/O: no `print`, no `input`, no Textual).
- Screens and widgets: `src/fray/tui/`.
- A new class: add a `ClassDef` in `engine/content.py`, then rerun the balance check and update the README matrix.
- Every bug fix gets a test that fails without the fix.
