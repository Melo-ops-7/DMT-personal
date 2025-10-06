"""大码头外部平台（mbz-edu.cn）统一 HTTP 客户端（免登录认证直连）。

封装外部教育平台提供的接口：
- GET  /eduservice/subject/getAllSubject                          获取课程分类树
- POST /eduservice/coursefront/getFrontCourseList/{p}/{s}/undefined 查全量 / 一级 / 二级课程
- POST /eduservice/coursefront/getUsersCourseList/{p}/{s}         查用户已购课程（带 token）
- GET  /educenter/member/getMemberInfo                            查用户信息与学习统计（带 token）
- GET  /educenter/member/loginCredentials                         校验外部 token 有效性
- POST /educenter/member/login                                    仅作可选服务号兜底（若 .env 配了账号）
"""

import re
import threading
import time
from dataclasses import dataclass
from typing import Any, Protocol

import httpx

from shared.infrastructure.config import Settings, get_settings
from shared.infrastructure.observability.logging import get_logger

logger = get_logger("external.mbz")

_HTML_TAG_RE = re.compile(r"<[^>]+>")


def _strip_html(html_text: str) -> str:
    return _HTML_TAG_RE.sub("", html_text or "").strip()


@dataclass(frozen=True)
class MbzSubject:
    """外部课程分类节点。"""

    id: str
    title: str
    parent_id: str | None = None
    children: tuple["MbzSubject", ...] = ()


@dataclass(frozen=True)
class MbzCourse:
    """外部课程数据。"""

    id: str
    title: str
    description: str = ""
    price: float = 0.0
    lesson_num: int = 0
    duration: float = 0.0
    cover: str = ""
    subject_id: str = ""
    subject_parent_id: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "courseId": self.id,
            "title": self.title,
            "description": self.description,
            "price": self.price,
            "lessonNum": self.lesson_num,
            "duration": self.duration,
            "cover": self.cover,
            "subjectId": self.subject_id,
            "subjectParentId": self.subject_parent_id,
        }


@dataclass(frozen=True)
class MbzUserInfo:
    """外部用户信息与学习统计（对应 getMemberInfo 的 data.userInfo）。"""

    id: str
    nickname: str = ""
    mobile: str = ""
    is_vip: int = 0
    avatar: str = ""
    class_id: int | None = None
    study_progress: Any = None
    study_status: Any = None
    day_study_time: int = 0
    week_study_time: int = 0
    month_study_time: int = 0
    quarter_study_time: int = 0
    pre_day_rank: int = 0
    pre_week_rank: int = 0
    pre_month_rank: int = 0
    pre_quarter_rank: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "nickname": self.nickname,
            "isVip": self.is_vip,
            "avatar": self.avatar,
            "classId": self.class_id,
            "studyProgress": self.study_progress,
            "studyStatus": self.study_status,
            "dayStudyTime": self.day_study_time,
            "weekStudyTime": self.week_study_time,
            "monthStudyTime": self.month_study_time,
            "quarterStudyTime": self.quarter_study_time,
            "preDayRank": self.pre_day_rank,
            "preWeekRank": self.pre_week_rank,
            "preMonthRank": self.pre_month_rank,
            "preQuarterRank": self.pre_quarter_rank,
        }


class MbzEduPort(Protocol):
    """大码头外部平台端口协议。"""

    def get_subject_tree(self) -> list[MbzSubject]: ...

    def get_front_courses(
        self,
        subject_id: str = "",
        subject_parent_id: str = "",
        page: int = 1,
        limit: int = 12,
    ) -> dict[str, Any]: ...

    def get_purchased_courses(
        self, token: str | None = None, page: int = 1, limit: int = 8
    ) -> list[MbzCourse]: ...

    def get_member_info(self, token: str | None = None) -> MbzUserInfo | None: ...

    def check_credentials(self, token: str | None = None) -> bool: ...


def parse_subject_tree_payload(payload: dict) -> list[MbzSubject]:
    raw_list = (payload.get("data") or {}).get("list") or []
    return [_parse_subject_node(item, None) for item in raw_list]


def _parse_subject_node(raw: dict, parent_id: str | None) -> MbzSubject:
    node_id = str(raw.get("id") or "")
    children = tuple(_parse_subject_node(c, node_id) for c in (raw.get("children") or []))
    return MbzSubject(
        id=node_id,
        title=raw.get("title") or "",
        parent_id=parent_id,
        children=children,
    )


def parse_course_items(payload: dict) -> list[MbzCourse]:
    data = payload.get("data") or {}
    items = (
        data.get("items")
        or data.get("list")
        or data.get("records")
        or data.get("courseList")
        or []
    )
    if isinstance(data, list):
        items = data
    return [_parse_course_item(item) for item in items if isinstance(item, dict)]


