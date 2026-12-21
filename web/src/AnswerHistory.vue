<script setup lang="ts">
import { computed, onMounted, ref, shallowRef } from 'vue'
import { History, ChevronDown, ArrowUpRight, CircleAlert } from '@lucide/vue'
import { api } from './store'
import { dateText, duration, modes } from './utils'
import type { HistoryItem } from './model'
const props = defineProps<{ qid: number }>()
const emit = defineEmits<{ report: [string] }>()
const items = shallowRef<HistoryItem[]>([])
const loading = ref(false),
  error = ref(''),
  index = ref(1),
  expanded = ref(false)
const latest = computed(() => items.value[0])
const previous = computed(() => items.value[index.value])
const pair = computed(() => (previous.value ? [previous.value, latest.value] : [latest.value]))
const comparable = computed(
  () =>
    previous.value &&
    previous.value.mode === latest.value.mode &&
    !['skipped', 'legacy'].includes(latest.value.mode),
)
const delta = computed(() => (comparable.value ? latest.value.score - previous.value.score : 0))
const gained = computed(() => {
  if (
    !previous.value?.detail ||
    !latest.value?.detail ||
    previous.value.detail.skipped ||
    latest.value.detail.skipped
  )
    return []
  return previous.value.detail.feedback.missing.filter(
    (item) => !latest.value.detail!.feedback.missing.includes(item),
  )
})
async function load() {
  error.value = ''
  loading.value = true
  try {
    items.value = await api<HistoryItem[]>('/questions/' + props.qid + '/history')
    expanded.value = items.value.length > 1
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    loading.value = false
  }
}
onMounted(load)
</script>
<template>
  <section class="past stack sm">
    <button
      class="row between history-toggle"
      :aria-expanded="expanded"
      @click="expanded = !expanded"
      :disabled="!latest"
    >
      <span class="row"><History :size="17" />历次回答</span>
      <span class="row"
        ><small v-if="latest">最近 {{ items.length }} 次</small
        ><ChevronDown :size="16" :class="{ up: expanded }"
      /></span>
    </button>
    <small v-if="loading">正在读取作答记录…</small>
    <p v-else-if="error" class="form-hint warn">
      <CircleAlert />{{ error }} <button class="link blue" @click="load">重试</button>
    </p>
    <small v-else-if="!latest">整场面试结束后可在这里回看回答。</small>
    <template v-else-if="expanded">
      <div v-if="previous" class="row between wrap compare">
        <label class="row"
          >对比
          <select v-model="index" aria-label="选择对比记录" class="field">
            <option v-for="(item, i) in items.slice(1)" :value="i + 1" :key="i">
              {{ dateText(item.at) }} · {{ item.score }} 分
            </option>
          </select>
        </label>
        <strong v-if="comparable" :class="delta >= 0 ? 'green' : 'amber'">{{
          delta === 0 ? '与此前持平' : delta > 0 ? '最近提高 ' + delta + ' 分' : '最近降低 ' + -delta + ' 分'
        }}</strong>
        <small v-else>两次记录不直接比较分数</small>
      </div>
      <div class="history-grid" :class="{ single: !previous }">
        <article
          v-for="(item, i) in pair"
          :key="i"
          class="history-entry"
          :class="{ newest: item === latest }"
        >
          <div class="row between">
            <strong>{{ item === latest ? '最近一次' : '此前回答' }}</strong>
            <b>{{ item.score }} 分</b>
          </div>
          <small
            >{{ dateText(item.at) }} · {{ modes[item.mode]
            }}<span v-if="item.seconds"> · {{ duration(item.seconds) }}</span></small
          >
          <template v-if="item.detail">
            <p>{{ item.detail.skipped ? '跳过了这道题' : item.detail.answer }}</p>
            <template v-for="(part, turn) in item.detail.rounds" :key="turn">
              <small class="blue">追问 {{ turn + 1 }} · {{ part.prompt }}</small>
              <p>{{ part.answer }}</p>
            </template>
            <template v-if="item.detail.follow_up">
              <small class="blue"
                >追问 {{ (item.detail.rounds?.length || 0) + 1 }} · {{ item.detail.follow_up }}</small
              >
              <p>{{ item.detail.supplement || '已跳过补答' }}</p>
            </template>
            <div class="suggest">
              <small>当时的建议</small>
              <p>{{ item.detail.feedback.suggestion }}</p>
            </div>
          </template>
          <p v-else>旧版导入仅保留成绩。</p>
          <button v-if="item.closed && item.run_id" class="link blue" @click="emit('report', item.run_id)">
            查看这场报告<ArrowUpRight :size="14" />
          </button>
        </article>
      </div>
      <div class="tag-group" v-if="gained.length">
        <small>新提及的要点</small
        ><span v-for="word in gained" :key="word" class="badge green">{{ word }}</span>
      </div>
    </template>
  </section>
</template>
<style scoped>
.past {
  border-block: 1px solid var(--line);
  padding: 16px 0;
  min-width: 0;
}
.history-toggle {
  width: 100%;
  font-size: 14px;
  font-weight: 600;
  color: var(--text);
}
.up {
  transform: rotate(180deg);
}
.history-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
  align-items: stretch;
}
.history-grid.single {
  grid-template-columns: 1fr;
}
.history-entry {
  min-width: 0;
  background: #f6f8fc;
  padding: 15px;
  border-radius: 12px;
  display: flex;
  flex-direction: column;
  gap: 7px;
  align-items: stretch;
  font-size: 14px;
  overflow-wrap: anywhere;
}
.history-entry.newest {
  background: #eef5ff;
}
.newest b {
  color: var(--main);
}
.history-entry p {
  white-space: pre-wrap;
  line-height: 1.8;
}
.history-entry button {
  align-self: flex-start;
  margin-top: 4px;
}
.suggest {
  border-top: 1px solid #dde6f4;
  padding-top: 8px;
  margin-top: auto;
}
.compare,
.compare small,
.compare select {
  font-size: 13px;
}
.compare select {
  width: auto;
  padding: 7px 9px;
  height: auto;
}
@media (max-width: 620px) {
  .history-grid {
    grid-template-columns: 1fr;
  }
  .newest {
    order: -1;
  }
}
</style>
