<script setup lang="ts">
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import PageHeader from '@/components/PageHeader.vue'
import StepProgress from '@/components/StepProgress.vue'
import FooterActions from '@/components/FooterActions.vue'
import SubjectSelector from '@/components/SubjectSelector.vue'
import { useFormStore } from '@/stores/form'
import { getProvinceByName, inferSubjectMode } from '@/config'
import type { PrimarySubject, SecondarySubject } from '@/types'

const router = useRouter()
const form = useFormStore()

const mode = computed(() => {
  const meta = getProvinceByName(form.province)
  return meta?.subjectMode || inferSubjectMode(form.province)
})

const isTraditional = computed(() => mode.value === 'traditional_science' || mode.value === 'traditional_arts')

const canProceed = computed(() => {
  if (isTraditional.value) return !!form.primarySubject
  return form.subjectsValid
})

function updatePrimary(p: PrimarySubject) {
  form.setPrimarySubject(p)
}
function toggleSec(s: SecondarySubject) {
  form.toggleSecondary(s)
}

function next() {
  if (!canProceed.value) return
  form.setStep(4)
  router.push('/step/4')
}
function back() { router.push('/step/2') }
</script>

<template>
  <div class="page">
    <PageHeader
      :step="3"
      title="你的选科？"
      :subtitle="`${form.province || '你的省份'} · ${mode === 'new_3plus3' ? '3+3 模式' : mode === 'new_3plus1plus2' ? '3+1+2 模式' : '传统文理'}`"
    />
    <StepProgress :current-step="3" />

    <div class="page-body">
      <SubjectSelector
        :mode="mode"
        :primary="form.primarySubject"
        :secondary="form.secondarySubjects"
        @update:primary="updatePrimary"
        @toggle-secondary="toggleSec"
      />
    </div>

    <FooterActions :next-disabled="!canProceed" show-save @back="back" @next="next" />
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
