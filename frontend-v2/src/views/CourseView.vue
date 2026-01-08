<template>
  <div v-if="course" class="course-page">
    <div class="wrap">
      <nav class="crumbs" aria-label="面包屑">
        <RouterLink to="/courses">全部课程</RouterLink>
        <span aria-hidden="true">/</span>
        <span>{{ course.name }}</span>
      </nav>

      <section class="intro">
        <div class="intro__copy">
          <p class="eyebrow mono">{{ course.module || course.code }}</p>
          <h1 class="intro__title">{{ course.name }}</h1>
          <p class="intro__medium">{{ subtitle }}</p>
          <p class="lead intro__desc">{{ course.blurb }}</p>

          <div class="intro__actions">
            <button class="btn btn--primary" type="button" @click="start">
              <span>开始学习</span><span class="arr" aria-hidden="true">→</span>
            </button>
            <button class="btn btn--line" type="button" @click="togglePlan">
              {{ inPlan ? '已加入学习计划' : '加入学习计划' }}
            </button>
          </div>

          <dl class="meta">
            <div v-for="item in meta" :key="item.label" class="meta__item">
              <dt>{{ item.label }}</dt>
              <dd>{{ item.value }}</dd>
            </div>
          </dl>
        </div>

        <div class="intro__shot">
          <CoverSheet :course="course" />
        </div>
      </section>

      <section class="outline">
        <div class="outline__head">
          <div>
            <p class="eyebrow">课程大纲</p>
            <h2 class="outline__title">{{ course.chapters.length }} 个单元 · 共 {{ course.lessons }} 讲</h2>
          </div>
          <p class="outline__note">单元按讲次顺序排，每讲配练习；进度按单元记录。</p>
        </div>

        <ol class="outline__list">
          <li v-for="(ch, i) in course.chapters" :key="ch.no" class="chapter" :style="{ '--i': i }">
            <span class="chapter__no mono">{{ ch.no }}</span>
            <span class="chapter__title">{{ ch.title }}</span>
            <span class="chapter__time mono">{{ ch.minutes }} 分钟</span>
            <span class="chapter__go" aria-hidden="true">→</span>
          </li>
        </ol>
      </section>

      <section class="agents">
        <div class="agents__copy">
          <p class="eyebrow">这门课里工作的智能体</p>
          <h2 class="agents__title">三个角色接力</h2>
          <p class="lead agents__lead">
            开课时由编排智能体把章节、题库与学情串起来；你看到的回答，来自这几个角色的协作。
          </p>
        </div>
        <ul class="agents__list">
          <li v-for="(a, i) in course.agents" :key="a" class="agents__item">
            <span class="mono agents__no">{{ String(i + 1).padStart(2, '0') }}</span>
            <span class="agents__name">{{ a }}</span>
          </li>
        </ul>
      </section>

      <section v-if="related.length" class="related">
        <div class="related__head">
          <h2 class="related__title">接着看</h2>
          <RouterLink class="related__all" to="/courses">全部课程 →</RouterLink>
        </div>
        <div class="related__grid">
          <CourseCard v-for="c in related" :key="c.id" :course="c" />
        </div>
      </section>
    </div>
  </div>

  <div v-else class="missing wrap">
    <p class="eyebrow">404</p>
    <h1 class="missing__title">这门课不存在</h1>
    <p class="lead">可能是链接过期了，回全部课程重新选一门。</p>
    <RouterLink class="btn btn--primary" to="/courses">回到全部课程</RouterLink>
  </div>
</template>

<script setup>
import { computed, ref, watchEffect } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import CoverSheet from '@/components/CoverSheet.vue'
import CourseCard from '@/components/CourseCard.vue'
import { findCourse, relatedCourses } from '@/data/courses'
import { token } from '@/data/session'

const route = useRoute()
const router = useRouter()
const course = computed(() => findCourse(route.params.id))
const related = computed(() => (course.value ? relatedCourses(course.value.id, 3) : []))
const inPlan = ref(false)

/* 副标就是这门课的方向与岗位，和封面上的内容对得上 */
const subtitle = computed(() => course.value?.topic || '')

const meta = computed(() => {
  const c = course.value
  if (!c) return []
  return [
    { label: '讲数', value: `${c.lessons} 讲` },
    { label: '时长', value: Number(c.hours) > 0 ? `${c.hours} 小时` : '待定' },
    { label: '难度', value: c.level },
    { label: '方向', value: c.direction || '综合' }
  ]
})

function togglePlan() {
  inPlan.value = !inPlan.value
}

function start() {
  if (!course.value) return
  const target = `/learn/${course.value.id}`
  router.push(token.value ? target : `/login?redirect=${encodeURIComponent(target)}`)
}

watchEffect(() => {
  if (course.value) document.title = `${course.value.name} · 大码头`
})
</script>

<style scoped>
.course-page {
  background: var(--bg);
  padding-top: clamp(20px, 3vw, 32px);
}

.crumbs {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 12.5px;
  color: var(--faint);
  margin-bottom: clamp(24px, 3.4vw, 40px);
}

.crumbs a {
  color: var(--soft);
}

.crumbs a:hover {
  color: var(--ink);
  text-decoration: underline;
  text-underline-offset: 4px;
}

