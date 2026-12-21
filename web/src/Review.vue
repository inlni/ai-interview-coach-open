<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import {
  ArrowRight,
  BookmarkCheck,
  CalendarClock,
  CircleCheck,
  ChevronRight,
  Star,
  NotebookText,
  Lightbulb,
  ArrowUpRight,
} from '@lucide/vue'
import { data, due, questions, roles, navigate, now, practice, starting } from './store'
import { dayKey, dueText, roleName } from './utils'
import type { Mark } from './model'
import QuestionRow from './QuestionRow.vue'
import Pager from './Pager.vue'

const tab = ref(0),
  role = ref(''),
  position = ref(1),
  start = ref<HTMLElement>()
const memory = computed(() => Object.values(data.memory).filter((m) => questions.value[m.qid]))
const upcoming = computed(() =>
  memory.value.filter((m) => !m.review && m.due && m.due > now.value).sort((a, b) => a.due! - b.due!),
)
const cards = computed(() => [
  {
    title: '待复习',
    icon: BookmarkCheck,
    color: 'blue',
    items: due.value,
    empty: '暂时没有待复习的题目',
    info: '低分题、跳过的题和你标记的重点会出现在这里。',
  },
  {
    title: '后续计划',
    icon: CalendarClock,
    color: 'green',
    items: upcoming.value,
    empty: '还没有安排下一次复习',
    info: '完成练习并达到 70 分后，会自动安排下次复习。',
  },
  {
    title: '我的收藏',
    icon: Star,
    color: 'amber',
    items: memory.value.filter((m) => m.favorite),
    empty: '还没有收藏题目',
    info: '点一下题目旁边的星标，方便回到这里集中练习。',
  },
  {
    title: '我的笔记',
    icon: NotebookText,
    color: 'purple',
    items: memory.value.filter((m) => m.note),
    empty: '还没有写笔记',
    info: '打开任意题目，记录你的答题思路或需要查证的细节。',
  },
])
const list = computed(() =>
  cards.value[tab.value].items.filter((m) => !role.value || questions.value[m.qid]?.direction === role.value),
)
const pages = computed(() => Math.ceil(list.value.length / 10))
const page = computed(() => Math.max(1, Math.min(pages.value, position.value)))
const offset = computed(() => (page.value - 1) * 10)
const rows = computed(() => list.value.slice(offset.value, offset.value + 10))
const queue = computed(() => rows.value.map((m) => m.qid))
const week = computed(() => {
  const days = []
  for (let i = 1; i <= 7; i++) {
    const d = new Date(now.value * 1000)
    d.setDate(d.getDate() + i)
    const key = dayKey(d.getTime() / 1000)
    days.push({
      day: i === 1 ? '明天' : d.getMonth() + 1 + '/' + d.getDate(),
      n: upcoming.value.filter((m) => dayKey(m.due!) === key).length,
    })
  }
  return days
})
const max = computed(() => Math.max(1, ...week.value.map((w) => w.n)))
const todayLater = computed(() => upcoming.value.filter((m) => dayKey(m.due!) === dayKey(now.value)).length)
const topics = computed(() => {
  const totals: Record<string, number> = {}
  due.value.forEach((m) => {
    const t = questions.value[m.qid]?.topic
    if (t) totals[t] = (totals[t] || 0) + 1
  })
  return Object.entries(totals)
    .sort((a, b) => b[1] - a[1])
    .slice(0, 4)
})
watch([tab, role], () => (position.value = 1))
function openTab(index: number, scroll = false) {
  tab.value = index
  role.value = ''
  if (scroll) jump(1)
}
function jump(n: number) {
  position.value = n
  start.value?.scrollIntoView({ block: 'start' })
}
function label(mark: Mark) {
  if (tab.value === 1) return dueText(mark, now.value)
  if (tab.value === 3) return mark.note.slice(0, 32)
  return mark.last_score == null ? '未练习' : '上次 ' + mark.last_score + ' 分'
}
</script>
<template>
  <div class="page-title">
    <div>
      <h1>复习中心</h1>
      <p>先补薄弱点，再按间隔重复练习。</p>
    </div>
    <button
      v-if="due.length"
      class="btn primary"
      @click="
        practice(
          due.slice(0, 10).map((m) => m.qid),
          'review',
        )
      "
      :disabled="starting"
    >
      开始复习 {{ Math.min(10, due.length) }} 题<ArrowRight />
    </button>
    <button class="btn primary" v-else @click="navigate('bank')">去练新题<ArrowRight /></button>
  </div>
  <div class="review-stats">
    <button
      v-for="(card, index) in cards"
      :key="card.title"
      class="card metric"
      :class="{ chosen: tab === index }"
      :aria-pressed="tab === index"
      @click="openTab(index)"
    >
      <span class="s-icon" :class="card.color"><component :is="card.icon" /></span>
      <span class="metric-body"
        >{{ card.title }}<strong>{{ card.items.length }}<small>题</small></strong></span
      >
      <ChevronRight :size="16" />
    </button>
  </div>
  <div class="review-body">
    <section ref="start" class="card padded tasks">
      <div class="section-top wrap">
        <h2>
          {{ cards[tab].title }}<span class="badge tint">{{ list.length }}</span>
        </h2>
        <div class="row">
          <select class="select" v-model="role" aria-label="复习岗位">
            <option value="">全部方向</option>
            <option v-for="s in roles" :key="s" :value="s">{{ roleName(s) }}</option>
          </select>
          <button
            v-if="list.length"
            class="btn soft sm"
            @click="practice(queue, 'review')"
            :disabled="starting"
          >
            练 {{ queue.length }} 题<ArrowUpRight />
          </button>
        </div>
      </div>
      <template v-if="rows.length">
        <QuestionRow
          v-for="(m, i) in rows"
          :key="m.qid"
          :q="questions[m.qid]"
          show-role
          :sequence="offset + i + 1"
          :hint="label(m)"
        />
        <Pager :page="page" :pages="pages" @jump="jump" />
      </template>
      <div v-else class="empty">
        <img src="/coach.webp" alt="" class="coach" />
        <h3>{{ role ? '这个方向暂时没有题目' : cards[tab].empty }}</h3>
        <p>{{ role ? '换个方向看看其他练习。' : cards[tab].info }}</p>
        <button v-if="role" class="btn soft" @click="role = ''">查看全部方向</button>
        <button v-else class="btn soft" @click="navigate('bank')">逛逛面试题库<ArrowRight /></button>
      </div>
    </section>
    <aside class="stack">
      <section class="card plan">
        <div class="section-top">
          <h3>未来一周</h3>
          <small>按到期日统计</small>
        </div>
        <div class="chart">
          <div v-for="w in week" :key="w.day">
            <b>{{ w.n }}</b><i
              :style="{ height: Math.max(3, (w.n / max) * 64) + 'px' }"
              :class="{ zero: !w.n }"
            ></i
            ><span>{{ w.day }}</span>
          </div>
        </div>
        <small v-if="todayLater">今天稍后还有 {{ todayLater }} 题到期。</small>
        <p v-if="!upcoming.length" class="small">达到 70 分后开始安排复习日期。</p>
        <button v-else class="link blue" @click="openTab(1, true)">
          查看后续计划 <ChevronRight :size="15" />
        </button>
      </section>
      <section v-if="topics.length" class="card plan stack">
        <h3>优先复习的知识点</h3>
        <button
          v-for="[topic, count] in topics"
          :key="topic"
          class="row between topic"
          @click="
            practice(
              due
                .filter((m) => questions[m.qid].topic === topic)
                .slice(0, 10)
                .map((m) => m.qid),
              'review',
            )
          "
          :disabled="starting"
        >
          {{ topic }}<span class="row">{{ count }} 题<ChevronRight :size="15" /></span>
        </button>
      </section>
      <section class="card plan guide stack">
        <h3 class="row"><Lightbulb :size="18" class="amber" />复习怎么安排？</h3>
        <p><CircleCheck />低于 70 分或主动标记的题目，先放进待复习。</p>
        <p>
          <CircleCheck />达到 70 分，明天再练。每次到期后稳定在 80 分以上，间隔会从 1 天逐步延长到
          3、7、14、30 和 60 天。
        </p>
      </section>
    </aside>
  </div>
