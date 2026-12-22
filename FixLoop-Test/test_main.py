
from main import calculate_total


def test_calculate_total():
    result = calculate_total(100, 5)
    assert result == 500


def test_zero_quantity():
    result = calculate_total(100, 0)
    assert result == 0
