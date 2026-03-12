import structlog
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session as DBSession
from sqlalchemy import func, case

from db.database import get_db
from db import telemetry
from db.models import Session, PerformanceMetric, PlaybackEvent, ModerationLog, ErrorLog

logger = structlog.get_logger()
router = APIRouter()

_openai_ok = False


def set_openai_status(ok: bool):
    global _openai_ok
    _openai_ok = ok


class CompleteRequest(BaseModel):
    session_id: str
    completion_rate: float
    playback_duration_ms: int
    was_paused: bool = False
    pause_count: int = 0


@router.post("/session/complete")
async def session_complete(
    request: CompleteRequest,
    db: DBSession = Depends(get_db),
):
    if not (0.0 <= request.completion_rate <= 1.0):
        raise HTTPException(status_code=400, detail="completion_rate must be between 0.0 and 1.0")

    from datetime import datetime, timezone
    now = datetime.now(timezone.utc).isoformat()

    telemetry.write_playback(
        db, request.session_id,
        completion_rate=request.completion_rate,
        was_paused=request.was_paused,
        pause_count=request.pause_count,
        playback_ended_at=now,
    )
    telemetry.update_session(
        db, request.session_id,
        status="completed",
        completed_at=now,
    )

    logger.info("playback.completed",
                session_id=request.session_id,
                completion_rate=request.completion_rate)
    return {"recorded": True}


@router.get("/health")
async def health(db: DBSession = Depends(get_db)):
    try:
        db.execute(__import__("sqlalchemy").text("SELECT 1"))
        db_ok = True
    except Exception:
        db_ok = False

    return {
        "status": "ok" if (_openai_ok and db_ok) else "degraded",
        "openai_connected": _openai_ok,
        "database_connected": db_ok,
        "version": "1.0.0",
    }


@router.get("/metrics/summary")
async def metrics_summary(db: DBSession = Depends(get_db)):
    total = db.query(func.count(Session.session_id)).scalar() or 0
    completed = db.query(func.count(Session.session_id)).filter(Session.status == "completed").scalar() or 0
    failed = db.query(func.count(Session.session_id)).filter(Session.status == "failed").scalar() or 0

    avg_completion = db.query(func.avg(PlaybackEvent.completion_rate)).scalar()
    avg_total_ms = db.query(func.avg(PerformanceMetric.total_server_ms)).scalar()
    avg_story_ms = db.query(func.avg(PerformanceMetric.story_generation_ms)).scalar()
    avg_tts_ms = db.query(func.avg(PerformanceMetric.tts_generation_ms)).scalar()

    mod_total = db.query(func.count(ModerationLog.log_id)).scalar() or 0
    mod_flagged = db.query(func.count(ModerationLog.log_id)).filter(ModerationLog.flagged == True).scalar() or 0

    # P95 latency approximation via sorting
    latencies = db.query(PerformanceMetric.total_server_ms).filter(
        PerformanceMetric.total_server_ms.isnot(None)
    ).order_by(PerformanceMetric.total_server_ms).all()

    p95_ms = None
    p50_ms = None
    if latencies:
        vals = [r[0] for r in latencies]
        p50_ms = vals[int(len(vals) * 0.50)]
        p95_ms = vals[min(int(len(vals) * 0.95), len(vals) - 1)]

    error_breakdown = {}
    errors = db.query(ErrorLog.error_type, func.count(ErrorLog.error_id)).group_by(ErrorLog.error_type).all()
    for etype, count in errors:
        error_breakdown[etype] = count

    return {
        "total_sessions": total,
        "completed_sessions": completed,
        "failed_sessions": failed,
        "success_rate": round((total - failed) / total, 4) if total else None,
        "avg_completion_rate": round(avg_completion, 3) if avg_completion else None,
        "avg_total_latency_ms": round(avg_total_ms) if avg_total_ms else None,
        "avg_story_generation_ms": round(avg_story_ms) if avg_story_ms else None,
        "avg_tts_generation_ms": round(avg_tts_ms) if avg_tts_ms else None,
        "p50_latency_ms": p50_ms,
        "p95_latency_ms": p95_ms,
        "moderation_block_rate": round(mod_flagged / mod_total, 4) if mod_total else 0.0,
        "error_breakdown": error_breakdown,
    }
