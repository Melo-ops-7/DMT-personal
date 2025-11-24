"""学情分析外部教育平台（mbz-edu.cn）只读适配器。"""

from datetime import datetime

from shared.infrastructure.external.mbz_client import HttpMbzClient, get_mbz_client

_MAX_PROGRESS_COURSES = 15


def _parse_iso_dt(raw: object) -> datetime | None:
    if not raw or not isinstance(raw, str):
        return None
    text = raw.strip().replace(" ", "T")
    try:
        return datetime.fromisoformat(text)
    except ValueError:
        return None


def _is_video_completed(item: dict) -> bool:
    progress = item.get("progress")
    if progress is not None:
        try:
            if float(progress) >= 90.0:
                return True
        except (TypeError, ValueError):
            pass
    is_finish = item.get("isFinish") or item.get("isCompleted") or item.get("finished")
    if isinstance(is_finish, bool):
        return is_finish
    if str(is_finish or "").strip() in {"1", "true", "True"}:
        return True
    return False


class MbzExternalStudyAdapter:
    """实现 `ExternalStudyPort`，从 mbz-edu.cn 读取学习时长/排名、已购课程与视频完成进度。"""

    def __init__(self, client: HttpMbzClient | None = None) -> None:
        self._client = client or get_mbz_client()

    def get_member_study_info(self, token: str | None = None) -> dict | None:
        info = self._client.get_member_info(token=token)
        return info.to_dict() if info else None

    def get_purchased_course_count(self, token: str | None = None) -> int | None:
        courses = self._client.get_purchased_courses(token=token, page=1, limit=100)
        return len(courses) if courses else None

    def get_purchased_study_summary(self, token: str | None = None) -> dict | None:
        """聚合外部已购课程数、总视频数、已完成视频数与最近看课时间。"""
        courses = self._client.get_purchased_courses(token=token, page=1, limit=100)
        if not courses:
            return None

        total_videos = 0
        completed_videos = 0
        last_completed_at: datetime | None = None

        for idx, course in enumerate(courses):
            items = (
                self._client.get_course_videos_with_progress(
                    course.id, token=token, page=1, limit=100
                )
                if idx < _MAX_PROGRESS_COURSES
                else []
            )
            if items:
                total_videos += len(items)
                for it in items:
                    if _is_video_completed(it):
                        completed_videos += 1
                        ts = _parse_iso_dt(
                            it.get("completedAt")
                            or it.get("gmtModified")
                            or it.get("updateTime")
                        )
                        if ts and (last_completed_at is None or ts > last_completed_at):
                            last_completed_at = ts
            else:
                total_videos += max(0, int(course.lesson_num or 0))

        return {
            "enrolledCourses": len(courses),
            "totalVideos": total_videos,
            "completedVideos": completed_videos,
            "lastCompletedAt": last_completed_at,
        }
