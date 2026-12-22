from fastapi import FastAPI

from app import orders
from app.legacy import blueprint

app = FastAPI()
app.include_router(orders.router, prefix="/api")


@app.get("/health")
async def show_health():
    return describe_health()


def describe_health():
    return {"status": "ok"}
