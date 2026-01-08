<template>
  <div class="login">
    <aside class="login__art">
      <video
        ref="clip"
        class="login__video"
        src="/art/login-coding-v4.mp4"
        poster="/art/login-coding.jpg"
        autoplay
        muted
        loop
        playsinline
        preload="auto"
        disablepictureinpicture
        aria-hidden="true"
      ></video>
      <div class="login__tint" aria-hidden="true"></div>
      <div class="login__artcopy">
        <p class="login__quote">不直接甩代码<br />带你把思路跑通</p>
        <p class="login__note">
          比起复制能跑的答案，我们更在意你真正写明白。<br />紧跟课程讲义逐行引导，让每次卡壳都变成顿悟。
        </p>
      </div>
    </aside>

    <section class="login__panel">
      <div class="login__form-wrap">
        <h1 class="login__title">欢迎登录</h1>

        <form class="form" @submit.prevent="submit">
          <label class="field">
            <span class="field__label">手机号</span>
            <input
              v-model="account"
              class="field__input"
              type="text"
              inputmode="tel"
              autocomplete="username"
            />
          </label>

          <label class="field">
            <span class="field__label">密码</span>
            <input
              v-model="password"
              class="field__input"
              type="password"
              autocomplete="current-password"
            />
          </label>

          <div class="form__row">
            <label class="check">
              <input v-model="remember" type="checkbox" />
              <span>记住我</span>
            </label>
            <button class="link" type="button">忘记密码</button>
          </div>

          <button class="btn btn--primary form__submit" type="submit" :disabled="loading">
            {{ loading ? '正在登录…' : '登录' }}
            <span v-if="!loading" class="arr" aria-hidden="true">→</span>
          </button>

          <p v-if="error" class="form__error">{{ error }}</p>
        </form>

        <p class="login__foot">
          还没有账号？<button class="link" type="button">申请开通</button>
        </p>
      </div>
    </section>
  </div>
</template>

<script setup>
import { ref, onMounted, onBeforeUnmount } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { signIn } from '@/data/session'
import { loginApi, getMemberInfoApi } from '@/api/member'

const router = useRouter()
const route = useRoute()
const clip = ref(null)
const account = ref('')
const password = ref('')
const remember = ref(true)
const loading = ref(false)
const error = ref('')

// 登录成功后回到来处（个人中心 / 上课页都带了 redirect），没带就去个人中心
function redirectAfterLogin() {
  const target = String(route.query.redirect || '')
  return target.startsWith('/') && !target.startsWith('//') ? target : '/account'
}

// 系统设置了「减少动态效果」就停在首帧，不当成会动的背景墙
let motionQuery = null
const onMotionChange = () => {
  const v = clip.value
  if (!v) return
  if (motionQuery.matches) {
    v.pause()
    v.removeAttribute('autoplay')
  } else {
    v.play().catch(() => {})
  }
}

onMounted(() => {
  motionQuery = window.matchMedia('(prefers-reduced-motion: reduce)')
  if (motionQuery.matches) onMotionChange()
  motionQuery.addEventListener?.('change', onMotionChange)
})

onBeforeUnmount(() => {
  motionQuery?.removeEventListener?.('change', onMotionChange)
})

