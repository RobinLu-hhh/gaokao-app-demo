<script setup lang="ts">
import { computed } from 'vue'
import type { PrimarySubject, SecondarySubject, SubjectMode } from '@/types'
import { findCombination } from '@/config'

const props = defineProps<{
  mode: SubjectMode
  primary: PrimarySubject
  secondary: SecondarySubject[]
}>()
const emit = defineEmits<{
  'update:primary': [PrimarySubject]
  toggleSecondary: [SecondarySubject]
}>()

const isNew312 = computed(() => props.mode === 'new_3plus1plus2')
const isNew33 = computed(() => props.mode === 'new_3plus3')
const isTraditional = computed(() => props.mode === 'traditional_science' || props.mode === 'traditional_arts')

const allSecondary: SecondarySubject[] = ['化学', '生物', '政治', '地理']
// 3+3: primary 不区分物理/历史,直接从6选3(简化为 primary=物理默认,从4选3)
// 这里为演示,3+3也用相同结构

const combination = computed(() => findCombination(props.primary, props.secondary))

function selectPrimary(subject: PrimarySubject) {
  emit('update:primary', subject)
}
function toggleSec(s: SecondarySubject) {
  emit('toggleSecondary', s)
}
function isSecDisabled(s: SecondarySubject) {
  return props.secondary.length >= 2 && !props.secondary.includes(s)
}
</script>

<template>
  <div class="subject-selector">
    <!-- 传统文理 -->
    <div v-if="isTraditional" class="section">
      <div class="section-title">选择科类</div>
      <div class="btn-row">
        <button
          :class="['big-choice', { active: primary === '物理' }]"
          @click="selectPrimary('物理')"
        >
          <span class="icon">🔬</span>
          <span class="text">理科</span>
          <span class="sub">物理 · 化学 · 生物</span>
        </button>
        <button
          :class="['big-choice', { active: primary === '历史' }]"
          @click="selectPrimary('历史')"
        >
          <span class="icon">📚</span>
          <span class="text">文科</span>
          <span class="sub">历史 · 政治 · 地理</span>
        </button>
      </div>
    </div>

    <!-- 3+1+2 -->
    <template v-else-if="isNew312">
      <div class="section">
        <div class="section-title">首选科目（选 1）</div>
        <div class="btn-row">
          <button
            :class="['big-choice', { active: primary === '物理' }]"
            @click="selectPrimary('物理')"
          >
            <span class="icon">🔬</span>
            <span class="text">物理</span>
            <span class="sub">覆盖 95% 理工医专业</span>
          </button>
          <button
            :class="['big-choice', { active: primary === '历史' }]"
            @click="selectPrimary('历史')"
          >
            <span class="icon">📜</span>
            <span class="text">历史</span>
            <span class="sub">覆盖 50% 文史类专业</span>
          </button>
        </div>
      </div>

      <div class="section">
        <div class="section-title">再选科目（选 2）</div>
        <div class="chip-row">
          <button
            v-for="s in allSecondary"
            :key="s"
            :class="['chip', { active: secondary.includes(s), disabled: isSecDisabled(s) }]"
            :disabled="isSecDisabled(s)"
            @click="toggleSec(s)"
          >
            {{ s }}
          </button>
        </div>
      </div>

      <div v-if="combination" class="coverage-hint">
        <span class="coverage-value">{{ combination.coverage.toFixed(1) }}%</span>
        <span class="coverage-desc">{{ combination.desc }}</span>
      </div>
    </template>

    <!-- 3+3 简化提示 -->
    <div v-else-if="isNew33" class="section">
      <div class="section-title">3+3 模式（选 3）</div>
      <p class="hint-text">当前省份为 3+3 模式，MVP 阶段简化为"首选 + 再选 2"。</p>
      <div class="btn-row">
        <button
          :class="['big-choice', { active: primary === '物理' }]"
          @click="selectPrimary('物理')"
        >
          <span class="icon">🔬</span>
          <span class="text">偏理</span>
        </button>
        <button
          :class="['big-choice', { active: primary === '历史' }]"
          @click="selectPrimary('历史')"
        >
          <span class="icon">📚</span>
          <span class="text">偏文</span>
        </button>
      </div>
      <div class="section-title mt">另外 2 门</div>
      <div class="chip-row">
        <button
          v-for="s in allSecondary"
          :key="s"
          :class="['chip', { active: secondary.includes(s), disabled: isSecDisabled(s) }]"
          :disabled="isSecDisabled(s)"
          @click="toggleSec(s)"
        >
          {{ s }}
        </button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.subject-selector { padding: 0 4px; }
.section { margin-bottom: 22px; }
.section-title {
  font-size: 13px;
  font-weight: 600;
  color: var(--slate-500);
  margin-bottom: 12px;
  letter-spacing: 0.5px;
}
.section-title.mt { margin-top: 18px; }
.btn-row {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
}
.big-choice {
  background: white;
  border: 1.5px solid var(--slate-200);
  border-radius: var(--radius-lg);
  padding: 20px 12px;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6px;
  transition: all 0.2s var(--ease-out-expo);
}
.big-choice .icon { font-size: 32px; }
.big-choice .text {
  font-size: 17px;
  font-weight: 700;
  color: var(--slate-900);
}
.big-choice .sub {
  font-size: 11px;
  color: var(--slate-500);
  text-align: center;
}
.big-choice:active { transform: scale(0.97); }
.big-choice.active {
  border-color: var(--sunrise-500);
  background: linear-gradient(135deg, var(--sunrise-50), var(--warm-50));
  box-shadow: 0 6px 20px rgba(249,115,22,0.2);
}
.big-choice.active .text { color: var(--sunrise-700); }
.chip-row {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
}
.chip {
  padding: 12px 20px;
  border-radius: var(--radius-full);
  background: white;
  border: 1.5px solid var(--slate-200);
  font-size: 15px;
  font-weight: 600;
  color: var(--slate-700);
  transition: all 0.2s;
}
.chip.active {
  border-color: var(--sky-500);
  background: var(--sky-50);
  color: var(--sky-700);
}
.chip.disabled { opacity: 0.4; }
.coverage-hint {
  margin-top: 14px;
  padding: 14px 16px;
  background: linear-gradient(135deg, var(--sunrise-50), var(--warm-50));
  border-radius: var(--radius-md);
  display: flex;
  align-items: baseline;
  gap: 12px;
}
.coverage-value {
  font-size: 24px;
  font-weight: 700;
  color: var(--sunrise-600);
}
.coverage-desc {
  font-size: 13px;
  color: var(--slate-600);
}
.hint-text {
  font-size: 13px;
  color: var(--slate-500);
  margin-bottom: 10px;
}
</style>
