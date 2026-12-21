<script setup lang="ts">
import { computed, ref } from 'vue'
import {
  Search,
  X,
  Info,
  ChevronRight,
  Download,
  Upload,
  ShieldCheck,
  Trash2,
  Check,
  KeyRound,
  LockKeyhole,
  Laptop,
  Sparkles,
  AlertCircle,
  ChevronDown,
} from '@lucide/vue'
import {
  api,
  applyState,
  catalog,
  closePanels,
  chooseRole,
  data,
  detail,
  fail,
  mode,
  navigate,
  notify,
  onAccount,
  panel,
  privateKey,
  provider,
  questions,
  refresh,
  roleAction,
  roles,
  selectedRole,
} from './store'
import { dayKey, download, matches, modes, roleName } from './utils'
import type { Mode, State } from './model'
import Modal from './Modal.vue'
import RoleIcon from './RoleIcon.vue'
import QuestionRow from './QuestionRow.vue'

const term = ref('')
const options = computed(() =>
  roles.value.map((role) => ({ role, count: catalog.value.filter((q) => q.direction === role).length })),
)
const results = computed(() =>
  term.value.trim()
    ? catalog.value.filter((q) => matches(q, term.value))
    : data.picks.map((p) => questions.value[p.id]),
)
const busy = ref(false),
  error = ref('')
const register = ref(false),
  username = ref(''),
  password = ref(''),
  migrate = ref(false)
const hasData = computed(() =>
  Boolean(
    data.runs.length ||
    Object.values(data.memory).some((m) => m.favorite || m.attempts || m.note || m.review),
  ),
)
const name = ref(data.user.name),
  goal = ref(data.user.goal),
  role = ref(data.user.role)
const confirm = ref(false),
  safety = ref(''),
  csv = ref<HTMLInputElement>(),
  csvResult = ref('')
const backup = ref<HTMLInputElement>(),
  fileToRestore = ref<File | null>(null)
const choice = ref<Mode>(mode.value),
  key = ref(privateKey.value)
