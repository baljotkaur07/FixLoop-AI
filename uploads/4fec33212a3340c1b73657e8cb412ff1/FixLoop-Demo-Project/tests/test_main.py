import pytest

from main import calculate_total, apply_discount, is_even


def test_calculate_total():
    assert calculate_total(100, 3) == 300


def test_apply_discount():
    assert apply_discount(100, 10) == 90


def test_invalid_discount():
    with pytest.raises(ValueError):
        apply_discount(100, 120)


@pytest.mark.parametrize("number", [2, 4, 8, 10])
def test_is_even(number):
    assert is_even(number) is True


@pytest.mark.parametrize("number", [1, 3, 7])
def test_is_odd_numbers_are_not_even(number):
    assert is_even(number) is False
