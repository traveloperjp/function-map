<script>
  export let order;
  export let onremove;
  import { formatPrice } from './orders';

  $: label = describe(order);

  function describe(order) {
    return `${order.id}: ${formatPrice(order.price)}`;
  }
</script>

<button on:click={onremove}>{label}</button>
