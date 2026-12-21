<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import {
  Search,
  X,
  Shuffle,
  RotateCcw,
  BookOpen,
  Star,
  ArrowRight,
  NotebookPen,
  ListFilter,
  BadgeCheck,
  LibraryBig,
} from '@lucide/vue'
import { catalog, data, navigate, params, practice, roles, route, selectedRole, starting } from './store'
import { levels, matches, roleName } from './utils'
import QuestionRow from './QuestionRow.vue'
import RoleIcon from './RoleIcon.vue'
import Pager from './Pager.vue'
const query = ref(''),
  level = ref(0),
  role = ref(''),
  topic = ref(''),
  tab = ref(''),
  source = ref(false)
const order = ref('default'),
  position = ref(1),
  pageSize = 12
const rows = ref<HTMLElement>()
const roleList = computed(() => ['', ...roles.value])
const sourcedTotal = computed(() => catalog.value.filter((q) => q.source).length)
const counts = computed(() =>
  Object.fromEntries(
    roleList.value.map((r) => [r, catalog.value.filter((q) => !r || q.direction === r).length]),
  ),
)
const rolePool = computed(() => catalog.value.filter((q) => !role.value || role.value === q.direction))
const topics = computed(() =>
  [...new Set(rolePool.value.map((q) => q.topic))].sort((a, b) => a.localeCompare(b, 'zh-CN')),
)
const tabs = [
  { id: '', name: '全部题目' },
  { id: 'new', name: '未练习' },
  { id: 'done', name: '练过的' },
  { id: 'favorite', name: '我的收藏' },
  { id: 'review', name: '待加强' },
  { id: 'note', name: '有笔记' },
]
function read() {
  const get = (s: string) => params.value.get(s) || ''
  role.value = roles.value.includes(get('role')) ? get('role') : ''
  topic.value = topics.value.includes(get('topic')) ? get('topic') : ''
  tab.value = tabs.some((t) => t.id === get('tab')) ? get('tab') : ''
  query.value = get('q').slice(0, 100)
  level.value = levels[Number(get('level'))] ? Number(get('level')) : 0
  source.value = get('source') === '1'
  order.value = ['level', 'weak', 'recent'].includes(get('order')) ? get('order') : 'default'
  position.value = 1
}
watch(route, read, { immediate: true })
const output = computed(() => {
  const pool = rolePool.value.filter((q) => {
    if (
      (level.value && level.value !== q.level) ||
      (topic.value && topic.value !== q.topic) ||
      (source.value && !q.source)
    )
      return false
    const m = data.memory[q.id]
    if (query.value.trim() && !matches(q, query.value, m?.note)) return false
    if (tab.value === 'favorite') return !!m?.favorite
    if (tab.value === 'review') return !!m?.review
    if (tab.value === 'note') return !!m?.note
    if (tab.value === 'new') return !m?.attempts
    if (tab.value === 'done') return !!m?.attempts
    return true
  })
  if (order.value === 'level') pool.sort((a, b) => a.level - b.level)
  else if (order.value === 'weak')
    pool.sort((a, b) => (data.memory[a.id]?.last_score ?? 101) - (data.memory[b.id]?.last_score ?? 101))
  else if (order.value === 'recent')
    pool.sort((a, b) => (data.memory[b.id]?.last_at ?? 0) - (data.memory[a.id]?.last_at ?? 0))
  return pool
})
const pages = computed(() => Math.ceil(output.value.length / pageSize))
const currentPage = computed(() => Math.max(1, Math.min(position.value, pages.value)))
const offset = computed(() => (currentPage.value - 1) * pageSize)
const pageItems = computed(() => output.value.slice(offset.value, offset.value + pageSize))
watch([role, query, tab, level, topic, order, source], () => {
  position.value = 1
  const values = new URLSearchParams()
  for (const [k, v] of Object.entries({
    role: role.value,
    q: query.value,
    tab: tab.value,
    level: level.value,
    topic: topic.value,
    order: order.value === 'default' ? '' : order.value,
    source: source.value ? 1 : 0,
  })) {
    if (v) values.set(k, String(v))
  }
  const address = 'bank' + (values.size ? '?' + values.toString() : '')
  if (location.hash !== '#' + address) history.replaceState(null, '', '#' + address)
  route.value = address
})
function filterRole(r: string) {
  role.value = r
  topic.value = ''
}
function reset() {
  filterRole('')
  level.value = 0
  source.value = false
  tab.value = ''
  query.value = ''
  order.value = 'default'
}
function jump(i: number) {
  position.value = i
  rows.value?.scrollIntoView({ block: 'start' })
}
function shuffle() {
  const ids = output.value.map((q) => q.id)
  for (let i = ids.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1))
    ;[ids[i], ids[j]] = [ids[j], ids[i]]
  }
  practice(ids.slice(0, 5))
}
function startInterview() {
  if (role.value) selectedRole.value = role.value
  navigate('setup')
}
</script>
<template>
  <div class="page-title">
    <div>
      <h1>面试题库</h1>
      <p>
        {{ roles.length }} 个方向 · {{ catalog.length }} 道题 ·
        {{ sourcedTotal === catalog.length ? '全部附有公开出处' : sourcedTotal + ' 道附有公开出处' }}
      </p>
    </div>
    <button class="btn primary" @click="startInterview">模拟面试<ArrowRight /></button>
  </div>
  <div class="bank-layout">
    <aside class="card roles">
      <h3>岗位方向</h3>
      <div class="role-list">
        <button v-for="r in roleList" :key="r" :class="{ picked: role === r }" @click="filterRole(r)">
          <RoleIcon v-if="r" :role="r" /><span v-else class="all"><LibraryBig :size="18" /></span>
          {{ r ? roleName(r) : '全部方向' }}<small>{{ counts[r] }}</small>
        </button>
      </div>
    </aside>
    <div class="stack">
      <div class="card filters">
        <div class="row between top">
          <label class="search-box expand">
            <Search /><input
              v-model="query"
              aria-label="搜索题库"
              maxlength="100"
              placeholder="输入题号（如 #14）、关键词或笔记"
            />
            <button v-if="query" aria-label="清空搜索" @click="query = ''"><X /></button>
          </label>
          <button class="btn soft" @click="shuffle" :disabled="starting || !output.length">
            <Shuffle />随机练 {{ Math.min(5, output.length) }} 题
          </button>
        </div>
        <div class="bank-choose">
          <select
            class="select mobile-roles"
            aria-label="岗位方向"
            :value="role"
            @change="filterRole(($event.target as HTMLSelectElement).value)"
          >
            <option v-for="r in roleList" :key="r" :value="r">
              {{ r ? roleName(r) : '全部方向' }} ({{ counts[r] }})
            </option>
          </select>
          <select class="select" v-model="level" aria-label="难度">
            <option v-for="(name, i) in levels" :key="i" :value="i">{{ name }}</option>
          </select>
          <select class="select" v-model="topic" aria-label="知识点">
            <option value="">全部知识点</option>
            <option v-for="s in topics" :key="s" :value="s">{{ s }}</option>
          </select>
          <label v-if="sourcedTotal < catalog.length" class="toggle"
            ><input type="checkbox" v-model="source" />只看有出处的题<BadgeCheck class="blue" :size="16"
          /></label>
          <button class="link" @click="reset"><RotateCcw :size="14" />重置</button>
        </div>
      </div>
      <section ref="rows" class="card bank-list">
        <div class="tabs" aria-label="题目状态">
          <button v-for="t in tabs" :key="t.id" :class="{ picked: tab === t.id }" @click="tab = t.id">
            <Star v-if="t.id === 'favorite'" :size="15" /><NotebookPen v-if="t.id === 'note'" :size="15" />{{
              t.name
            }}
          </button>
        </div>
        <div class="row between list-sub">
          <small>{{ role ? roleName(role) : '全部方向' }} · {{ output.length }} 道题</small>
          <label class="row">
            <ListFilter :size="15" />
            <select aria-label="题目排序" v-model="order">
              <option value="default">默认排序</option>
              <option value="level">由浅入深</option>
              <option value="weak">低分优先</option>
              <option value="recent">最近练习</option>
            </select>
          </label>
        </div>
        <template v-if="output.length">
          <QuestionRow
            v-for="(q, i) in pageItems"
            :q="q"
            :sequence="offset + i + 1"
            :show-role="!role"
            :key="q.id"
            :hint="
              tab === 'note'
                ? data.memory[q.id].note.slice(0, 30)
                : data.memory[q.id]?.attempts
                  ? '上次 ' + data.memory[q.id].last_score + ' 分'
                  : ''
            "
          />
          <Pager :page="currentPage" :pages="pages" @jump="jump" />
        </template>
        <div class="empty" v-else>
          <BookOpen />
          <h3>{{ tab === 'favorite' ? '没有符合条件的收藏' : '没有符合条件的题目' }}</h3>
          <p>
            {{
              tab === 'favorite' ? '点击题目右侧的星标，就能在这里找到它。' : '试试其他关键词或放宽筛选条件。'
            }}
          </p>
          <button class="btn soft" @click="reset">查看全部题目</button>
        </div>
      </section>
    </div>
  </div>
