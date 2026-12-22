# FixLoop Demo Project

A small Python project created to test FixLoop AI.

## Contents
- `main.py`: sample functions
- `tests/test_main.py`: pytest tests

## Run tests
```bash
python -m pytest -q
```

## Expected result
Most tests should pass. `test_calculate_total` is intentionally expected to fail
because the function currently adds price and quantity instead of multiplying them.
