<script lang="ts">
  import OrderRow from './OrderRow.svelte';
  import { addOrder, formatPrice } from './orders';

  let { onSaved }: { onSaved: (id: number) => void } = $props();
  let orders = $state<{ id: number; price: number }[]>([]);
  let total = $derived(sumPrices(orders));

  function sumPrices(list: { price: number }[]) {
    return list.reduce((sum, order) => sum + order.price, 0);
  }

  async function submit() {
    const order = await addOrder(100);
    orders.push(order);
    onSaved(order.id);
  }
</script>

<form onsubmit={submit}>
  {#each orders as order (order.id)}
    <OrderRow {order} onremove={() => remove(order.id)} />
  {/each}
  <p>{formatPrice(total)}</p>
</form>

<script module>
  export function remove(id) {
    console.log(id);
  }
</script>

<style>
  form { color: red; }
</style>
