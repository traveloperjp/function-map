import { ref } from "vue";

export function useOrders() {
  const orders = ref([]);

  async function loadOrders() {
    const response = await fetch("/api/orders");
    orders.value = await response.json();
  }

  const removeOrder = async (id) => {
    await fetch(`/api/orders/${id}`, { method: "DELETE" });
    await loadOrders();
  };

  return { orders, loadOrders, removeOrder };
}
