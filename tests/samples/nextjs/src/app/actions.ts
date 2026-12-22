"use server";
import { redirect } from "next/navigation";
import { repository } from "@/lib/orders";

export async function cancelOrder(id: string) {
  await repository.remove(id);
  redirect("/orders");
}
