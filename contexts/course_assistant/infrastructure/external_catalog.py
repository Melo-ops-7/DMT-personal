"""外部教育平台（mbz-edu.cn）课程/已购课程/会员信息防腐层适配器。"""

from shared.infrastructure.external.mbz_client import HttpMbzClient, get_mbz_client


class MbzExternalCourseAdapter:
    """将共享 `HttpMbzClient` 适配为 `course_assistant` 的 `ExternalCoursePort`。"""

    def __init__(self, client: HttpMbzClient | None = None) -> None:
        self._client = client or get_mbz_client()

    def list_front_courses(
        self,
        subject_id: str = "",
        subject_parent_id: str = "",
        page: int = 1,
        limit: int = 12,
    ) -> dict:
        res = self._client.get_front_courses(
            subject_id=subject_id,
            subject_parent_id=subject_parent_id,
            page=page,
            limit=limit,
        )
        return {
            "total": res["total"],
            "current": res["current"],
            "pages": res["pages"],
            "items": [c.to_dict() for c in res["items"]],
        }

    def list_purchased_courses(
        self, token: str | None = None, page: int = 1, limit: int = 8
    ) -> list[dict]:
        courses = self._client.get_purchased_courses(token=token, page=page, limit=limit)
        return [c.to_dict() for c in courses]

    def get_member_info(self, token: str | None = None) -> dict | None:
        info = self._client.get_member_info(token=token)
        return info.to_dict() if info else None
