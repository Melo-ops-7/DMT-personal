<template>
  <div class="wall-wrap" ref="root">
    <div class="wall" :class="`wall--${variant}`" :data-rows="rowList.length">
      <div class="wall__tilt">
        <div
          v-for="row in rowList"
          :key="row.key"
          class="wall__track"
          :class="{ 'wall__track--reverse': row.reverse }"
          :style="{ '--dur': `${row.dur}s` }"
        >
          <component
            :is="tileTag(c, i, row)"
            v-for="(c, i) in row.items"
            :key="`${row.key}-${c.key}-${i}`"
            class="wall__card"
            v-bind="tileAttrs(c, i, row)"
          >
            <!-- 底图：这张封面自己的「边缘延展」色块，空隙由它接着，不是白也不是脏色 -->
            <img
              class="wall__fill"
              :src="frameOf(c.src)"
              alt=""
              aria-hidden="true"
              decoding="async"
            />
            <img
              class="wall__img"
              :src="c.src"
              alt=""
              decoding="async"
            />
          </component>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'
import { courses } from '@/data/courses'
import { frameOf } from '@/data/coverFrame'

const props = defineProps({
  rows: { type: Number, default: 2 },
  variant: { type: String, default: 'stage' }, // stage | band
  speed: { type: Number, default: 52 }
})

const root = ref(null)
let observer = null

/* 墙面直接用课程数据：每张图就是那门课的封面，点进去就是那门课。
   wall: false 的课在全部课程里照常出现（一门都不少），只是封面跟别的课同一张模板，
   墙上只留一张代表，免得屏幕上同时出现两张几乎一样的图。 */
const deck = computed(() =>
  courses
    .filter((c) => c.wall !== false)
    .map((c) => ({
      key: c.id,
      src: c.cover,
      to: `/courses/${c.id}`,
      label: `${c.name} — ${c.topic}`
    }))
)


/* 关键：把整副牌按行切开，一行只拿自己的那一段，行与行不共用任何一张。
   这样无论三行漂到什么位置，屏幕上都不会同时出现两张一样的图。
   每行依旧放两遍保证无缝，重复的那一份在 12 张之外（约 2800px），落在屏幕外。 */
const rowList = computed(() => {
  const count = Math.max(1, Math.round(props.rows))
  const list = deck.value
  const size = Math.ceil(list.length / count) || 1
  return Array.from({ length: count }, (_, r) => {
    const slice = list.slice(r * size, r * size + size)
    const items = slice.length ? slice : list.slice(0, 1)
    return {
      key: `r${r}`,
      reverse: r % 2 === 1,
      dur: props.speed + r * 8,
      size: items.length,
      items: [...items, ...items]
    }
  })
})

/* 每行放两遍保证无缝。两遍都是真的链接，随便点哪张都能进课程；
   重复的那一遍只是不占焦点顺序、不进无障碍树，免得同一张图被读两次。 */
function tileTag() {
  return RouterLink
}

function tileAttrs(course, index, row) {
  if (index < row.size) {
    return { to: course.to, 'aria-label': course.label }
  }
  return { to: course.to, 'aria-hidden': 'true', tabindex: '-1' }
}

onMounted(() => {
  // 滚出视口就停，省电
  observer = new IntersectionObserver(
    ([entry]) => {
      if (root.value) root.value.dataset.offscreen = String(!entry.isIntersecting)
    },
    { rootMargin: '120px' }
  )
  if (root.value) observer.observe(root.value)
})

onBeforeUnmount(() => observer?.disconnect())
</script>

<style scoped>
.wall-wrap {
  position: relative;
  width: 100%;
  height: 100%;
}

