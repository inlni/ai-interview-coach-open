<script setup lang="ts">
import { computed } from 'vue'
import { ChevronLeft, ChevronRight } from '@lucide/vue'
const props = defineProps<{ page: number; pages: number }>()
defineEmits<{ jump: [page: number] }>()
const numbers = computed(() => {
  const middle = Math.min(Math.max(3, props.page), props.pages - 2)
  const items = Array.from({ length: Math.min(5, props.pages) }, (_, i) => Math.max(1, middle - 2) + i)
  if (items[0] > 1) {
    if (items[0] > 2) items.unshift(-1)
    items.unshift(1)
  }
  if (items[items.length - 1] < props.pages) {
    if (items[items.length - 1] < props.pages - 1) items.push(-2)
    items.push(props.pages)
  }
  return items
})
</script>
<template>
  <nav v-if="pages > 1" class="pager" aria-label="分页">
    <button :disabled="page <= 1" aria-label="上一页" @click="$emit('jump', page - 1)">
      <ChevronLeft :size="16" />
    </button>
    <template v-for="i in numbers" :key="i"
      ><button v-if="i > 0" :aria-current="i === page ? 'page' : undefined" @click="$emit('jump', i)">
        {{ i }}</button
      ><span v-else>…</span></template
    >
    <button :disabled="page >= pages" aria-label="下一页" @click="$emit('jump', page + 1)">
      <ChevronRight :size="16" />
    </button>
  </nav>
</template>
<style scoped>
.pager {
  display: flex;
  gap: 6px;
  align-items: center;
  justify-content: center;
  margin-top: 24px;
  flex-wrap: wrap;
}
.pager button {
  width: 34px;
  height: 34px;
  border-radius: 8px;
  font-size: 14px;
  color: var(--text);
}
.pager button:hover:not(:disabled) {
  background: var(--soft);
}
.pager button[aria-current='page'] {
  color: var(--main);
  background: var(--pale);
  font-weight: 600;
}
@media (max-width: 530px) {
  .pager {
    gap: 2px;
  }
  .pager button {
    width: 27px;
  }
}
</style>
