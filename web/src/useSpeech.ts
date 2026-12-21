import { onBeforeUnmount, ref, type Ref } from 'vue'
import { notify } from './store'

interface Recognition {
  lang: string
  continuous: boolean
  interimResults: boolean
  onresult: ((event: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null
  onerror: ((event: { error: string }) => void) | null
  onend: (() => void) | null
  start: () => void
  stop: () => void
  abort: () => void
}
type Engine = new () => Recognition
const speechWindow = window as Window & { SpeechRecognition?: Engine; webkitSpeechRecognition?: Engine }
const Recognizer = speechWindow.SpeechRecognition || speechWindow.webkitSpeechRecognition

export function useSpeech(answer: Ref<string>) {
  const canListen = !!Recognizer && window.isSecureContext
  const canSpeak = 'speechSynthesis' in window
  const listening = ref(false),
    speaking = ref(false)
  let mic: Recognition | null = null
  function silence() {
    if (canSpeak && speaking.value) window.speechSynthesis.cancel()
    speaking.value = false
  }
  function stop() {
    silence()
    if (mic) {
      mic.onresult = null
      mic.onerror = null
      mic.onend = null
      mic.abort()
      mic = null
    }
    listening.value = false
  }
  function speak(text: string) {
    if (!canSpeak || speaking.value) {
      silence()
      return
    }
    silence()
    const speech = new SpeechSynthesisUtterance(text)
    speech.lang = 'zh-CN'
    const voices = window.speechSynthesis.getVoices()
    const voice = voices.find((v) => v.localService && /^zh[-_](CN|Hans)/i.test(v.lang))
    if (voice) speech.voice = voice
    speech.rate = 0.98
    speaking.value = true
    speech.onend = () => {
      speaking.value = false
    }
    speech.onerror = (e) => {
      speaking.value = false
      if (!['interrupted', 'canceled'].includes(e.error)) notify('当前浏览器无法朗读，请检查中文语音设置。')
    }
    window.speechSynthesis.speak(speech)
  }
  function listen() {
    if (!Recognizer || !canListen) return
    if (mic) {
      mic.stop()
      return
    }
    silence()
    const engine = new Recognizer()
    mic = engine
    engine.lang = 'zh-CN'
    engine.continuous = true
    engine.interimResults = false
    const original = answer.value.trimEnd()
    engine.onresult = (e) => {
      const recognized = Array.from(e.results)
        .map((row) => row[0].transcript)
        .join('')
      answer.value = (original + (original ? '\n' : '') + recognized).slice(0, 5000)
    }
    engine.onerror = (e) => {
      if (e.error === 'not-allowed') notify('未获得麦克风权限，可直接打字作答。')
      else if (e.error !== 'aborted') notify('未能识别语音，请重试或改用文字输入。')
    }
    engine.onend = () => {
      listening.value = false
      mic = null
    }
    try {
      listening.value = true
      engine.start()
    } catch {
      stop()
      notify('当前浏览器无法使用语音识别，请使用文字输入。')
    }
  }
  onBeforeUnmount(stop)
  return { canListen, canSpeak, speaking, listening, speak, listen, stop }
}
