<template>
  <footer class="foot">
    <div class="wrap foot__inner">
      <div class="foot__top">
        <div class="foot__brand">
          <p class="foot__wm">大码头学院</p>
          <p class="foot__tag">智能教育平台 · 让每一门课长出智能</p>
        </div>

        <nav class="foot__cols" aria-label="页脚导航">
          <div v-for="col in cols" :key="col.title" class="foot__col">
            <p class="foot__coltitle">{{ col.title }}</p>
            <RouterLink v-for="link in col.links" :key="link.label" class="foot__link" :to="link.to">
              {{ link.label }}
            </RouterLink>
          </div>
        </nav>
      </div>

      <div class="foot__bottom">
        <p class="mono">© 2026 大码头 · 演示站点</p>
        <p class="foot__meta">
          <span>教材与题库由教研团队维护</span>
          <span class="foot__dot" aria-hidden="true">·</span>
          <span>课程封面为本项目原创视觉</span>
        </p>
      </div>
    </div>
  </footer>
</template>

<script setup>
const cols = [
  {
    title: '平台',
    links: [{ label: '全部课程', to: '/courses' }]
  },
  {
    title: '使用',
    links: [
      { label: '开始学习', to: '/courses' },
      { label: '登录', to: '/login' },
      { label: '课程详情示例', to: '/courses/python' }
    ]
  },
  {
    title: '说明',
    links: [
      { label: '设计语言', to: '/courses' },
      { label: '常见问题', to: '/courses' },
      { label: '联系我们', to: '/courses' }
    ]
  }
]
</script>

<style scoped>
.foot {
  border-top: 1px solid var(--line);
  background: var(--bg);
  padding-top: clamp(44px, 5vw, 68px);
}

.foot__inner {
  padding-bottom: 28px;
}

.foot__top {
  display: grid;
  grid-template-columns: minmax(0, 1.1fr) minmax(0, 1.4fr);
  gap: clamp(28px, 5vw, 80px);
  padding-bottom: clamp(36px, 4vw, 56px);
}

.foot__wm {
  font-family: var(--serif);
  font-size: clamp(34px, 3.4vw, 44px);
  line-height: 1;
  letter-spacing: -0.03em;
}

.foot__tag {
  margin-top: 14px;
  max-width: 24em;
  font-size: 13px;
  line-height: 1.7;
  color: var(--soft);
}

.foot__cols {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 24px;
}

.foot__col {
  display: flex;
  flex-direction: column;
  gap: 9px;
}

.foot__coltitle {
  font-size: 12px;
  letter-spacing: 0.06em;
  text-transform: uppercase;
  color: var(--faint);
  margin-bottom: 4px;
}

.foot__link {
  font-size: 13px;
  color: var(--soft);
  width: fit-content;
  transition: color 0.18s ease;
}

.foot__link:hover {
  color: var(--ink);
  text-decoration: underline;
  text-underline-offset: 4px;
}

.foot__bottom {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
  padding-top: 20px;
  border-top: 1px solid var(--hairline);
  font-size: 11.5px;
  color: var(--faint);
}

.foot__meta {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.foot__dot {
  opacity: 0.6;
}

@media (max-width: 820px) {
  .foot__top {
    grid-template-columns: 1fr;
  }
  .foot__cols {
    gap: 18px;
  }
  .foot__bottom {
    flex-direction: column;
    align-items: flex-start;
    gap: 8px;
  }
}
</style>
