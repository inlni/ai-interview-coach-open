import type { Activity, Config, Question, Mark } from './model'

export const levels = ['全部难度', '基础', '进阶', '挑战']
export const modes: Record<string, string> = {
  local: '本地分析',
  server: '站点 AI',
  zhipu: '智谱 GLM',
  deepseek: 'DeepSeek',
  skipped: '跳过',
  legacy: '旧版导入',
}
export const kinds = { targeted: '简历定制', practice: '专项练习', interview: '模拟面试', review: '复习巩固' }
export const roles: Record<string, string> = {
  前端: '前端开发',
  后端: '后端开发',
  Agent: 'AI Agent',
  通用: '通用面试',
  全部: '综合方向',
}
export const roleName = (s: string) => roles[s] || s
export const runTitle = (c: Config) => roleName(c.role) + ' · ' + kinds[c.kind]
export const dimensionNames = (mode: string) => [
  mode === 'local' ? '要点相关度' : '专业准确性',
  '表达清晰度',
  '内容完整性',
]
export const dayKey = (seconds: number) => new Date(seconds * 1000).toLocaleDateString('sv-SE')
export const dateText = (s: number) =>
  new Date(s * 1000).toLocaleString('zh-CN', {
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  })
export function duration(n: number) {
  if (n < 60) return Math.floor(n) + ' 秒'
  if (n < 3600) return Math.floor(n / 60) + ' 分 ' + (n % 60 ? Math.floor(n % 60) + ' 秒' : '')
  return Math.floor(n / 3600) + ' 小时 ' + Math.floor((n % 3600) / 60) + ' 分'
}
export function clock(seconds: number) {
  return [Math.floor(seconds / 60), Math.floor(seconds % 60)].map((n) => String(n).padStart(2, '0')).join(':')
}
export function average(values: number[]) {
  return values.length ? Math.round(values.reduce((sum, v) => sum + v, 0) / values.length) : 0
}
export function dueText(m: Mark | undefined, now: number) {
  if (!m?.due) return ''
  if (m.due <= now) return '可以复习'
  const wait = m.due - now
  if (wait < 3600) return Math.ceil(wait / 60) + ' 分钟后'
  if (wait < 86400) return Math.ceil(wait / 3600) + ' 小时后'
  return Math.ceil(wait / 86400) + ' 天后'
}
export function streak(days: Activity[], now: number) {
  const finished = new Set(days.map((a) => dayKey(a.at)))
  let t = finished.has(dayKey(now)) ? now : now - 86400
  let i = 0
  while (finished.has(dayKey(t))) {
    i++
    t -= 86400
  }
  return i
}
export const norm = (s: string) => s.normalize('NFKC').trim().toLowerCase().replace(/\s+/g, '')
export function matches(q: Question, query: string, note?: string) {
  const byId = query
    .trim()
    .normalize('NFKC')
    .match(/^#(\d+)$/)
  if (byId) return q.id === Number(byId[1])
  if (note && norm(note).includes(norm(query))) return true
  const text = norm(
    [q.id, q.question, q.topic, q.direction, roleName(q.direction), ...q.tags, q.source?.title || ''].join(
      ' ',
    ),
  )
  return query
    .trim()
    .split(/\s+/)
    .every((key) => text.includes(norm(key)))
}
export function download(filename: string, content: string, mime = 'text/markdown') {
  const url = URL.createObjectURL(new Blob([content], { type: mime + ';charset=utf-8' }))
  const link = document.createElement('a')
  link.download = filename
  link.href = url
  link.click()
  setTimeout(() => URL.revokeObjectURL(url), 3000)
}
export function summaryScore(n: number) {
  return n >= 85 ? '表现出色' : n >= 70 ? '平均分达标' : n >= 50 ? '继续巩固' : '需要再练'
}
