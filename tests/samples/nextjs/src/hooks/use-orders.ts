import { useState } from "react";
import type { Order } from "@/lib/orders";

export function useOrders(initialOrders: Order[]) {
  const [orders, setOrders] = useState<Order[]>(initialOrders);

  const reload = async () => {
    const response = await fetch("/api/orders");
    setOrders(await response.json());
  };

  const createOrder = async (draft: { name: string }) => {
    await fetch("/api/orders", { method: "POST", body: JSON.stringify(draft) });
    await reload();
  };

  const deleteOrder = async (id: string) => {
    await fetch(`/api/orders/${id}`, { method: "DELETE" });
  };

  return { orders, createOrder, deleteOrder, reload };
}
