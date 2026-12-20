# Quality gate

The maintenance branch must pass the following checks before it is merged into `main`:

1. Install the project and development dependencies with `pip install -e ".[dev]"`.
2. Compile all Python modules and tests with `python -m compileall -q src tests`.
3. Run Ruff against application code and tests with `ruff check src tests`.
4. Run the complete test suite with `pytest`.

A failed check blocks the merge. Fix the underlying issue and rerun the full workflow; do not bypass the check or merge a failing build.
