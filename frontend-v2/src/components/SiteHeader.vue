<template>
  <header class="top">
    <RouterLink class="brand" to="/" aria-label="大码头学院首页">
      <span class="brand__mark" aria-hidden="true">
        <img src="/logo.png" alt="" />
      </span>
      <span class="brand__wm">大码头学院</span>
    </RouterLink>

    <nav class="top__nav" aria-label="主导航">
      <RouterLink
        v-for="item in nav"
        :key="item.to"
        :to="item.to"
        class="top__navlink"
        :class="{ 'is-on': isOn(item) }"
      >
        {{ item.label }}
      </RouterLink>
      <button v-if="user" class="btn btn--chip top__auth" type="button" @click="logout">
        <span class="top__long">退出登录</span>
        <span class="top__compact">退出</span>
      </button>
      <RouterLink v-else class="btn btn--chip top__auth" to="/login">
        <span class="top__long">登录 / 注册</span>
        <span class="top__compact">登录</span>
      </RouterLink>
    </nav>
  </header>
</template>

<script setup>
import { useRoute, useRouter } from 'vue-router'
import { user, signOut } from '@/data/session'

const route = useRoute()
const router = useRouter()

const nav = [
  { label: '首页', to: '/' },
  { label: '全部课程', to: '/courses' },
  { label: '个人中心', to: '/account' }
]

/* 「首页」只在根路径算选中，不然它会把所有路由都点亮 */
function isOn(item) {
  if (item.to === '/') return route.path === '/'
  return route.path === item.to || route.path.startsWith(`${item.to}/`)
}

function logout() {
  signOut()
  router.push('/')
}
</script>

<style scoped>
.top {
  position: sticky;
  top: 0;
  z-index: 30;
  display: flex;
  align-items: center;
  gap: 24px;
  min-height: 58px;
  padding: 10px var(--gutter);
  background: var(--bg);
}

.top::after {
  content: '';
  position: absolute;
  left: var(--gutter);
  right: var(--gutter);
  bottom: 0;
  height: 1px;
  background: var(--line);
  pointer-events: none;
}

.brand {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-shrink: 0;
}

.brand__mark {
  display: grid;
  place-items: center;
  width: 44px;
  height: 44px;
  transition: transform 0.5s var(--snap);
}

.brand:hover .brand__mark {
  transform: rotate(-9deg) scale(1.06);
}

.brand__mark img {
  width: 100%;
  height: 100%;
  object-fit: contain;
}

.brand__wm {
  font-family: var(--serif);
  font-size: 20px;
  line-height: 1;
  letter-spacing: 0.01em;
  white-space: nowrap;
}

.top__nav {
  display: flex;
  align-items: center;
  gap: 26px;
  margin-left: auto;
  min-width: 0;
}

.top__navlink {
  position: relative;
  font-size: 15px;
  line-height: 22px;
  color: var(--soft);
  transition: color 0.2s ease;
  white-space: nowrap;
}

.top__navlink:hover,
.top__navlink.is-on {
  color: var(--ink);
}

/* 选中的那一项下面有一小段短线 */
.top__navlink.is-on::after {
  content: '';
  position: absolute;
  left: 0;
  right: 0;
  bottom: -6px;
  height: 1px;
  background: var(--ink);
}

.top__auth {
  height: 36px;
  padding-inline: 18px;
  font-size: 14px;
}

.top__compact {
  display: none;
}

@media (max-width: 820px) {
  .top {
    gap: 12px;
    min-height: 54px;
  }
  .top__nav {
    gap: 16px;
  }
  .top__navlink {
    font-size: 14px;
  }
  /* 小屏上品牌本身就是首页，省掉一项 */
  .top__navlink:first-child {
    display: none;
  }
  .brand__wm {
    font-size: 17px;
  }
  .brand__mark {
    width: 34px;
    height: 34px;
  }
}

@media (max-width: 480px) {
  .top__nav {
    gap: 13px;
  }
  .top__auth {
    height: 32px;
    padding-inline: 13px;
  }
  .top__long {
    display: none;
  }
  .top__compact {
    display: inline;
  }
  .brand__wm {
    font-size: 21px;
  }
}
</style>
