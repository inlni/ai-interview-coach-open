<script setup lang="ts">
import { computed, ref } from 'vue'
import {
  Sparkles,
  ChevronDown,
  ArrowRight,
  ChevronRight,
  BriefcaseBusiness,
  ListChecks,
  Pencil,
  RotateCw,
  Play,
  FileUser,
  BookOpenCheck,
  Star,
  CircleCheck,
  CalendarDays,
  Flame,
  Target,
} from '@lucide/vue'
import {
  data,
  selectedRole,
  selectedCount,
  questions,
  navigate,
  openRoles,
  catalog,
  roles,
  createRun,
  starting,
  today,
  now,
  panel,
  unfinished,
  due,
  visitSession,
  mode,
  provider,
  practice,
} from './store'
import { dayKey, roleName, runTitle, streak, modes } from './utils'
import QuestionRow from './QuestionRow.vue'
import RoleIcon from './RoleIcon.vue'

const directions = ['前端', '后端', '数据分析', 'Agent', '产品经理', '用户运营']
const bankCounts = computed(() =>
  Object.fromEntries(roles.value.map((r) => [r, catalog.value.filter((q) => q.direction === r).length])),
)
const poolCount = computed(
  () => catalog.value.filter((q) => q.direction === selectedRole.value && !q.case).length,
)
const counts = computed(() =>
  [...new Set([3, 5, 8, 10, 15, 20, selectedCount.value].map((n) => Math.min(n, poolCount.value)))].sort(
    (a, b) => a - b,
  ),
)
const activeCount = computed(() => Math.min(poolCount.value, selectedCount.value))
const round = ref(0)
const suggested = computed(() => {
  const start = (round.value * 4) % data.picks.length
  return [...data.picks.slice(start), ...data.picks.slice(0, start)].slice(0, 4)
})
const week = computed(() => {
  const date = new Date(now.value * 1000)
  const begin = new Date(date)
  begin.setDate(date.getDate() - ((date.getDay() + 6) % 7))
  const dates = new Set(data.activity.map((r) => dayKey(r.at)))
  return Array.from('一二三四五六日').map((label, i) => {
    const d = new Date(begin)
    d.setDate(begin.getDate() + i)
    return {
      day: d.getDate(),
      label,
      current: d.toDateString() === date.toDateString(),
      done: dates.has(dayKey(d.getTime() / 1000)),
    }
  })
})
const countStreak = computed(() => streak(data.activity, now.value))
const progress = computed(() => Math.min(1, today.value.length / data.user.goal))
const starCount = computed(() => Object.values(data.memory).filter((it) => it.favorite).length)
const cont = computed(() => unfinished.value[0])
function start() {
  createRun({ count: activeCount.value, kind: 'interview' })
}
</script>
<template>
  <section class="hero" aria-label="快捷模拟面试">
    <div class="hero-viewport" aria-hidden="true"><div class="hero-art"></div></div>
    <div class="hero-content">
      <div class="hero-label"><Sparkles :size="16" fill="currentColor" stroke-width="1.6" />AI 模拟面试</div>
      <h1>今天，想练<span>哪个岗位？</span></h1>
      <p>小屿会根据你的回答追问，<span>结束后生成复盘报告。</span></p>
      <div class="hero-form">
        <button class="hero-input hero-role" @click="openRoles()">
          <BriefcaseBusiness :size="19" /><span>{{ roleName(selectedRole) }}</span
          ><ChevronDown :size="16" />
        </button>
        <label class="hero-input hero-count">
          <ListChecks :size="19" />{{ activeCount }} 道题<ChevronDown :size="16" />
          <select
            aria-label="题目数量"
            :value="activeCount"
            @change="selectedCount = Number(($event.target as HTMLSelectElement).value)"
          >
            <option v-for="n in counts" :key="n" :value="n">{{ n }} 道题</option>
          </select>
        </label>
        <button class="btn primary hero-go" @click="start" :disabled="starting">
          开始面试<ArrowRight :size="19" />
        </button>
      </div>
    </div>
  </section>
  <button v-if="mode !== 'local'" class="link active-model" @click="panel = 'model'">
    当前使用 {{ mode === 'server' ? provider : modes[mode] }} 在线评分，提交回答可能消耗额度 · 更改
  </button>

  <button v-if="cont" class="continue card" @click="visitSession(cont.id)">
    <span class="continue-play"><Play :size="16" fill="currentColor" /></span>
    <span
      ><strong>继续上次练习</strong
      ><span>{{ runTitle(cont.config) }} · 已完成 {{ cont.cursor }} / {{ cont.config.count }} 题</span></span
    >
    <ArrowRight :size="19" />
  </button>

  <div class="dashboard">
    <div class="home-left">
      <section class="career-block" aria-label="岗位题库">
        <div class="section-top">
          <h2>岗位题库</h2>
          <button class="link" @click="openRoles('browse')">
            {{ roles.length }} 个方向 · {{ catalog.length }} 题 <ChevronRight :size="16" />
          </button>
        </div>
        <div class="career-grid">
          <button
            v-for="role in directions"
            :key="role"
            class="card career-card"
            @click="navigate('bank?role=' + encodeURIComponent(role))"
          >
            <RoleIcon :role="role" />
            <div>
              <strong>{{ roleName(role) }}</strong><small>{{ bankCounts[role] }} 道题</small>
            </div>
            <ChevronRight :size="16" class="career-arrow" />
          </button>
        </div>
      </section>

      <section class="home-suggest card">
        <div class="section-top">
          <h2>今日推荐</h2>
          <button class="tag-control" @click="panel = 'settings'" title="设置目标题库">
            {{ roleName(data.user.role) }}<ChevronDown :size="13" />
          </button>
          <button class="link refresh" v-if="data.picks.length > 4" @click="round++">
            <RotateCw :size="15" />换一批
          </button>
        </div>
        <QuestionRow
          v-for="(p, i) in suggested"
          :q="questions[p.id]"
          :sequence="i + 1"
          :key="p.id"
          :hint="p.reason === '还没练过' ? '' : p.reason"
        />
        <div class="suggest-footer">
          <button class="link blue" :disabled="starting" @click="practice(suggested.map((p) => p.id))">
            练习这 {{ suggested.length }} 题<ArrowRight :size="15" />
          </button>
        </div>
      </section>
    </div>
    <aside class="home-right">
      <section class="card progress-card">
        <div class="section-top">
          <h2>今日进度</h2>
          <button class="link" @click="panel = 'settings'"><Pencil :size="14" />调整目标</button>
        </div>
        <div class="progress-middle">
          <div class="progress-ring" :style="{ '--angle': progress * 360 + 'deg' }">
            <div>
              <strong
                >{{ today.length }}<small> / {{ data.user.goal }}</small></strong
              ><span>今日练习</span>
            </div>
          </div>
          <div class="progress-counters">
            <div>
              <span><Flame :size="18" class="orange-fill" />连续练习</span
              ><strong>{{ countStreak }} <small>天</small></strong>
            </div>
            <div>
              <span><CircleCheck :size="17" class="green" />累计答题</span
              ><strong>{{ data.activity.length }} <small>题</small></strong>
            </div>
          </div>
        </div>
        <div class="weekline" aria-label="本周练习日历">
          <div
            v-for="w in week"
            :key="w.label"
            :class="{ current: w.current, done: w.done }"
            :title="w.done ? '已练习' : w.current ? '今天' : '未练习'"
          >
            <span>{{ w.label }}</span><b
              ><CircleCheck v-if="w.done" :size="20" /><template v-else>{{ w.day }}</template></b
            >
          </div>
        </div>
      </section>
      <section class="card shortcuts">
        <h2>我的练习</h2>
        <button @click="navigate('review')">
          <span class="s-icon purple"><BookOpenCheck /></span>待复习<span>{{ due.length }} 题</span
          ><ChevronRight />
        </button>
        <button @click="navigate('bank?tab=favorite')">
          <span class="s-icon amber"><Star /></span>我的收藏<span>{{ starCount }} 题</span><ChevronRight />
        </button>
        <button @click="navigate('records')">
          <span class="s-icon blue"><CalendarDays /></span>练习记录<span>{{ data.runs.length }} 场</span
          ><ChevronRight />
        </button>
      </section>
      <button class="card resume-card" @click="navigate('resume')">
        <span class="resume-art"><FileUser /><Target /></span>
        <strong>简历定制面试</strong>
        <span>根据简历和岗位要求匹配题目</span>
        <b>去定制 <ArrowRight :size="15" /></b>
      </button>
    </aside>
  </div>
</template>
