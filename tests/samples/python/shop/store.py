from __future__ import annotations

import json
from pathlib import Path
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from .orders import Order


class Store(Protocol):
    def load(self) -> list[Order]: ...

    def save(self, orders: list[Order]) -> None: ...


class JsonStore(Store):
    def __init__(self, path: str) -> None:
        self._path = Path(path)

    def load(self) -> list[Order]:
        from .orders import Order

        return [Order.parse(row) for row in self._read_rows()]

    def save(self, orders: list[Order]) -> None:
        self._path.write_text(json.dumps([order.id for order in orders]))

    def _read_rows(self) -> list[dict]:
        return json.loads(self._path.read_text())
