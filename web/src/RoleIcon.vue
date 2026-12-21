<script setup lang="ts">
import { computed } from 'vue'
import {
  Coffee,
  Braces,
  Database,
  BrainCircuit,
  Smartphone,
  Blocks,
  Layers3,
  CheckCheck,
  Cloud,
  MessagesSquare,
  CodeXml,
  Binary,
  Cpu,
  TabletSmartphone,
  Sparkles,
} from '@lucide/vue'
const props = defineProps<{ role: string }>()
const artwork: Record<string, string> = {
  前端: '0% 0%',
  后端: '50% 0%',
  数据分析: '100% 0%',
  Agent: '0% 100%',
  产品经理: '50% 100%',
  用户运营: '100% 100%',
}
const choices: Record<string, [unknown, string, string]> = {
  'Java 开发': [Coffee, '#ee752e', '#fff1df'],
  'Python 开发': [Braces, '#3674c8', '#e2f0ff'],
  'Go 开发': [CodeXml, '#0497ad', '#daf7fc'],
  数据库开发: [Database, '#7461d0', '#f2edff'],
  软件测试: [CheckCheck, '#158764', '#dbf9f1'],
  云计算运维: [Cloud, '#417aec', '#e1f1ff'],
  机器学习算法: [BrainCircuit, '#834de4', '#f2eaff'],
  'Android 开发': [Smartphone, '#3c9d49', '#dcf8df'],
  大数据开发: [Layers3, '#088e83', '#ebfffb'],
  'C++ 开发': [Binary, '#426fda', '#e3eaff'],
  嵌入式开发: [Cpu, '#02899a', '#dff9f7'],
  'iOS 开发': [TabletSmartphone, '#456599', '#e7eff8'],
  'C# 开发': [Blocks, '#8c48c4', '#f3e5ff'],
  'PHP 开发': [Braces, '#5556cd', '#eceeff'],
  'AI 产品经理': [Sparkles, '#9b54c8', '#f7edff'],
  通用: [MessagesSquare, '#dd8149', '#ffefe0'],
}
const icon = computed(() => choices[props.role] || [Blocks, '#4168db', '#e9f1ff'])
</script>
<template>
  <span
    class="career-art"
    v-if="artwork[role]"
    :style="{ backgroundPosition: artwork[role] }"
    aria-hidden="true"
  ></span>
  <span v-else class="career-symbol" :style="{ backgroundColor: icon[2], color: icon[1] }"
    ><component :is="icon[0]"
  /></span>
</template>
