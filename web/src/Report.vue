<script setup lang="ts">
import { computed, nextTick, onMounted, ref } from 'vue'
import {
  ArrowLeft,
  ArrowRight,
  RotateCcw,
  ChevronDown,
  Download,
  Printer,
  Clock3,
  CheckCheck,
  MessagesSquare,
  Target,
  CircleCheck,
  ListChecks,
} from '@lucide/vue'
import { navigate, params, practice, questions, selectedRole, starting } from './store'
import type { Session } from './model'
import { dayKey, dateText, duration, download, levels, runTitle, summaryScore } from './utils'
import { markdown, metrics } from './reporting'
import Feedback from './Feedback.vue'

const props = defineProps<{ run: Session }>()
const m = computed(() => metrics(props.run, questions.value))
const target = props.run.answers.findIndex((a) => a.qid === Number(params.value.get('qid')))
const open = ref(new Set([target >= 0 ? target : m.value.focus[0]?.i]))
onMounted(async () => {
  if (target < 0) return
  await nextTick()
  document.getElementById('item-' + target)?.scrollIntoView({ block: 'start' })
})
const weakOnly = ref(false)
const items = computed(() =>
  props.run.answers
    .map((a, i) => ({ a, i, q: questions.value[a.qid] }))
    .filter((r) => !weakOnly.value || r.a.feedback.score < 70),
)
const allOpen = computed(() => items.value.every((r) => open.value.has(r.i)))
function toggle(i: number) {
  if (open.value.has(i)) open.value.delete(i)
  else open.value.add(i)
}
function toggleAll() {
  open.value = new Set(allOpen.value ? [] : items.value.map((r) => r.i))
}
function exportReport() {
  download(
    '面试岛-' + props.run.config.role + '-' + dayKey(props.run.started) + '-复盘.md',
    markdown(props.run, questions.value),
  )
}
async function print() {
  const value = open.value,
    filter = weakOnly.value
  weakOnly.value = false
  open.value = new Set(props.run.answers.map((_, i) => i))
  await nextTick()
  window.print()
  open.value = value
  weakOnly.value = filter
}
function again() {
  const role = props.run.config.role
  if (role !== '全部') selectedRole.value = role
  navigate('setup')
}
function retry() {
  const list = m.value.weak.length ? m.value.weak : m.value.focus
  practice(
    list.map((x) => x.a.qid),
    'review',
  )
}
</script>
<template>
  <div class="report">
    <div class="row between report-nav wrap">
      <button class="link" @click="navigate('records')"><ArrowLeft :size="16" />练习记录</button>
      <div class="row">
        <button class="btn sm" @click="exportReport"><Download />导出报告</button>
        <button class="btn sm" @click="print"><Printer />打印 / PDF</button>
      </div>
    </div>
    <div class="page-title">
      <div>
        <h1>{{ runTitle(run.config) }}报告</h1>
        <p>
          {{ dateText(run.started) }} · {{ m.sources }}
          <span v-if="run.cursor < run.config.count"> · 提前结束</span>
        </p>
      </div>
      <button class="btn primary" @click="again">再来一场<ArrowRight /></button>
    </div>
    <section class="card report-overview">
      <div class="score-hero">
        <div class="dial" :style="{ '--angle': m.avg * 3.6 + 'deg' }">
          <div>
            <b>{{ m.avg }}</b><span>综合得分</span>
          </div>
        </div>
        <div class="overall">
          <h2>{{ m.skipped === run.cursor ? '已生成复习清单' : summaryScore(m.avg) }}</h2>
          <p><ListChecks />完成 {{ run.cursor }} / {{ run.config.count }} 题</p>
          <p><Clock3 />用时 {{ duration(m.seconds) }}</p>
          <p v-if="run.config.follow"><MessagesSquare />完成补答 {{ m.followed }} 次</p>
        </div>
      </div>
      <div class="dimensions">
        <h3>能力维度</h3>
        <div v-for="d in m.dims" :key="d.label" class="dimension">
          <span>{{ d.label }}</span>
          <div class="bar"><i :style="{ width: d.value + '%' }"></i></div>
          <b>{{ d.value }}</b>
        </div>
      </div>
      <div class="statstrip">
        <span class="green"><CircleCheck />{{ m.good }} 题达到 70 分</span>
        <span class="amber"><Target />{{ m.weak.length }} 题建议再练</span>
        <small
          >{{ m.skipped ? '含跳过的 ' + m.skipped + ' 题，按 0 分计算。' : ''
          }}{{ m.local ? '本地分析根据要点和表达估算，不能验证事实正确性。' : '评分仅供练习参考。' }}</small
        >
      </div>
    </section>
    <section class="card advice">
      <img src="/coach.webp" alt="" />
      <div class="expand">
        <h3>小屿的复盘建议</h3>
        <p>{{ m.suggestion }}</p>
      </div>
      <button class="btn soft" :disabled="starting" @click="retry">
        <RotateCcw />{{ m.weak.length ? '重练 ' + m.weak.length + ' 道弱项' : '重练本场题目' }}
      </button>
    </section>
    <div class="section-top wrap breakdown">
      <h2>逐题复盘</h2>
      <div class="row">
        <label class="toggle" v-if="m.weak.length"
          ><input type="checkbox" v-model="weakOnly" />只看待加强</label
        ><button class="link blue" @click="toggleAll">{{ allOpen ? '全部收起' : '全部展开' }}</button>
      </div>
    </div>
    <div class="stack question-list">
      <section v-for="{ a, i, q } in items" :key="q.id" :id="'item-' + i" class="card report-item">
        <button class="report-item-title" :aria-expanded="open.has(i)" @click="toggle(i)">
          <span class="index">{{ String(i + 1).padStart(2, '0') }}</span>
          <span class="expand">
            <strong>{{ q.question }}</strong>
            <span class="tag-group"
              ><span class="level" :class="'lv' + q.level">{{ levels[q.level] }}</span
              ><small>{{ q.topic }}</small
              ><small v-if="a.skipped" class="amber">已跳过</small
              ><small v-if="a.follow_up" class="purple">{{ (a.rounds?.length || 0) + 1 }} 轮追问</small></span
            >
          </span>
          <b :class="a.feedback.score < 70 ? 'amber' : 'green'">{{ a.feedback.score }} 分</b>
          <ChevronDown :size="18" />
        </button>
        <div class="item-content" v-if="open.has(i)">
          <Feedback :reply="a"
            ><button class="link blue repeat" :disabled="starting" @click="practice([q.id])">
              <RotateCcw :size="15" />重练本题
            </button></Feedback
          >
        </div>
      </section>
    </div>
    <div class="report-end">
      <button class="btn" @click="navigate('home')">返回首页</button
      ><button class="btn primary" @click="navigate('review')"><CheckCheck />去复习中心</button>
    </div>
  </div>
