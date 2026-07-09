<script setup lang="ts">
import { useRouter } from 'vue-router'
import PageHeader from '@/components/PageHeader.vue'
import StepProgress from '@/components/StepProgress.vue'
import FooterActions from '@/components/FooterActions.vue'
import { schoolTypeOptions } from '@/config'
import { useFormStore } from '@/stores/form'

const router = useRouter()
const form = useFormStore()

function toggle(t: string) {
  const list = [...form.schoolTypes]
  const idx = list.indexOf(t)
  if (idx >= 0) list.splice(idx, 1)
  else list.push(t)
  form.setSchoolTypes(list)
}

function next() {
  form.setStep(5)
  router.push('/step/5')
}
function back() { router.push('/step/3') }
</script>

<template>
  <div class="page">
    <PageHeader :step="4" title="你想上什么样的大学？" subtitle="可多选，也可跳过（后续会按分数自动匹配）" />
    <StepProgress :current-step="4" />

    <div class="page-body">
      <div class="chip-grid">
        <button
          v-for="t in schoolTypeOptions"
          :key="t"
          :class="['type-chip', { active: form.schoolTypes.includes(t) }]"
          @click="toggle(t)"
        >
          {{ t }}
        </button>
      </div>
      <div class="hint">✨ 未选则默认不筛选，推荐会覆盖所有匹配层级</div>
    </div>

    <FooterActions show-save @back="back" @next="next" />
  </div>
</template>

<style scoped>
.page {
  height: 100%;
  display: flex;
  flex-direction: column;
  background: var(--warm-50);
}
.page-body {
  flex: 1;
  overflow-y: auto;
  padding: 4px 24px 20px;
}
.chip-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 10px;
}
.type-chip {
  padding: 16px 12px;
  border-radius: var(--radius-md);
  background: white;
  border: 1.5px solid var(--slate-200);
  font-size: 14px;
  font-weight: 600;
  color: var(--slate-700);
  transition: all 0.2s var(--ease-out-expo);
  text-align: center;
}
.type-chip:active { transform: scale(0.97); }
.type-chip.active {
  border-color: var(--sunrise-500);
  background: linear-gradient(135deg, var(--sunrise-50), var(--warm-50));
  color: var(--sunrise-700);
  box-shadow: 0 4px 12px rgba(249,115,22,0.15);
}
.hint {
  margin-top: 20px;
  padding: 12px 14px;
  background: var(--sky-50);
  border-radius: var(--radius-sm);
  color: var(--sky-800);
  font-size: 12px;
}
</style>
