<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import PageHeader from '@/components/PageHeader.vue'
import { useFormStore } from '@/stores/form'
import { findCombination } from '@/config'

const router = useRouter()
const form = useFormStore()
const loading = ref(false)

const combination = computed(() => findCombination(form.primarySubject, form.secondarySubjects))

const summaryItems = computed(() => [
  { key: 'province', label: '省份', value: form.province, step: 1 },
  {
    key: 'score',
    label: '分数 / 位次',
    value: form.score ? `${form.score} 分（≈ ${form.rank?.toLocaleString()} 位）` : '',
    step: 2,
  },
  {
    key: 'subject',
    label: '选科',
    value: combination.value
      ? `${form.primarySubject} + ${form.secondarySubjects.join(' + ')}（覆盖 ${combination.value.coverage.toFixed(1)}%）`
      : form.primarySubject,
    step: 3,
  },
  {
    key: 'school',
    label: '目标院校',
    value: form.schoolTypes.length ? form.schoolTypes.join('、') : '未限定',
    step: 4,
  },
  {
    key: 'region',
    label: '意向地区',
    value: form.regions.length ? form.regions.map((r) => r.label).join('、') : '未限定',
    step: 5,
  },
  {
    key: 'major',
    label: '专业方向',
    value: form.majors.length ? form.majors.join('、') : '未限定',
    step: 6,
  },
  {
    key: 'weights',
    label: '权重',
    value: `名气 ${form.weights.prestige.toFixed(1)} · 地点 ${form.weights.location.toFixed(1)} · 就业 ${form.weights.career.toFixed(1)}`,
    step: 7,
  },
])

function goEdit(step: number) {
  router.push(`/step/${step}`)
}

function submit() {
  loading.value = true
  setTimeout(() => {
    loading.value = false
    router.push('/results')
  }, 900)
}

function back() { router.push('/step/7') }
</script>

<template>
  <div class="page">
    <PageHeader title="确认信息" subtitle="确认无误后生成推荐结果" />

    <div class="page-body">
      <div v-for="item in summaryItems" :key="item.key" class="summary-item" @click="goEdit(item.step)">
        <div class="summary-label">{{ item.label }}</div>
        <div class="summary-value">
          <span :class="{ empty: !item.value }">{{ item.value || '未填写' }}</span>
          <span class="edit-hint">修改 ›</span>
        </div>
      </div>
    </div>

    <div class="page-footer">
      <button class="btn ghost" @click="back">← 返回</button>
      <button class="btn primary" :disabled="loading" @click="submit">
        <span v-if="loading" class="spinner" />
        <span v-else>✨ 生成我的志愿推荐</span>
      </button>
    </div>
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
.summary-item {
  padding: 14px 16px;
  border-radius: var(--radius-md);
  background: white;
  margin-bottom: 10px;
  border: 1px solid var(--slate-100);
  cursor: pointer;
  transition: all 0.2s;
}
.summary-item:active { transform: scale(0.99); }
.summary-item:hover { border-color: var(--sunrise-300); }
.summary-label {
  font-size: 12px;
  color: var(--slate-500);
  margin-bottom: 6px;
  font-weight: 600;
  letter-spacing: 0.3px;
}
.summary-value {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  font-size: 14px;
  color: var(--slate-900);
  font-weight: 500;
}
.summary-value .empty { color: var(--slate-300); }
.edit-hint {
  font-size: 12px;
  color: var(--sunrise-500);
  font-weight: 600;
  flex-shrink: 0;
}
.page-footer {
  padding: 16px 24px 24px;
  display: flex;
  gap: 12px;
  align-items: center;
}
.btn {
  padding: 14px 22px;
  border-radius: var(--radius-full);
  font-size: 15px;
  font-weight: 600;
  transition: all 0.25s var(--ease-out-expo);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
}
.btn:active { transform: scale(0.97); }
.btn.ghost { color: var(--slate-600); background: transparent; }
.btn.primary {
  flex: 1;
  background: linear-gradient(135deg, var(--sunrise-500), var(--sunrise-600));
  color: white;
  box-shadow: 0 6px 20px rgba(249,115,22,0.35);
}
.btn:disabled { opacity: 0.6; cursor: not-allowed; }
.spinner {
  width: 18px;
  height: 18px;
  border: 2.5px solid rgba(255,255,255,0.4);
  border-top-color: white;
  border-radius: 50%;
  animation: spin 0.8s linear infinite;
}
</style>
