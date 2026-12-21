<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import {
  Search,
  ChevronDown,
  BookOpen,
  Settings,
  UserRound,
  LoaderCircle,
  LogIn,
  Menu,
  X,
  Star,
  FileUser,
  BookOpenCheck,
  CircleHelp,
  LogOut,
  History,
  Bot,
  House,
  SlidersHorizontal,
} from '@lucide/vue'
import {
  panel,
  page,
  route,
  navigate,
  ready,
  message,
  data,
  due,
  loadingError,
  boot,
  detail,
  api,
  onAccount,
  fail,
  mode,
  provider,
} from './store'
import { modes } from './utils'
import type { State } from './model'
import Home from './Home.vue'
import SetupView from './SetupView.vue'
import Bank from './Bank.vue'
import Review from './Review.vue'
import Records from './Records.vue'
import RunView from './RunView.vue'
import Panels from './Panels.vue'
import QuestionDetail from './QuestionDetail.vue'

const items = [
  { id: 'home', name: '首页', icon: House },
  { id: 'setup', name: '模拟面试', icon: Bot },
  { id: 'bank', name: '面试题库', icon: BookOpen },
  { id: 'review', name: '复习中心', icon: BookOpenCheck },
  { id: 'records', name: '练习记录', icon: History },
]
const menu = ref(false),
  mobile = ref(false)
const active = computed(
  () => ({ session: 'setup', report: 'records', resume: 'setup' })[page.value] || page.value,
)
const viewKey = computed(() => (['session', 'report'].includes(page.value) ? route.value : page.value))
const links = [
  { name: '我的收藏', href: 'bank?tab=favorite', icon: Star },
  { name: '简历定制', href: 'resume', icon: FileUser },
]
function toggleMenu(which: 'account' | 'mobile') {
  menu.value = which === 'account' && !menu.value
  mobile.value = which === 'mobile' && !mobile.value
}
function openLink(href: string) {
  hide()
  navigate(href)
}
function hide() {
  menu.value = false
  mobile.value = false
}
function keypress(e: KeyboardEvent) {
  if (e.key === 'Escape') hide()
  if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
    e.preventDefault()
    if (panel.value === 'none' && !detail.value && page.value !== 'session') {
      panel.value = 'search'
    }
  }
}
async function logout() {
  try {
    onAccount(await api<State>('/logout', {}))
    hide()
  } catch (e) {
    fail(e)
  }
}
watch([route, panel, detail], hide)
watch(
  active,
  () => {
    document.title = (items.find((link) => link.id === active.value)?.name || 'AI 模拟面试') + ' · 面试岛'
  },
  { immediate: true },
)
onMounted(() => {
  boot()
  window.addEventListener('keydown', keypress)
})
onUnmounted(() => window.removeEventListener('keydown', keypress))
</script>

<template>
  <a href="#content" class="skip" @click.prevent="($refs.main as HTMLElement)?.focus()">跳到主要内容</a>
  <template v-if="ready">
    <header class="topbar" v-if="page !== 'session'">
      <div class="shell header-in">
        <a href="#home" class="logo" @click="hide"
          ><img src="/island.svg" width="39" height="39" alt="" />面试岛</a
        >
        <nav class="nav-links" aria-label="主导航">
          <a
            v-for="item in items"
            :key="item.id"
            :href="'#' + item.id"
            :aria-current="active === item.id ? 'page' : undefined"
            :class="{ selected: active === item.id }"
          >
            {{ item.name }}
            <i v-if="item.id === 'review' && due.length" class="red-dot"></i>
          </a>
        </nav>
        <div class="header-end">
          <button class="search-shortcut" aria-label="搜索面试题" @click="panel = 'search'">
            <Search :size="17" /><span>搜索面试题</span><kbd>Ctrl K</kbd>
          </button>
          <button
            class="icon-btn head-config"
            title="评分设置"
            aria-label="评分设置"
            @click="panel = 'model'"
          >
            <Settings :size="20" />
          </button>
          <div class="profile-anchor">
            <button
              class="profile"
              @click="toggleMenu('account')"
              :aria-expanded="menu"
              aria-label="我的账号"
            >
              <span class="avatar" :class="{ member: data.user.handle }"
                ><span v-if="data.user.handle">{{ data.user.name.slice(0, 1) }}</span
                ><UserRound v-else :size="20"
              /></span>
              <span>{{ data.user.name }}</span><ChevronDown :size="14" />
            </button>
            <template v-if="menu">
              <div class="outside" @click="hide"></div>
              <section class="account-list flyout">
                <div class="account-greet">
                  <strong>{{ data.user.name }}</strong><small>{{
                    data.user.handle ? '@' + data.user.handle : '当前使用访客档案'
                  }}</small>
                </div>
                <button v-if="!data.user.handle" class="blue" @click="panel = 'account'">
                  <LogIn />登录 / 注册
                </button>
                <button v-for="l in links" :key="l.href" @click="openLink(l.href)">
                  <component :is="l.icon" />{{ l.name }}
                </button>
                <button @click="panel = 'settings'"><SlidersHorizontal />个人设置</button>
                <button @click="panel = 'model'">
                  <Settings />评分设置<small>{{ mode === 'server' ? provider : modes[mode] }}</small>
                </button>
                <button @click="panel = 'help'"><CircleHelp />使用帮助</button>
                <button v-if="data.user.handle" @click="logout"><LogOut />退出登录</button>
              </section>
            </template>
          </div>
          <button
            class="icon-btn mobile-menu-btn"
            aria-label="打开导航"
            :aria-expanded="mobile"
            @click="toggleMenu('mobile')"
          >
            <X v-if="mobile" /><Menu v-else />
          </button>
        </div>
      </div>
      <template v-if="mobile">
        <div class="outside below" @click="hide"></div>
        <nav class="mobile-menu">
          <a
            v-for="item in items"
            :key="item.id"
            :href="'#' + item.id"
            :class="{ blue: active === item.id }"
            @click="hide"
            ><component :is="item.icon" />{{ item.name }}</a
          >
          <a href="#resume" @click="hide"><FileUser />简历定制</a>
        </nav>
      </template>
    </header>
    <main
      class="shell"
      :class="{ 'session-shell': page === 'session' }"
      tabindex="-1"
      id="content"
      ref="main"
      :key="viewKey"
    >
      <SetupView v-if="page === 'setup' || page === 'resume'" />
      <Bank v-else-if="page === 'bank'" />
      <Review v-else-if="page === 'review'" />
      <Records v-else-if="page === 'records'" />
      <RunView v-else-if="page === 'session' || page === 'report'" />
      <Home v-else />
    </main>
    <footer class="shell site-end" v-if="page !== 'session'">
      <span>面试岛 · AI 面试练习</span>
      <span class="footer-buttons"
        ><button @click="panel = 'help'">使用帮助</button><button @click="panel = 'settings'">数据管理</button
        ><button @click="panel = 'model'">{{ mode === 'server' ? provider : modes[mode] }}</button></span
      >
    </footer>
    <Panels v-if="panel !== 'none'" :key="panel" />
    <QuestionDetail v-if="detail" :key="detail" :item-id="detail" />
  </template>
  <section v-else class="waiting">
    <img src="/island.svg" width="54" height="54" alt="面试岛" />
    <template v-if="loadingError"
      ><p>{{ loadingError }}</p>
      <button class="btn primary" @click="boot">重新连接</button></template
    >
    <span v-else class="row"><LoaderCircle class="spin" />正在打开练习档案…</span>
  </section>
  <Transition name="toast"
    ><div v-if="message" class="toast" role="status">{{ message }}</div></Transition
  >
</template>
