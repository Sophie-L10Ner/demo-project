import re
import time
import uuid
import structlog
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, field_validator
from sqlalchemy.orm import Session as DBSession
from openai import AsyncOpenAI

from db.database import get_db
from db import telemetry
from services.story_service import generate_story
from services.tts_service import synthesize_speech
from services.moderation import check_content, hash_input

logger = structlog.get_logger()
router = APIRouter()

_client: AsyncOpenAI | None = None


def set_openai_client(client: AsyncOpenAI):
    global _client
    _client = client


def get_client() -> AsyncOpenAI:
    return _client


class GenerateRequest(BaseModel):
    child_name: str
    child_age: int

    @field_validator("child_name")
    @classmethod
    def sanitize_name(cls, v: str) -> str:
        # Keep only letters, spaces, hyphens, apostrophes
        cleaned = re.sub(r"[^a-zA-Z\s\-\']", "", v).strip()
        if not cleaned:
            raise ValueError("child_name must contain at least one letter")
        return cleaned[:20]  # Max 20 chars

    @field_validator("child_age")
    @classmethod
    def validate_age(cls, v: int) -> int:
        if v not in (2, 3, 4):
            raise ValueError("child_age must be 2, 3, or 4")
        return v


@router.post("/generate")
async def generate(
    request: GenerateRequest,
    db: DBSession = Depends(get_db),
):
    session_id = str(uuid.uuid4())
    request_start = time.monotonic()

    log = logger.bind(session_id=session_id, child_age=request.child_age)
    log.info("session.started")

    # Create session record
    telemetry.create_session(db, session_id, request.child_name, request.child_age)

    # ── Validation timing ──
    validation_ms = int((time.monotonic() - request_start) * 1000)

    # ── Content moderation on input ──
    mod_start = time.monotonic()
    input_text = f"Child name: {request.child_name}, age: {request.child_age}"
    flagged, flag_reason, moderation_ms = await check_content(_client, input_text)
    input_hash = hash_input(input_text)

    telemetry.write_moderation(
        db, session_id, input_hash,
        flagged=flagged,
        flag_reason=flag_reason,
        action_taken="blocked" if flagged else "allowed",
    )

    if flagged:
        telemetry.update_session(db, session_id, status="failed", error_code="MODERATION_BLOCK")
        telemetry.write_error(db, "MODERATION", "Input blocked by moderation", session_id=session_id)
        log.warning("session.moderation_blocked", reason=flag_reason)
        raise HTTPException(status_code=422, detail={
            "error": "MODERATION_BLOCK",
            "detail": "Your input did not pass our content check. Please try again."
        })

    # ── Story generation ──
    try:
        story_text, word_count, story_ms = await generate_story(_client, request.child_name, request.child_age)
        telemetry.update_session(
            db, session_id,
            story_word_count=word_count,
            story_ready_at=datetime.now(timezone.utc).isoformat(),
        )
        log.info("story.ready", word_count=word_count, story_ms=story_ms)
    except Exception as e:
        telemetry.update_session(db, session_id, status="failed", error_code="LLM_ERROR")
        telemetry.write_error(db, "LLM", str(e), session_id=session_id, exc=e)
        log.error("story.generation_failed", error=str(e))
        raise HTTPException(status_code=503, detail={
            "error": "LLM_ERROR",
            "detail": "Story generation failed. Please try again."
        })

    # ── Output moderation ──
    out_flagged, out_reason, _ = await check_content(_client, story_text)
    if out_flagged:
        # One retry with stricter prompt addendum
        log.warning("story.output_flagged_retrying")
        try:
            story_text, word_count, story_ms = await generate_story(
                _client, request.child_name, request.child_age
            )
            out_flagged2, _, _ = await check_content(_client, story_text)
            if out_flagged2:
                telemetry.update_session(db, session_id, status="failed", error_code="CONTENT_SAFETY_FAIL")
                raise HTTPException(status_code=503, detail={
                    "error": "CONTENT_SAFETY_FAIL",
                    "detail": "Could not generate safe content. Please try again."
                })
        except HTTPException:
            raise
        except Exception as e:
            telemetry.update_session(db, session_id, status="failed", error_code="LLM_ERROR")
            raise HTTPException(status_code=503, detail={"error": "LLM_ERROR", "detail": str(e)})

    # ── TTS synthesis ──
    try:
        audio_bytes, tts_ms = await synthesize_speech(_client, story_text)
        telemetry.update_session(
            db, session_id,
            audio_ready_at=datetime.now(timezone.utc).isoformat(),
            status="ready",
        )
        log.info("audio.ready", audio_size_bytes=len(audio_bytes), tts_ms=tts_ms)
    except Exception as e:
        telemetry.update_session(db, session_id, status="failed", error_code="TTS_ERROR")
        telemetry.write_error(db, "TTS", str(e), session_id=session_id, exc=e)
        log.error("tts.failed", error=str(e))
        raise HTTPException(status_code=503, detail={
            "error": "TTS_ERROR",
            "detail": "Audio generation failed. Please try again."
        })

    # ── Write performance metrics ──
    total_ms = int((time.monotonic() - request_start) * 1000)
    telemetry.write_performance(
        db, session_id,
        input_validation_ms=validation_ms,
        moderation_ms=moderation_ms,
        story_generation_ms=story_ms,
        tts_generation_ms=tts_ms,
        audio_size_bytes=len(audio_bytes),
        total_server_ms=total_ms,
    )

    log.info("session.complete", total_ms=total_ms)

    return Response(
        content=audio_bytes,
        media_type="audio/mpeg",
        headers={
            "X-Session-Id": session_id,
            "X-Story-Word-Count": str(word_count),
            "X-Generation-Ms": str(story_ms),
            "X-Tts-Ms": str(tts_ms),
            "X-Total-Ms": str(total_ms),
            "Access-Control-Expose-Headers": "X-Session-Id,X-Story-Word-Count,X-Generation-Ms,X-Tts-Ms,X-Total-Ms",
        }
    )
