<script setup>
defineProps(['order']);
const describe = (order) => `注文${order.id}`;
</script>

<template>
  <h1>{{ describe(order) }}</h1>
</template>
