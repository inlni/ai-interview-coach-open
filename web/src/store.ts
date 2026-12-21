import { computed, reactive, ref, shallowRef } from 'vue'
import type { Boot, Config, Mode, Mark, Session, State, Question, Match } from './model'
import { dayKey } from './utils'

export const catalog = shallowRef<Question[]>([])
export const questions = computed<Record<number, Question>>(() =>
  Object.fromEntries(catalog.value.map((q) => [q.id, q])),
)
export const roles = ref<string[]>([])
export const provider = ref<string | null>(null)
export const data = reactive<State>({
  user: { id: 0, handle: null, name: '访客', role: '前端', goal: 5, created: 0 },
  memory: {},
  runs: [],
  activity: [],
  picks: [],
})
export const current = shallowRef<Session | null>(null)
export const ready = ref(false),
  loadingError = ref(''),
  starting = ref(false)
export const now = ref(Date.now() / 1000)
setInterval(() => (now.value = Date.now() / 1000), 30000)
export const today = computed(() => data.activity.filter((a) => dayKey(a.at) === dayKey(now.value)))
export const due = computed(() =>
  Object.values(data.memory)
    .filter((m) => m.review || (m.due && m.due <= now.value))
    .sort(
      (a, b) =>
        b.review - a.review || (a.last_score ?? 0) - (b.last_score ?? 0) || (a.due ?? 0) - (b.due ?? 0),
    ),
)
export const unfinished = computed(() => data.runs.filter((r) => !r.closed))
export const completed = computed(() => data.runs.filter((r) => r.closed))
export const mode = ref<Mode>('local')
export const privateKey = ref('')
export const selectedRole = ref('前端')
export const selectedCount = ref(5)
export const selection = ref<Match | null>(null)
export const resumeText = ref(''),
  jobText = ref('')
export const message = ref('')
export type Panel = 'account' | 'settings' | 'model' | 'roles' | 'search' | 'help' | 'none'
export const panel = ref<Panel>('none')
export const detail = ref<number | null>(null)
export const roleAction = ref<'select' | 'browse'>('select')
let messageTimer = 0
export function notify(s: string) {
  message.value = s
  clearTimeout(messageTimer)
  messageTimer = window.setTimeout(() => (message.value = ''), 3600)
}

export class ApiError extends Error {
  constructor(
    msg: string,
    public code: number,
  ) {
    super(msg)
  }
}

export async function api<T>(
  url: string,
  body?: unknown,
  method?: string,
  headers: Record<string, string> = {},
): Promise<T> {
  const isForm = body instanceof FormData
  const req: RequestInit = {
    method: method || (body === undefined ? 'GET' : 'POST'),
    headers: {
      'X-Interview-Island': '1',
      ...(data.user.id ? { 'X-Island-User': String(data.user.id) } : {}),
      ...(isForm || body === undefined ? {} : { 'Content-Type': 'application/json' }),
      ...headers,
    },
    body: isForm ? body : JSON.stringify(body),
    signal: AbortSignal.timeout(80000),
  }
  let response: Response
  try {
    response = await fetch('/api' + url, req)
  } catch {
    throw new ApiError('连接中断，请确认面试岛服务仍在运行，再重试。', 0)
  }
  const result = await response.json().catch(() => null)
  if (!response.ok) throw new ApiError(result?.detail || '服务暂时出错，请稍后重试。', response.status)
  return result
}
export function fail(e: unknown) {
  notify(e instanceof Error ? e.message : '操作失败，请重试。')
}
export function applyState(result: State) {
  Object.assign(data, {
    user: result.user,
    memory: result.memory,
    runs: result.runs,
    activity: result.activity,
    picks: result.picks,
  })
  now.value = Date.now() / 1000
}
export async function refresh() {
  applyState(await api<State>('/state'))
}
export async function boot() {
  loadingError.value = ''
  try {
    const r = await api<Boot>('/boot')
    catalog.value = r.questions
    roles.value = r.roles
    provider.value = r.provider
    applyState(r)
    selectedRole.value = r.user.role
    ready.value = true
  } catch (e) {
    loadingError.value = (e as Error).message
  }
}

