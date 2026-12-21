<script setup lang="ts">
import { ExternalLink, BookOpenText } from '@lucide/vue'
import type { Question } from './model'
defineProps<{ q: Question }>()
</script>
<template>
  <div class="source-line">
    <BookOpenText :size="16" />
    <span v-if="q.source"
      ><a :href="q.source.url" target="_blank" rel="noopener noreferrer"
        >{{ q.source.title }} · {{ q.source.section }} <ExternalLink :size="14" /></a
      ><span class="provenance">题干据原文整理，参考要点由本站归纳。</span></span
    >
    <span v-else>{{ q.case ? q.case + ' · 个人项目案例' : '旧版自备练习题' }}，未附外部出处</span>
  </div>
</template>
<style scoped>
.source-line {
  display: flex;
  gap: 7px;
  align-items: flex-start;
  font-size: 13px;
  color: var(--muted);
  line-height: 1.75;
  overflow-wrap: anywhere;
}
.source-line > svg {
  margin-top: 3px;
}
a {
  color: #476dba;
}
.provenance {
  display: block;
  font-size: 12px;
  margin-top: 3px;
}
a:hover {
  text-decoration: underline;
  text-underline-offset: 3px;
}
</style>
