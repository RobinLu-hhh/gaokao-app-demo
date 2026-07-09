<script setup lang="ts">
import { showToast } from 'vant'
import { useFormStore } from '@/stores/form'

defineProps<{
  backLabel?: string
  nextLabel?: string
  nextDisabled?: boolean
  showSave?: boolean
}>()

const emit = defineEmits<{
  back: []
  next: []
}>()

const form = useFormStore()

function handleSave() {
  form.saveDraft()
  showToast({ message: '进度已保存', position: 'bottom' })
}
</script>

<template>
  <div class="page-footer">
    <button class="btn btn-ghost" @click="emit('back')">
      <slot name="back">{{ backLabel || '← 上一步' }}</slot>
    </button>
    <button v-if="showSave" class="btn btn-ghost btn-save" @click="handleSave">💾 保存</button>
    <button class="btn btn-primary" :disabled="nextDisabled" @click="emit('next')">
      <slot name="next">{{ nextLabel || '下一步' }}</slot>
    </button>
  </div>
</template>

<style scoped>
.page-footer {
  padding: 16px 24px 24px;
  flex-shrink: 0;
  display: flex;
  gap: 12px;
  align-items: center;
  background: linear-gradient(180deg, transparent, var(--warm-50) 40%);
}

.btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  padding: 14px 20px;
  border-radius: var(--radius-full);
  font-size: 16px;
  font-weight: 600;
  border: none;
  cursor: pointer;
  transition: all 0.25s var(--ease-out-expo);
  white-space: nowrap;
  user-select: none;
  -webkit-tap-highlight-color: transparent;
}
.btn:active {
  transform: scale(0.96);
}
.btn:disabled {
  opacity: 0.4;
  cursor: not-allowed;
}
.btn:disabled:active {
  transform: none;
}

.btn-primary {
  background: linear-gradient(135deg, var(--sunrise-500), var(--sunrise-600));
  color: white;
  flex: 1;
  box-shadow: 0 4px 16px rgba(249, 115, 22, 0.35);
}

.btn-ghost {
  background: transparent;
  color: var(--slate-500);
  padding: 14px 12px;
  font-size: 15px;
}
.btn-ghost:hover {
  color: var(--slate-700);
}
.btn-save {
  color: var(--sunrise-600);
  padding: 14px 10px;
  font-size: 13px;
}
</style>