const personal = computed(() => choice.value === 'zhipu' || choice.value === 'deepseek')
const list = computed<{ mode: Mode; name: string; desc: string }[]>(() => [
  { mode: 'local', name: '本地分析', desc: '免费离线，按题目要点和表达结构给出建议。' },
  ...(provider.value
    ? [
        {
          mode: 'server' as const,
          name: provider.value + ' · 本机配置',
          desc: '使用此电脑上已配置的站点密钥。',
        },
      ]
    : []),
  { mode: 'deepseek', name: 'DeepSeek', desc: '使用你自己的 DeepSeek API Key。' },
  { mode: 'zhipu', name: '智谱 GLM', desc: '使用你自己的智谱 API Key。' },
])
async function wait(task: () => Promise<void>) {
  if (busy.value) return
  error.value = ''
  busy.value = true
  try {
    await task()
  } catch (e) {
    error.value = (e as Error).message
    fail(e)
  } finally {
    busy.value = false
  }
}
function accountTab(create: boolean) {
  register.value = create
  error.value = ''
}
function cancelClear() {
  confirm.value = false
  safety.value = ''
}
function authenticate() {
  if (!/^[a-zA-Z0-9_\-\u4e00-\u9fff]{3,24}$/.test(username.value.trim())) {
    error.value = '账号需为 3 到 24 位中英文、数字、下划线或短横线。'
    return
  }
  wait(async () => {
    const state = await api<State>(register.value ? '/register' : '/login', {
      handle: username.value.trim(),
      password: password.value,
      migrate: migrate.value,
    })
    onAccount(state, register.value || migrate.value)
    notify(register.value ? '注册成功，已保留本次访客练习。' : '欢迎回来，' + state.user.name)
  })
}
function save() {
  wait(async () => {
    applyState(
      await api<State>('/profile', { name: name.value, role: role.value, goal: goal.value }, 'PATCH'),
    )
    selectedRole.value = data.user.role
    closePanels()
    notify('练习目标已更新')
  })
}
function saveModel() {
  if (personal.value && !key.value.trim()) {
    notify('请输入 API Key')
    return
  }
  privateKey.value = personal.value ? key.value.trim() : ''
  mode.value = choice.value
  closePanels()
  notify('下次练习使用' + (choice.value === 'server' ? provider.value : modes[choice.value]))
}
function saveCopy() {
  wait(async () => {
    const exported = await api('/export')
    download(
      '面试岛-练习数据-' + dayKey(Date.now() / 1000) + '.json',
      JSON.stringify(exported),
      'application/json',
    )
    notify('已导出，文件含有你的回答，请妥善保管。')
  })
}
function selectBackup() {
  const file = backup.value?.files?.[0]
  if (backup.value) backup.value.value = ''
  if (!file) return
  if (file.size > 32 * 1024 * 1024) {
    notify('备份文件不能超过 32 MB')
    return
  }
  fileToRestore.value = file
  error.value = ''
}
function restore() {
  if (!fileToRestore.value || hasData.value) return
  const form = new FormData()
  form.set('file', fileToRestore.value)
  wait(async () => {
    const state = await api<State>('/restore', form, 'POST', { 'X-Island-Confirm': 'restore' })
    onAccount(state)
    notify('已恢复 ' + state.runs.length + ' 场练习和 ' + state.activity.length + ' 条成绩。')
  })
}
function importCsv() {
  const file = csv.value?.files?.[0]
  if (!file) return
  if (csv.value) csv.value.value = ''
  if (file.size > 5 * 1024 * 1024) {
    notify('文件不能超过 5 MB')
    return
  }
  const form = new FormData()
  form.set('file', file)
  wait(async () => {
    const r = await api<{ imported: number; ignored: number }>('/legacy', form)
    csvResult.value = '已导入 ' + r.imported + ' 条，重复或无效 ' + r.ignored + ' 条。'
    await refresh()
  })
}
function clear() {
  if (safety.value !== '清空') return
  wait(async () => {
    onAccount(await api<State>('/data', {}, 'DELETE', { 'X-Island-Confirm': 'clear' }))
    notify('已清空当前档案的练习数据')
  })
}
function fullSearch() {
  navigate('bank?q=' + encodeURIComponent(term.value))
}
function close() {
  if (!busy.value) closePanels()
}
</script>
<template>
  <Modal
    v-if="panel === 'roles'"
    :title="roleAction === 'select' ? '选择面试岗位' : '全部岗位题库'"
    wide
    @close="close"
  >
    <div class="role-grid">
      <button
        v-for="it in options"
        :key="it.role"
        :class="{ picked: roleAction === 'select' && selectedRole === it.role }"
        @click="chooseRole(it.role)"
      >
        <RoleIcon :role="it.role" /><span
          >{{ roleName(it.role) }}<small>{{ it.count }} 道题</small></span
        >
        <Check v-if="roleAction === 'select' && selectedRole === it.role" :size="17" class="blue" />
        <ChevronRight v-else :size="15" class="muted" />
      </button>
    </div>
    <template #foot
      ><button v-if="roleAction === 'browse'" class="btn soft" @click="navigate('bank')">
        浏览全部 {{ catalog.length }} 道题<ChevronRight /></button
      ><span v-else class="small">在模拟面试中还能设置难度、追问和评分方式。</span></template
    >
  </Modal>
  <Modal v-else-if="panel === 'search'" wide title="搜索面试题" @close="close">
    <form class="search-box" @submit.prevent="fullSearch">
      <Search /><input
        data-focus
        type="search"
        aria-label="输入关键词"
        v-model="term"
        maxlength="100"
        placeholder="搜索题目、岗位或知识点，如 Java 线程池"
      />
      <button type="button" v-if="term" aria-label="清空搜索" @click="term = ''"><X /></button>
    </form>
    <p class="search-label">{{ term.trim() ? '找到 ' + results.length + ' 道题' : '今日推荐' }}</p>
    <div v-for="q in results.slice(0, 6)" :key="q.id" @click="detail && (panel = 'none')">
      <QuestionRow :q="q" show-role />
    </div>
    <div class="empty" v-if="!results.length">
      <Search />
      <h3>没找到对应题目</h3>
      <p>换个技术名词，或者减少关键词再试。</p>
    </div>
    <template #foot
      ><button class="btn primary sm" @click="fullSearch">
        {{ term.trim() ? '在题库查看结果' : '浏览题库' }}<ChevronRight /></button
    ></template>
  </Modal>
  <Modal
    v-else-if="panel === 'account'"
    narrow
    :title="register ? '创建本地账号' : '登录面试岛'"
    @close="close"
  >
    <form @submit.prevent="authenticate" class="stack">
      <div class="segments">
        <button type="button" :class="{ chosen: !register }" @click="accountTab(false)">登录</button>
        <button type="button" :class="{ chosen: register }" @click="accountTab(true)">注册</button>
      </div>
      <label
        ><span class="label">账号</span
        ><input
          class="field"
          data-focus
          v-model="username"
          required
          minlength="3"
          maxlength="24"
          autocomplete="username"
          placeholder="3 到 24 位中英文、数字、_ 或 -"
      /></label>
      <label
        ><span class="label">密码</span
        ><input
          class="field"
          v-model="password"
          required
          minlength="8"
          maxlength="128"
          type="password"
          :autocomplete="register ? 'new-password' : 'current-password'"
          placeholder="至少 8 位，请妥善保存"
      /></label>
      <p class="small red" role="alert" v-if="error">{{ error }}</p>
      <div v-if="hasData && !register" class="stack sm">
        <label class="toggle"
          ><input type="checkbox" v-model="migrate" />将当前访客的练习、笔记和收藏并入账号</label
        >
        <small v-if="!migrate" class="amber">不勾选将失去对这份访客档案的访问。可以先导出练习数据。</small>
        <button type="button" v-if="!migrate" class="link blue" @click="saveCopy" :disabled="busy">
          导出访客数据
        </button>
      </div>
      <button class="btn primary full" :disabled="busy">
        {{ busy ? '请稍候…' : register ? '注册并保留访客进度' : '登录' }}
      </button>
      <div class="form-hint">
        <LockKeyhole />账号保存在运行网站的这台电脑上。用同一服务登录可找回进度。与同学共用时，请记得退出登录。
      </div>
    </form>
  </Modal>
  <Modal
    v-else-if="panel === 'settings'"
    :title="fileToRestore ? '恢复练习数据' : confirm ? '清空练习数据' : '个人设置'"
    @close="close"
  >
    <div class="stack" v-if="fileToRestore">
      <p>将「{{ fileToRestore.name }}」中的作答、练习目标、笔记和复习计划恢复到当前空白档案。</p>
      <p class="small">只使用你自己导出的备份。恢复后账号和昵称不变，未完成的场次将使用本地分析。</p>
      <p class="small red" role="alert" v-if="error">{{ error }}</p>
    </div>
    <div class="stack" v-else-if="confirm">
      <p>将永久删除「{{ data.user.name }}」的所有回答、报告、收藏、笔记和复习计划，保留账号与目标设置。</p>
      <button class="link blue" @click="saveCopy" :disabled="busy"><Download :size="16" />先导出数据</button>
      <label
        ><span class="label">请输入「清空」确认</span
        ><input class="field" v-model="safety" autocomplete="off"
      /></label>
    </div>
    <form v-else id="profile-edit" @submit.prevent="save" class="stack">
      <div class="form-hint" v-if="!data.user.handle">
        <Info /><span
          >正在用访客档案，清除浏览器数据可能丢失访问权限。<button
            type="button"
            class="link blue"
            @click="panel = 'account'"
          >
            登录或注册
          </button></span
        >
      </div>
      <label
        ><span class="label">昵称</span><input class="field" v-model.trim="name" required maxlength="20"
      /></label>
      <div class="row">
        <label class="expand"
          ><span class="label">目标岗位</span>
          <select class="select" v-model="role">
            <option v-for="s in roles" :key="s" :value="s">{{ roleName(s) }}</option>
          </select>
        </label>
        <label class="expand"
          ><span class="label">每日目标 <small>1 到 50 题</small></span
          ><input type="number" v-model.number="goal" required min="1" max="50" class="field"
        /></label>
      </div>
      <hr class="divider" />
      <div class="stack sm">
        <h3>练习数据</h3>
        <p class="small">
          数据保存在这台电脑。JSON 备份含已提交的回答和笔记，不含密码、密钥或未提交草稿。可另行导入旧版
          records.csv，重复成绩会跳过。
        </p>
        <div class="row wrap">
          <button type="button" class="btn sm" @click="saveCopy" :disabled="busy">
            <Download />导出 JSON
          </button>
          <button type="button" class="btn sm" @click="backup?.click()" :disabled="busy || hasData">
            <Upload />恢复 JSON
          </button>
          <input ref="backup" type="file" accept=".json" hidden @change="selectBackup" />
          <button type="button" class="btn sm" @click="csv?.click()" :disabled="busy">
            <Upload />导入旧版 CSV
          </button>
          <input ref="csv" type="file" accept=".csv" hidden @change="importCsv" />
        </div>
        <small v-if="hasData">为避免覆盖数据，请在空白访客档案或新账号中恢复备份。</small>
        <small class="green" v-if="csvResult">{{ csvResult }}</small>
        <button class="link red clear-btn" type="button" @click="confirm = true" :disabled="busy || !hasData">
          <Trash2 :size="15" />清空练习数据
        </button>
      </div>
    </form>
    <template #foot>
      <template v-if="fileToRestore"
        ><button class="btn" :disabled="busy" @click="fileToRestore = null">取消</button
        ><button class="btn primary" :disabled="busy || hasData" @click="restore">
          {{ busy ? '正在恢复…' : '确认恢复' }}
        </button></template
      >
      <template v-else-if="confirm"
        ><button class="btn" @click="cancelClear">取消</button
        ><button class="btn danger" :disabled="busy || safety !== '清空'" @click="clear">
          永久删除
        </button></template
      >
      <template v-else
        ><button class="btn" @click="close">取消</button
        ><button type="submit" class="btn primary" form="profile-edit" :disabled="busy">
          保存设置
        </button></template
      >
    </template>
  </Modal>
  <Modal v-else-if="panel === 'model'" title="评分设置" @close="close">
    <form class="stack" id="model-settings" @submit.prevent="saveModel">
      <p class="small">设置对新练习生效，页面刷新后恢复本地分析。</p>
      <div class="stack sm">
        <label
          v-for="it in list"
          :key="it.mode"
          class="model-option"
          :class="{ selected: choice === it.mode }"
        >
          <input
            type="radio"
            v-model="choice"
            :value="it.mode"
            name="mode"
            @change="key = choice === mode ? privateKey : ''"
          />
          <Laptop v-if="it.mode === 'local'" /><KeyRound v-else-if="it.mode === 'server'" /><Sparkles
            v-else
          />
          <span
            >{{ it.name }}<small>{{ it.desc }}</small></span
          >
        </label>
      </div>
      <label v-if="personal"
        ><span class="label">个人 API Key</span
        ><input
          type="password"
          autocomplete="off"
          maxlength="512"
          required
          class="field"
          v-model.trim="key"
          placeholder="仅在本页内存中使用，刷新后清除"
      /></label>
      <div class="form-hint" v-if="choice === 'local'">
        <ShieldCheck />回答仅在本地处理。评分根据关键词和表达结构估算，无法验证事实或代码正确性。
      </div>
      <div class="form-hint warn" v-else>
        <AlertCircle />题目、参考要点和本题问答将发给所选服务，可能消耗额度。每次提交请求一次，每题含追问最多四次。请先去掉敏感信息。在线评分失败时，本场剩余练习自动改用本地分析。
      </div>
    </form>
    <template #foot
      ><button class="btn" @click="close">取消</button
      ><button class="btn primary" type="submit" form="model-settings">保存评分方式</button></template
    >
  </Modal>
  <Modal v-else title="使用帮助" @close="close">
    <div class="stack help">
      <div class="form-hint">
        <Info />双击「启动面试岛.cmd」即可打开网站。请保留启动窗口，结束后可在窗口中按 Ctrl + C 停止。
      </div>
      <details open>
        <summary>第一次来，怎么开始？<ChevronDown /></summary>
        <p>
          首页选岗位和题数，点击「开始面试」。先独立回答，再根据追问补充。用 Ctrl + Enter
          提交。随时可暂存，回到首页或练习记录继续。
        </p>
      </details>
      <details>
        <summary>怎么找到适合岗位的题？<ChevronDown /></summary>
        <p>
          在「模拟面试」里选择简历定制，贴入岗位描述或简历，按匹配到的技能选题。也可以按 Ctrl + K
          搜索，点星标收藏。
        </p>
      </details>
      <details>
        <summary>评分和追问从哪里来？<ChevronDown /></summary>
        <p>
          题库中的每道题都标有出处。追问是练习提示，由本地规则或你选择的模型根据作答生成。在模拟面试里可选
          0 到 3 次。所有补答合并评分，关键词只反映提到了什么，判断对错请查阅原文。
        </p>
      </details>
      <details>
        <summary>什么时候该复习？<ChevronDown /></summary>
        <p>
          低于 70 分、跳过或手动标记的题会优先进入复习。稳定掌握后，间隔逐步从 1 天增加至 60
          天。到「复习中心」查看。
        </p>
      </details>
      <details>
        <summary>同学也能用吗？<ChevronDown /></summary>
        <p>
          每位同学可在自己的电脑本地启动，或在同一台机器分别注册账号。账号和数据只属于运行服务的电脑。访客依靠当前浏览器保留身份，长期使用请注册。
        </p>
      </details>
    </div>
  </Modal>
