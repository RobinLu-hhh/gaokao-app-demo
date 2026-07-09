<script setup lang="ts">
defineProps<{
  step?: number
  title: string
  subtitle?: string
}>()
</script>

<template>
  <div class="page-header anim-slide-up">
    <span v-if="step" class="step-indicator">第 {{ step }} 步 · 共 7 步</span>
    <h2>{{ title }}</h2>
    <p v-if="subtitle" class="subtitle">{{ subtitle }}</p>
  </div>
</template>

<style scoped>
.page-header {
  padding: 62px 24px 12px;
  flex-shrink: 0;
}
.step-indicator {
  font-size: 13px;
  font-weight: 600;
  color: var(--sunrise-500);
  text-transform: uppercase;
  letter-spacing: 1px;
}
h2 {
  font-size: 26px;
  font-weight: 700;
  color: var(--slate-900);
  margin-top: 6px;
  letter-spacing: -0.3px;
}
.subtitle {
  font-size: 14px;
  color: var(--slate-500);
  margin-top: 6px;
  line-height: 1.5;
}

@media (max-width: 500px) {
  .page-header {
    padding-top: 24px;
  }
}
</style>