async function submit() {
  error.value = ''
  const mobile = account.value.trim()
  if (!mobile) {
    error.value = '请输入手机号。'
    return
  }
  if (!password.value) {
    error.value = '请输入密码。'
    return
  }

  loading.value = true
  try {
    // 1. 换 token；2. 顺手拉一次会员资料（失败也不影响登录）
    const nextToken = await loginApi({ mobile, password: password.value })
    signIn(null, nextToken)
    try {
      const info = await getMemberInfoApi()
      if (info) signIn(info, nextToken)
    } catch {
      /* 资料稍后在个人中心还会重拉 */
    }
    router.push(redirectAfterLogin())
  } catch (e) {
    error.value = e?.message || '登录失败，请稍后重试'
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.login {
  display: grid;
  grid-template-columns: minmax(0, 1.05fr) minmax(0, 0.95fr);
  min-height: calc(100svh - 58px);
  background: var(--bg);
}

/* ---------- 左：画面 ---------- */

.login__art {
  position: relative;
  overflow: hidden;
  isolation: isolate;
  min-height: 420px;
}

.login__video {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  object-fit: cover;
  object-position: center 48%;
  background: #0b1524;
  display: block;
}

.login__tint {
  position: absolute;
  inset: 0;
  background: linear-gradient(
    195deg,
    rgba(9, 22, 40, 0.3) 0%,
    rgba(8, 19, 34, 0.5) 44%,
    rgba(6, 14, 26, 0.88) 100%
  );
}

.login__artcopy {
  position: relative;
  z-index: 1;
  display: flex;
  flex-direction: column;
  justify-content: flex-end;
  height: 100%;
  padding: clamp(28px, 4vw, 56px);
  color: #f2f5f8;
}

.login__quote {
  font-family: var(--serif);
  font-size: clamp(28px, 3.2vw, 44px);
  line-height: 1.24;
  letter-spacing: -0.022em;
  color: #fff;
}

.login__note {
  margin-top: 14px;
  max-width: 26em;
  font-size: 13px;
  line-height: 1.7;
  color: rgba(242, 245, 248, 0.74);
}

/* ---------- 右：表单 ---------- */

.login__panel {
  display: grid;
  place-items: center;
  padding: clamp(32px, 5vw, 64px) clamp(20px, 4vw, 56px);
}

.login__form-wrap {
  width: 100%;
  max-width: 380px;
}

.login__title {
  font-size: clamp(28px, 2.8vw, 36px);
  color: var(--ink-deep);
}

.form {
  margin-top: 26px;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.field {
  display: flex;
  flex-direction: column;
  gap: 7px;
}

.field__label {
  font-size: 12px;
  color: var(--soft);
}

.field__input {
  height: 42px;
  padding: 0 13px;
  border-radius: var(--radius-sm);
  border: 1px solid var(--hairline);
  background: #fff;
  font-size: 13.5px;
  transition: border-color 0.2s ease, box-shadow 0.2s ease;
}

.field__input::placeholder {
  color: var(--faint);
}

.field__input:focus {
  outline: none;
  border-color: #9fb09c;
  box-shadow: 0 0 0 3px rgba(53, 76, 58, 0.1);
}

.form__row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-top: -2px;
}

.check {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  font-size: 12.5px;
  color: var(--soft);
  cursor: pointer;
}

.check input {
  width: 14px;
  height: 14px;
  accent-color: var(--accent);
}

.link {
  font-size: 12.5px;
  color: var(--accent);
  padding: 0;
}

.link:hover {
  text-decoration: underline;
  text-underline-offset: 3px;
}

.form__submit {
  height: 42px;
  margin-top: 6px;
  width: 100%;
}

.form__submit:disabled {
  opacity: 0.6;
  cursor: default;
  transform: none;
}

.form__error {
  font-size: 12.5px;
  color: #a4422f;
}

.login__foot {
  margin-top: 22px;
  font-size: 12.5px;
  color: var(--faint);
  text-align: center;
}

@media (max-width: 900px) {
  .login {
    grid-template-columns: 1fr;
    min-height: 0;
  }
  .login__art {
    min-height: 340px;
  }
  /* 小屏上画面更扁，压暗得多一点，保证文字能读 */
  .login__tint {
    background: linear-gradient(
      180deg,
      rgba(8, 18, 32, 0.18) 0%,
      rgba(8, 18, 32, 0.58) 44%,
      rgba(6, 14, 26, 0.92) 100%
    );
  }
  .login__quote {
    font-size: clamp(26px, 6vw, 34px);
  }
  .login__panel {
    padding-top: 36px;
    padding-bottom: 56px;
  }
}
</style>