</template>
<style scoped>
.report-item {
  scroll-margin-top: calc(var(--top) + 12px);
}
.report {
  width: min(100%, 1050px);
  margin: auto;
}
.report-nav {
  margin: 0 0 22px;
}
.report-overview {
  display: grid;
  grid-template-columns: 1fr 1fr;
  overflow: hidden;
}
.score-hero {
  background: linear-gradient(105deg, #f0f7ff, #fff);
  padding: 30px 8%;
  display: flex;
  align-items: center;
  gap: 11%;
}
.dial {
  width: 151px;
  height: 151px;
  border-radius: 50%;
  background: conic-gradient(var(--main) var(--angle), #dfeaff 0);
  padding: 10px;
  box-shadow: 0 3px 5px #5483e10a;
}
.dial > div {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  background: white;
  border-radius: 50%;
  height: 100%;
  gap: 4px;
}
.dial b {
  font-size: 46px;
  line-height: 1.2;
  color: var(--main);
  letter-spacing: -0.04em;
  font-weight: 700;
}
.dial span {
  font-size: 13px;
  color: var(--muted);
}
.overall {
  display: grid;
  gap: 8px;
}
.overall h2 {
  margin-bottom: 3px;
}
.overall p,
.statstrip > span {
  display: flex;
  align-items: center;
  gap: 7px;
  font-size: 14px;
}
.overall svg,
.statstrip svg {
  width: 16px;
  height: 16px;
}
.overall svg {
  color: #7289a9;
}
.dimensions {
  padding: 32px 9% 29px 2%;
  display: grid;
  gap: 12px;
  align-content: center;
}
.dimension {
  display: flex;
  gap: 15px;
  align-items: center;
  font-size: 14px;
}
.dimension b {
  width: 26px;
  text-align: right;
}
.dimension span {
  width: 82px;
  color: var(--text);
}
.bar {
  background: #edf1f8;
  flex: 1;
  height: 9px;
  overflow: hidden;
  border-radius: 5px;
}
.bar i {
  display: block;
  height: 100%;
  border-radius: 5px;
  background: #4685ff;
}
.dimension:nth-child(3) i {
  background: #1cb395;
}
.dimension:nth-child(4) i {
  background: #9174ef;
}
.statstrip {
  border-top: 1px solid var(--line);
  grid-column: span 2;
  display: flex;
  gap: 18px;
  align-items: center;
  flex-wrap: wrap;
  padding: 17px 29px;
}
.statstrip small {
  margin-left: auto;
}
.advice {
  display: flex;
  align-items: center;
  gap: 20px;
  padding: 18px 26px;
  margin: 18px 0 30px;
}
.advice img {
  width: 69px;
  height: 69px;
}
.advice p {
  font-size: 14px;
  margin-top: 6px;
}
.breakdown {
  margin-bottom: 16px;
}
.breakdown .row {
  gap: 20px;
}
.report-item-title {
  display: flex;
  align-items: center;
  text-align: left;
  width: 100%;
  gap: 18px;
  padding: 21px 25px;
}
.report-item-title .index {
  color: #94a5bf;
  font-weight: 600;
}
.report-item-title strong {
  font-size: 16px;
  line-height: 1.65;
  display: block;
  margin-bottom: 8px;
  overflow-wrap: anywhere;
}
.report-item-title:hover strong {
  color: var(--main);
}
.report-item-title svg {
  color: var(--muted);
}
.report-item-title[aria-expanded='true'] svg {
  transform: rotate(180deg);
}
.item-content {
  border-top: 1px solid var(--line);
  padding: 21px 27px;
}
.repeat {
  margin-left: auto;
}
.report-end {
  display: flex;
  justify-content: center;
  gap: 10px;
  margin: 24px 0 0;
}
@media (max-width: 900px) {
  .score-hero {
    gap: 6%;
    padding: 24px;
  }
  .dial {
    width: 123px;
    height: 123px;
  }
  .dial b {
    font-size: 38px;
  }
  .statstrip small {
    width: 100%;
  }
  .statstrip {
    gap: 10px 22px;
  }
}
@media (max-width: 730px) {
  .report-overview {
    display: block;
  }
  .score-hero {
    justify-content: center;
    gap: 12%;
    background: linear-gradient(#eff7ff, #fff);
  }
  .dimensions {
    padding: 0 20px 20px;
    gap: 10px;
  }
  .statstrip {
    padding: 15px 20px;
  }
  .advice {
    display: grid;
    grid-template-columns: auto 1fr;
    gap: 11px;
    padding: 18px;
  }
  .advice img {
    width: 50px;
    height: 50px;
  }
  .advice .btn {
    grid-column: span 2;
  }
  .report-item-title {
    padding: 17px;
    gap: 10px;
  }
  .report-item-title strong {
    font-size: 15px;
  }
  .item-content {
    padding: 17px;
  }
  .breakdown .row {
    gap: 12px;
  }
  .breakdown .toggle {
    font-size: 13px;
  }
  .report-nav .btn {
    font-size: 13px;
    padding: 0 10px;
  }
  .report-item-title .index {
    display: none;
  }
  .report-nav {
    margin-bottom: 16px;
  }
}
</style>
<style>
@media print {
  .topbar,
  .site-end,
  .toast,
  .report button:not(.report-item-title),
  .report .toggle,
  .report .feedback-actions,
  .report-nav,
  .report-end,
  .report-item-title > svg {
    display: none !important;
  }
  html,
  body {
    background: white !important;
    print-color-adjust: exact;
  }
  main.shell {
    width: 100%;
    padding: 0;
  }
  .report-item-title,
  .report .source,
  .report .coaching,
  .report .answer-back,
  .report .report-overview,
  .report .advice {
    break-inside: avoid;
  }
  .report .report-item-title {
    break-after: avoid;
  }
  .report .report-item,
  .report .report-overview {
    box-shadow: none;
  }
  .report .report-overview {
    overflow: visible;
  }
}
</style>
