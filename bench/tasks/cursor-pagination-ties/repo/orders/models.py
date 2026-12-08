from dataclasses import dataclass


@dataclass(frozen=True)
class Order:
    id: int
    created_at: int  # unix seconds
    total: int  # cents
