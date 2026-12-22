import { OrderRepository, type Store } from "./order-repository";
import { MemoryStore } from "./memory-store";

export type Order = { id: string; name: string; price: number };

const store: Store = new MemoryStore();
export const repository = new OrderRepository(store);

export async function fetchOrders(): Promise<Order[]> {
  return repository.findAll();
}

export async function findOrder(id: string): Promise<Order | null> {
  const orders = await fetchOrders();
  return orders.find((order) => order.id === id) ?? null;
}

export async function saveOrder(draft: { name: string }) {
  const order: Order = { id: crypto.randomUUID(), name: draft.name, price: 0 };
  await repository.add(order);
  return order;
}
