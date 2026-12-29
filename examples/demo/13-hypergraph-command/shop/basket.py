"""What somebody wants to buy."""

from prices import price_of


class Basket:
    def __init__(self):
        self.names = []

    def add(self, name):
        self.names.append(name)

    def total(self):
        return sum(price_of(name) for name in self.names)
