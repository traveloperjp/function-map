"use client";
import Link from "next/link";
import { useCart } from "@/stores/cart";

export function Header() {
  const count = useCart((state) => state.countItems());
  return (
    <header>
      <Link href="/orders">注文 {count}</Link>
    </header>
  );
}
