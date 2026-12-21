<script setup lang="ts">
import { nextTick, onBeforeUnmount, onMounted, ref } from 'vue'
import { X } from '@lucide/vue'
import { message } from './store'
defineProps<{ title: string; wide?: boolean; narrow?: boolean }>()
const emit = defineEmits<{ close: [] }>()
const dialog = ref<HTMLDialogElement>()
function outside(e: MouseEvent) {
  if (e.target !== dialog.value) return
  const b = dialog.value.getBoundingClientRect()
  if (e.clientX < b.left || e.clientX > b.right || e.clientY < b.top || e.clientY > b.bottom) emit('close')
}
onMounted(async () => {
  dialog.value?.showModal()
  document.body.style.overflow = 'hidden'
  await nextTick()
  dialog.value?.querySelector<HTMLElement>('[data-focus]')?.focus()
})
onBeforeUnmount(() => {
  dialog.value?.close()
  if (!document.querySelector('dialog[open]')) document.body.style.overflow = ''
})
</script>
<template>
  <dialog
    ref="dialog"
    class="modal"
    :class="{ wide, narrow }"
    @cancel.prevent="emit('close')"
    @click="outside"
    :aria-label="title"
  >
    <div class="modal-title row between">
      <h2>{{ title }}</h2>
      <button class="icon-btn" aria-label="关闭" @click="emit('close')"><X :size="21" /></button>
    </div>
    <div class="modal-body"><slot /></div>
    <div v-if="$slots.foot" class="modal-actions"><slot name="foot" /></div>
    <div v-if="message" class="dialog-notice" role="status">{{ message }}</div>
  </dialog>
</template>
