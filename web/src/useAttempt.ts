import { computed, nextTick, onBeforeUnmount, onMounted, ref, shallowRef, watch } from 'vue'
import type { Session, Reply } from './model'
import {
  api,
  ApiError,
  current,
  data,
  fail,
  mode,
  navigate,
  notify,
  page,
  pathId,
  privateKey,
  questions,
  refresh,
} from './store'
import { useSpeech } from './useSpeech'

type Dialog = 'skip' | 'finish' | 'mic' | 'key' | ''

export function useAttempt() {
  const run = shallowRef<Session | null>(null)
  const feedback = shallowRef<Reply | null>(null)
  const busy = ref(false),
    error = ref(''),
    dialog = ref<Dialog>('')
  const answer = ref(''),
    seconds = ref(0),
    saved = ref(true)
  const speech = useSpeech(answer)
  const stage = computed(() => (run.value?.pending ? 'follow' : 'answer'))
  const step = computed(() => run.value?.plan[run.value.cursor])
  const question = computed(() => (step.value ? questions.value[step.value.id] : null))
  const roundIndex = computed(() => run.value?.pending?.rounds?.length || 0)
  const draft = computed(() =>
    run.value && step.value
      ? 'island:' +
        data.user.id +
        ':' +
        run.value.id +
        ':' +
        run.value.cursor +
        ':' +
        stage.value +
        (roundIndex.value ? ':' + roundIndex.value : '')
      : '',
  )
  const text = computed(() => run.value?.pending?.follow_up || question.value?.question || '')
  const working = computed(
    () => !!(run.value && !run.value.closed && !feedback.value && page.value === 'session'),
  )
  const canFinish = computed(() => !!(run.value?.cursor || run.value?.pending))
  const key = ref(''),
    local = ref(false)
  const isPersonal = computed(() => ['deepseek', 'zhipu'].includes(run.value?.config.mode || ''))
  const online = computed(() => run.value?.config.mode !== 'local' && !local.value)
  const keyRequired = computed(() => online.value && isPersonal.value && !key.value.trim())
  let valid = true,
    allowMic = false,
    timer = 0,
    draftKey = ''
  const id = pathId.value
  let last = 0
  function remember() {
    if (!draftKey || !working.value) return
    try {
      sessionStorage.setItem(draftKey, JSON.stringify({ answer: answer.value, seconds: seconds.value }))
      saved.value = true
    } catch {
      saved.value = false
    }
  }
  function discard() {
    if (draftKey)
      try {
        sessionStorage.removeItem(draftKey)
      } catch {
        /* 无存储权限时可继续在线作答 */
      }
    draftKey = ''
  }
  function restore() {
    draftKey = ''
    answer.value = ''
    seconds.value = 0
    if (!working.value) return
    try {
      const draftValue = JSON.parse(sessionStorage.getItem(draft.value) || 'null')
      if (typeof draftValue?.answer === 'string') answer.value = draftValue.answer.slice(0, 5000)
      seconds.value = Math.min(86400, Math.max(0, Number(draftValue?.seconds) || 0))
    } catch {
      saved.value = false
    }
    draftKey = draft.value
    last = Date.now()
  }
  function tick() {
    const time = Date.now()
    if (!working.value || busy.value || document.hidden || dialog.value) {
      last = time
      return
    }
    const elapsed = Math.floor((time - last) / 1000)
    if (elapsed > 0) {
      seconds.value = Math.min(86400, seconds.value + Math.min(elapsed, 5))
      last += elapsed * 1000
      if (seconds.value % 5 === 0) remember()
    }
  }
  watch(answer, remember, { flush: 'sync' })
  function syncVisibility() {
    if (document.hidden) {
      remember()
      speech.stop()
    }
    last = Date.now()
  }
  function report() {
    if (run.value) navigate('report/' + run.value.id, true)
  }
  function next() {
    feedback.value = null
    if (run.value?.closed) {
      report()
      return
    }
    restore()
    window.scrollTo(0, 0)
  }
  function startMic() {
    dialog.value = ''
    allowMic = true
    speech.listen()
  }
  function requestMic() {
    if (allowMic) startMic()
    else dialog.value = 'mic'
  }
  async function load() {
    error.value = ''
    try {
      if (!/^[0-9a-f]{24}$/.test(id)) throw new Error('练习链接不完整，请从练习记录打开。')
      const result = current.value?.id === id ? current.value : await api<Session>('/runs/' + id)
      if (!valid) return
      current.value = null
      run.value = result
      if (result.closed && page.value === 'session') {
        report()
        return
      }
      if (!result.closed && page.value === 'report') {
        navigate('session/' + id, true)
        return
      }
      if (result.config.mode === 'server' && mode.value !== 'server') local.value = true
      if (result.config.mode === mode.value && isPersonal.value) key.value = privateKey.value
      restore()
    } catch (e) {
      if (valid) error.value = (e as Error).message
    }
  }
  async function submit(action: 'send' | 'skip' | 'finish' = 'send') {
    if (!working.value || !run.value || busy.value || speech.listening.value) return
    const finish = action === 'finish',
      skip = action === 'skip'
    if (!skip && !finish) {
      if (!answer.value.trim()) {
        notify('先写下回答再提交。')
        return
      }
      if (keyRequired.value) {
        dialog.value = 'key'
        return
      }
    }
    remember()
    speech.stop()
    dialog.value = ''
    busy.value = true
    const before = run.value
    try {
      const payload = finish
        ? {}
        : {
            pos: before.cursor,
            stage: stage.value,
            round_index: roundIndex.value,
            seconds: seconds.value,
            answer: skip ? '' : answer.value.trim(),
            skip,
            key: !skip && isPersonal.value && !local.value ? key.value.trim() : '',
            local_only: local.value,
          }
      const result = await api<Session>('/runs/' + id + (finish ? '/finish' : '/answer'), payload)
      if (!valid) {
        if (data.user.id) await refresh()
        return
      }
      discard()
      run.value = result
      if (before.config.mode !== 'local' && result.config.mode === 'local' && !local.value) {
        key.value = ''
        notify('在线评分未完成，本场已切换到本地分析。')
      }
      if (!finish && result.config.instant && !result.pending && result.answers.length) {
        feedback.value = result.answers[result.answers.length - 1]
      }
      if (!result.pending) await refresh().catch(fail)
      if (!valid) return
      if (!feedback.value && result.closed) {
        report()
        return
      }
      await nextTick()
      restore()
      window.scrollTo(0, 0)
    } catch (e) {
      if (!valid) return
      fail(e)
      if (e instanceof ApiError && e.code === 409) {
        await load()
        await refresh().catch(fail)
      }
    } finally {
      busy.value = false
      last = Date.now()
    }
  }
  function resumeWithKey() {
    if (!key.value.trim()) return
    dialog.value = ''
    submit()
  }
  function useLocal() {
    local.value = true
    key.value = ''
    dialog.value = ''
  }
  function offline() {
    useLocal()
    submit()
  }
  function pause() {
    if (busy.value) return
    remember()
    navigate('home')
    notify(saved.value ? '已暂存，回到首页可继续练习。' : '已提交的回答已保存，文字草稿未能写入。')
  }
  onMounted(() => {
    load()
    timer = window.setInterval(tick, 400)
    document.addEventListener('visibilitychange', syncVisibility)
    window.addEventListener('pagehide', remember)
  })
  onBeforeUnmount(() => {
    valid = false
    remember()
    clearInterval(timer)
    document.removeEventListener('visibilitychange', syncVisibility)
    window.removeEventListener('pagehide', remember)
  })
  return {
    run,
    feedback,
    question,
    stage,
    step,
    text,
    answer,
    seconds,
    saved,
    busy,
    error,
    dialog,
    canFinish,
    key,
    online,
    keyRequired,
    pause,
    load,
    submit,
    report,
    next,
    useLocal,
    offline,
    resumeWithKey,
    startMic,
    requestMic,
    ...speech,
  }
}
