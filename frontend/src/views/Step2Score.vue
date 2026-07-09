<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import PageHeader from '@/components/PageHeader.vue'
import StepProgress from '@/components/StepProgress.vue'
import FooterActions from '@/components/FooterActions.vue'
import { useFormStore } from '@/stores/form'

const router = useRouter()
const form = useFormStore()

const scoreInput = ref<string>(form.score ? String(form.score) : '')
const rankInput = ref<string>(form.rank ? String(form.rank) : '')

function onScoreInput(e: Event) {
  const target = e.target as HTMLInputElement
  const val = target.value.replace(/[^\d]/g, '').slice(0, 3)
  scoreInput.value = val
  form.setScore(val ? Number(val) : null)
}

function onRankInput(e: Event) {
  const target = e.target as HTMLInputElement
  const val = target.value.replace(/[^\d]/g, '').slice(0, 7)
  rankInput.value = val
  form.setRankManually(val ? Number(val) : null)
}

watch(() => form.rank, (v) => {
  const s = v ? String(v) : ''
  if (s !== rankInput.value) rankInput.value = s
})

const rankValid = computed(() => !!form.rank && form.rank >= 1 && form.rank <= 2_000_000)
const canProceed = computed(() => form.scoreValid && rankValid.value)

function next() {
  if (!canProceed.value) return
  form.setStep(3)
  router.push('/step/3')
}
function back() { router.push('/step/1') }
</script>

<template>
  <div class="page">
    <PageHeader :step="2" title="你估分和位次？" :subtitle="`${form.province || '你的省份'} · 2026 年高考`" />
    <StepProgress :current-step="2" />

    <div class="page-body">
      <div class="score-input-wrap anim-slide-up">
        <input
          type="tel"
          inputmode="numeric"
          maxlength="3"
          placeholder="000"
          class="score-input"
          :value="scoreInput"
          @input="onScoreInput"
        />
        <span class="score-unit">分</span>
      </div>
      <div class="score-hint">请输入 100-750 之间的整数</div>

      <div class="rank-card anim-slide-up anim-delay-1">
        <div class="rank-label">
          你的位次（一分一段表中的排名）
          <span class="rank-required">*必填</span>
        </div>
        <div class="rank-input-wrap">
          <input
            type="tel"
            inputmode="numeric"
            maxlength="7"
            placeholder="例如 9500"
            class="rank-input"
            :value="rankInput"
            @input="onRankInput"
          />
          <span class="rank-unit">名</span>
        </div>
        <div class="rank-hint">
          官方一分一段表 / 教育考试院查分页面可查；此位次直接决定推荐的准确度。
        </div>
      </div>

      <div v-if="scoreInput && !form.provinceValid" class="warn-box">
        ⚠️ 请先在上一步选择省份
      </div>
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
.score-input-wrap {
  margin-top: 12px;
  display: flex;
  align-items: baseline;
  justify-content: center;
  gap: 8px;
}
.score-input {
  font-size: 72px;
  font-weight: 800;
  color: var(--sunrise-600);
  text-align: center;
  border: none;
  outline: none;
  background: transparent;
  width: 220px;
  letter-spacing: 2px;
  font-family: -apple-system, 'SF Mono', monospace;
}
.score-input::placeholder {
  color: var(--slate-300);
}
.score-unit {
  font-size: 24px;
  font-weight: 600;
  color: var(--slate-500);
}
.score-hint {
  text-align: center;
  font-size: 13px;
  color: var(--slate-500);
  margin-bottom: 20px;
}
.rank-card {
  margin-top: 8px;
  background: white;
  border-radius: var(--radius-lg);
  padding: 18px 20px;
  border: 1px solid var(--slate-100);
  box-shadow: var(--shadow-sm);
}
.rank-label {
  font-size: 14px;
  font-weight: 600;
  color: var(--slate-700);
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
}
.rank-required {
  font-size: 12px;
  color: var(--sunrise-600);
  font-weight: 500;
}
.rank-input-wrap {
  display: flex;
  align-items: baseline;
  gap: 6px;
  border-bottom: 2px solid var(--slate-200);
  padding-bottom: 8px;
}
.rank-input {
  flex: 1;
  font-size: 32px;
  font-weight: 700;
  color: var(--slate-900);
  border: none;
  outline: none;
  background: transparent;
  font-family: -apple-system, 'SF Mono', monospace;
}
.rank-input::placeholder {
  color: var(--slate-300);
  font-weight: 500;
}
.rank-unit {
  font-size: 16px;
  color: var(--slate-500);
  font-weight: 600;
}
.rank-hint {
  font-size: 12px;
  color: var(--slate-500);
  margin-top: 10px;
  line-height: 1.5;
}
.warn-box {
  margin-top: 20px;
  padding: 12px 16px;
  background: #fef2f2;
  border-left: 3px solid #ef4444;
  border-radius: var(--radius-sm);
  color: #b91c1c;
  font-size: 13px;
}
</style>