</template>
<style scoped>
.review-stats {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 18px;
  margin-bottom: 23px;
}
.metric {
  display: flex;
  gap: 16px;
  align-items: center;
  text-align: left;
  padding: 21px 23px;
}
.metric:hover,
.metric.chosen {
  border-color: #98bcff;
  box-shadow: 0 2px 14px #2563f60a;
}
.metric.chosen {
  outline: 1px solid #78a5ff;
  background: linear-gradient(120deg, #fff 45%, #f1f6ff);
}
.metric .s-icon {
  width: 47px;
  height: 47px;
  border-radius: 14px;
}
.metric .s-icon svg {
  width: 23px;
  height: 23px;
}
.metric .s-icon.green {
  background: #e2f8f1;
}
.metric-body {
  display: grid;
  gap: 4px;
  font-size: 14px;
  color: var(--text);
  flex: 1;
}
.metric-body strong {
  font-size: 26px;
  font-weight: 700;
  color: var(--ink);
}
.metric-body small {
  font-weight: 400;
  margin-left: 6px;
}
.metric > svg {
  color: #a3afc2;
}
.metric.chosen > svg {
  color: var(--main);
}
.review-body {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(320px, 30%);
  gap: var(--space);
  align-items: start;
}
.tasks {
  scroll-margin-top: 95px;
}
.tasks .section-top {
  padding-bottom: 10px;
  border-bottom: 1px solid var(--line);
}
.tasks .select {
  font-size: 13px;
  width: auto;
  padding: 7px 32px 7px 11px;
}
.empty {
  min-height: 360px;
}
.plan {
  padding: 22px 23px;
}
.chart {
  display: grid;
  grid-template-columns: repeat(7, 1fr);
  gap: 5px;
  height: 112px;
  margin: 20px 0 15px;
}
.chart > div {
  display: flex;
  flex-direction: column;
  justify-content: end;
  gap: 4px;
  align-items: center;
}
.chart b {
  font-size: 12px;
  color: #5275b8;
}
.chart span {
  font-size: 11px;
  color: var(--muted);
  white-space: nowrap;
}
.chart i {
  background: linear-gradient(#477fff, #7cafff);
  border-radius: 6px 6px 0 0;
  width: 19px;
}
.chart i.zero {
  background: #e2eaf6;
}
.topic {
  font-size: 14px;
  color: var(--text);
}
.topic:hover {
  color: var(--main);
}
.topic span {
  color: var(--muted);
  font-size: 13px;
}
.guide p {
  display: flex;
  gap: 8px;
  font-size: 14px;
  line-height: 1.8;
}
.guide p svg {
  margin-top: 5px;
  width: 16px;
  height: 16px;
  color: var(--green);
}
@media (max-width: 1050px) {
  .metric {
    padding: 18px;
    gap: 11px;
  }
  .review-stats {
    gap: 12px;
  }
  .metric > svg {
    display: none;
  }
}
@media (max-width: 880px) {
  .review-body {
    display: flex;
    flex-direction: column;
    align-items: stretch;
  }
  .metric {
    padding: 14px;
    gap: 9px;
  }
  .metric .s-icon {
    width: 36px;
    height: 36px;
  }
  .review-stats {
    margin-bottom: 16px;
  }
  aside {
    display: grid;
    grid-template-columns: repeat(2, 1fr);
  }
  .empty {
    min-height: 250px;
  }
}
@media (max-width: 690px) {
  .metric-body {
    font-size: 13px;
    gap: 1px;
  }
  .metric-body strong {
    font-size: 22px;
  }
  .metric {
    padding: 12px 15px;
  }
  .review-stats {
    grid-template-columns: 1fr 1fr;
    gap: 10px;
  }
  .metric > svg {
    display: block;
  }
  .tasks {
    padding: 16px;
  }
  .tasks .section-top {
    gap: 10px;
  }
  .tasks h2 {
    gap: 5px;
  }
  .tasks .badge {
    font-size: 11px;
  }
  .tasks .btn.sm {
    padding: 0 10px;
  }
  .tasks .select {
    max-width: 104px;
  }
  aside {
    display: flex;
  }
  .page-title p {
    font-size: 13px;
  }
}
</style>
