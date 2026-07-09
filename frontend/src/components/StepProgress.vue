<script setup lang="ts">
const props = defineProps<{
  currentStep: number
  totalSteps?: number
}>()

const total = props.totalSteps ?? 7
</script>

<template>
  <div class="progress-wrap">
    <div class="progress-bar">
      <div class="progress-fill" :style="{ width: `${(currentStep / total) * 100}%` }" />
    </div>
  </div>
</template>

<style scoped>
.progress-wrap {
  padding: 0 24px 16px;
  flex-shrink: 0;
}
.progress-bar {
  height: 4px;
  background: var(--slate-200);
  border-radius: 2px;
  overflow: hidden;
}
.progress-fill {
  height: 100%;
  background: linear-gradient(90deg, var(--sunrise-400), var(--sunrise-500));
  border-radius: 2px;
  transition: width 0.5s var(--ease-out-expo);
}
</style>
