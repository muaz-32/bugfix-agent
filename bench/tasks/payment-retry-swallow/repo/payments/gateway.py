"""Client for the payment provider."""
from .retry import retrying


class Gateway:
    def __init__(self, transport):
        self._transport = transport  # callable(amount) -> receipt id

    @retrying(attempts=3)
    def charge(self, amount: float) -> str:
        if amount <= 0:
            raise ValueError("amount must be positive")
        return self._transport(amount)
