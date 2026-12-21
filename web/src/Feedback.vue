<script setup lang="ts">
import { computed } from 'vue'
import {
  Lightbulb,
  CircleCheck,
  MessagesSquare,
  AlertCircle,
  NotebookPen,
  BookmarkPlus,
  Star,
} from '@lucide/vue'
import { questions, data, detail, toggleFav, toggleReview } from './store'
import { dimensionNames, modes, duration } from './utils'
import type { Reply } from './model'
import SourceLine from './SourceLine.vue'
const props = defineProps<{ reply: Reply }>()
const q = computed(() => questions.value[props.reply.qid])
const g = computed(() => props.reply.feedback)
const m = computed(() => data.memory[props.reply.qid])
const gained = computed(
  () => props.reply.initial_missing?.filter((term) => !g.value.missing.includes(term)) || [],
)
</script>
<template>
  <div class="feedback">
    <div class="rating">
      <span class="points" :class="{ weak: g.score < 70 }"
        ><b>{{ g.score }}</b> / 100</span
      >
      <span class="badge">{{ modes[g.mode] }}</span>
      <small>用时 {{ duration(reply.seconds) }}</small>
    </div>
    <div v-if="!reply.skipped" class="bars">
      <div v-for="(value, i) in g.dims" :key="i">
        <div class="row between">
          <span>{{ dimensionNames(g.mode)[i] }}</span><b>{{ value }}</b>
        </div>
        <div class="track"><i :style="{ width: value + '%' }"></i></div>
      </div>
    </div>
    <p class="form-hint warn" v-if="g.issue"><AlertCircle />{{ g.issue }}</p>
    <div class="answer-back" v-if="!reply.skipped">
      <h4>我的回答</h4>
      <p>{{ reply.answer }}</p>
      <template v-for="(part, i) in reply.rounds" :key="i">
        <div class="follow">
          <MessagesSquare :size="16" />追问 {{ i + 1 }} · {{ modes[part.mode] }} · {{ part.prompt }}
        </div>
        <small class="amber" v-if="part.issue">{{ part.issue }}</small>
        <p>{{ part.answer }}</p>
      </template>
      <template v-if="reply.follow_up">
        <div class="follow">
          <MessagesSquare :size="16" />追问 {{ (reply.rounds?.length || 0) + 1 }} ·
          {{ modes[reply.follow_mode || 'local'] }} · {{ reply.follow_up }}
        </div>
        <small v-if="reply.follow_issue && reply.follow_issue !== g.issue" class="amber">{{
          reply.follow_issue
        }}</small>
        <p>{{ reply.supplement || '已跳过补答' }}</p>
      </template>
    </div>
    <div class="coaching">
      <h4 class="row blue"><CircleCheck :size="17" />本题反馈</h4>
      <p>{{ g.summary }}</p>
      <div class="tag-group" v-if="gained.length">
        <small>补答新增</small><span class="badge green" v-for="word in gained" :key="word">{{ word }}</span>
      </div>
      <div class="tag-group" v-if="g.hits.length">
        <small>提到了</small><span class="badge green" v-for="word in g.hits" :key="word">{{ word }}</span>
      </div>
      <div class="tag-group" v-if="g.missing.length">
        <small>可再核对</small
        ><span class="badge amber" v-for="word in g.missing" :key="word">{{ word }}</span>
      </div>
      <div class="next-step">
        <Lightbulb :size="18" />
        <p>{{ g.suggestion }}</p>
      </div>
    </div>
    <div class="source">
      <h4>参考要点</h4>
      <p>{{ q.reference }}</p>
      <SourceLine :q="q" />
    </div>
    <small class="check-note" v-if="!reply.skipped"
      >关键词来自本地匹配，未匹配的词也可能已用其他方式表达。{{
        g.mode === 'local' ? '本地分数无法验证事实正确性。' : '模型反馈可能有误，请对照出处复核。'
      }}</small
    >
    <div class="feedback-actions">
      <button class="link fav" :class="{ on: m?.favorite }" @click="toggleFav(q.id)">
        <Star :size="15" />{{ m?.favorite ? '已收藏' : '收藏' }}
      </button>
      <button class="link" :class="{ blue: m?.review }" @click="toggleReview(q.id)">
        <BookmarkPlus :size="15" />{{ m?.review ? '移出复习' : '加入复习' }}
      </button>
      <button class="link" @click="detail = q.id">
        <NotebookPen :size="15" />{{
          (m?.attempts || 0) > 1 ? '对比历次回答' : m?.note ? '查看笔记' : '写笔记'
        }}
      </button>
      <slot />
    </div>
  </div>
</template>
<style scoped>
.feedback {
  display: grid;
  gap: 18px;
  min-width: 0;
}
.rating,
.feedback-actions {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}
.points {
  color: #6a85b5;
  font-size: 14px;
  font-weight: 500;
  line-height: 1.2;
}
.points b {
  font-size: 30px;
  color: var(--main);
  font-weight: 700;
}
.points.weak b {
  color: var(--orange);
}
.bars {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 24px;
}
.bars span,
.bars b {
  font-size: 13px;
  color: var(--text);
}
.track {
  height: 6px;
  background: #e7edf6;
  overflow: hidden;
  border-radius: 4px;
  margin-top: 7px;
}
.track i {
  background: #4b83ff;
  display: block;
  height: 100%;
  border-radius: 4px;
}
.bars > div:nth-child(2) i {
  background: #20b198;
}
.bars > div:nth-child(3) i {
  background: #9174ef;
}
.answer-back,
.coaching,
.source {
  display: grid;
  gap: 9px;
  min-width: 0;
  overflow-wrap: anywhere;
}
.coaching,
.answer-back {
  padding: 17px 20px;
  border-radius: 13px;
  background: #f6f8fc;
}
.coaching {
  background: #f0f6ff;
}
.feedback p {
  white-space: pre-wrap;
  line-height: 1.85;
  font-size: 15px;
}
.follow,
.next-step {
  display: flex;
  gap: 7px;
  align-items: flex-start;
}
.follow svg,
.next-step svg {
  margin-top: 4px;
}
.follow {
  margin-top: 5px;
  color: #516eae;
  font-size: 14px;
  font-weight: 550;
}
.next-step {
  margin-top: 4px;
  border-top: 1px solid #dae7fb;
  padding-top: 10px;
  color: #cb8311;
}
.tag-group .green {
  background: #dff7ee;
}
.tag-group .amber {
  background: #fff1db;
}
.tag-group small {
  min-width: 58px;
}
.tag-group .badge {
  font-size: 13px;
}
.check-note {
  font-size: 12px;
}
.feedback-actions {
  gap: 18px;
  border-top: 1px solid var(--line);
  padding-top: 16px;
}
@media (max-width: 640px) {
  .bars {
    grid-template-columns: 1fr;
    gap: 10px;
  }
  .bars > div {
    display: flex;
    align-items: center;
    gap: 16px;
  }
  .bars .row {
    width: 108px;
  }
  .track {
    flex: 1;
    margin-top: 0;
  }
  .coaching,
  .answer-back {
    padding: 14px;
  }
  .feedback p {
    font-size: 14px;
  }
  .feedback-actions {
    gap: 13px;
  }
  .feedback-actions .link {
    font-size: 13px;
  }
}
</style>