.wall {
  --gap: 14px;
  --card-w: clamp(180px, 18.6vw, 278px);
  position: relative;
  width: 100%;
  height: 100%;
  overflow: hidden;
  isolation: isolate;
  /* 左右两侧淡出 + 上下淡出，交叉取交集 */
  -webkit-mask-image: linear-gradient(90deg, transparent 0%, #000 7% 93%, transparent 100%),
    linear-gradient(#0000 0%, #000 15% 78%, transparent 100%);
  mask-image: linear-gradient(90deg, transparent 0%, #000 7% 93%, transparent 100%),
    linear-gradient(#0000 0%, #000 15% 78%, transparent 100%);
  -webkit-mask-composite: source-in;
  mask-composite: intersect;
}

/* 三行墙：卡片缩一档，三层都落在视窗里，上下各留半截被淡出 */
.wall[data-rows='3'] {
  --gap: 13px;
  --card-w: clamp(152px, 15.6vw, 244px);
  -webkit-mask-image: linear-gradient(90deg, transparent 0%, #000 7% 93%, transparent 100%),
    linear-gradient(#0000 0%, #000 16% 88%, transparent 100%);
  mask-image: linear-gradient(90deg, transparent 0%, #000 7% 93%, transparent 100%),
    linear-gradient(#0000 0%, #000 16% 88%, transparent 100%);
}

.wall__tilt {
  position: absolute;
  inset: -16% -10%;
  display: flex;
  flex-direction: column;
  justify-content: center;
  gap: var(--gap);
  transform: rotate(-8deg);
}

/* 首屏往下压一点，让第三行贴着视口底边流出去 */
.wall--stage .wall__tilt {
  transform: rotate(-8deg) translateY(3%);
}

.wall__track {
  display: flex;
  align-items: center;
  gap: var(--gap);
  width: max-content;
  animation: wall-scroll var(--dur, 52s) linear infinite;
  will-change: transform;
}

.wall__track--reverse {
  animation-direction: reverse;
}

/* 只在滚出屏幕时暂停（省性能）。鼠标放上来不停，卡片照样可点 */
.wall-wrap[data-offscreen='true'] .wall__track {
  animation-play-state: paused;
}

@keyframes wall-scroll {
  from {
    transform: translate3d(0, 0, 0);
  }
  to {
    /* -50% 差半个 gap，补上才是无缝 */
    transform: translate3d(calc(-50% - var(--gap) / 2), 0, 0);
  }
}

.wall__card {
  position: relative;
  flex: none;
  display: block;
  width: var(--card-w);
  aspect-ratio: 16 / 9;
  border-radius: 10px;
  overflow: hidden;
  background: #e7e5dc;
  box-shadow: 0 18px 40px rgba(17, 27, 22, 0.22), 0 3px 10px rgba(17, 27, 22, 0.1);
  transition: transform 0.4s var(--glide), box-shadow 0.36s ease;
  will-change: transform;
  cursor: pointer;
  isolation: isolate;
}

/* 底图：封面自己的边缘延展色（离线生成，ratio 与卡片一致，不需要放大裁切）。
   主图 contain 后留下的空隙就由它接住，颜色来自图片最外一圈像素。 */
.wall__fill {
  position: absolute;
  inset: 0;
  z-index: 0;
  width: 100%;
  height: 100%;
  object-fit: cover;
  object-position: center;
  pointer-events: none;
}

/* 主图保持原比例，不拉伸；多出来的空隙由下面那层延展色接着 */
.wall__img {
  position: absolute;
  inset: 0;
  z-index: 1;
  width: 100%;
  height: 100%;
  object-fit: contain;
  object-position: center;
  background: transparent;
  /* 边缘 3% 羽化，主图和底下的延展色之间不留一道硬边 */
  -webkit-mask-image: linear-gradient(90deg, #0000 0%, #000 3%, #000 97%, #0000 100%),
    linear-gradient(#0000 0%, #000 3%, #000 97%, #0000 100%);
  -webkit-mask-composite: source-in;
  mask-image: linear-gradient(90deg, #0000 0%, #000 3%, #000 97%, #0000 100%),
    linear-gradient(#0000 0%, #000 3%, #000 97%, #0000 100%);
  mask-composite: intersect;
  transition: transform 0.9s var(--glide);
  will-change: transform;
}

a.wall__card:hover,
a.wall__card:focus-visible {
  transform: translateY(-6px) scale(1.028);
  box-shadow: 0 26px 52px rgba(17, 27, 22, 0.3), 0 6px 14px rgba(17, 27, 22, 0.14);
  z-index: 2;
}

a.wall__card:hover .wall__img,
a.wall__card:focus-visible .wall__img {
  transform: scale(1.035);
}

/* 课程页顶部的窄带 */
.wall--band {
  -webkit-mask-image: linear-gradient(90deg, transparent 0%, #000 5% 95%, transparent 100%),
    linear-gradient(#0000 0%, #000 20% 60%, transparent 100%);
  mask-image: linear-gradient(90deg, transparent 0%, #000 5% 95%, transparent 100%),
    linear-gradient(#0000 0%, #000 20% 60%, transparent 100%);
}

.wall--band .wall__tilt {
  inset: -32% -8%;
}

.wall--band .wall__card {
  --card-w: clamp(170px, 17vw, 240px);
  width: var(--card-w);
}

.wall--band[data-rows='3'] .wall__card {
  --card-w: clamp(118px, 11.6vw, 168px);
}

@media (max-width: 760px) {
  .wall {
    --card-w: clamp(150px, 46vw, 210px);
    --gap: 10px;
  }
  .wall[data-rows='3'] {
    --card-w: clamp(98px, 28vw, 140px);
    --gap: 10px;
    -webkit-mask-image: linear-gradient(90deg, transparent 0%, #000 6% 94%, transparent 100%),
      linear-gradient(#0000 0%, #000 12% 86%, transparent 100%);
    mask-image: linear-gradient(90deg, transparent 0%, #000 6% 94%, transparent 100%),
      linear-gradient(#0000 0%, #000 12% 86%, transparent 100%);
  }
  .wall--band[data-rows='3'] .wall__card {
    --card-w: clamp(106px, 30vw, 146px);
  }
  .wall__tilt {
    inset: -14% -18%;
  }
}
</style>
