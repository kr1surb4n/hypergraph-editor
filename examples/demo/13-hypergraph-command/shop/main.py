"""A very small shop."""

from basket import Basket

basket = Basket()
basket.add("apple")
basket.add("coffee")
print(f"to pay: {basket.total():.2f}")
