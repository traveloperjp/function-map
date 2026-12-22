import { OrderList } from "@/components/order-list";
import { fetchOrders } from "@/lib/orders";

export default async function OrdersPage() {
  const orders = await fetchOrders();
  return <OrderList initialOrders={orders} />;
}
