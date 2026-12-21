<script setup lang="ts">
import { computed, ref } from 'vue'
import {
  ArrowRight,
  Bot,
  ChevronDown,
  CircleCheck,
  ExternalLink,
  FileUser,
  MessageCircleMore,
  Settings2,
  Timer,
  Play,
  NotebookTabs,
} from '@lucide/vue'
import {
  catalog,
  createRun,
  mode,
  navigate,
  openRoles,
  page,
  panel,
  provider,
  selectedCount,
  selectedRole,
  selection,
  starting,
  unfinished,
  visitSession,
} from './store'
import { levels, modes, roleName, runTitle } from './utils'
import ResumeMatch from './ResumeMatch.vue'
import RoleIcon from './RoleIcon.vue'

const targeted = computed(() => page.value === 'resume')
const level = ref(0),
  depth = ref(1),
  instant = ref(false)
const pool = computed(() =>
  catalog.value.filter(
    (q) =>
      q.source && !q.case && selectedRole.value === q.direction && (!level.value || level.value === q.level),
  ),
)
const number = computed(() => Math.min(selectedCount.value, pool.value.length))
const counts = computed(() =>
  [...new Set([3, 5, 8, 10, 15, 20, selectedCount.value].map((n) => Math.min(n, pool.value.length)))]
    .filter(Boolean)
    .sort((a, b) => a - b),
)
const hit = computed(() =>
  targeted.value && selection.value
    ? pool.value.filter((q) =>
        q.tags.some((t) => selection.value!.resume.includes(t) || selection.value!.jd.includes(t)),
      )
    : [],
)
const summary = computed(() => [
  { label: '面试岗位', value: roleName(selectedRole.value) },
  { label: '面试难度', value: level.value ? levels[level.value] : '混合难度' },
  { label: '主问题', value: number.value + ' 道' },
  { label: '答后追问', value: depth.value ? '每题 ' + depth.value + ' 次' : '关闭' },
  { label: '反馈时机', value: instant.value ? '每题结束后' : '本场结束后' },
])
const startable = computed(
  () => number.value > 0 && (!targeted.value || (!!selection.value && !!hit.value.length)),
)
const estimate = computed(() => number.value * (2 + depth.value))
const cont = computed(() => unfinished.value[0])
function start() {
  if (!startable.value) return
  const match = targeted.value ? selection.value : null
  createRun({
    kind: targeted.value ? 'targeted' : 'interview',
    count: number.value,
    level: level.value,
    sourced: true,
    instant: instant.value,
    follow: depth.value > 0,
    follow_depth: depth.value || 1,
    skills: match?.resume || [],
    job_skills: match?.jd || [],
  })
}
</script>
<template>
  <div class="page-title">
    <div>
      <h1>模拟面试</h1>
      <p>选好练习方向，让小屿陪你完成一场面试。</p>
    </div>
    <div class="segments select-kind">
      <button :class="{ chosen: !targeted }" @click="navigate('setup')"><Bot :size="17" />岗位面试</button>
      <button :class="{ chosen: targeted }" @click="navigate('resume')">
        <FileUser :size="17" />简历定制
      </button>
    </div>
  </div>
  <div class="setup-grid">
    <div class="settings stack">
      <ResumeMatch v-if="targeted" />
      <section class="card padded stack custom">
        <div class="section-top">
          <h2>面试设置</h2>
          <button class="link" @click="navigate('bank?role=' + encodeURIComponent(selectedRole))">
            查看题库<ExternalLink :size="15" />
          </button>
        </div>
        <div>
          <span class="label">岗位方向</span>
          <button class="role-choice" @click="openRoles()">
            <RoleIcon :role="selectedRole" /> {{ roleName(selectedRole) }} <small>换个岗位</small
            ><ChevronDown :size="17" />
          </button>
        </div>
        <div>
          <span class="label">面试难度</span>
          <div class="choice-grid">
            <button
              v-for="(name, index) in levels"
              :key="name"
              :class="{ chosen: level === index }"
              :aria-pressed="level === index"
              @click="level = index"
            >
              {{ index === 0 ? '混合难度' : name }}<CircleCheck v-if="level === index" :size="16" />
            </button>
          </div>
          <p class="tip">
            {{
              level
                ? '从所选难度里挑选未练过或需要巩固的题目。'
                : '先热身，再根据作答表现调整后续题目的顺序。'
            }}
          </p>
        </div>
        <div>
          <div class="label">
            题目数量 <small>当前可练 {{ pool.length }} 题</small>
          </div>
          <div class="row wrap number-grid" v-if="counts.length">
            <button
              v-for="n in counts"
              :key="n"
              :aria-pressed="number === n"
              :class="{ chosen: number === n }"
              @click="selectedCount = n"
            >
              {{ n }} 题
            </button>
          </div>
          <p v-else class="form-hint warn">当前条件下没有题目，换个难度或方向试试。</p>
        </div>
        <hr class="divider" />
        <div>
          <div class="label">答后追问 <small>每道主问题</small></div>
          <div class="choice-grid" role="group" aria-label="追问次数">
            <button
              v-for="n in [0, 1, 2, 3]"
              :key="n"
              :class="{ chosen: depth === n }"
              :aria-pressed="depth === n"
              @click="depth = n"
            >
              {{ n ? n + ' 次' : '关闭' }}<CircleCheck v-if="depth === n" :size="16" />
            </button>
          </div>
          <p class="tip">
            {{
              depth
                ? '小屿根据回答继续追问，所有补答合并计分。可以随时跳过剩余追问。'
                : '每题提交一次，适合快速自测。'
            }}
          </p>
        </div>
        <label class="toggle switch"
          ><span>每题即时反馈<small>关闭后，整场结束时统一查看报告。</small></span
          ><input type="checkbox" v-model="instant"
        /></label>
      </section>
      <button v-if="cont" class="card resume-link" @click="visitSession(cont.id)">
        <Play :size="18" class="blue" /><span
          >继续上次的{{ runTitle(cont.config) }}
          <small>已完成 {{ cont.cursor }} / {{ cont.config.count }} 题</small></span
        ><ArrowRight :size="18" />
      </button>
    </div>
    <aside class="stack">
      <section class="card preview">
        <div class="coach-banner">
          <div class="stack sm">
            <span class="row"><MessageCircleMore :size="17" />你的面试官</span><strong>小屿</strong>
          </div>
          <img src="/coach.webp" alt="" />
        </div>
        <div class="summary">
          <dl>
            <div v-for="line in summary" :key="line.label">
              <dt>{{ line.label }}</dt>
              <dd>{{ line.value }}</dd>
            </div>
            <div>
              <dt>评分方式</dt>
              <dd>
                <button class="link blue" @click="panel = 'model'">
                  {{ mode === 'server' ? provider : modes[mode] }}<Settings2 :size="15" />
                </button>
              </dd>
            </div>
          </dl>
          <p class="form-hint warn" v-if="mode !== 'local'">
            将向 {{ mode === 'server' ? provider : modes[mode] }} 发送题目和回答，最多请求
            {{ number * (1 + depth) }} 次，可能消耗额度。
          </p>
          <p v-if="targeted" class="form-hint" :class="{ warn: selection && !hit.length }">
            <NotebookTabs />{{
              !selection
                ? '先填写简历或岗位描述，再点击「匹配面试题」。'
                : !hit.length
                  ? '该方向没有命中关键词的题目，请更换岗位、难度或补充描述。'
                  : '命中 ' + hit.length + ' 题。先练匹配的题目，不足时从同岗位补齐。'
            }}
          </p>
          <div class="length" v-if="estimate"><Timer :size="16" />预计 {{ estimate }} 分钟 · 可随时暂停</div>
          <button class="btn primary full lg" :disabled="!startable || starting" @click="start">
            {{ starting ? '正在准备…' : '开始面试' }}<ArrowRight />
          </button>
        </div>
      </section>
      <div class="small notice">每道题都有公开出处。提交回答后，可在反馈中查阅参考要点和原文链接。</div>
    </aside>
  </div>