def _parse_course_item(raw: dict) -> MbzCourse:
    return MbzCourse(
        id=str(raw.get("id") or raw.get("courseId") or ""),
        title=raw.get("title") or raw.get("name") or "",
        description=_strip_html(raw.get("description") or ""),
        price=float(raw.get("price") or 0),
        lesson_num=int(raw.get("lessonNum") or 0),
        duration=float(raw.get("duration") or 0),
        cover=raw.get("cover") or "",
        subject_id=str(raw.get("subjectId") or ""),
        subject_parent_id=str(raw.get("subjectParentId") or ""),
    )


def parse_member_info_payload(payload: dict) -> MbzUserInfo | None:
    data = payload.get("data") or {}
    user = data.get("userInfo") if isinstance(data, dict) else None
    if not isinstance(user, dict) or not user.get("id"):
        return None
    return MbzUserInfo(
        id=str(user.get("id") or ""),
        nickname=user.get("nickname") or "",
        mobile=user.get("mobile") or "",
        is_vip=int(user.get("isVip") or 0),
        avatar=user.get("avatar") or "",
        class_id=user.get("classId"),
        study_progress=user.get("studyProgress"),
        study_status=user.get("studyStatus"),
        day_study_time=int(user.get("dayStudyTime") or 0),
        week_study_time=int(user.get("weekStudyTime") or 0),
        month_study_time=int(user.get("monthStudyTime") or 0),
        quarter_study_time=int(user.get("quarterStudyTime") or 0),
        pre_day_rank=int(user.get("preDayRank") or 0),
        pre_week_rank=int(user.get("preWeekRank") or 0),
        pre_month_rank=int(user.get("preMonthRank") or 0),
        pre_quarter_rank=int(user.get("preQuarterRank") or 0),
    )


def extract_request_token(
    token_header: str | None = None,
    gj_token_cookie: str | None = None,
    authorization: str | None = None,
) -> str | None:
    """从 HTTP 请求头（token / Authorization）或 cookie（gj_token）提取外部平台 token。"""
    if token_header and token_header.strip():
        return token_header.strip()
    if gj_token_cookie and gj_token_cookie.strip():
        return gj_token_cookie.strip()
    if authorization and authorization.strip():
        raw = authorization.strip()
        if raw.lower().startswith("bearer "):
            return raw[7:].strip() or None
        return raw
    return None


