import type { Store } from "./order-repository";

export class MemoryStore implements Store {
  #texts = new Map<string, string>();

  async read(key: string) {
    return this.#texts.get(key) ?? null;
  }

  async write(key: string, text: string) {
    this.#texts.set(key, text);
  }
}
