import type { Order } from "./orders";

export interface Store {
  read(key: string): Promise<string | null>;
  write(key: string, text: string): Promise<void>;
}

export class OrderRepository {
  constructor(private readonly store: Store) {}

  async findAll(): Promise<Order[]> {
    return JSON.parse((await this.store.read("orders")) ?? "[]");
  }

  async add(order: Order) {
    const orders = await this.findAll();
    await this.save([...orders, order]);
  }

  async remove(id: string) {
    const orders = await this.findAll();
    await this.save(orders.filter((order) => order.id !== id));
  }

  private async save(orders: Order[]) {
    await this.store.write("orders", JSON.stringify(orders));
  }
}
