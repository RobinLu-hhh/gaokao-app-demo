<script setup lang="ts">
// PhoneFrame - 桌面视图下的手机外壳，移动端全屏展示
</script>

<template>
  <div class="phone-frame">
    <div class="status-bar">
      <span class="time">9:41</span>
      <span class="icons">
        <svg viewBox="0 0 20 20" width="16" height="16" fill="currentColor">
          <path d="M1 8 L10 15 L19 8 L19 4 L10 11 L1 4 Z" opacity="0.9" />
        </svg>
        <span style="font-weight: 700">100%</span>
      </span>
    </div>
    <div class="screen-container">
      <slot />
    </div>
  </div>
</template>

<style scoped>
.phone-frame {
  width: 390px;
  height: 844px;
  background: var(--warm-50);
  border-radius: 44px;
  overflow: hidden;
  position: relative;
  box-shadow: 0 0 0 3px #1e293b, 0 0 0 6px #334155, var(--shadow-xl);
}

.status-bar {
  height: 54px;
  padding: 14px 28px 0;
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 13px;
  font-weight: 600;
  color: var(--slate-900);
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  z-index: 100;
  pointer-events: none;
}
.status-bar .time {
  letter-spacing: 0.5px;
}
.status-bar .icons {
  display: flex;
  gap: 6px;
  align-items: center;
}

.screen-container {
  height: 100%;
  display: flex;
  flex-direction: column;
  position: relative;
}

@media (max-width: 500px) {
  .phone-frame {
    width: 100vw;
    height: 100vh;
    height: 100dvh;
    border-radius: 0;
    box-shadow: none;
  }
  .status-bar {
    display: none;
  }
}
</style>
