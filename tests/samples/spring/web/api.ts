export const loadOrders = () => fetch('/api/orders').then((response) => response.json());
export const loadOrder = (id: number) => fetch(`/api/orders/${id}`);
export const addOrder = (order: object) => fetch('/api/orders', { method: 'POST', body: JSON.stringify(order) });