/* ---------- 介绍 ---------- */

.intro {
  display: grid;
  grid-template-columns: minmax(0, 1.1fr) minmax(0, 1fr);
  align-items: center;
  gap: clamp(28px, 4.6vw, 64px);
  padding-bottom: clamp(40px, 5vw, 72px);
}

.intro__title {
  font-size: clamp(30px, 3.5vw, 46px);
  color: var(--ink-deep);
}

.intro__medium {
  margin-top: 10px;
  font-family: var(--serif);
  font-size: clamp(16px, 1.4vw, 19px);
  color: var(--accent);
}

.intro__desc {
  margin-top: 18px;
  max-width: 30em;
}

.intro__actions {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  margin-top: 26px;
}

.meta {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 14px;
  margin: 34px 0 0;
  padding-top: 20px;
  border-top: 1px solid var(--line);
}

.meta__item dt {
  font-size: 11px;
  letter-spacing: 0.04em;
  color: var(--faint);
  margin-bottom: 5px;
}

.meta__item dd {
  margin: 0;
  font-size: 14px;
  color: var(--ink);
}

.intro__shot {
  position: relative;
  aspect-ratio: 16 / 11;
  border-radius: 14px;
  overflow: hidden;
  box-shadow: 0 26px 60px rgba(20, 30, 24, 0.18), 0 3px 10px rgba(20, 30, 24, 0.08);
}

/* ---------- 大纲 ---------- */

.outline {
  padding-block: clamp(36px, 4vw, 56px);
  border-top: 1px solid var(--line);
  scroll-margin-top: 90px;
}

.outline__head {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 20px;
  margin-bottom: 8px;
}

.outline__title {
  font-size: clamp(24px, 2.6vw, 34px);
}

.outline__note {
  font-size: 12.5px;
  color: var(--faint);
  max-width: 22em;
  text-align: right;
}

.outline__list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  column-gap: clamp(20px, 3vw, 40px);
}

.chapter {
  display: grid;
  grid-template-columns: 34px minmax(0, 1fr) auto 18px;
  align-items: center;
  gap: 10px;
  padding: 18px 4px;
  border-top: 1px solid var(--hairline);
  cursor: pointer;
  transition: background-color 0.2s ease, padding-left 0.28s var(--glide);
}

.chapter:hover {
  background: rgba(232, 237, 223, 0.42);
  padding-left: 12px;
}

.chapter__no {
  font-size: 11.5px;
  color: var(--accent);
}

.chapter__title {
  font-size: 14px;
  color: var(--ink);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.chapter__time {
  font-size: 11.5px;
  color: var(--faint);
}

.chapter__go {
  color: var(--faint);
  font-size: 12px;
  opacity: 0;
  transform: translateX(-4px);
  transition: opacity 0.2s ease, transform 0.2s ease;
}

.chapter:hover .chapter__go {
  opacity: 1;
  transform: translateX(0);
}

/* ---------- 智能体 ---------- */

.agents {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 0.9fr);
  gap: clamp(24px, 4vw, 56px);
  align-items: center;
  padding-block: clamp(36px, 4vw, 56px);
  border-top: 1px solid var(--line);
}

.agents__title {
  font-size: clamp(24px, 2.6vw, 34px);
}

.agents__lead {
  margin-top: 12px;
  max-width: 28em;
}

.agents__list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
}

.agents__item {
  display: flex;
  align-items: baseline;
  gap: 14px;
  padding: 14px 0;
  border-bottom: 1px solid var(--hairline);
}

.agents__item:first-child {
  border-top: 1px solid var(--hairline);
}

.agents__no {
  font-size: 11px;
  color: var(--faint);
}

.agents__name {
  font-family: var(--serif);
  font-size: 20px;
  color: var(--ink);
}

/* ---------- 相关 ---------- */

.related {
  padding-block: clamp(40px, 5vw, 64px) clamp(56px, 6vw, 88px);
  border-top: 1px solid var(--line);
}

.related__head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 24px;
}

.related__title {
  font-size: clamp(24px, 2.4vw, 30px);
}

.related__all {
  font-size: 13px;
  color: var(--accent);
}

.related__all:hover {
  text-decoration: underline;
  text-underline-offset: 4px;
}

.related__grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: clamp(20px, 2.4vw, 28px);
}

/* ---------- 缺失 ---------- */

.missing {
  padding-block: clamp(60px, 9vw, 120px);
  text-align: center;
}

.missing__title {
  font-size: clamp(30px, 4vw, 46px);
}

.missing .lead {
  margin: 12px 0 24px;
}

@media (max-width: 980px) {
  .intro {
    grid-template-columns: 1fr;
  }
  .intro__shot {
    order: -1;
  }
  .outline__list {
    grid-template-columns: 1fr;
  }
  .agents {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 820px) {
  .outline__head {
    flex-direction: column;
    align-items: flex-start;
    gap: 8px;
  }
  .outline__note {
    text-align: left;
  }
  .related__grid {
    grid-template-columns: 1fr;
    gap: 26px;
  }
  .meta {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 16px;
  }
  .chapter {
    grid-template-columns: 30px minmax(0, 1fr) auto;
  }
  .chapter__go {
    display: none;
  }
}
</style>
