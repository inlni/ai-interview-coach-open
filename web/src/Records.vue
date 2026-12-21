<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import {
  ArrowRight,
  Trash2,
  Play,
  History,
  ChevronRight,
  ListChecks,
  Clock3,
  CalendarCheck,
  ChartSpline,
  FileDown,
  Target,
} from '@lucide/vue'
import {
  api,
  applyState,
  data,
  detail,
  fail,
  navigate,
  notify,
  panel,
  practice,
  questions,
  roles,
  visitReport,
  visitSession,
} from './store'
import { average, dateText, duration, levels, roleName, runTitle } from './utils'
import type { Overview, State } from './model'
import Pager from './Pager.vue'
import ProgressChart from './ProgressChart.vue'
import RoleIcon from './RoleIcon.vue'
import Modal from './Modal.vue'

const role = ref(''),
  tab = ref(''),
  position = ref(1),
  list = ref<HTMLElement>()
const selected = ref<Overview | null>(null),
  removing = ref(false)
const activities = computed(() =>
  data.activity.filter((a) => !role.value || questions.value[a.qid]?.direction === role.value),
)
const history = computed(() => {
  const ids = new Set(activities.value.map((a) => a.run_id))
  return data.runs.filter((r) => !role.value || r.config.role === role.value || ids.has(r.id))
})
const legacy = computed(() => activities.value.filter((a) => a.mode === 'legacy'))
const tabs = computed(() => [
  { id: '', name: '所有场次', count: history.value.length },
  { id: 'open', name: '进行中', count: history.value.filter((r) => !r.closed).length },
  { id: 'closed', name: '已完成', count: history.value.filter((r) => r.closed).length },
  { id: 'legacy', name: '旧版成绩', count: legacy.value.length },
])
const runs = computed(() =>
  history.value.filter((r) => !tab.value || (tab.value === 'open' ? !r.closed : !!r.closed)),
)
const pages = computed(() =>
  Math.ceil((tab.value === 'legacy' ? legacy.value.length : runs.value.length) / 8),
)
const current = computed(() => Math.max(1, Math.min(position.value, pages.value)))
const offset = computed(() => (current.value - 1) * 8)
const stats = computed(() => [
  { label: '累计作答', icon: ListChecks, value: activities.value.length, unit: '题', color: 'blue' },
  { label: '已完成练习', icon: CalendarCheck, value: tabs.value[2].count, unit: '场', color: 'green' },
  {
    label: '平均得分',
    icon: ChartSpline,
    value: activities.value.length ? average(activities.value.map((a) => a.score)) : '—',
    unit: '分',
    color: 'purple',
  },
  {
    label: '累计作答时长',
    icon: Clock3,
    value: duration(activities.value.reduce((s, a) => s + a.seconds, 0)),
    unit: '',
    color: 'amber',
  },
])
const weakness = computed(() => {
  const groups = new Map<string, { scores: number[]; items: Set<number> }>()
  for (const row of activities.value) {
    const name = questions.value[row.qid].topic
    if (!groups.has(name)) groups.set(name, { scores: [], items: new Set() })
    const group = groups.get(name)!
    if (group.scores.length < 10) {
      group.scores.push(row.score)
      group.items.add(row.qid)
    }
  }
  return [...groups.entries()]
    .map(([name, g]) => ({ name, ids: [...g.items], value: average(g.scores), count: g.scores.length }))
    .sort((a, b) => a.value - b.value || b.count - a.count)
    .slice(0, 4)
})
watch([role, tab], () => (position.value = 1))
function jump(n: number) {
  position.value = n
  list.value?.scrollIntoView({ block: 'start' })
}
async function remove() {
  if (!selected.value || removing.value) return
  removing.value = true
  const id = selected.value.id
  try {
    applyState(await api<State>('/runs/' + id, {}, 'DELETE'))
    try {
      for (const k of Object.keys(sessionStorage))
        if (k.startsWith('island:' + data.user.id + ':' + id + ':')) sessionStorage.removeItem(k)
    } catch {
      /* 浏览器可禁用会话存储 */
    }
    selected.value = null
    notify('已删除本场练习，复习计划已更新。')
  } catch (e) {
    fail(e)
  } finally {
    removing.value = false
  }
}
</script>
<template>
  <div class="page-title">
    <div>
      <h1>练习记录</h1>
      <p>回看每次回答，了解还可以在哪些地方进步。</p>
    </div>
    <div class="row">
      <select class="select" aria-label="查看岗位" v-model="role">
        <option value="">全部方向</option>
        <option v-for="s in roles" :key="s" :value="s">{{ roleName(s) }}</option>
      </select>
      <button class="btn" @click="panel = 'settings'"><FileDown />数据管理</button>
    </div>
  </div>
  <div class="summary-grid">
    <div v-for="item in stats" :key="item.label" class="card stat">
      <div class="row"><component :is="item.icon" :class="item.color" :size="19" />{{ item.label }}</div>
      <strong :class="{ long: !item.unit }"
        >{{ item.value }}<small>{{ item.unit }}</small></strong
      >
    </div>
  </div>
  <div v-if="activities.length" class="track-grid">
    <ProgressChart :entries="activities" />
    <section class="card padded stack focus">
      <div class="section-top">
        <h3 class="row"><Target :size="18" class="blue" />知识点表现</h3>
        <small>低分优先</small>
      </div>
      <button v-for="w in weakness" :key="w.name" class="row topic" @click="practice(w.ids, 'review')">
        <span>{{ w.name }}</span><small>{{ w.count }} 次</small>
        <div><i :class="{ low: w.value < 70 }" :style="{ width: w.value + '%' }"></i></div>
        <b>{{ w.value }}</b><ChevronRight :size="15" />
      </button>
      <p class="small">每个知识点取最近 10 次以内的平均分。点击任一行重练对应题目。</p>
    </section>
  </div>
  <section ref="list" class="card history">
    <div class="tabs">
      <button v-for="item in tabs" :key="item.id" :class="{ chosen: tab === item.id }" @click="tab = item.id">
        {{ item.name }}<small v-if="item.count">{{ item.count }}</small>
      </button>
    </div>
    <template v-if="tab === 'legacy'">
      <template v-if="legacy.length">
        <button
          v-for="(a, i) in legacy.slice(offset, offset + 8)"
          :key="i"
          class="row old"
          @click="detail = a.qid"
        >
          <span class="level" :class="'lv' + questions[a.qid].level">{{
            levels[questions[a.qid].level]
          }}</span>
          <span
            >{{ questions[a.qid].question
            }}<small>{{ roleName(questions[a.qid].direction) }} · {{ dateText(a.at) }}</small></span
          >
          <b>{{ a.score }} 分</b><ChevronRight :size="17" />
        </button>
      </template>
      <div v-else class="empty">
        <FileDown />
        <h3>没有旧版成绩</h3>
        <p>首次升级可手动导入旧版 records.csv，原文件会保留。</p>
        <button class="btn soft" @click="panel = 'settings'">导入旧版成绩</button>
      </div>
    </template>
    <template v-else-if="runs.length">
      <article v-for="r in runs.slice(offset, offset + 8)" :key="r.id" class="run">
        <button class="row select-run" @click="r.closed ? visitReport(r.id) : visitSession(r.id)">
          <RoleIcon :role="r.config.role" />
          <span class="run-label">
            <strong>{{ runTitle(r.config) }}</strong>
            <small
              >{{ dateText(r.updated) }} · {{ r.cursor }} / {{ r.config.count }} 题 ·
              {{ duration(r.seconds) }}</small
            >
          </span>
          <span class="result" v-if="r.closed"
            ><b :class="(r.score || 0) >= 70 ? 'green' : 'amber'">{{ Math.round(r.score || 0) }} 分</b
            ><small>{{ r.cursor === r.config.count ? '已完成' : '提前结束' }}</small></span
          >
          <span v-else class="badge tint">进行中</span>
          <span class="btn sm" :class="{ soft: !r.closed }"
            ><Play v-if="!r.closed" />{{ r.closed ? '查看报告' : '继续练习' }}<ChevronRight v-if="r.closed"
          /></span>
        </button>
        <button class="icon-btn" aria-label="删除本场练习" title="删除本场练习" @click="selected = r">
          <Trash2 :size="17" />
        </button>
      </article>
    </template>
    <div class="empty" v-else>
      <History />
      <h3>
        {{ tab === 'open' ? '没有进行中的练习' : tab === 'closed' ? '还没有完成练习' : '还没有练习记录' }}
      </h3>
      <p>从一场短面试开始。已提交的回答、得分和复盘报告都会汇集到这里。</p>
      <button class="btn primary" @click="navigate('setup')">开始模拟面试<ArrowRight /></button>
    </div>
    <Pager :page="current" :pages="pages" @jump="jump" />
    <p class="small records-hint" v-if="activities.length">
      统计包含跳过的题目和旧版成绩。旧版记录没有计时，未计入总时长。不同评分方式的分数仅供参考。
    </p>
  </section>
  <Modal v-if="selected" narrow title="删除这场练习？" @close="selected = null">
    <p>
      将删除 {{ dateText(selected.updated) }} 的「{{
        runTitle(selected.config)
      }}」及本场回答和报告，重新计算复习计划。收藏和笔记会保留。此操作无法撤销。
    </p>
    <template #foot
      ><button class="btn" @click="selected = null" :disabled="removing">取消</button
      ><button class="btn danger" :disabled="removing" @click="remove">确认删除</button></template
    >
  </Modal>