export const route = ref(location.hash.slice(1) || 'home')
export const page = computed(() => route.value.split(/[/?]/)[0] || 'home')
export const params = computed(() => new URLSearchParams(route.value.split('?')[1]))
export const pathId = computed(() => route.value.split('?')[0].split('/')[1] || '')
export function closePanels() {
  panel.value = 'none'
  detail.value = null
}
export function navigate(to: string, replace = false) {
  closePanels()
  if (replace) location.replace('#' + to)
  else location.hash = to
}
window.addEventListener('hashchange', () => {
  closePanels()
  route.value = location.hash.slice(1) || 'home'
  window.scrollTo(0, 0)
})

function transferDrafts(target?: number) {
  try {
    const oldPrefix = 'island:' + data.user.id + ':'
    for (const key of Object.keys(sessionStorage)) {
      if (!key.startsWith('island:')) continue
      if (target && key.startsWith(oldPrefix)) {
        if (target === data.user.id) continue
        const value = sessionStorage.getItem(key)
        if (value) sessionStorage.setItem('island:' + target + ':' + key.slice(oldPrefix.length), value)
      }
      sessionStorage.removeItem(key)
    }
  } catch {
    // 隐私模式下可能没有会话存储权限，账号操作仍应生效。
  }
}
const tabs = typeof BroadcastChannel === 'function' ? new BroadcastChannel('island-account') : null
tabs?.addEventListener('message', (event) => {
  if (event.data?.event !== 'changed' || event.data.from !== data.user.id) return
  transferDrafts(event.data.keep ? event.data.to : undefined)
  location.replace('#home')
  location.reload()
})
export function onAccount(result: State, keepDrafts = false) {
  tabs?.postMessage({ event: 'changed', from: data.user.id, to: result.user.id, keep: keepDrafts })
  transferDrafts(keepDrafts ? result.user.id : undefined)
  privateKey.value = ''
  mode.value = 'local'
  current.value = null
  resumeText.value = ''
  jobText.value = ''
  selection.value = null
  applyState(result)
  selectedRole.value = data.user.role
  selectedCount.value = 5
  navigate('home', true)
}
export async function updateMark(
  id: number,
  fields: { note?: string; review?: boolean; favorite?: boolean },
) {
  const result = await api<Mark>('/marks/' + id, fields, 'PATCH')
  data.memory[id] = result
  now.value = Date.now() / 1000
}
export async function toggleFav(id: number) {
  const selected = !data.memory[id]?.favorite
  try {
    await updateMark(id, { favorite: selected })
    notify(selected ? '已加入收藏' : '已取消收藏')
  } catch (e) {
    fail(e)
  }
}
export async function toggleReview(id: number) {
  const selected = !data.memory[id]?.review
  try {
    await updateMark(id, { review: selected })
    notify(selected ? '已加入重点复习' : '已移出复习计划')
  } catch (e) {
    fail(e)
  }
}
export function chooseRole(direction: string) {
  if (roleAction.value === 'browse') navigate('bank?role=' + encodeURIComponent(direction))
  else {
    selectedRole.value = direction
    panel.value = 'none'
  }
}
export function openRoles(action: 'select' | 'browse' = 'select') {
  roleAction.value = action
  panel.value = 'roles'
}
export async function createRun(setup: Partial<Config> & { qids?: number[] }) {
  if (starting.value) return
  if (['deepseek', 'zhipu'].includes(mode.value) && !privateKey.value) {
    panel.value = 'model'
    notify('请先输入模型密钥')
    return
  }
  starting.value = true
  try {
    const r = await api<Session>('/runs', {
      role: selectedRole.value,
      count: selectedCount.value,
      mode: mode.value,
      ...setup,
    })
    current.value = r
    navigate('session/' + r.id)
    await refresh()
  } catch (e) {
    fail(e)
  } finally {
    starting.value = false
  }
}
export function practice(qids: number[], kind: 'practice' | 'review' = 'practice') {
  if (!qids.length) {
    notify('没有可练习的题目')
    return
  }
  return createRun({ kind, qids: qids.slice(0, 20) })
}
export function visitSession(id: string) {
  navigate('session/' + id)
}
export function visitReport(id: string, qid?: number) {
  navigate('report/' + id + (qid ? '?qid=' + qid : ''))
}
