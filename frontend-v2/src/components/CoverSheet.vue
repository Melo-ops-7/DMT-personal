<template>
  <div class="sheet">
    <!-- 底层：这张封面自己的「边缘延展」色块，把 contain 留出的空隙接着 -->
    <img
      class="sheet__fill"
      :src="frameOf(course.cover)"
      alt=""
      aria-hidden="true"
      loading="lazy"
      decoding="async"
    />
    <img
      class="sheet__bg"
      :src="course.cover"
      :alt="`${course.name} 封面`"
      loading="lazy"
      decoding="async"
    />
  </div>
</template>

<script setup>
/* 封面就是后端课程自带的那张图，图里已经写着课程名，
   所以不再叠任何文字、也不再套别的画风 —— 点哪张就是哪门课。 */
import { frameOf } from '@/data/coverFrame'

defineProps({
  course: { type: Object, required: true }
})
</script>

<style scoped>
.sheet {
  container-type: inline-size;
  position: relative;
  width: 100%;
  height: 100%;
  overflow: hidden;
  background: #e7e5dc;
  isolation: isolate;
}

/* 封面宽高比从 1.33 到 2.88 都有，主图保持原比例不拉伸，
   四周的空隙交给这张边缘延展底图接住，颜色就是封面自己的边缘色 */
.sheet__fill {
  position: absolute;
  inset: 0;
  z-index: 0;
  width: 100%;
  height: 100%;
  object-fit: cover;
  object-position: center;
  pointer-events: none;
}

.sheet__bg {
  position: absolute;
  inset: 0;
  z-index: 1;
  width: 100%;
  height: 100%;
  object-fit: contain;
  object-position: center;
  transition: transform 0.9s var(--glide);
  will-change: transform;
}

.sheet:hover .sheet__bg {
  transform: scale(1.035);
}

@media (prefers-reduced-motion: reduce) {
  .sheet:hover .sheet__bg {
    transform: none;
  }
}
</style>
