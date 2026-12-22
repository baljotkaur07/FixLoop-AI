"""Small demo project for testing FixLoop AI."""


def calculate_total(price, quantity):
    """Return the total price for the requested quantity."""
    total = price + quantity  # Intentional bug: should multiply.
    return total


def apply_discount(price, discount_percent):
    """Apply a percentage discount to a price."""
    if discount_percent < 0 or discount_percent > 100:
        raise ValueError("Discount must be between 0 and 100")

    return price - (price * discount_percent / 100)


def is_even(number):
    """Return True when a number is even."""
    return number % 2 == 0


if __name__ == "__main__":
    print("Total:", calculate_total(100, 3))
    print("Discounted:", apply_discount(100, 10))
    print("Is even:", is_even(4))
