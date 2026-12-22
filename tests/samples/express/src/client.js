export async function loadOrders() {
  const response = await fetch('/api/orders');
  return response.json();
}

export async function deleteOrder(id) {
  await fetch(`/api/orders/${id}`, { method: 'DELETE' });
}
