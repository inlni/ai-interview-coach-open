<script setup lang="ts">
import { computed, ref } from 'vue'
import { Star, ArrowRight, BookmarkCheck, ChevronDown, ChevronUp, NotebookPen, Eye, Check } from '@lucide/vue'
import {
  closePanels,
  data,
  fail,
  notify,
  now,
  practice,
  questions,
  starting,
  toggleFav,
  toggleReview,
  updateMark,
  visitReport,
} from './store'
import { dueText, levels, roleName } from './utils'
import Modal from './Modal.vue'
import SourceLine from './SourceLine.vue'
import AnswerHistory from './AnswerHistory.vue'
const props = defineProps<{ itemId: number }>()
const q = computed(() => questions.value[props.itemId])
const m = computed(() => data.memory[props.itemId])
const note = ref(m.value?.note || '')
const show = ref(false),
  writing = ref(Boolean(note.value)),
  saving = ref(false)
const edited = computed(() => note.value.trim() !== (m.value?.note || ''))
async function save() {
  if (!edited.value) return true
  if (saving.value) return false
  saving.value = true
  try {
    await updateMark(props.itemId, { note: note.value })
    notify('笔记已保存')
    return true
  } catch (e) {
    fail(e)
    return false
  } finally {
    saving.value = false
  }
}
async function close() {
  if (await save()) closePanels()
}
async function start() {
  if (await save()) practice([q.value.id])
}
async function report(id: string) {
  if (await save()) visitReport(id, q.value.id)
}
</script>
<template>
  <Modal v-if="q" :title="'题目 #' + String(q.id).padStart(3, '0')" wide @close="close">
    <article class="stack">
      <div class="tag-group">
        <span class="level" :class="'lv' + q.level">{{ levels[q.level] }}</span>
        <span class="badge tint">{{ roleName(q.direction) }}</span><span class="badge">{{ q.topic }}</span>
        <span class="small" v-if="m?.attempts"
          >已练 {{ m.attempts }} 次 · 上次 {{ m.last_score }} 分 · 最高 {{ m.best }} 分</span
        >
      </div>
      <h2>{{ q.question }}</h2>
      <SourceLine :q="q" />
      <div class="answer-in">
        <button class="row between" @click="show = !show" :aria-expanded="show">
          <span class="row"><Eye :size="17" />{{ show ? '参考要点' : '查看参考要点' }}</span
          ><ChevronUp v-if="show" :size="18" /><ChevronDown v-else :size="18" />
        </button>
        <div v-if="show" class="stack">
          <p>{{ q.reference }}</p>
          <div class="tag-group">
            <small>核心词</small
            ><span class="badge tint" v-for="s in q.concepts" :key="s">{{ s.split('|')[0] }}</span>
          </div>
          <small>要点用于自查，可结合实际项目用自己的话回答。</small>
        </div>
      </div>
      <AnswerHistory v-if="m?.attempts" :qid="q.id" @report="report" />
      <section class="stack sm">
        <div class="row between">
          <button class="link" @click="writing = !writing" :aria-expanded="writing">
            <NotebookPen :size="17" />我的笔记<ChevronDown :size="16" />
          </button>
          <button v-if="writing" class="link blue" @click="save" :disabled="!edited || saving">
            <Check :size="15" />{{ edited ? '保存笔记' : '已保存' }}
          </button>
        </div>
        <textarea
          v-if="writing"
          class="field"
          aria-label="我的笔记"
          rows="4"
          v-model="note"
          maxlength="2000"
          placeholder="写下还想练习的表达，关闭时自动保存…"
        />
      </section>
      <small v-if="m?.due">复习计划 · {{ dueText(m, now) }}</small>
    </article>
    <template #foot>
      <button class="btn ghost sm fav" :class="{ on: m?.favorite }" @click="toggleFav(q.id)">
        <Star />{{ m?.favorite ? '已收藏' : '收藏' }}
      </button>
      <button class="btn ghost sm" :class="{ blue: m?.review }" @click="toggleReview(q.id)">
        <BookmarkCheck />{{ m?.review ? '移出复习' : '加入复习' }}
      </button>
      <button class="btn primary start" @click="start" :disabled="starting || saving">
        练习这道题<ArrowRight />
      </button>
    </template>
  </Modal>
</template>
<style scoped>
h2 {
  font-size: 21px;
  line-height: 1.65;
  overflow-wrap: anywhere;
}
.answer-in {
  border: 1px solid #e3eaf6;
  background: #f8faff;
  border-radius: 12px;
}
.answer-in > button {
  width: 100%;
  padding: 15px 17px;
  color: var(--main);
  font-size: 14px;
  font-weight: 600;
}
.answer-in > div {
  padding: 0 17px 16px;
  gap: 12px;
}
.answer-in p {
  white-space: pre-wrap;
  line-height: 1.9;
  font-size: 15px;
}
.start {
  margin-left: auto;
}
@media (max-width: 560px) {
  .start {
    width: 100%;
  }
  h2 {
    font-size: 18px;
  }
  .btn.ghost {
    flex: 1;
  }
}
</style>
