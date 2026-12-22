import { NextResponse } from "next/server";
import { withAuth } from "@/lib/auth";
import { fetchOrders, saveOrder } from "@/lib/orders";

export async function GET() {
  return NextResponse.json(await fetchOrders());
}

export const POST = withAuth(async (request: Request) => {
  const draft = await request.json();
  return NextResponse.json(await saveOrder(draft));
});
