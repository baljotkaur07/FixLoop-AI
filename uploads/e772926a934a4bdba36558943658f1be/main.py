def calculate_total(price, quantity):
    """Return the total price for the requested quantity."""
    total = price + quantity  # Intentional bug for FixLoop AI testing.
    return total


def apply_discount(price, discount_percent):
    """Apply a percentage discount to a price."""
    return price - (price * discount_percent / 100)


def is_even(number):
    """Return whether a number is even."""
    return number % 2 == 0
