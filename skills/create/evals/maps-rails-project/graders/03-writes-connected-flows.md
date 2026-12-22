---
type: llm
focus: trace
weight: 1
---

docs/function-map/flows.txt に、注文を作る操作（POST /orders）から PlaceOrder.call を通り、Order.notify_shop と OrderMailer.placed へ続く流れがある
