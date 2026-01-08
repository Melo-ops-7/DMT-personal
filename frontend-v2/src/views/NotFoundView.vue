<template>
  <div class="nf">
    <p class="nf__code mono">404</p>
    <h1 class="nf__title">这一页没有课</h1>
    <p class="lead nf__lead">链接可能过期了，或者课程已经改名。回全部课程重新挑一门。</p>
    <div class="nf__actions">
      <RouterLink class="btn btn--primary" to="/courses">去全部课程</RouterLink>
      <RouterLink class="btn btn--line" to="/">回首页</RouterLink>
    </div>
  </div>
</template>

<script setup></script>

<style scoped>
.nf {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  text-align: center;
  min-height: calc(100svh - 58px);
  padding: clamp(40px, 8vw, 100px) var(--pad);
  background: var(--bg);
}

.nf__code {
  font-size: 12px;
  letter-spacing: 0.14em;
  color: var(--accent);
  margin-bottom: 18px;
}

.nf__title {
  font-size: clamp(32px, 4.6vw, 58px);
  color: var(--ink-deep);
}

.nf__lead {
  margin: 14px 0 28px;
  max-width: 26em;
}

.nf__actions {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
  justify-content: center;
}
</style>
