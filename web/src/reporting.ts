import type { Question, Session } from './model'
import { average, dateText, dimensionNames, duration, modes, runTitle } from './utils'

export function metrics(run: Session, bank: Record<number, Question>) {
  const scores = run.answers.map((a) => a.feedback.score)
  const graded = run.answers.filter((a) => !a.skipped)
  const sources = [...new Set(graded.map((a) => a.feedback.mode))]
  const local = sources.includes('local')
  const labels = dimensionNames(local ? 'local' : 'ai')
  if (sources.length > 1 && local) labels[0] = '要点与专业'
  const dims = labels.map((label, i) => ({
    label,
    value: average(run.answers.map((a) => a.feedback.dims[i])),
  }))
  const focus = run.answers.map((a, i) => ({ a, i })).sort((l, r) => l.a.feedback.score - r.a.feedback.score)
  const weak = focus.filter((x) => x.a.feedback.score < 70)
  const worst = focus[0]?.a
  const topic = worst ? bank[worst.qid].topic : ''
  const suggestion = !worst
    ? '完成一题后再查看复盘。'
    : worst.skipped
      ? '先复习「' + topic + '」中跳过的题，读完要点后再独立回答一次。'
      : '下一步练习「' + topic + '」。' + worst.feedback.suggestion
  return {
    avg: average(scores),
    dims,
    seconds: run.answers.reduce((s, a) => s + a.seconds, 0),
    skipped: run.answers.length - graded.length,
    good: scores.filter((s) => s >= 70).length,
    followed: run.answers.reduce((n, a) => n + (a.rounds?.length || 0) + (a.supplement ? 1 : 0), 0),
    weak,
    focus,
    suggestion,
    local,
    sources: sources.map((k) => modes[k]).join(' / ') || '全部跳过',
  }
}

// 以缩进文本保留回答中的代码，避免导出的笔记把用户内容当成富文本。
function block(value: string) {
  return value
    .replace(/\r\n?/g, '\n')
    .split('\n')
    .map((line) => '    ' + line)
    .join('\n')
}
export function markdown(run: Session, bank: Record<number, Question>) {
  const m = metrics(run, bank)
  const lines = [
    '# 面试岛 · ' + runTitle(run.config) + '复盘',
    dateText(run.started) +
      ' · 完成 ' +
      run.cursor +
      ' / ' +
      run.config.count +
      ' 题 · 用时 ' +
      duration(m.seconds),
    '综合 ' + m.avg + ' 分 · ' + m.sources + ' · 跳过 ' + m.skipped + ' 题',
    m.dims.map((d) => d.label + ' ' + d.value + ' 分').join(' / '),
    '评分仅供练习参考。关键词匹配无法判断事实正确性。',
    '## 下一步',
    block(m.suggestion),
  ]
  run.answers.forEach((a, i) => {
    const q = bank[a.qid]
    lines.push(
      '## 第 ' + (i + 1) + ' 题 · ' + q.topic + ' · ' + a.feedback.score + ' 分',
      q.question,
      '### 我的回答',
      block(a.skipped ? '本题已跳过' : a.answer),
    )
    a.rounds?.forEach((r, i) => {
      lines.push('### 追问 ' + (i + 1) + ' 与补答 · ' + modes[r.mode], block(r.prompt), block(r.answer))
      if (r.issue) lines.push(block(r.issue))
    })
    if (a.follow_up) {
      lines.push(
        '### 追问 ' + ((a.rounds?.length || 0) + 1) + ' 与补答 · ' + modes[a.follow_mode || 'local'],
        block(a.follow_up),
        block(a.supplement || '未补答'),
      )
      if (a.follow_issue && a.follow_issue !== a.feedback.issue) lines.push(block(a.follow_issue))
    }
    const gained = a.initial_missing?.filter((t) => !a.feedback.missing.includes(t))
    if (gained?.length) lines.push('补答新增的要点', block(gained.join('、')))
    lines.push(
      '### 反馈 · ' + modes[a.feedback.mode],
      block(a.feedback.summary),
      block(a.feedback.suggestion),
    )
    if (a.feedback.issue) lines.push(block(a.feedback.issue))
    if (a.feedback.missing.length) lines.push('可再核对 ' + a.feedback.missing.join('、'))
    lines.push('### 参考要点', block(q.reference))
    if (q.source) lines.push('[' + q.source.title + ' · ' + q.source.section + '](' + q.source.url + ')')
    else lines.push('旧版自备练习题，未附外部出处。')
  })
  return lines.join('\n\n') + '\n'
}
