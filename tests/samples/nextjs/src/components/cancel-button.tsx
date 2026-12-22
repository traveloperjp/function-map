"use client";
import { cancelOrder } from "@/app/actions";

export const CancelButton = ({ id }: { id: string }) => (
  <form action={cancelOrder.bind(null, id)}>
    <button>取り消す</button>
  </form>
);
