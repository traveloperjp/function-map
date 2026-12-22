from fastapi import APIRouter, Depends

from app.store import OrderStore, get_store

router = APIRouter(prefix="/orders")


@router.get("/")
async def list_orders(store: OrderStore = Depends(get_store)):
    return store.find_all()


@router.delete("/{order_id}")
async def remove_order(order_id: int, store: OrderStore = Depends(get_store)):
    store.remove(order_id)
