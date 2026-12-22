from dataclasses import dataclass, field

from .store import Store


@dataclass
class Order:
    id: str
    prices: list[int] = field(default_factory=list)

    @property
    def total(self) -> int:
        """合計金額を返す。"""
        return sum(self.prices)

    @classmethod
    def parse(cls, fields: dict) -> "Order":
        return cls(fields["id"], [_to_price(text) for text in fields["prices"]])


def _to_price(text: str) -> int:
    return int(text)


class OrderService:
    def __init__(self, store: Store) -> None:
        self._store = store

    def find_recent(self) -> list[Order]:
        orders = self._store.load()
        return sorted(orders, key=lambda order: order.total)[-10:]

    def place(self, order: Order) -> Order:
        self._store.save([*self.find_recent(), order])
        return order
