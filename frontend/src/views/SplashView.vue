<script setup lang="ts">
import { useRouter } from 'vue-router'
import { useFormStore } from '@/stores/form'
import { copy } from '@/config'

const router = useRouter()
const form = useFormStore()
const splash = copy.splash

function start() {
  form.setStep(1)
  router.push('/step/1')
}

function resume() {
  form.setStep(form.currentStep || 1)
  router.push(`/step/${form.currentStep || 1}`)
}

function resetAndStart() {
  form.reset()
  form.setStep(1)
  router.push('/step/1')
}

const hasDraft = !!form.province || !!form.score
</script>

<template>
  <div class="splash">
    <div class="hero anim-slide-up">
      <div class="brand-icon">{{ splash.brandIcon }}</div>
      <h1 class="brand-title">{{ splash.brandTitle }}</h1>
      <p class="brand-tag">{{ splash.brandTag }}</p>
    </div>

    <div class="feature-list anim-slide-up anim-delay-1">
      <div v-for="feature in splash.features" :key="feature" class="feature-item">
        <span class="dot"></span>
        <span>{{ feature }}</span>
      </div>
    </div>

    <div class="actions anim-slide-up anim-delay-2">
      <button v-if="hasDraft" class="btn primary" @click="resume">继续填写（第 {{ form.currentStep || 1 }} 步）</button>
      <button v-if="hasDraft" class="btn ghost" @click="resetAndStart">重新开始</button>
      <button v-else class="btn primary" @click="start">开始探索</button>
    </div>
  </div>
</template>

<style scoped>
.splash {
  flex: 1;
  padding: 80px 32px 40px;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  background: linear-gradient(180deg, var(--warm-50), #ffffff);
}
.hero { text-align: center; }
.brand-icon {
  font-size: 64px;
  animation: float 3s ease-in-out infinite;
}
.brand-title {
  font-size: 32px;
  font-weight: 800;
  color: var(--slate-900);
  margin-top: 16px;
  letter-spacing: -0.5px;
  background: linear-gradient(135deg, var(--sunrise-600), var(--sky-600));
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
  background-clip: text;
}
.brand-tag {
  font-size: 15px;
  color: var(--slate-500);
  margin-top: 12px;
}
.feature-list {
  display: flex;
  flex-direction: column;
  gap: 14px;
  margin: 32px 0;
}
.feature-item {
  display: flex;
  align-items: center;
  gap: 12px;
  font-size: 14px;
  color: var(--slate-700);
}
.dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: linear-gradient(135deg, var(--sunrise-500), var(--gold-500));
}
.actions {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.btn {
  padding: 16px 24px;
  border-radius: var(--radius-full);
  font-size: 16px;
  font-weight: 600;
  transition: all 0.25s var(--ease-out-expo);
}
.btn:active { transform: scale(0.97); }
.btn.primary {
  background: linear-gradient(135deg, var(--sunrise-500), var(--sunrise-600));
  color: white;
  box-shadow: 0 6px 20px rgba(249,115,22,0.35);
}
.btn.ghost {
  background: transparent;
  color: var(--slate-500);
  font-size: 14px;
}
</style>
