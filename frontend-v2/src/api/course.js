/**
 * 课程播放相关接口（走大码头上游 /eduvod）。
 * 都需要登录 token，没登录或过期时上游回 code 20081「登陆凭证过期，请重新登录」。
 */
import { api } from './http'

const EXPIRED = 20081

/* 某门课的课时列表（含时长、观看进度、讲义）。需已购且登录 */
export async function getCourseVideosApi(courseId, page = 1, size = 100) {
  const res = await api(`/eduvod/video/getFrontVideoList/${courseId}/${page}/${size}`, {
    method: 'POST'
  })
  if (res?.success && res.code === 20000) {
    const d = res.data
    const list = Array.isArray(d) ? d : d?.list || d?.items || d?.rows || d?.videoList || []
    return { videos: list, total: Number(d?.total ?? list.length) }
  }
  throw apiError(res, '课时列表没取到')
}

/* 某门课的前台详情（getFrontCourseInfo：常携带 videoList 中的 courseDocument 与 summary） */
export async function getFrontCourseInfoApi(courseId) {
  const res = await api(`/eduservice/coursefront/getFrontCourseInfo/${courseId}`)
  if (res?.success && res.code === 20000) {
    const d = res.data || {}
    const direct = Array.isArray(d.videoList) ? d.videoList : []
    const chapters = Array.isArray(d.chapterVideoList)
      ? d.chapterVideoList
      : Array.isArray(d.chapterList)
        ? d.chapterList
        : []
    const nested = chapters.flatMap((c) => (Array.isArray(c?.children) ? c.children : []))
    return {
      course: d.courseWebVo || d.course || null,
      videos: direct.length ? direct : nested
    }
  }
  return { course: null, videos: [] }
}

/**
 * 合并拉取某门课的完整课时元数据（同时调用 getFrontVideoList 与 getFrontCourseInfo，
 * 按 videoId / title 融合 duration、courseDocument 与 summary，确保自主练习与章节考试都能读到讲义与摘要）。
 */
export async function getCourseFullVideosApi(courseId) {
  const [vodRes, infoRes] = await Promise.allSettled([
    getCourseVideosApi(courseId, 1, 200),
    getFrontCourseInfoApi(courseId)
  ])

  const vodList = vodRes.status === 'fulfilled' ? vodRes.value?.videos || [] : []
  const infoList = infoRes.status === 'fulfilled' ? infoRes.value?.videos || [] : []

  if (!vodList.length && !infoList.length) {
    if (vodRes.status === 'rejected') throw vodRes.reason
    return { videos: [], total: 0 }
  }

  if (!vodList.length) {
    return { videos: infoList, total: infoList.length }
  }

  const byId = new Map()
  const byTitle = new Map()
  for (const item of infoList) {
    const id = String(item?.id || item?.videoId || '')
    if (id) byId.set(id, item)
    const t = String(item?.title || '').trim()
    if (t) byTitle.set(t, item)
  }

  const merged = vodList.map((v) => {
    const id = String(v?.id || v?.videoId || '')
    const t = String(v?.title || '').trim()
    const extra = (id && byId.get(id)) || (t && byTitle.get(t)) || null
    if (!extra) return v
    return {
      ...extra,
      ...v,
      courseDocument: v.courseDocument || v.contentMd || extra.courseDocument || extra.contentMd || '',
      summary: v.summary || extra.summary || '',
      duration: v.duration ?? v.durationSeconds ?? extra.duration ?? extra.durationSeconds ?? 0
    }
  })

  return { videos: merged, total: merged.length }
}

/* 阿里云点播播放凭证：拿到 playAuth 才能用 Aliplayer 起播 */
export async function getPlayAuthApi(vid) {
  const res = await api(`/eduvod/video/getPlayAuth/${vid}`)
  if (res?.success && res.code === 20000) {
    const d = res.data
    return typeof d === 'string' ? d : d?.playAuth || d?.playauth || ''
  }
  throw apiError(res, '播放凭证没取到')
}

/* 上报观看进度（秒） */
export async function reportProgressApi(vid, seconds) {
  try {
    await api(`/eduvod/study-progress/updateStatisticsProgress/${vid}/${Math.max(0, Math.floor(seconds))}`, {
      method: 'PUT'
    })
  } catch {
    /* 进度上报失败不打扰观看 */
  }
}

function apiError(res, fallback) {
  const err = new Error(res?.message || res?.error || fallback)
  err.code = res?.code
  err.expired = res?.code === EXPIRED
  return err
}