</template>
<style scoped>
.bank-layout {
  display: grid;
  grid-template-columns: 225px minmax(0, 1fr);
  gap: var(--space);
  align-items: start;
}
.roles {
  padding: 20px 13px 15px;
  --size: 26px;
}
.roles h3 {
  margin: 0 12px 14px;
}
.role-list {
  display: flex;
  flex-direction: column;
  gap: 3px;
}
.role-list button {
  padding: 8px 11px;
  display: flex;
  align-items: center;
  gap: 10px;
  border-radius: 9px;
  font-size: 14px;
  color: var(--text);
  text-align: left;
}
.all {
  display: inline-flex;
  width: 26px;
  justify-content: center;
}
.role-list button:hover {
  background: var(--soft);
}
.role-list button.picked {
  background: var(--pale);
  color: var(--main);
  font-weight: 600;
}
.role-list small {
  margin-left: auto;
  font-size: 12px;
}
.role-list .picked small {
  color: inherit;
}
.filters {
  padding: 22px 26px;
}
.top {
  gap: 14px;
}
.top .btn {
  height: 48px;
}
.bank-choose {
  margin-top: 16px;
  display: flex;
  gap: 14px;
  align-items: center;
  flex-wrap: wrap;
}
.bank-choose .select {
  width: auto;
  max-width: 200px;
  padding: 8px 34px 8px 14px;
}
.bank-choose .link {
  margin-left: auto;
}
.bank-choose .toggle {
  margin-left: 6px;
}
.mobile-roles {
  display: none;
}
.bank-list {
  padding: 0 26px 24px;
  scroll-margin-top: 90px;
  overflow: hidden;
}
.tabs {
  display: flex;
  gap: 27px;
  white-space: nowrap;
  overflow: auto;
  border-bottom: 1px solid var(--line);
  scrollbar-width: thin;
}
.tabs button {
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 19px 0 17px;
  color: var(--muted);
  gap: 5px;
  border-bottom: 3px solid transparent;
}
.tabs .picked,
.tabs button:hover {
  color: var(--main);
}
.tabs .picked {
  font-weight: 600;
  border-color: var(--main);
}
.list-sub {
  margin: 15px 0 0;
  color: var(--muted);
}
.list-sub label {
  gap: 4px;
}
.list-sub select {
  font-size: 13px;
  background: transparent;
  border: 0;
}
@media (max-width: 1050px) {
  .bank-layout {
    grid-template-columns: 200px minmax(0, 1fr);
  }
  .tabs {
    gap: 17px;
  }
  .tabs button {
    font-size: 14px;
  }
  .bank-choose {
    gap: 9px;
  }
  .role-list button {
    padding: 8px 6px;
  }
}
@media (max-width: 900px) {
  .bank-layout {
    display: block;
  }
  .roles {
    display: none;
  }
  .mobile-roles {
    display: block;
  }
}
@media (max-width: 650px) {
  .filters {
    padding: 15px;
  }
  .bank-list {
    padding: 0 16px 18px;
  }
  .bank-choose {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 10px;
  }
  .bank-choose .select {
    width: 100%;
    font-size: 13px;
    max-width: none;
    padding-left: 10px;
    min-width: 0;
  }
  .bank-choose .select:nth-of-type(3) {
    grid-column: span 2;
  }
  .bank-choose .toggle {
    font-size: 13px;
    margin-left: 0;
    gap: 6px;
  }
  .bank-choose .toggle svg {
    display: none;
  }
  .bank-choose .link {
    justify-self: end;
  }
  .top {
    gap: 6px;
  }
  .top .btn {
    padding: 0 10px;
    font-size: 13px;
    height: 43px;
  }
  .top .btn svg {
    width: 15px;
  }
  .search-box {
    padding: 0 10px;
    gap: 4px;
  }
  .search-box input {
    font-size: 13px;
    height: 41px;
  }
  .tabs {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 5px;
    border: 0;
    margin-top: 14px;
  }
  .tabs button {
    font-size: 13px;
    min-height: 36px;
    border: 0;
    padding: 5px;
    border-radius: 9px;
    gap: 3px;
  }
  .tabs .picked {
    background: #edf4ff;
  }
  .page-title {
    position: relative;
  }
  .page-title p {
    font-size: 13px;
    margin-top: 11px;
  }
  .page-title .btn {
    position: absolute;
    top: 0;
    right: 0;
  }
  .page-title .btn {
    padding: 0 12px;
    height: 36px;
    font-size: 13px;
  }
}
</style>
