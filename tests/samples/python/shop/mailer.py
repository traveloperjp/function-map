def send_receipt(order) -> None:
    text = build_text(order)
    print(text)


def build_text(order) -> str:
    return f"ご注文ありがとうございます: {order.id}"
