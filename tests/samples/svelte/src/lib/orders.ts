export async function addOrder(price: number) {
  return save({ id: 1, price });
}

function save(order: { id: number; price: number }) {
  return order;
}

export const formatPrice = (price: number) => `${price}円`;
