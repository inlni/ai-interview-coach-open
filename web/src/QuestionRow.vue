<script setup lang="ts">
import { Star, ChevronRight, CircleCheck, BookOpenCheck } from '@lucide/vue'
import { data, detail, toggleFav } from './store'
import { levels, roleName } from './utils'
import type { Question } from './model'
defineProps<{ q: Question; hint?: string; showRole?: boolean; sequence?: number }>()
</script>
<template>
  <div class="qrow">
    <button class="qopen" @click="detail = q.id">
      <span v-if="sequence" class="sequence">{{ String(sequence).padStart(2, '0') }}</span>
      <div class="qcopy">
        <span class="qtext">{{ q.question }}</span>
        <span class="qmeta">
          <span class="level" :class="'lv' + q.level">{{ levels[q.level] }}</span>
          <span v-if="showRole">{{ roleName(q.direction) }}</span>
          <span>{{ q.topic }}</span>
          <span v-if="q.case" class="case-label">{{ q.case }}案例</span>
          <span v-if="hint" class="hint">{{ hint }}</span>
          <span v-if="data.memory[q.id]?.review" class="amber"><BookOpenCheck :size="13" />待加强</span>
          <span v-else-if="data.memory[q.id]?.attempts" class="green"><CircleCheck :size="13" />已练习</span>
        </span>
      </div>
    </button>
    <button
      class="icon-btn fav"
      :class="{ on: data.memory[q.id]?.favorite }"
      :aria-label="data.memory[q.id]?.favorite ? '取消收藏' : '收藏本题'"
      @click="toggleFav(q.id)"
    >
      <Star :size="18" />
    </button>
    <button class="icon-btn qnext" aria-label="查看题目" @click="detail = q.id">
      <ChevronRight :size="17" />
    </button>
  </div>
</template>
