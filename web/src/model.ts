export interface Question {
  id: number
  direction: string
  question: string
  reference: string
  source?: { title: string; section: string; url: string }
  case?: string
  topic: string
  level: number
  tags: string[]
  concepts: string[]
}
export interface Mark {
  qid: number
  favorite: number
  review: number
  streak: number
  gap: number
  last_score: number | null
  best: number | null
  last_at: number | null
  due: number | null
  attempts: number
  note: string
}
export type Mode = 'local' | 'deepseek' | 'zhipu' | 'server'
export interface Config {
  kind: 'interview' | 'practice' | 'review' | 'targeted'
  role: string
  count: number
  level: number
  sourced: boolean
  instant: boolean
  follow: boolean
  follow_depth?: number
  mode: Mode
  skills: string[]
  job_skills: string[]
}
export interface PickItem {
  id: number
  reason: string
}
export interface Overview {
  id: string
  config: Config
  started: number
  updated: number
  closed: number | null
  cursor: number
  score: number | null
  seconds: number
}
export interface Grade {
  dims: number[]
  score: number
  mode: string
  hits: string[]
  missing: string[]
  summary: string
  suggestion: string
  issue?: string
}
export interface Reply {
  qid: number
  answer: string
  seconds: number
  follow_up: string
  follow_mode?: string
  follow_issue?: string
  rounds?: { prompt: string; answer: string; mode: string; issue?: string }[]
  initial_missing?: string[]
  follow_skipped?: boolean
  supplement: string
  skipped: boolean
  feedback: Grade
}
export interface Session extends Omit<Overview, 'score' | 'seconds'> {
  pending: Omit<Reply, 'feedback'> | null
  plan: PickItem[]
  answers: Reply[]
}
export interface Activity {
  run_id: string | null
  qid: number
  score: number
  mode: string
  dims: number[]
  at: number
  seconds: number
}
export interface HistoryItem extends Omit<Activity, 'qid' | 'dims'> {
  detail: Reply | null
  closed: number | null
}
export interface State {
  user: { id: number; handle: string | null; name: string; role: string; goal: number; created: number }
  memory: Record<number, Mark>
  runs: Overview[]
  activity: Activity[]
  picks: PickItem[]
}
export interface Boot extends State {
  questions: Question[]
  roles: string[]
  provider: string | null
}
export interface Match {
  resume: string[]
  jd: string[]
  roles: string[]
}
