<template>
  <RouterLink class="card" :to="`/courses/${course.id}`" :aria-label="`${course.name} — ${course.topic}`">
    <div class="card__shot">
      <CoverSheet :course="course" />
    </div>

    <div class="card__body">
      <div class="card__head">
        <span class="card__id">
          <span class="card__code">{{ course.module || course.code }}</span>
          <span class="card__name">{{ course.name }}</span>
        </span>
      </div>
      <p class="card__topic">{{ course.topic }}</p>
      <p class="card__domain">{{ course.lessons }} 讲<span v-if="Number(course.hours) > 0"> · {{ course.hours }} 小时</span> · {{ course.level }}</p>
    </div>
  </RouterLink>
</template>

<script setup>
import CoverSheet from './CoverSheet.vue'

defineProps({
  course: { type: Object, required: true }
})
</script>

<style scoped>
.card {
  display: flex;
  flex-direction: column;
  gap: 14px;
  min-width: 0;
}

.card__shot {
  position: relative;
  aspect-ratio: 16 / 9;
  width: 100%;
  border-radius: var(--radius);
  overflow: hidden;
  background: #e7e5dc;
  box-shadow: 0 10px 30px rgba(20, 30, 24, 0.08), 0 1px 3px rgba(20, 30, 24, 0.06);
  transition: transform 0.4s var(--glide), box-shadow 0.36s ease;
}

.card:hover .card__shot {
  transform: translateY(-4px);
  box-shadow: 0 20px 44px rgba(20, 30, 24, 0.14), 0 2px 6px rgba(20, 30, 24, 0.08);
}

.card__body {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding-inline: 2px;
}

.card__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

.card__id {
  display: inline-flex;
  align-items: baseline;
  gap: 8px;
  min-width: 0;
}

.card__code {
  font-family: var(--mono);
  font-size: 11.5px;
  font-weight: 600;
  color: var(--accent);
  flex: none;
}

.card__name {
  font-family: var(--serif);
  font-size: 20px;
  line-height: 1.24;
  letter-spacing: -0.02em;
  color: var(--ink);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.card__topic {
  font-size: 13.5px;
  line-height: 1.45;
  color: var(--ink);
  margin-top: 2px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.card__domain {
  font-size: 12.5px;
  line-height: 1.45;
  color: var(--muted);
}

@media (max-width: 520px) {
  .card__name {
    font-size: 19px;
  }
}
</style>
