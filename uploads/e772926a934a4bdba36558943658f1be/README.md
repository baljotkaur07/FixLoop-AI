# FixLoop AI Demo Project

A small Python project for testing FixLoop AI's upload, analysis, test execution,
and repair suggestion workflow.

The `calculate_total` function intentionally contains a bug: it adds price and
quantity instead of multiplying them. The test suite should therefore report
failures for the two `calculate_total` tests while the other four tests pass.

Run from this directory:

```bash
python -m pytest -q
```
