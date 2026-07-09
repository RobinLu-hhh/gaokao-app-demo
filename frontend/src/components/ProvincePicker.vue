<script setup lang="ts">
import { computed } from 'vue'
import { provinces, copy } from '@/config'
import type { ProvinceMeta } from '@/types'

const props = defineProps<{ modelValue: string }>()
const emit = defineEmits<{ 'update:modelValue': [string, string] }>()

const hotProvinces = computed(() => provinces.filter((p) => p.hot))
const otherProvinces = computed(() => provinces.filter((p) => !p.hot))

function pick(p: ProvinceMeta) {
  emit('update:modelValue', p.name, p.code)
}

const modeLabel = copy.subjectModeLabel
</script>

<template>
  <div class="province-picker">
    <div class="section-title">🔥 高考大省</div>
    <div class="province-grid">
      <button
        v-for="p in hotProvinces"
        :key="p.code"
        :class="['province-card', { active: modelValue === p.name }]"
        @click="pick(p)"
      >
        <div class="province-name">{{ p.name }}</div>
        <div class="province-mode">{{ modeLabel[p.subjectMode] }}</div>
      </button>
    </div>

    <div class="section-title mt">其他省份</div>
    <div class="province-grid dense">
      <button
        v-for="p in otherProvinces"
        :key="p.code"
        :class="['province-card small', { active: modelValue === p.name }]"
        @click="pick(p)"
      >
        <div class="province-name">{{ p.name }}</div>
      </button>
    </div>
  </div>
</template>

<style scoped>
.province-picker {
  padding: 0 4px;
}
.section-title {
  font-size: 13px;
  font-weight: 600;
  color: var(--slate-500);
  margin-bottom: 10px;
  letter-spacing: 0.5px;
}
.section-title.mt { margin-top: 20px; }
.province-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 10px;
}
.province-grid.dense { grid-template-columns: repeat(4, 1fr); }
.province-card {
  padding: 14px 6px;
  border-radius: var(--radius-md);
  background: white;
  border: 1.5px solid var(--slate-200);
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
  transition: all 0.2s var(--ease-out-expo);
}
.province-card.small { padding: 10px 4px; }
.province-card:active { transform: scale(0.96); }
.province-card.active {
  border-color: var(--sunrise-500);
  background: linear-gradient(135deg, var(--sunrise-50), var(--warm-50));
  box-shadow: 0 4px 12px rgba(249,115,22,0.18);
}
.province-name {
  font-size: 15px;
  font-weight: 600;
  color: var(--slate-900);
}
.province-card.small .province-name { font-size: 13px; }
.province-mode {
  font-size: 11px;
  color: var(--slate-500);
}
.province-card.active .province-mode { color: var(--sunrise-600); }
</style>
