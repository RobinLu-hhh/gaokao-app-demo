<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import PageHeader from '@/components/PageHeader.vue'
import StepProgress from '@/components/StepProgress.vue'
import FooterActions from '@/components/FooterActions.vue'
import { useFormStore } from '@/stores/form'
import { validateRankVsScore } from '@/utils/rank'

const router = useRouter()
const form = useFormStore()

const scoreInput = ref<string>(form.score ? String(form.score) : '')
const manualRankInput = ref<string>('')

function onScoreInput(e: Event) {
  const target = e.target as HTMLInputElement
  const val = target.value.replace(/[^\d]/g, '').slice(0, 3)
  scoreInput.value = val
  form.setScore(val ? Number(val) : null)
}

const rankBox = computed(() => {
  if (!form.rank) return null
  return {
    rank: form.rank,
    conf: form.rankConfidence,
    source: form.rankSource,
  }
})

const confMeta: Record<string, { text: string; color: string; hint: string }> = {
  green: { text: '高置信', color: '#10b981', hint: '基于官方一分一段数据插值' },
  yellow: { text: '中置信', color: '#eab308', hint: '本科线附近，误差 ±8-10%' },
  orange: { text: '低置信', color: '#f97316', hint: '锚点外推，误差可能较大' },
  red: { text: '不可用', color: '#ef4444', hint: '数据缺失，请手动输入位次' },
}

const showManual = ref(false)
function applyManualRank() {
  const n = Number(manualRankInput.value.replace(/[^\d]/g, ''))
  if (!n) return
  const check = validateRankVsScore(n, form.rank || n)
  if (!check.valid && form.rank) {
    if (!confirm(`${check.message}\n\n是否确认使用手动输入的位次？`)) return
  }
  form.setRankManually(n)
  showManual.value = false
}

const canProceed = computed(() => form.scoreValid)

function next() {
  if (!canProceed.value) return
  form.setStep(3)
  router.push('/step/3')
}
function back() { router.push('/step/1') }

watch(
  () => form.province,
  () => {
    // 分数触发时会重估
    if (form.score) form.setScore(form.score)
  },
)
</script>

<template>
  <div class="page">
    <PageHeader :step="2" title="你估分多少？" :subtitle="`${form.province || '你的省份'} · 2026 年高考`" />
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

      <div v-if="rankBox" class="rank-card anim-slide-up anim-delay-1">
        <div class="rank-title">
          你的预估位次
          <span
            v-if="rankBox.conf"
            class="conf-badge"
            :style="{ background: confMeta[rankBox.conf].color + '15', color: confMeta[rankBox.conf].color }"
          >
            {{ confMeta[rankBox.conf].text }}
          </span>
        </div>
        <div class="rank-value">≈ {{ rankBox.rank.toLocaleString() }}</div>
        <div class="rank-hint">{{ rankBox.conf ? confMeta[rankBox.conf].hint : '' }}</div>
        <button class="manual-btn" @click="showManual = !showManual">
          {{ showManual ? '取消手动输入' : '📝 手动输入更准位次' }}
        </button>
        <div v-if="showManual" class="manual-box">
          <input
            v-model="manualRankInput"
            type="tel"
            inputmode="numeric"
            placeholder="输入实际位次"
            class="manual-input"
          />
          <button class="manual-apply" @click="applyManualRank">应用</button>
        </div>
      </div>

      <div v-else-if="form.scoreValid" class="waiting-card anim-slide-up anim-delay-1">
        <div class="waiting-icon">⏳</div>
        <div class="waiting-title">位次估算将在下一步显示</div>
        <div class="waiting-text">
          位次估算需要「省份 + 分数 + 选科」三个条件。<br />
          下一步选完选科后会自动计算。
        </div>
      </div>

      <div v-if="scoreInput && !form.provinceValid" class="warn-box">
        ⚠️ 请先在上一步选择省份，才能估算位次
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
  margin-bottom: 24px;
}
.rank-card {
  background: white;
  border-radius: var(--radius-lg);
  padding: 20px;
  border: 1px solid var(--slate-100);
  box-shadow: var(--shadow-sm);
}
.rank-title {
  font-size: 13px;
  color: var(--slate-500);
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.conf-badge {
  padding: 3px 10px;
  border-radius: var(--radius-full);
  font-size: 12px;
  font-weight: 600;
}
.rank-value {
  font-size: 34px;
  font-weight: 800;
  color: var(--slate-900);
  margin: 8px 0 4px;
  font-family: -apple-system, 'SF Mono', monospace;
}
.rank-hint {
  font-size: 12px;
  color: var(--slate-500);
  margin-bottom: 12px;
}
.manual-btn {
  width: 100%;
  padding: 10px;
  border-radius: var(--radius-md);
  background: var(--sky-50);
  color: var(--sky-700);
  font-size: 13px;
  font-weight: 600;
}
.manual-box {
  margin-top: 10px;
  display: flex;
  gap: 8px;
}
.manual-input {
  flex: 1;
  padding: 10px 12px;
  border-radius: var(--radius-md);
  border: 1.5px solid var(--slate-200);
  font-size: 14px;
  outline: none;
}
.manual-input:focus { border-color: var(--sky-500); }
.manual-apply {
  padding: 10px 18px;
  background: var(--sky-500);
  color: white;
  border-radius: var(--radius-md);
  font-size: 14px;
  font-weight: 600;
}
.waiting-card {
  background: linear-gradient(135deg, var(--sky-50), white);
  border-radius: var(--radius-lg);
  padding: 24px 20px;
  border: 1px dashed var(--sky-300);
  text-align: center;
}
.waiting-icon {
  font-size: 32px;
  margin-bottom: 8px;
}
.waiting-title {
  font-size: 15px;
  font-weight: 700;
  color: var(--sky-800);
  margin-bottom: 6px;
}
.waiting-text {
  font-size: 12px;
  color: var(--slate-500);
  line-height: 1.6;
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
