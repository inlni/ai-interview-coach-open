<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { ChartNoAxesCombined, MousePointer2 } from '@lucide/vue'
import type { Activity } from './model'
import { data, detail, questions, visitReport, visitSession } from './store'
import { dateText, modes } from './utils'
const props = defineProps<{ entries: Activity[] }>()
const points = computed(() =>
  [...props.entries.slice(0, 12)].reverse().map((a, i, all) => ({
    a,
    x: all.length === 1 ? 50 : 3 + (i * 94) / (all.length - 1),
    y: 100 - a.score,
  })),
)
const focus = ref(-1)
watch(points, () => (focus.value = -1))
const line = computed(() => points.value.map(({ x, y }) => x + ',' + y).join(' '))
const area = computed(() => (points.value.length > 1 ? '3,100 ' + line.value + ' 97,100' : ''))
const active = computed(() => points.value[focus.value] || points.value.at(-1))
function visit(a: Activity) {
  if (!a.run_id) {
    detail.value = a.qid
    return
  }
  if (data.runs.find((r) => r.id === a.run_id)?.closed) visitReport(a.run_id)
  else visitSession(a.run_id)
}
</script>
<template>
  <section class="card padded trend">
    <div class="section-top">
      <h3>最近得分</h3>
      <small>最近 {{ points.length }} 次作答</small>
    </div>
    <template v-if="active">
      <div class="plot" aria-label="按作答顺序展示得分" @mouseleave="focus = -1">
        <div v-for="n in [0, 25, 50, 75, 100]" :key="n" class="tick" :style="{ bottom: n + '%' }">
          <span>{{ n }}</span>
        </div>
        <svg class="line" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
          <defs>
            <linearGradient id="area" x1="0" x2="0" y1="0" y2="1">
              <stop offset="0%" stop-color="#5187fe" stop-opacity=".25" />
              <stop offset="100%" stop-color="#a4ceff" stop-opacity=".08" />
            </linearGradient>
          </defs>
          <polygon v-if="area" :points="area" fill="url(#area)" stroke="none" />
          <polyline
            v-if="area"
            :points="line"
            stroke="#3977fb"
            vector-effect="non-scaling-stroke"
            stroke-width="2.5"
            fill="none"
            stroke-linejoin="round"
            stroke-linecap="round"
          />
        </svg>
        <div v-for="({ a, x, y }, i) in points" :key="i" class="point" :style="{ left: x + '%' }">
          <button
            :class="{ active: active.a === a }"
            :style="{ top: y + '%' }"
            :aria-label="dateText(a.at) + ' ' + questions[a.qid].topic + ' ' + a.score + ' 分'"
            @focus="focus = i"
            @mouseenter="focus = i"
            @click="focus = i"
          ></button>
          <span>{{ i + 1 }}</span>
        </div>
      </div>
      <button class="chart-focus" @click="visit(active.a)">
        <strong>{{ active.a.score }} 分</strong>
        <span>{{ questions[active.a.qid].topic }} · {{ modes[active.a.mode] }}</span>
        <small>{{ dateText(active.a.at) }}</small><MousePointer2 :size="14" />
      </button>
    </template>
    <div v-else class="empty">
      <ChartNoAxesCombined />
      <h3>等待第一次作答</h3>
      <p>练过的题会按顺序连成一条得分曲线。</p>
    </div>
  </section>
</template>
<style scoped>
.trend {
  min-width: 0;
}
.plot {
  height: 150px;
  margin: 30px 6px 43px 37px;
  position: relative;
}
.tick {
  position: absolute;
  left: 0;
  width: 100%;
  border-top: 1px dashed #e1e8f3;
}
.tick span {
  font-size: 12px;
  color: var(--muted);
  position: absolute;
  right: calc(100% + 11px);
  transform: translateY(-50%);
}
.line,
.point {
  position: absolute;
  top: 0;
  height: 100%;
}
.line {
  left: 0;
  width: 100%;
}
.point button {
  position: absolute;
  width: 20px;
  height: 20px;
  transform: translate(-50%, -50%);
  border-radius: 100%;
  display: grid;
  place-items: center;
}
.point button:before {
  content: '';
  border-radius: 50%;
  width: 7px;
  height: 7px;
  background: white;
  border: 2px solid #3977fb;
}
.point button.active:before {
  background: #3977fb;
  box-shadow: 0 0 0 5px #3977fb21;
}
.point span {
  position: absolute;
  top: calc(100% + 9px);
  color: var(--muted);
  font-size: 12px;
  transform: translateX(-50%);
}
.chart-focus {
  width: 100%;
  display: flex;
  align-items: center;
  gap: 10px;
  font-size: 13px;
  color: var(--text);
  background: var(--soft);
  border-radius: 10px;
  padding: 11px 14px;
}
.chart-focus:hover {
  background: var(--pale);
}
.chart-focus strong {
  font-size: 15px;
  color: var(--main);
}
.chart-focus span {
  flex: 1;
  text-align: left;
}
.chart-focus small {
  white-space: nowrap;
}
@media (max-width: 580px) {
  .plot {
    margin-left: 29px;
  }
  .chart-focus {
    padding: 9px;
    gap: 7px;
  }
  .chart-focus span {
    overflow: hidden;
    white-space: nowrap;
    max-width: calc(100% - 130px);
    text-overflow: ellipsis;
  }
  .chart-focus small {
    font-size: 12px;
  }
  .chart-focus svg {
    display: none;
  }
}
</style>
