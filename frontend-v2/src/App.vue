<template>
  <div class="app">
    <SiteHeader />
    <main class="app__main">
      <RouterView v-slot="{ Component }">
        <Transition name="fade" mode="out-in">
          <component :is="Component" />
        </Transition>
      </RouterView>
    </main>
    <SiteFooter v-if="!route.meta?.hideFooter" />
    <!-- 顾问客服只挂在首页，其它页面不出现 -->
    <SalesChatWidget v-if="route.name === 'home'" />
  </div>
</template>

<script setup>
import { useRoute } from 'vue-router'
import SiteHeader from '@/components/SiteHeader.vue'
import SiteFooter from '@/components/SiteFooter.vue'
import SalesChatWidget from '@/components/SalesChatWidget.vue'

const route = useRoute()
</script>

<style scoped>
.app {
  display: flex;
  flex-direction: column;
  min-height: 100vh;
}

.app__main {
  flex: 1;
  min-width: 0;
}
</style>
