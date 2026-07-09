<script setup lang="ts">
import PhoneFrame from '@/components/PhoneFrame.vue'
</script>

<template>
  <div class="app-shell">
    <PhoneFrame>
      <router-view v-slot="{ Component }">
        <transition name="slide" mode="out-in">
          <component :is="Component" />
        </transition>
      </router-view>
    </PhoneFrame>
  </div>
</template>

<style scoped>
.app-shell {
  min-height: 100vh;
  min-height: 100dvh;
  display: flex;
  justify-content: center;
  align-items: center;
  padding: 20px;
  background: radial-gradient(circle at 30% 30%, #1e293b 0%, #0f172a 60%);
}

@media (max-width: 500px) {
  .app-shell {
    padding: 0;
    background: var(--warm-50);
  }
}

/* 页面切换：右进左出，带缓动 */
.slide-enter-active,
.slide-leave-active {
  transition: transform 0.42s cubic-bezier(0.22, 1, 0.36, 1),
              opacity 0.32s ease;
  will-change: transform, opacity;
}
.slide-enter-from {
  opacity: 0;
  transform: translate3d(24px, 0, 0);
}
.slide-leave-to {
  opacity: 0;
  transform: translate3d(-24px, 0, 0);
}
</style>
