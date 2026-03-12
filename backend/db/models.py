from sqlalchemy import Column, String, Integer, Float, Boolean, Text, ForeignKey
from sqlalchemy.orm import relationship
from db.database import Base


class Session(Base):
    __tablename__ = "sessions"

    session_id = Column(String, primary_key=True)
    child_name = Column(String, nullable=False)
    child_age = Column(Integer, nullable=False)
    story_word_count = Column(Integer, nullable=True)
    status = Column(String, nullable=False, default="generating")
    error_code = Column(String, nullable=True)
    created_at = Column(String, nullable=False)
    story_ready_at = Column(String, nullable=True)
    audio_ready_at = Column(String, nullable=True)
    completed_at = Column(String, nullable=True)

    performance = relationship("PerformanceMetric", back_populates="session", uselist=False)
    playback = relationship("PlaybackEvent", back_populates="session", uselist=False)
    moderation = relationship("ModerationLog", back_populates="session", uselist=False)
    errors = relationship("ErrorLog", back_populates="session")


class PerformanceMetric(Base):
    __tablename__ = "performance_metrics"

    metric_id = Column(String, primary_key=True)
    session_id = Column(String, ForeignKey("sessions.session_id"), nullable=False)
    input_validation_ms = Column(Integer, nullable=True)
    moderation_ms = Column(Integer, nullable=True)
    story_generation_ms = Column(Integer, nullable=True)
    tts_generation_ms = Column(Integer, nullable=True)
    audio_size_bytes = Column(Integer, nullable=True)
    audio_duration_ms = Column(Integer, nullable=True)
    total_server_ms = Column(Integer, nullable=True)

    session = relationship("Session", back_populates="performance")


class PlaybackEvent(Base):
    __tablename__ = "playback_events"

    event_id = Column(String, primary_key=True)
    session_id = Column(String, ForeignKey("sessions.session_id"), nullable=False)
    playback_started_at = Column(String, nullable=True)
    playback_ended_at = Column(String, nullable=True)
    completion_rate = Column(Float, nullable=True)
    was_paused = Column(Boolean, default=False)
    pause_count = Column(Integer, default=0)

    session = relationship("Session", back_populates="playback")


class ModerationLog(Base):
    __tablename__ = "moderation_logs"

    log_id = Column(String, primary_key=True)
    session_id = Column(String, ForeignKey("sessions.session_id"), nullable=False)
    input_hash = Column(String, nullable=False)
    flagged = Column(Boolean, nullable=False, default=False)
    flag_reason = Column(String, nullable=True)
    checked_at = Column(String, nullable=False)
    action_taken = Column(String, nullable=False)

    session = relationship("Session", back_populates="moderation")


class ErrorLog(Base):
    __tablename__ = "error_logs"

    error_id = Column(String, primary_key=True)
    session_id = Column(String, nullable=True)
    error_type = Column(String, nullable=False)
    error_message = Column(Text, nullable=False)
    stack_trace = Column(Text, nullable=True)
    occurred_at = Column(String, nullable=False)

    session = relationship("Session", back_populates="errors", foreign_keys=[session_id],
                           primaryjoin="ErrorLog.session_id == Session.session_id")
