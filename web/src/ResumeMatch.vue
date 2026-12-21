<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import {
  CheckCheck,
  FileText,
  Upload,
  ScanText,
  ShieldCheck,
  X,
  LoaderCircle,
  ArrowUpRight,
} from '@lucide/vue'
import { api, catalog, fail, jobText, notify, resumeText, selectedRole, selection } from './store'
import type { Match } from './model'
import { roleName } from './utils'
const file = ref<HTMLInputElement>(),
  status = ref<'reading' | 'matching' | ''>('')
const enough = computed(() => !!(jobText.value.trim() || resumeText.value.trim()))
const common = computed(() => selection.value?.resume.filter((x) => selection.value?.jd.includes(x)) || [])
const onlyJob = computed(() => selection.value?.jd.filter((x) => !common.value.includes(x)) || [])
const onlyResume = computed(() => selection.value?.resume.filter((x) => !common.value.includes(x)) || [])
const groups = computed(() =>
  [
    { label: '双方提到', terms: common.value, css: 'green' },
    { label: resumeText.value.trim() ? '仅岗位提到' : '岗位关键词', terms: onlyJob.value, css: 'amber' },
    { label: jobText.value.trim() ? '仅简历提到' : '简历关键词', terms: onlyResume.value, css: 'blue' },
  ].filter((g) => g.terms.length),
)
const suggestions = computed(
  () =>
    selection.value?.roles.map((role) => ({
      role,
      count: catalog.value.filter(
        (q) =>
          !q.case &&
          q.direction === role &&
          q.tags.some((tag) => selection.value?.jd.includes(tag) || selection.value?.resume.includes(tag)),
      ).length,
    })) || [],
)
let valid = true
onBeforeUnmount(() => {
  valid = false
})
watch(
  [jobText, resumeText],
  () => {
    selection.value = null
  },
  { flush: 'sync' },
)
async function extract() {
  const selected = file.value?.files?.[0]
  if (!selected || status.value) return
  if (file.value) file.value.value = ''
  if (selected.size > 5 * 1024 * 1024) {
    notify('文件超过 5 MB，请缩小文件或粘贴文字。')
    return
  }
  status.value = 'reading'
  try {
    const form = new FormData()
    form.set('file', selected)
    const result = await api<{ text: string; truncated: boolean }>('/extract', form)
    if (!valid) return
    resumeText.value = result.text
    notify(result.truncated ? '文件较长，仅提取前 24000 个字符。' : '已提取文字，你可以在匹配前修改。')
  } catch (e) {
    if (valid) fail(e)
  } finally {
    status.value = ''
  }
}
async function match() {
  if (!enough.value || status.value) return
  status.value = 'matching'
  try {
    const result = await api<Match>('/match', { resume: resumeText.value, jd: jobText.value })
    if (!valid) return
    selection.value = result
    if (result.roles.length) selectedRole.value = result.roles[0]
  } catch (e) {
    if (valid) fail(e)
  } finally {
    status.value = ''
  }
}
function reset() {
  jobText.value = ''
  resumeText.value = ''
  selection.value = null
}
</script>
<template>
  <section class="card padded stack">
    <div class="row between">
      <h2 class="row"><FileText :size="21" class="blue" />简历与岗位</h2>
      <button class="link" v-if="enough" :disabled="!!status" @click="reset"><X :size="15" />清空内容</button>
    </div>
    <p class="form-hint">
      <ShieldCheck />填写任意一项即可。简历和岗位原文仅在本机提取关键词，不写入练习数据库。建议去掉姓名、电话和住址。
    </p>
    <div class="text-grid">
      <div>
        <div class="row between match-title">
          <label for="resume" class="label">我的简历</label>
          <button class="link blue" @click="file?.click()" :disabled="!!status">
            <Upload :size="15" />{{ status === 'reading' ? '提取中…' : '上传简历' }}
          </button>
          <input ref="file" hidden type="file" accept=".pdf,.docx,.txt,.md" @change="extract" />
        </div>
        <textarea
          id="resume"
          class="field"
          :disabled="!!status"
          v-model="resumeText"
          maxlength="24000"
          rows="6"
          autocomplete="off"
          placeholder="粘贴项目经历和技能，或上传不超过 5 MB 的 PDF、DOCX、TXT、MD 文件。"
        />
        <small>{{ resumeText.length }} / 24000</small>
      </div>
      <div>
        <div class="match-title">
          <label class="label" for="jd">岗位描述 <small>JD</small></label>
        </div>
        <textarea
          id="jd"
          class="field"
          :disabled="!!status"
          v-model="jobText"
          maxlength="24000"
          rows="6"
          placeholder="把招聘页面的岗位名称、工作职责和任职要求粘贴到这里。"
          autocomplete="off"
        />
        <small>{{ jobText.length }} / 24000</small>
      </div>
    </div>
    <div class="row between wrap">
      <small>仅从已有题库匹配，优先覆盖岗位要求。</small>
      <button class="btn" :disabled="!enough || !!status" @click="match">
        <LoaderCircle v-if="status === 'matching'" class="spin" /><ScanText v-else />{{
          selection ? '重新匹配' : '匹配面试题'
        }}
      </button>
    </div>
    <div class="stack result" v-if="selection" aria-live="polite">
      <h3 class="row"><CheckCheck :size="19" class="green" />匹配结果</h3>
      <div v-for="g in groups" :key="g.label" class="tag-group">
        <span class="match-label">{{ g.label }}</span><span
          v-for="t in g.terms"
          :key="t"
          class="badge"
          :class="g.css"
          >{{ t }}</span
        >
      </div>
      <small v-if="!groups.length">没有匹配到词表中的技能。可补充具体技术或岗位要求，再试一次。</small>
      <template v-if="suggestions.length">
        <div class="tag-group">
          <span class="match-label">建议方向</span>
          <button
            v-for="s in suggestions"
            :key="s.role"
            class="btn sm"
            :class="{ soft: selectedRole === s.role }"
            @click="selectedRole = s.role"
          >
            {{ roleName(s.role) }} · {{ s.count }} 题 <ArrowUpRight :size="14" />
          </button>
        </div>
        <small>题数为命中关键词的题目数。未提到的词可用作复习提示，不能据此判断能力。</small>
      </template>
    </div>
  </section>
</template>
<style scoped>
.text-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 16px;
}
.match-title {
  display: flex;
  align-items: center;
  height: 34px;
  margin-bottom: 6px;
}
.match-title label {
  margin: 0;
}
.text-grid small {
  font-size: 12px;
}
.result {
  border-top: 1px solid var(--line);
  padding-top: 18px;
  gap: 12px;
}
.match-label {
  color: var(--text);
  font-size: 13px;
  min-width: 78px;
}
.result .badge {
  background: #f4f7fd;
  font-size: 13px;
}
@media (max-width: 650px) {
  .text-grid {
    grid-template-columns: 1fr;
    gap: 4px;
  }
  .field {
    height: 125px;
  }
}
</style>
