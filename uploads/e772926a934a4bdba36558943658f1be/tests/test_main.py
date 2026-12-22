from main import apply_discount, calculate_total, is_even


def test_calculate_total_basic():
    assert calculate_total(100, 5) == 500


def test_calculate_total_zero_quantity():
    assert calculate_total(100, 0) == 0


def test_apply_discount():
    assert apply_discount(200, 10) == 180


def test_apply_full_discount():
    assert apply_discount(200, 100) == 0


def test_is_even_true():
    assert is_even(8) is True


def test_is_even_false():
    assert is_even(7) is False
