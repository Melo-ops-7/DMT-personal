"""FastAPI 应用装配入口（组合根）。

创建应用实例，挂载 CORS 与 TraceId 中间件、注册全局异常处理器、
并汇总各上下文与总控路由。若存在已构建的前端产物 `frontend/dist`，
自动在根路径 `/` 与 `/assets` 提供静态页面托管。
生产以 `api.main:app` 作为 uvicorn/systemd 入口。
"""

from contextlib import asynccontextmanager
from pathlib import Path
import threading

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
import httpx

from api.handlers import register_exception_handlers
from api.routes.health import router as health_router
from contexts.course_assistant.interface.routes import router as course_router
from contexts.learning_analytics.interface.routes import router as analytics_router
from contexts.sales_assistant.infrastructure.course_catalog import MbCourseCatalog
from contexts.sales_assistant.infrastructure.sqlite_catalog import sync_catalog_to_sqlite
from contexts.sales_assistant.interface.routes import router as sales_router
from contexts.self_practice.interface.routes import router as practice_router
from contexts.teaching_assistant.interface.routes import router as teaching_router
from orchestrator.interface.routes import router as orchestrator_router
from shared.infrastructure.config import get_settings
from shared.infrastructure.db.session import get_session
from shared.infrastructure.observability.logging import configure_logging, get_logger
from shared.infrastructure.observability.tracing import TraceIdMiddleware

_ROOT = Path(__file__).resolve().parent.parent


def _pick_frontend_dist() -> Path:
    """优先挂新的 frontend-v2 产物；没有则回落到旧 frontend/dist。"""
    for cand in (_ROOT / "frontend-v2" / "dist", _ROOT / "frontend" / "dist"):
        if (cand / "index.html").is_file():
            return cand
    return _ROOT / "frontend" / "dist"


FRONTEND_DIST_DIR = _pick_frontend_dist()
_startup_logger = get_logger("api.startup")


def _refresh_catalog_cache_async() -> None:
    """后台刷新本地 SQLite 课程与分类树缓存；若外网不可用则自动降级沿用本地缓存。"""
    settings = get_settings()
    if not settings.auto_sync_catalog_on_startup:
        return

    def _worker() -> None:
        gen = get_session()
        try:
            session = next(gen)
            remote = MbCourseCatalog(
                settings.subject_api_url,
                settings.course_list_api_url,
                timeout=int(settings.mbz_timeout_seconds),
            )
            result = sync_catalog_to_sqlite(session, remote)
            _startup_logger.info("startup.catalog_sync_ok", **result)
        except Exception as exc:
            _startup_logger.warning(
                "startup.catalog_sync_fallback_local",
                reason=str(exc),
            )
        finally:
            try:
                next(gen)
            except StopIteration:
                pass

    threading.Thread(target=_worker, name="catalog-startup-sync", daemon=True).start()


@asynccontextmanager
async def _lifespan(app: FastAPI):
    _refresh_catalog_cache_async()
    yield


_MBZ_PROXY_PREFIXES = ("educenter", "eduservice", "eduvod")
_HOP_BY_HOP_HEADERS = frozenset(
    {
        "host",
        "connection",
        "keep-alive",
        "proxy-authenticate",
        "proxy-authorization",
        "te",
        "trailers",
        "transfer-encoding",
        "upgrade",
        "content-length",
        "content-encoding",
        "accept-encoding",
    }
)


def _mount_mbz_proxy(app: FastAPI) -> None:
    """单端口部署/Cloudflare Tunnel 直出时，把外部业务接口透传至 mbz-edu.cn。"""
    settings = get_settings()
    upstream_base = settings.mbz_base_url.rstrip("/")
    timeout = float(settings.mbz_timeout_seconds)

    async def _proxy_to_mbz(request: Request, prefix: str, path: str) -> Response:
        target_url = f"{upstream_base}/{prefix}/{path}"
        if request.url.query:
            target_url = f"{target_url}?{request.url.query}"

        forward_headers = {
            k: v
            for k, v in request.headers.items()
            if k.lower() not in _HOP_BY_HOP_HEADERS
        }
        body = await request.body()

        async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
            upstream_resp = await client.request(
                method=request.method,
                url=target_url,
                headers=forward_headers,
                content=body if body else None,
            )

        resp_headers = {
            k: v
            for k, v in upstream_resp.headers.items()
            if k.lower() not in _HOP_BY_HOP_HEADERS
        }
        return Response(
            content=upstream_resp.content,
            status_code=upstream_resp.status_code,
            headers=resp_headers,
            media_type=upstream_resp.headers.get("content-type"),
        )

    for _prefix in _MBZ_PROXY_PREFIXES:

        def _make_handler(p: str):
            async def _handler(path: str, request: Request) -> Response:
                return await _proxy_to_mbz(request, p, path)

            return _handler

        app.add_api_route(
            f"/{_prefix}/{{path:path}}",
            _make_handler(_prefix),
            methods=["GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS"],
            include_in_schema=False,
        )


def _mount_frontend(app: FastAPI) -> None:
    """当存在前端打包产物时挂载首页、SPA 路由与静态资源（不影响未知 API 路径的 404 语义）。"""
    index_html = FRONTEND_DIST_DIR / "index.html"
    if not index_html.is_file():
        return
    assets_dir = FRONTEND_DIST_DIR / "assets"
    if assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=assets_dir), name="frontend-assets")
    # frontend-v2 的图片、字体、登录页视频不在 /assets 下，单独挂载
    for sub in ("art", "fonts", "vendor"):
        sub_dir = FRONTEND_DIST_DIR / sub
        if sub_dir.is_dir():
            app.mount(f"/{sub}", StaticFiles(directory=sub_dir), name=f"frontend-{sub}")
    # 同时挂载 dist 根目录下的静态文件（如 /logo.png、/favicon.svg），避免单端口部署 404
    for root_file in FRONTEND_DIST_DIR.iterdir():
        if root_file.is_file() and root_file.name != "index.html":
            def _make_static_file_handler(fp: Path):
                def _serve_file() -> FileResponse:
                    return FileResponse(fp)

                return _serve_file

            app.add_api_route(
                f"/{root_file.name}",
                _make_static_file_handler(root_file),
                methods=["GET", "HEAD"],
                include_in_schema=False,
            )

    def _serve_index() -> FileResponse:
        return FileResponse(index_html)

    for spa_route in (
        "/",
        "/course",
        "/course/{rest:path}",
        "/my-courses",
        "/study/{rest:path}",
        "/analytics",
        "/ucenter",
        "/login",
        "/courses",
        "/courses/{rest:path}",
        "/account",
        "/learn/{rest:path}",
    ):
        app.add_api_route(spa_route, _serve_index, methods=["GET"], include_in_schema=False)


def create_app() -> FastAPI:
    """构建并返回配置好的 FastAPI 应用（中间件 + 异常处理 + 全部路由）。"""
    configure_logging()
    app = FastAPI(
        title="大码头 · 教育智能体平台",
        description="基于 DDD 限界上下文与多智能体协同的后端 AI 中台",
        version="0.2.0",
        lifespan=_lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(TraceIdMiddleware)
    register_exception_handlers(app)
    app.include_router(health_router)
    app.include_router(orchestrator_router)
    app.include_router(course_router)
    app.include_router(analytics_router)
    app.include_router(practice_router)
    app.include_router(sales_router)
    app.include_router(teaching_router)
    _mount_mbz_proxy(app)
    _mount_frontend(app)
    return app


app = create_app()
