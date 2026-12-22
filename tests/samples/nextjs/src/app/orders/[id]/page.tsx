import { notFound } from "next/navigation";
import { findOrder } from "@/lib/orders";
import { formatPrice } from "@/lib/format";
import { CancelButton } from "@/components/cancel-button";

type Props = { params: Promise<{ id: string }> };

export async function generateMetadata({ params }: Props) {
  const order = await findOrder((await params).id);
  return { title: order?.name };
}

const OrderPage = async ({ params }: Props) => {
  const { id } = await params;
  const order = await findOrder(id);
  if (!order) notFound();
  return (
    <main>
      <p>{formatPrice(order.price)}</p>
      <CancelButton id={id} />
    </main>
  );
};

export default OrderPage;
