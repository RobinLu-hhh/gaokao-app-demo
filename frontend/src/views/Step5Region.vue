<script setup lang="ts">
import { useRouter } from 'vue-router'
import PageHeader from '@/components/PageHeader.vue'
import StepProgress from '@/components/StepProgress.vue'
import FooterActions from '@/components/FooterActions.vue'
import RegionPicker from '@/components/RegionPicker.vue'
import { useFormStore } from '@/stores/form'
import type { RegionSelection } from '@/types'

const router = useRouter()
const form = useFormStore()

function update(list: RegionSelection[]) {
  form.setRegions(list)
}

function next() {
  form.setStep(6)
  router.push('/step/6')
}
function back() { router.push('/step/4') }
</script>

<template>
  <div class="page">
    <PageHeader :step="5" title="想去哪些城市或地区？" subtitle="可选省份或具体城市，多选" />
    <StepProgress :current-step="5" />

    <div class="page-body">
      <RegionPicker :model-value="form.regions" @update:model-value="update" />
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
</style>
