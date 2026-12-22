import { repository } from "@/lib/orders";

export async function DELETE(_request: Request, { params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  await repository.remove(id);
  return new Response(null, { status: 204 });
}
