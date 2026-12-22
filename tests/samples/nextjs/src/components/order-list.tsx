"use client";
import { memo, useCallback } from "react";
import { useRouter } from "next/navigation";
import { useOrders } from "@/hooks/use-orders";
import type { Order } from "@/lib/orders";
import { formatPrice } from "@/lib/format";

type Props = { initialOrders: Order[] };

export function OrderList({ initialOrders }: Props) {
  const router = useRouter();
  const { orders, createOrder, reload } = useOrders(initialOrders);

  const handleSelect = useCallback((id: string) => {
    router.push(`/orders/${id}`);
  }, [router]);

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault();
    await createOrder({ name: "新しい注文" });
  }

  return (
    <form onSubmit={handleSubmit}>
      <button type="button" onClick={() => reload()}>更新</button>
      {orders.map((order) => (
        <OrderRow key={order.id} order={order} onSelect={handleSelect} />
      ))}
    </form>
  );
}

const OrderRow = memo(function OrderRow({ order, onSelect }: { order: Order; onSelect: (id: string) => void }) {
  return (
    <li>
      <button onClick={() => onSelect(order.id)}>{formatPrice(order.price)}</button>
    </li>
  );
});