</template>
<style scoped>
.setup-grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(315px, 32%);
  gap: var(--space);
  align-items: start;
}
.select-kind {
  background: #e9eef7;
}
.select-kind button {
  min-height: 36px;
  min-width: 120px;
}
.settings {
  gap: 20px;
}
.custom {
  gap: 22px;
  padding: 28px 32px 30px;
}
.label {
  font-size: 15px;
  margin-bottom: 11px;
}
.label small {
  margin-left: 6px;
}
.role-choice,
.choice-grid button,
.number-grid button {
  height: 47px;
  border: 1px solid #dce4ee;
  border-radius: 11px;
  display: flex;
  align-items: center;
  gap: 8px;
  justify-content: center;
  font-size: 15px;
  color: var(--text);
}
.role-choice {
  height: 64px;
  padding: 0 18px;
  gap: 13px;
  width: 100%;
  font-size: 16px;
  font-weight: 600;
  --size: 39px;
}
.role-choice small {
  margin-left: auto;
  font-weight: 400;
}
.role-choice > svg {
  color: var(--muted);
}
.choice-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 12px;
}
.number-grid {
  gap: 12px;
}
.number-grid button {
  min-width: 79px;
  flex: 1;
  max-width: 150px;
}
.choice-grid .chosen,
.number-grid .chosen {
  background: #f1f6ff;
  color: var(--main);
  border-color: #618fff;
  font-weight: 600;
}
.role-choice:hover,
.choice-grid button:hover,
.number-grid button:hover {
  border-color: #80aaff;
}
.tip {
  font-size: 13px;
  color: var(--muted);
  margin-top: 9px;
}
.toggle span {
  font-weight: 550;
  font-size: 15px;
}
.toggle small {
  display: block;
  font-weight: 400;
  margin-top: 3px;
}
.resume-link {
  display: flex;
  align-items: center;
  padding: 17px 24px;
  gap: 13px;
  text-align: left;
}
.resume-link span {
  flex: 1;
}
.resume-link small {
  display: block;
  margin-top: 4px;
}
.resume-link:hover {
  border-color: #b5cfff;
}
aside {
  position: sticky;
  top: calc(var(--top) + 22px);
}
.preview {
  overflow: hidden;
}
.coach-banner {
  position: relative;
  display: flex;
  align-items: center;
  height: 142px;
  background:
    radial-gradient(circle at 84% 40%, #f8fcff99, transparent 26%), linear-gradient(120deg, #eef7ff, #cfeaff);
  overflow: hidden;
  padding: 0 27px;
}
.coach-banner span {
  font-size: 14px;
  color: #416bb4;
}
.coach-banner strong {
  font-size: 26px;
  letter-spacing: 1px;
}
.coach-banner img {
  width: 168px;
  position: absolute;
  bottom: -29px;
  right: 6%;
}
.summary {
  padding: 24px 27px 27px;
}
.summary dl {
  display: grid;
  gap: 15px;
  padding: 0 0 21px;
  margin-bottom: 20px;
  border-bottom: 1px solid var(--line);
  font-size: 15px;
}
.summary dl > div {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.summary dt {
  color: var(--muted);
}
.summary dd {
  font-weight: 550;
}
.length {
  color: var(--muted);
  font-size: 14px;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  margin-bottom: 14px;
}
.summary p {
  margin-bottom: 16px;
}
.notice {
  padding: 0 10px;
}
@media (max-width: 1050px) {
  .custom {
    padding: 23px;
  }
  .choice-grid {
    gap: 7px;
  }
  .choice-grid button {
    gap: 4px;
    font-size: 14px;
  }
  .number-grid {
    gap: 6px;
  }
  .number-grid button {
    min-width: 62px;
  }
}
@media (max-width: 880px) {
  .setup-grid {
    display: flex;
    flex-direction: column;
    align-items: stretch;
  }
  aside {
    position: static;
  }
  .preview {
    display: grid;
    grid-template-columns: 34% 1fr;
  }
  .coach-banner {
    height: 100%;
    align-items: start;
    padding-top: 40px;
  }
  .coach-banner img {
    width: 100%;
    right: 0;
  }
  .summary {
    padding: 20px;
  }
  .summary dl {
    gap: 8px;
  }
}
@media (max-width: 600px) {
  .custom {
    padding: 19px;
    gap: 19px;
  }
  .select-kind {
    width: 100%;
  }
  .choice-grid button {
    font-size: 13px;
    height: 43px;
    gap: 0;
  }
  .choice-grid button svg {
    display: none;
  }
  .number-grid button {
    height: 41px;
    min-width: 28%;
  }
  .role-choice {
    padding: 0 14px;
  }
  .preview {
    display: block;
  }
  .coach-banner {
    padding: 0 22px;
    height: 109px;
    align-items: center;
  }
  .coach-banner img {
    width: 132px;
  }
  .role-choice small {
    font-size: 12px;
  }
}
</style>
