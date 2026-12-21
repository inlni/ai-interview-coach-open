<script setup lang="ts">
import { computed } from 'vue'
import {
  ArrowRight,
  Pause,
  Flag,
  Star,
  Clock3,
  SkipForward,
  Mic,
  MicOff,
  Send,
  Volume2,
  VolumeX,
  MessagesSquare,
  Check,
  LoaderCircle,
  CircleAlert,
  ChevronDown,
  CheckCheck,
  AudioLines,
  BookOpen,
} from '@lucide/vue'
import { data, navigate, page, provider, questions, toggleFav } from './store'
import { roleName, kinds, levels, modes, clock } from './utils'
import { useAttempt } from './useAttempt'
import Feedback from './Feedback.vue'
import Modal from './Modal.vue'
import Report from './Report.vue'

const {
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
  canListen,
  canSpeak,
  listening,
  speaking,
  speak,
} = useAttempt()
const engine = computed(() =>
  !online.value
    ? '本地分析'
    : run.value?.config.mode === 'server'
      ? provider.value || '站点 AI'
      : modes[run.value!.config.mode],
)
const spent = computed(() => seconds.value + (run.value?.pending?.seconds || 0))
const inFollow = computed(() => stage.value === 'follow')
const roundNumber = computed(() => (run.value?.pending?.rounds?.length || 0) + 1)
const depth = computed(() => run.value?.config.follow_depth || 1)
const progress = computed(() =>
  run.value
    ? (run.value.cursor + (run.value.pending ? roundNumber.value / (depth.value + 1) : 0)) /
      run.value.config.count
    : 0,
)
const last = computed(() => !!run.value && run.value.cursor + 1 === run.value.config.count)
function send(e: KeyboardEvent) {
  if (!e.isComposing && (e.ctrlKey || e.metaKey) && e.key === 'Enter') {
    e.preventDefault()
    submit()
  }
}
</script>
<template>
  <section v-if="error" class="empty card">
    <CircleAlert />
    <h2>无法打开练习</h2>
    <p>{{ error }}</p>
    <div class="row">
      <button class="btn" @click="load">重试</button
      ><button class="btn primary" @click="navigate('records')">查看练习记录</button>
    </div>
  </section>
  <div class="waiting" v-else-if="!run"><LoaderCircle class="spin" />正在准备题目…</div>
  <Report v-else-if="page === 'report' && run.closed" :run="run" />
  <div v-else class="room">
    <div class="room-nav">
      <button class="logo" aria-label="返回首页" :disabled="busy || listening" @click="pause">
        <img src="/island.svg" width="38" alt="" />面试岛
      </button>
      <span class="room-title">{{ roleName(run.config.role) }} · {{ kinds[run.config.kind] }}</span>
      <div v-if="!run.closed" class="room-actions">
        <button class="btn sm" :disabled="busy || listening" @click="pause"><Pause />暂存退出</button>
        <button class="btn sm ghost" :disabled="busy || listening || !canFinish" @click="dialog = 'finish'">
          <Flag />提前结束
        </button>
      </div>
      <button v-else class="btn sm soft" @click="report">查看报告<ArrowRight /></button>
    </div>
    <div class="room-body">
      <aside class="stack">
        <section class="card interviewer">
          <div class="portrait">
            <img src="/coach.webp" alt="面试官小屿" />
          </div>
          <div class="identity">
            <h2>面试官小屿</h2>
            <div class="row status">
              <i></i
              >{{ busy ? '正在分析回答' : feedback ? '本题已完成' : inFollow ? '继续追问' : '等待你的回答' }}
            </div>
          </div>
          <div class="room-tags">
            <span>{{ engine }}</span><span>{{ run.config.instant ? '即时反馈' : '结束后反馈' }}</span>
          </div>
        </section>
        <section class="card small-progress">
          <div class="row between">
            <strong>本场进度</strong
            ><span
              ><b>{{ run.cursor }}</b> / {{ run.config.count }}</span
            >
          </div>
          <div class="track"><i :style="{ width: 100 * progress + '%' }"></i></div>
          <div class="steps">
            <div
              v-for="(p, i) in run.plan"
              :key="p.id"
              :class="{ done: i < run.cursor, active: i === run.cursor && !feedback }"
              :title="'第 ' + (i + 1) + ' 题' + (i < run.cursor ? '，已完成' : '')"
            >
              <Check v-if="i < run.cursor" :size="15" /><template v-else>{{ i + 1 }}</template>
            </div>
          </div>
          <small v-if="run.config.follow">每题最多追问 {{ depth }} 次，初答和补答合并计分。</small>
        </section>
      </aside>
      <div class="stack main-step">
        <section v-if="feedback" class="card question-area stack">
          <div class="row between">
            <span class="badge tint">第 {{ run.cursor }} 题 · 即时反馈</span
            ><button class="link blue" @click="next">
              {{ run.closed ? '查看报告' : '下一题' }}<ArrowRight :size="16" />
            </button>
          </div>
          <h2>{{ questions[feedback.qid].question }}</h2>
          <Feedback :reply="feedback" />
          <div class="row between feedback-buttons">
            <button class="btn" @click="navigate('bank')"><BookOpen />回题库</button>
            <button class="btn primary" @click="next">
              {{ run.closed ? '查看本场报告' : '继续下一题' }}<ArrowRight />
            </button>
          </div>
        </section>
        <section v-else-if="question" class="card question-area">
          <div class="qnav">
            <span class="qnumber"
              >第 {{ run.cursor + 1 }} <span>/ {{ run.config.count }}</span> 题</span
            >
            <span class="level" :class="'lv' + question.level">{{ levels[question.level] }}</span>
            <span class="topic">{{ question.topic }}</span>
            <div class="qactions">
              <button
                v-if="canSpeak"
                class="icon-btn"
                :class="{ blue: speaking }"
                :disabled="listening || busy"
                :aria-label="speaking ? '停止朗读' : '朗读题目'"
                :title="speaking ? '停止朗读' : '朗读题目'"
                @click="speak(text)"
              >
                <VolumeX v-if="speaking" /><Volume2 v-else />
              </button>
              <button
                class="icon-btn fav"
                :class="{ on: data.memory[question.id]?.favorite }"
                :aria-label="data.memory[question.id]?.favorite ? '取消收藏' : '收藏本题'"
                title="收藏本题"
                @click="toggleFav(question.id)"
              >
                <Star />
              </button>
            </div>
          </div>
          <div class="qtext-block" aria-live="polite">
            <div v-if="run.pending" class="follow-copy">
              <details>
                <summary>
                  <span>原题 · {{ question.question }}</span
                  ><ChevronDown :size="16" />
                </summary>
                <p>{{ run.pending.answer }}</p>
                <template v-for="(item, i) in run.pending.rounds" :key="i">
                  <p class="blue">追问 {{ i + 1 }} · {{ item.prompt }}</p>
                  <p>{{ item.answer }}</p>
                </template>
              </details>
              <div class="row follow-title">
                <MessagesSquare :size="17" />追问 {{ roundNumber }} / {{ depth }} ·
                {{ modes[run.pending.follow_mode || 'local'] }}
              </div>
              <p class="form-hint warn" v-if="run.pending.follow_issue">{{ run.pending.follow_issue }}</p>
            </div>
            <h1>{{ text }}</h1>
            <p v-if="!inFollow && run.config.kind === 'targeted'">{{ step?.reason }}</p>
          </div>
          <div class="row between answer-title">
            <label for="answer">{{ inFollow ? '我的补充' : '我的回答' }}</label>
            <span class="timer"><Clock3 :size="16" />{{ clock(spent) }}</span>
          </div>
          <div class="answer-box">
            <textarea
              id="answer"
              v-model="answer"
              maxlength="5000"
              :disabled="busy"
              :readonly="listening"
              autocomplete="off"
              @keydown="send"
              :placeholder="
                listening
                  ? '正在听你说话…'
                  : inFollow
                    ? '围绕追问补充即可，不用重复前面的回答。'
                    : '把这里当成真实面试。先说结论，再说明理由，最后举个例子。'
              "
            ></textarea>
            <div class="row between input-end">
              <button
                v-if="canListen"
                class="link"
                :class="{ red: listening }"
                :disabled="busy"
                @click="requestMic"
              >
                <MicOff v-if="listening" :size="17" /><Mic v-else :size="17" />{{
                  listening ? '停止识别' : '语音输入'
                }}<AudioLines v-if="listening" :size="18" />
              </button>
              <small v-else>文字作答</small>
              <small>{{ answer.length }} / 5000</small>
            </div>
          </div>
          <div class="row between draft-row">
            <small v-if="!saved" class="amber">浏览器无法保存草稿，请先提交。</small>
            <small v-else-if="answer"><CheckCheck :size="14" /> 草稿保存在当前标签页</small>
            <small v-else>答题不限时</small>
            <small class="submit-kbd"><kbd>Ctrl</kbd> + <kbd>Enter</kbd> 提交</small>
          </div>
          <p v-if="keyRequired" class="form-hint warn">
            本场使用个人密钥，刷新后需重新输入。也可以在提交时改用本地分析。
          </p>
          <div class="row between submission">
            <button class="btn ghost skip-link" :disabled="busy || listening" @click="dialog = 'skip'">
              <SkipForward />{{ inFollow ? '跳过追问' : '跳过本题' }}
            </button>
            <button
              class="btn primary lg send"
              :disabled="busy || !answer.trim() || listening"
              @click="submit()"
            >
              <template v-if="busy"><LoaderCircle class="spin" />正在分析…</template>
              <template v-else
                >{{
                  inFollow
                    ? '提交补答'
                    : run.config.follow
                      ? '提交回答'
                      : last && !run.config.instant
                        ? '提交并查看报告'
                        : '提交回答'
                }}<Send
              /></template>
            </button>
          </div>
        </section>
        <p v-if="!feedback" class="small room-note">
          {{
            online
              ? '本场使用 ' + engine + '。提交会发送题目和回答，可能消耗额度，请避免填写隐私信息。'
              : '当前为本地分析，回答保存在本机。分数用于练习参考。'
          }}
          <button v-if="online" class="link blue" :disabled="busy || listening" @click="useLocal">
            改用本地分析
          </button>
        </p>
      </div>
    </div>
    <Modal
      v-if="dialog === 'skip'"
      narrow
      :title="inFollow ? '跳过这次追问？' : '跳过这道题？'"
      @close="dialog = ''"
    >
      <p>
        {{
          inFollow
            ? '将结束本题的剩余追问，仅按已提交的回答计分。未提交的补答不会保存。'
            : '本题将记为 0 分，加入复习计划。未提交的草稿不会保存。'
        }}
      </p>
      <template #foot
        ><button class="btn" @click="dialog = ''">继续回答</button
        ><button class="btn primary" @click="submit('skip')">确认跳过</button></template
      >
    </Modal>
    <Modal v-if="dialog === 'finish'" narrow title="提前结束本场练习？" @close="dialog = ''">
      <p>
        仅按已提交的
        {{ run.cursor + (run.pending ? 1 : 0) }} 道题生成报告。未提交的草稿会丢弃，结束后无法继续本场。
      </p>
      <template #foot
        ><button class="btn" @click="dialog = ''">继续练习</button
        ><button class="btn primary" @click="submit('finish')">生成报告</button></template
      >
    </Modal>
    <Modal v-if="dialog === 'mic'" narrow title="使用浏览器语音输入？" @close="dialog = ''">
      <p>
        语音由浏览器识别，可能发送给浏览器的语音服务。面试岛不保存录音。识别结束后，你可以修改文字再提交。
      </p>
      <template #foot
        ><button class="btn" @click="dialog = ''">使用文字</button
        ><button class="btn primary" @click="startMic">开启语音</button></template
      >
    </Modal>
    <Modal v-if="dialog === 'key'" title="继续本场评分" @close="dialog = ''">
      <form class="stack" id="resume-key" @submit.prevent="resumeWithKey">
        <label
          ><span class="label">{{ engine }} API Key</span
          ><input
            data-focus
            class="field"
            type="password"
            required
            maxlength="512"
            autocomplete="off"
            v-model.trim="key"
        /></label>
        <p class="small">
          仅本场临时使用。在线评分会发送题目和回答，可能消耗额度。也可以把本场剩余练习改为本地分析。
        </p>
      </form>
      <template #foot
        ><button class="btn" @click="offline">本地分析并提交</button
        ><button class="btn primary" form="resume-key" type="submit">在线提交</button></template
      >
    </Modal>
  </div>
</template>
<style scoped src="./room.css"></style>
