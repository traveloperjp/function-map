<template>
  <article>
    <p>{{ formatName(order.name) }}</p>
    <button type="button" @click="handleClick">削除</button>
  </article>
</template>

<script setup lang="ts">
const props = defineProps<{ order: { id: string; name: string } }>();
const emit = defineEmits<{ remove: [id: string] }>();

const formatName = (name: string) => name.trim();

function handleClick() {
  emit("remove", props.order.id);
}
</script>
