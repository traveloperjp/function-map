const orders = new Map();

export const findAll = async () => [...orders.values()];
export const find = async (id) => orders.get(id);
export async function add(order) {
  orders.set(createId(), order);
  return order;
}
export async function remove(id) {
  orders.delete(id);
}
function createId() {
  return crypto.randomUUID();
}
