<script setup lang="ts">
import { useRouter } from 'vue-router'
import PageHeader from '@/components/PageHeader.vue'
import StepProgress from '@/components/StepProgress.vue'
import FooterActions from '@/components/FooterActions.vue'
import TriangleWeightPicker from '@/components/TriangleWeightPicker.vue'
import { useFormStore } from '@/stores/form'
import type { Weights } from '@/types'

const router = useRouter()
const form = useFormStore()

function update(w: Weights) {
  form.setWeights(w)
}

function next() {
  form.setStep(8)
  router.push('/confirm')
}
function back() { router.push('/step/6') }
</script>

<template>
  <div class="page">
    <PageHeader :step="7" title="学校 · 地点 · 就业 · 三选一，最看重哪个？" subtitle="拖动黄点调节三者权重" />
    <StepProgress :current-step="7" />

    <div class="page-body">
      <TriangleWeightPicker :model-value="form.weights" @update:model-value="update" />
    </div>

    <FooterActions next-label="生成推荐 →" show-save @back="back" @next="next" />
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
  padding: 4px 8px 20px;
}
</style>
