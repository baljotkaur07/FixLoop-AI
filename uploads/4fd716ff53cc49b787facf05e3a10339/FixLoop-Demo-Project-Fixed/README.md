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
One test is intentionally expected to fail because `calculate_total`
adds price and quantity instead of multiplying them.
