"""注文のAPI。"""
from fastapi import Depends, FastAPI

from . import mailer
from .orders import Order, OrderService
from .store import JsonStore

app = FastAPI()


def get_service() -> OrderService:
    return OrderService(JsonStore("orders.json"))


@app.get("/orders")
async def list_orders(service: OrderService = Depends(get_service)):
    return [{"id": order.id, "total": order.total} for order in service.find_recent()]


@app.post("/orders")
async def create_order(draft: dict, service: OrderService = Depends(get_service)):
    order = service.place(Order.parse(draft))
    mailer.send_receipt(order)
    return {"text": f"合計は{order.total}円"}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app)
    print(get_service().find_recent())
