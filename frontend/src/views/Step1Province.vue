<script setup lang="ts">
import { useRouter } from 'vue-router'
import PageHeader from '@/components/PageHeader.vue'
import StepProgress from '@/components/StepProgress.vue'
import FooterActions from '@/components/FooterActions.vue'
import ProvincePicker from '@/components/ProvincePicker.vue'
import { useFormStore } from '@/stores/form'

const router = useRouter()
const form = useFormStore()

function onPick(name: string, code: string) {
  form.setProvince(name, code)
}

function next() {
  if (!form.provinceValid) return
  form.setStep(2)
  router.push('/step/2')
}
function back() { router.push('/home') }
</script>

<template>
  <div class="page">
    <PageHeader :step="1" title="你在哪个省份高考？" subtitle="不同省份采用不同的选科模式和录取批次" />
    <StepProgress :current-step="1" />
    <div class="page-body">
      <ProvincePicker :model-value="form.province" @update:model-value="onPick" />
    </div>
    <FooterActions :next-disabled="!form.provinceValid" show-save @back="back" @next="next" />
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
