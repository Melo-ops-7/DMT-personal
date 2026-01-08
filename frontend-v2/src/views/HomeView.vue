<template>
  <div class="home">
    <!-- ============ 首屏 ============ -->
    <section class="stage" ref="stage">
      <div class="stage__plate" aria-hidden="true">
        <img src="/art/hero-plate.jpg" alt="" fetchpriority="high" decoding="async" />
      </div>
      <div class="stage__scrim" aria-hidden="true"></div>

      <div class="stage__inner">
        <div class="stage__copy">
          <h1 class="stage__title">大码头<span class="stage__title-ai">AI</span></h1>
          <p class="stage__lead">
            只教一线真正在用的技术，紧贴企业真实技术栈，涵盖后端微服务、前端框架与大模型工程落地，每一门课都直奔实战。
          </p>
          <div class="stage__actions">
            <RouterLink class="btn btn--primary" to="/courses">
              <span>开始学习</span><span class="arr" aria-hidden="true">→</span>
            </RouterLink>
          </div>
        </div>

        <div class="stage__wall">
          <CoverWall :rows="3" :speed="52" />
        </div>
      </div>
    </section>
  </div>
</template>

<script setup>
import { onBeforeUnmount, onMounted, ref } from 'vue'
import CoverWall from '@/components/CoverWall.vue'

const stage = ref(null)
let frame = 0

function onScroll() {
  if (frame) return
  frame = requestAnimationFrame(() => {
    frame = 0
    if (!stage.value) return
    const y = Math.min(window.scrollY, 900)
    stage.value.style.setProperty('--shift', `${y * 0.09}px`)
  })
}

onMounted(() => {
  if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return
  window.addEventListener('scroll', onScroll, { passive: true })
  onScroll()
})

onBeforeUnmount(() => {
  window.removeEventListener('scroll', onScroll)
  if (frame) cancelAnimationFrame(frame)
})
</script>

<style scoped>
/* ================= 首屏 ================= */

.stage {
  --shift: 0px;
  position: relative;
  display: flex;
  flex-direction: column;
  height: min(900px, calc(100svh - 58px));
  min-height: 660px;
  /* 和页脚同色，滚到底时不会在两者之间出现一条色差线 */
  background: var(--bg);
  overflow: hidden;
}

/* 首屏底边：让封面墙淡进页面底色，直接接上页脚，不留平切边 */
.stage::after {
  content: '';
  position: absolute;
  left: 0;
  right: 0;
  bottom: 0;
  z-index: 3;
  height: 15%;
  min-height: 88px;
  pointer-events: none;
  background: linear-gradient(
    180deg,
    rgba(250, 248, 241, 0) 0%,
    rgba(250, 248, 241, 0.86) 58%,
    #faf8f1 100%
  );
}

/* 官方课程封面自带画面，首屏底图退到几乎不可见，免得两层图打架 */
.stage__plate {
  position: absolute;
  inset: -5% 0;
  z-index: 0;
  opacity: 0.16;
  filter: saturate(0.4) blur(1px);
  transform: scale(1.04) translate3d(0, var(--shift), 0);
  will-change: transform;
}

.stage__plate img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  object-position: center 52%;
}

.stage__scrim {
  position: absolute;
  inset: 0;
  z-index: 1;
  pointer-events: none;
  background: linear-gradient(
    180deg,
    rgba(250, 248, 241, 0.96) 0%,
    rgba(247, 245, 238, 0.88) 22%,
    rgba(247, 245, 238, 0.52) 46%,
    rgba(247, 245, 238, 0.08) 68%,
    rgba(20, 32, 26, 0.06) 100%
  );
}

.stage__inner {
  position: relative;
  z-index: 2;
  display: flex;
  flex-direction: column;
  flex: 1;
  min-height: 0;
  padding-top: clamp(30px, 4.4vh, 52px);
}

.stage__copy {
  max-width: 760px;
  margin-inline: auto;
  padding-inline: var(--pad);
  text-align: center;
  flex: none;
}

/* 毛笔艺术字：马善政毛笔体，仅打包「大码头」三个字（约 2KB） */
@font-face {
  font-family: 'MaShanZheng Brush';
  src: url('/fonts/mashanzheng-subset.woff2?v=3') format('woff2');
  font-display: swap;
}

/* 手写毛笔风拉丁体：Caveat Brush，仅打包「AI」两个字（约 3.6KB），与马善政毛笔笔画粗细统一 */
@font-face {
  font-family: 'Caveat Brush AI';
  src: url('/fonts/caveatbrush-ai-subset.woff2') format('woff2');
  font-display: swap;
}

.stage__title {
  font-family: 'MaShanZheng Brush', var(--serif);
  font-weight: 400;
  font-size: clamp(58px, 7.6vw, 100px);
  line-height: 1.04;
  letter-spacing: 0.04em;
  color: var(--ink-deep);
  text-wrap: balance;
}

.stage__title-ai {
  font-family: 'Caveat Brush AI', var(--serif);
  font-size: 1.12em;
  margin-left: 0.08em;
  letter-spacing: 0.02em;
}

.stage__lead {
  max-width: 620px;
  margin: 18px auto 0;
  color: #35433a;
  font-size: clamp(14px, 1.12vw, 15.5px);
  line-height: 1.72;
}

/* 桌面端在逗号处断行；窄屏交给自然换行 */
.br-desk {
  display: inline;
}

.stage__actions {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 12px;
  margin-top: 26px;
}

.stage__wall {
  position: relative;
  flex: 1;
  min-height: 0;
  margin-top: clamp(20px, 3vh, 34px);
}

/* ================= 响应式 ================= */

@media (max-width: 820px) {
  .stage {
    height: auto;
    min-height: 0;
  }
  .stage__inner {
    padding-top: 32px;
  }
  .stage__title {
    /* 三个大字在 320px 屏上也留足呼吸感，跟着 vw 缩 */
    font-size: clamp(46px, 13vw, 58px);
  }
  .stage__lead {
    font-size: 13.5px;
    max-width: 32em;
  }
  .br-desk {
    display: none;
  }
  .stage__wall {
    flex: none;
    height: 340px;
    margin-top: 18px;
  }
  /* 手机上墙只有 340px 高，底部渐变跟着收窄，别把第三行压没了 */
  .stage::after {
    height: 72px;
    min-height: 0;
  }
  /* 手机上墙只有 340px 高，底部渐变跟着收窄，别把第三行压没了 */
  .stage::after {
    height: 72px;
    min-height: 0;
  }
}

@media (max-width: 520px) {
  .stage__wall {
    height: 300px;
  }
}
</style>