</template>
<style scoped>
.page-title .select {
  min-width: 140px;
  padding-block: 10px;
}
.summary-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 18px;
  margin-bottom: 22px;
}
.stat {
  padding: 20px 25px;
}
.stat .row {
  font-size: 14px;
  color: var(--text);
}
.stat strong {
  font-size: 27px;
  display: block;
  margin-top: 6px;
  line-height: 40px;
}
.stat strong.long {
  font-size: 22px;
}
.stat small {
  margin-left: 5px;
  font-size: 14px;
  font-weight: 400;
}
.track-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.5fr) minmax(355px, 1fr);
  gap: var(--space);
  margin-bottom: 22px;
}
.focus {
  gap: 21px;
}
.topic {
  display: grid;
  grid-template-columns: 1.1fr 42px minmax(50px, 1fr) 28px 16px;
  gap: 8px;
  text-align: left;
  font-size: 14px;
}
.topic span {
  overflow: hidden;
  white-space: nowrap;
  text-overflow: ellipsis;
}
.topic svg {
  color: var(--muted);
}
.topic:hover {
  color: var(--main);
}
.topic b {
  text-align: right;
}
.topic div {
  height: 7px;
  border-radius: 6px;
  background: #eaf0f8;
  overflow: hidden;
}
.topic i {
  display: block;
  height: 100%;
  border-radius: 6px;
  background: #2fbd98;
}
.topic i.low {
  background: #f6ab51;
}
.focus p {
  margin-top: auto;
}
.history {
  padding: 0 27px 21px;
  scroll-margin-top: 92px;
}
.tabs {
  display: flex;
  gap: 24px;
  border-bottom: 1px solid var(--line);
  overflow: auto;
  scrollbar-width: thin;
}
.tabs button {
  color: var(--muted);
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 20px 0 17px;
  white-space: nowrap;
  border-bottom: 3px solid transparent;
}
.tabs button.chosen,
.tabs button:hover {
  color: var(--main);
}
.tabs .chosen {
  border-color: var(--main);
  font-weight: 600;
}
.tabs small {
  font-size: 12px;
  color: inherit;
  background: var(--soft);
  padding: 1px 7px;
  border-radius: 12px;
}
.run,
.old {
  display: flex;
  gap: 18px;
  align-items: center;
  border-bottom: 1px solid var(--line);
}
.select-run,
.old {
  text-align: left;
  gap: 18px;
  padding: 18px 0;
  min-width: 0;
}
.select-run {
  --size: 49px;
  flex: 1;
}
.old {
  width: 100%;
}
.old span:nth-child(2),
.run-label {
  flex: 1;
}
.run-label strong {
  font-size: 16px;
}
.select-run small,
.old small {
  display: block;
  margin-top: 5px;
}
.select-run .btn {
  margin-left: 3%;
}
.old:hover,
.select-run:hover .run-label strong {
  color: var(--main);
}
.result {
  text-align: right;
}
.result small {
  font-size: 12px;
}
.run .icon-btn svg {
  width: 17px;
}
.run .icon-btn:hover {
  color: var(--red);
  background: #fff4f4;
}
.records-hint {
  margin-top: 18px;
  font-size: 12px;
}
@media (max-width: 920px) {
  .track-grid {
    grid-template-columns: 1fr;
  }
  .summary-grid {
    gap: 12px;
  }
  .stat {
    padding: 15px 18px;
  }
  .stat strong.long {
    font-size: 18px;
  }
  .topic {
    grid-template-columns: 1fr 45px 1.6fr 30px 18px;
  }
}
@media (max-width: 720px) {
  .summary-grid {
    grid-template-columns: 1fr 1fr;
    gap: 10px;
    margin-bottom: 16px;
  }
  .stat {
    padding: 14px 16px;
  }
  .stat strong {
    font-size: 23px;
    line-height: 1.4;
  }
  .stat strong.long {
    font-size: 17px;
    line-height: 32px;
  }
  .page-title .row {
    width: 100%;
    justify-content: space-between;
  }
  .page-title .select {
    width: auto;
    flex: 1;
  }
  .page-title .btn {
    font-size: 14px;
  }
  .history {
    padding: 0 16px 16px;
  }
  .tabs {
    gap: 18px;
    scrollbar-width: none;
  }
  .tabs button {
    font-size: 14px;
  }
  .run,
  .select-run {
    gap: 7px;
  }
  .select-run {
    --size: 34px;
  }
  .run-label strong {
    font-size: 14px;
  }
  .select-run small {
    font-size: 11px;
  }
  .select-run .btn,
  .result small {
    display: none;
  }
  .result b {
    font-size: 14px;
  }
  .run .icon-btn {
    width: 25px;
  }
  .select-run .badge {
    padding: 4px 6px;
    font-size: 12px;
  }
  .track-grid {
    margin-bottom: 16px;
  }
  .topic {
    grid-template-columns: 1fr 36px 1fr 28px 15px;
  }
  .old {
    font-size: 14px;
    gap: 9px;
  }
}
@media (max-width: 430px) {
  .select-run > span:first-child {
    display: none;
  }
  .stat .row {
    font-size: 13px;
  }
  .tabs {
    gap: 15px;
  }
}
</style>
