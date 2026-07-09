<script setup lang="ts">
import { useRouter } from 'vue-router'
import PageHeader from '@/components/PageHeader.vue'
import StepProgress from '@/components/StepProgress.vue'
import FooterActions from '@/components/FooterActions.vue'
import { majorOptions } from '@/config'
import { useFormStore } from '@/stores/form'

const router = useRouter()
const form = useFormStore()

function toggle(m: string) {
  const list = [...form.majors]
  const idx = list.indexOf(m)
  if (idx >= 0) list.splice(idx, 1)
  else list.push(m)
  form.setMajors(list)
}

function next() {
  form.setStep(7)
  router.push('/step/7')
}
function back() { router.push('/step/5') }
</script>

<template>
  <div class="page">
    <PageHeader :step="6" title="你对哪些专业感兴趣？" subtitle='至少选 1 个，不确定也可以选"先不确定"' />
    <StepProgress :current-step="6" />

    <div class="page-body">
      <div class="chip-grid">
        <button
          v-for="m in majorOptions"
          :key="m"
          :class="['major-chip', { active: form.majors.includes(m) }]"
          @click="toggle(m)"
        >
          {{ m }}
        </button>
      </div>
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
.major-chip {
  padding: 14px 12px;
  border-radius: var(--radius-md);
  background: white;
  border: 1.5px solid var(--slate-200);
  font-size: 14px;
  font-weight: 600;
  color: var(--slate-700);
  transition: all 0.2s var(--ease-out-expo);
  text-align: center;
}
.major-chip:active { transform: scale(0.97); }
.major-chip.active {
  border-color: var(--sky-500);
  background: var(--sky-50);
  color: var(--sky-700);
  box-shadow: 0 4px 12px rgba(14,165,233,0.18);
}
</style>
