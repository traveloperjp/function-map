import { create } from "zustand";

type CartState = { items: string[]; addItem: (id: string) => void; countItems: () => number };

export const useCart = create<CartState>((set, get) => ({
  items: [],
  addItem: (id) => set((state) => ({ items: [...state.items, normalizeId(id)] })),
  countItems: () => get().items.length,
}));

function normalizeId(id: string) {
  return id.trim();
}