</template>

<style scoped>
.role-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
}
.role-grid button,
.model-option {
  display: flex;
  align-items: center;
  gap: 12px;
  text-align: left;
  padding: 13px 12px;
  border-radius: 13px;
  border: 1px solid var(--line);
  font-weight: 550;
}
.role-grid button:hover,
.role-grid button.picked,
.model-option:hover,
.model-option.selected {
  background: #f5f9ff;
  border-color: #8fb7ff;
}
.role-grid button > span:nth-child(2),
.model-option span {
  flex: 1;
}
.role-grid small,
.model-option small {
  display: block;
  font-size: 12px;
  margin-top: 4px;
  font-weight: 400;
}
.search-label {
  margin-top: 16px;
  color: var(--muted);
  font-size: 13px;
}
.model-option {
  cursor: pointer;
  padding: 11px 16px;
  font-size: 15px;
}
.model-option input {
  accent-color: var(--main);
  margin: 0;
}
.model-option svg {
  width: 21px;
  color: var(--main);
}
.clear-btn {
  margin-top: 8px;
  font-size: 13px;
  align-self: flex-start;
}
.help details {
  border-bottom: 1px solid var(--line);
  padding: 0 0 14px;
}
.help details:last-child {
  border: 0;
  padding-bottom: 0;
}
.help summary {
  display: flex;
  justify-content: space-between;
  font-weight: 550;
  list-style: none;
}
.help summary svg {
  width: 18px;
  color: var(--muted);
}
.help details[open] svg {
  transform: rotate(180deg);
}
.help p {
  font-size: 14px;
  line-height: 1.9;
  margin-top: 9px;
}
@media (max-width: 700px) {
  .role-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 7px;
  }
  .role-grid button {
    font-size: 13px;
    --size: 35px;
    gap: 5px;
    padding: 9px 6px;
  }
  .role-grid button > svg {
    display: none;
  }
}
</style>
