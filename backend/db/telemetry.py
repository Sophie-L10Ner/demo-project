import uuid
from datetime import datetime, timezone
from sqlalchemy.orm import Session as DBSession
from db.models import Session, PerformanceMetric, PlaybackEvent, ModerationLog, ErrorLog
import traceback


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def create_session(db: DBSession, session_id: str, child_name: str, child_age: int) -> Session:
    record = Session(
        session_id=session_id,
        child_name=child_name,
        child_age=child_age,
        status="generating",
        created_at=now_iso(),
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def update_session(db: DBSession, session_id: str, **kwargs):
    record = db.query(Session).filter(Session.session_id == session_id).first()
    if record:
        for k, v in kwargs.items():
            setattr(record, k, v)
        db.commit()


def write_performance(db: DBSession, session_id: str, **kwargs):
    record = PerformanceMetric(
        metric_id=str(uuid.uuid4()),
        session_id=session_id,
        **kwargs,
    )
    db.add(record)
    db.commit()


def write_playback(db: DBSession, session_id: str, **kwargs):
    existing = db.query(PlaybackEvent).filter(PlaybackEvent.session_id == session_id).first()
    if existing:
        for k, v in kwargs.items():
            setattr(existing, k, v)
        db.commit()
        return

    record = PlaybackEvent(
        event_id=str(uuid.uuid4()),
        session_id=session_id,
        **kwargs,
    )
    db.add(record)
    db.commit()


def write_moderation(db: DBSession, session_id: str, input_hash: str,
                     flagged: bool, flag_reason: str | None, action_taken: str):
    record = ModerationLog(
        log_id=str(uuid.uuid4()),
        session_id=session_id,
        input_hash=input_hash,
        flagged=flagged,
        flag_reason=flag_reason,
        checked_at=now_iso(),
        action_taken=action_taken,
    )
    db.add(record)
    db.commit()


def write_error(db: DBSession, error_type: str, error_message: str,
                session_id: str | None = None, exc: Exception | None = None):
    record = ErrorLog(
        error_id=str(uuid.uuid4()),
        session_id=session_id,
        error_type=error_type,
        error_message=error_message,
        stack_trace=traceback.format_exc() if exc else None,
        occurred_at=now_iso(),
    )
    db.add(record)
    db.commit()
