<template>
  <div class="courses-page">
    <h1 class="sr-only">全部课程</h1>

    <div class="filters">
      <div class="wrap filters__inner">
        <div class="filters__bar" role="group" aria-label="按方向筛选">
          <button
            v-for="t in tracks"
            :key="t.id"
            class="chip"
            type="button"
            :aria-pressed="track === t.id"
            @click="track = t.id"
          >
            {{ t.label }}
            <span class="chip__count">{{ trackCount(t) }}</span>
          </button>
        </div>

        <label class="search">
          <svg viewBox="0 0 16 16" aria-hidden="true">
            <circle cx="7" cy="7" r="4.6" fill="none" stroke="currentColor" stroke-width="1.4" />
            <path d="m10.6 10.6 3 3" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" />
          </svg>
          <input v-model="query" type="search" placeholder="搜课程、方向或岗位" aria-label="搜索课程" />
          <button v-if="query" class="search__clear" type="button" aria-label="清空搜索" @click="query = ''">×</button>
        </label>
      </div>
    </div>

    <section class="list">
      <div class="wrap">
        <p class="list__meta">
          共 <span class="mono">{{ filtered.length }}</span> 门课程
          <span v-if="track !== 'all' || query"> · 已筛选</span>
        </p>

        <div v-if="filtered.length" class="list__grid">
          <CourseCard v-for="course in filtered" :key="course.id" :course="course" />
        </div>

        <div v-else class="empty">
          <p class="empty__title">没找到这门课</p>
          <p class="empty__text">换个关键词，或者把方向切回「全部课程」。</p>
          <button class="btn btn--line btn--sm" type="button" @click="reset">重置筛选</button>
        </div>
      </div>
    </section>
  </div>
</template>

<script setup>
import { computed, ref } from 'vue'
import CourseCard from '@/components/CourseCard.vue'
import { courses, trackCount, tracks } from '@/data/courses'

const track = ref('all')
const query = ref('')

const filtered = computed(() => {
  const current = tracks.find((t) => t.id === track.value)
  const base = current?.ids ? courses.filter((c) => current.ids.includes(c.id)) : courses
  const q = query.value.trim().toLowerCase()
  if (!q) return base
  return base.filter((c) =>
    [c.name, c.topic, c.domain, c.code, c.module].some((field) => (field || '').toLowerCase().includes(q))
  )
})

function reset() {
  track.value = 'all'
  query.value = ''
}
</script>

<style scoped>
.courses-page {
  background: var(--bg);
  /* 没有头部了，筛选条直接从导航下面开始，给一点呼吸的间隙 */
  padding-top: clamp(18px, 2.6vw, 30px);
}

/* ---------- 筛选 ---------- */

.filters {
  position: sticky;
  top: 58px;
  z-index: 20;
  padding-block: 14px;
  /* 吸顶条用实色，滚过去的卡片不会在它底下透影 */
  background: var(--bg);
  border-bottom: 1px solid var(--line);
}

.filters__inner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
}

.filters__bar {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.chip {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  min-height: 36px;
  padding: 0 16px;
  border-radius: var(--pill);
  border: 1px solid var(--hairline);
  background: #fff;
  color: var(--soft);
  font-size: 13px;
  font-weight: 500;
  transition: background-color 0.2s ease, color 0.2s ease, border-color 0.2s ease;
}

.chip:hover {
  color: var(--ink);
  border-color: #b7c2b9;
}

.chip[aria-pressed='true'] {
  background: var(--ink);
  border-color: var(--ink);
  color: #fff;
}

.chip__count {
  font-family: var(--mono);
  font-size: 11.5px;
  opacity: 0.7;
}

.search {
  position: relative;
  display: flex;
  align-items: center;
  gap: 8px;
  height: 36px;
  padding: 0 32px 0 12px;
  border-radius: var(--pill);
  border: 1px solid var(--hairline);
  background: #fff;
  color: var(--faint);
  min-width: 240px;
  transition: border-color 0.2s ease, box-shadow 0.2s ease;
}

.search:focus-within {
  border-color: #b7c2b9;
  box-shadow: 0 0 0 3px rgba(53, 76, 58, 0.08);
}

.search svg {
  width: 15px;
  height: 15px;
  flex: none;
}

.search input {
  width: 100%;
  border: 0;
  outline: none;
  background: transparent;
  font-size: 13px;
  color: var(--ink);
}

.search input::placeholder {
  color: var(--faint);
}

.search input::-webkit-search-cancel-button {
  display: none;
}

.search__clear {
  position: absolute;
  right: 8px;
  width: 22px;
  height: 22px;
  border-radius: 50%;
  color: var(--soft);
  display: grid;
  place-items: center;
  font-size: 15px;
  line-height: 1;
}

.search__clear:hover {
  background: var(--chip-hover);
}

/* ---------- 列表 ---------- */

.list {
  padding-block: clamp(32px, 4vw, 52px) clamp(56px, 6vw, 88px);
}

.list__meta {
  font-size: 12.5px;
  color: var(--faint);
  margin-bottom: 22px;
}

.list__grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: clamp(28px, 3vw, 40px) clamp(20px, 2.2vw, 28px);
}

.empty {
  padding: clamp(40px, 7vw, 80px) 0;
  border-top: 1px solid var(--line);
  text-align: center;
}

.empty__title {
  font-family: var(--serif);
  font-size: 26px;
  color: var(--ink);
}

.empty__text {
  margin: 10px 0 20px;
  font-size: 13.5px;
  color: var(--soft);
}

@media (max-width: 1080px) {
  .list__grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 820px) {
  .filters {
    top: 54px;
  }
  .filters__inner {
    gap: 10px;
  }
  .filters__bar {
    flex-wrap: nowrap;
    overflow-x: auto;
    padding-bottom: 2px;
    width: 100%;
    scrollbar-width: none;
  }
  .filters__bar::-webkit-scrollbar {
    display: none;
  }
  .chip {
    flex: none;
  }
  .search {
    width: 100%;
    min-width: 0;
  }
  .list__grid {
    grid-template-columns: 1fr;
    gap: 30px;
  }
}
</style>
