class OrderStore:
    def __init__(self):
        self.orders = {}

    def find_all(self):
        return list(self.orders.values())

    def remove(self, order_id):
        self.orders.pop(order_id, None)


def get_store() -> OrderStore:
    return OrderStore()
