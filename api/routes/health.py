"""健康检查路由：供 nginx / 负载均衡 / 容器探活使用。"""

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from shared.infrastructure.config import get_settings
from shared.infrastructure.db.session import get_session
from shared.infrastructure.observability.tracing import get_trace_id
from shared.infrastructure.web.response import ok

router = APIRouter()


@router.get("/health")
async def health():
    """存活探针：进程在运行即返回 ok。"""
    return ok(data={"status": "ok"}, trace_id=get_trace_id())


@router.get("/ready")
async def ready(session: Session = Depends(get_session)):
    """就绪探针：校验数据库连通性并返回模型/配置摘要。"""
    settings = get_settings()
    db_status = "ok"
    try:
        session.execute(text("SELECT 1"))
    except Exception:
        db_status = "error"
    return ok(
        data={
            "status": "ready" if db_status == "ok" else "degraded",
            "database": db_status,
            "llmProvider": settings.llm_provider,
            "embeddingProvider": settings.embedding_provider,
        },
        trace_id=get_trace_id(),
    )
