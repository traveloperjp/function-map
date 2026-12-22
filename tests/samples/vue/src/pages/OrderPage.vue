<script setup lang="ts">
import { computed, onMounted } from "vue";
import OrderCard from "../components/OrderCard.vue";
import { useOrders } from "../composables/useOrders";

const { orders, loadOrders, removeOrder } = useOrders();
const title = computed(() => buildTitle(orders.value.length));

function buildTitle(count: number): string {
  return `注文 ${count}件`;
}

function handleRemove(id: string) {
  removeOrder(id);
}

onMounted(loadOrders);
</script>

<template>
  <h1>{{ title }}</h1>
  <button @click="refresh">更新</button>
  <OrderCard v-for="order in orders" :key="order.id" :order="order" @remove="handleRemove" />
</template>

<script lang="ts">
export function refresh() {
  location.reload();
}
</script>

<style scoped>
h1 { color: red; }
</style>