class HttpMbzClient:
    """大码头外部平台 HTTP 客户端（复用 httpx 连接池，TTL 缓存分类树，不强制登录认证）。"""

    def __init__(
        self,
        base_url: str = "https://www.mbz-edu.cn",
        subject_url: str | None = None,
        course_list_url: str | None = None,
        default_token: str = "",
        login_mobile: str = "",
        login_password: str = "",
        timeout: int = 15,
        tree_ttl_seconds: int = 600,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._subject_url = subject_url or f"{self._base_url}/eduservice/subject/getAllSubject"
        self._course_list_url = (
            course_list_url
            or f"{self._base_url}/eduservice/coursefront/getFrontCourseList/1/12/undefined"
        )
        self._default_token = default_token.strip()
        self._login_mobile = login_mobile.strip()
        self._login_password = login_password.strip()
        self._timeout = timeout
        self._tree_ttl = tree_ttl_seconds
        self._tree_cache: tuple[list[MbzSubject], float] | None = None
        self._cached_login_token: str | None = None
        self._lock = threading.Lock()
        self._client = httpx.Client(timeout=timeout)

    def resolve_token(self, explicit_token: str | None = None) -> str | None:
        """按优先级解析 token：调用方传入 > 配置默认 token > 可选服务账号登录。"""
        if explicit_token and explicit_token.strip():
            return explicit_token.strip()
        if self._default_token:
            return self._default_token
        if self._cached_login_token:
            return self._cached_login_token
        if self._login_mobile and self._login_password:
            return self._login_with_credentials()
        return None

    def _login_with_credentials(self) -> str | None:
        url = f"{self._base_url}/educenter/member/login"
        try:
            resp = self._client.post(
                url,
                json={"mobile": self._login_mobile, "password": self._login_password},
            )
            resp.raise_for_status()
            payload = resp.json()
            token = (payload.get("data") or {}).get("token")
            if token:
                self._cached_login_token = str(token)
                return self._cached_login_token
        except Exception:
            logger.warning("mbz.auto_login_failed", exc_info=True)
        return None

    def get_subject_tree(self) -> list[MbzSubject]:
        """获取课程分类树（带 TTL 缓存；失败时不缓存空结果以便下次恢复）。"""
        now = time.monotonic()
        if self._tree_cache is not None:
            nodes, expire_at = self._tree_cache
            if now < expire_at:
                return nodes
        with self._lock:
            if self._tree_cache is not None:
                nodes, expire_at = self._tree_cache
                if time.monotonic() < expire_at:
                    return nodes
            resp = self._client.get(self._subject_url)
            resp.raise_for_status()
            nodes = parse_subject_tree_payload(resp.json())
            self._tree_cache = (nodes, time.monotonic() + self._tree_ttl)
            return nodes

    def get_front_courses(
        self,
        subject_id: str = "",
        subject_parent_id: str = "",
        page: int = 1,
        limit: int = 12,
    ) -> dict[str, Any]:
        """查询前台课程列表：支持 `{}`（全部）、`{subjectId:"", subjectParentId}`（一级）、`{subjectId, subjectParentId}`（二级）。"""
        if page == 1 and limit == 12 and self._course_list_url:
            url = self._course_list_url
        else:
            url = f"{self._base_url}/eduservice/coursefront/getFrontCourseList/{page}/{limit}/undefined"

        if not subject_id and not subject_parent_id:
            body: dict[str, str] = {}
        else:
            body = {"subjectId": subject_id, "subjectParentId": subject_parent_id}

        resp = self._client.post(url, json=body)
        resp.raise_for_status()
        payload = resp.json()
        data = payload.get("data") or {}
        courses = parse_course_items(payload)
        return {
            "total": int(data.get("total") or len(courses)),
            "current": int(data.get("current") or page),
            "pages": int(data.get("pages") or 1),
            "items": courses,
        }

    def get_purchased_courses(
        self, token: str | None = None, page: int = 1, limit: int = 50
    ) -> list[MbzCourse]:
        """查询已购课程（POST getUsersCourseList/{page}/{limit}，无有效 token 返回空列表）。"""
        resolved = self.resolve_token(token)
        if not resolved:
            return []
        url = f"{self._base_url}/eduservice/coursefront/getUsersCourseList/{page}/{limit}"
        try:
            resp = self._client.post(url, headers={"token": resolved}, json={})
            resp.raise_for_status()
            payload = resp.json()
            if payload.get("success") is False:
                return []
            return parse_course_items(payload)
        except Exception:
            logger.warning("mbz.get_purchased_courses_failed", exc_info=True)
            return []

    def get_course_videos_with_progress(
        self, course_id: str, token: str | None = None, page: int = 1, limit: int = 100
    ) -> list[dict[str, Any]]:
        """查询单门课程下的视频列表及学员观看进度（POST getFrontVideoList/{courseId}/{page}/{limit}）。"""
        if not course_id:
            return []
        resolved = self.resolve_token(token)
        headers = {"token": resolved} if resolved else {}
        url = f"{self._base_url}/eduvod/video/getFrontVideoList/{course_id}/{page}/{limit}"
        try:
            resp = self._client.post(url, headers=headers)
            resp.raise_for_status()
            payload = resp.json()
            if payload.get("success") is False:
                return []
            data = payload.get("data") or {}
            items = data.get("items") or data.get("list") or []
            return [it for it in items if isinstance(it, dict)]
        except Exception:
            logger.warning(
                "mbz.get_course_videos_progress_failed",
                course_id=course_id,
                exc_info=True,
            )
            return []

    def get_member_info(self, token: str | None = None) -> MbzUserInfo | None:
        """获取外部用户信息与学习统计（GET getMemberInfo，无有效 token 返回 None）。"""
        resolved = self.resolve_token(token)
        if not resolved:
            return None
        url = f"{self._base_url}/educenter/member/getMemberInfo"
        try:
            resp = self._client.get(url, headers={"token": resolved})
            resp.raise_for_status()
            payload = resp.json()
            if payload.get("success") is False:
                return None
            return parse_member_info_payload(payload)
        except Exception:
            logger.warning("mbz.get_member_info_failed", exc_info=True)
            return None

    def check_credentials(self, token: str | None = None) -> bool:
        """检查外部 token 是否有效（GET loginCredentials）。"""
        resolved = self.resolve_token(token)
        if not resolved:
            return False
        url = f"{self._base_url}/educenter/member/loginCredentials"
        try:
            resp = self._client.get(url, headers={"token": resolved})
            resp.raise_for_status()
            payload = resp.json()
            return bool(payload.get("success"))
        except Exception:
            logger.warning("mbz.check_credentials_failed", exc_info=True)
            return False


_mbz_client: HttpMbzClient | None = None
_mbz_lock = threading.Lock()


def get_mbz_client(settings: Settings | None = None) -> HttpMbzClient:
    """获取进程内单例 HttpMbzClient。"""
    global _mbz_client
    if _mbz_client is None:
        with _mbz_lock:
            if _mbz_client is None:
                cfg = settings or get_settings()
                _mbz_client = HttpMbzClient(
                    base_url=cfg.mbz_base_url,
                    subject_url=cfg.subject_api_url,
                    course_list_url=cfg.course_list_api_url,
                    default_token=cfg.mbz_default_token,
                    login_mobile=cfg.mbz_login_mobile,
                    login_password=cfg.mbz_login_password,
                    timeout=cfg.mbz_timeout_seconds,
                )
    return _mbz_client
