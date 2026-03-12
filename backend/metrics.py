"""
CLI metrics dashboard. Run with: python metrics.py
"""
import sys
import os

sys.path.insert(0, os.path.dirname(__file__))

from sqlalchemy import func, create_engine
from sqlalchemy.orm import sessionmaker
from db.models import Session, PerformanceMetric, PlaybackEvent, ModerationLog, ErrorLog

engine = create_engine("sqlite:///./storyquest.db", connect_args={"check_same_thread": False})
DBSession = sessionmaker(bind=engine)
db = DBSession()

W = 50

def header(title):
    print(f"\n{'═' * W}")
    print(f"  {title}")
    print(f"{'═' * W}")

def row(label, value, target=None, good_fn=None):
    status = ""
    if target is not None and good_fn is not None and value is not None:
        status = "  ✓" if good_fn(value) else "  ⚠"
    print(f"  {label:<28} {str(value) if value is not None else 'N/A':>10}{status}")

total = db.query(func.count(Session.session_id)).scalar() or 0
completed = db.query(func.count(Session.session_id)).filter(Session.status == "completed").scalar() or 0
failed = db.query(func.count(Session.session_id)).filter(Session.status == "failed").scalar() or 0

avg_completion = db.query(func.avg(PlaybackEvent.completion_rate)).scalar()
avg_total_ms = db.query(func.avg(PerformanceMetric.total_server_ms)).scalar()
avg_story_ms = db.query(func.avg(PerformanceMetric.story_generation_ms)).scalar()
avg_tts_ms = db.query(func.avg(PerformanceMetric.tts_generation_ms)).scalar()

mod_total = db.query(func.count(ModerationLog.log_id)).scalar() or 0
mod_flagged = db.query(func.count(ModerationLog.log_id)).filter(ModerationLog.flagged == True).scalar() or 0

latencies = db.query(PerformanceMetric.total_server_ms).filter(
    PerformanceMetric.total_server_ms.isnot(None)
).order_by(PerformanceMetric.total_server_ms).all()

p50_ms = p95_ms = None
if latencies:
    vals = [r[0] for r in latencies]
    p50_ms = vals[int(len(vals) * 0.50)]
    p95_ms = vals[min(int(len(vals) * 0.95), len(vals) - 1)]

success_rate = round((total - failed) / total * 100, 1) if total else None
completion_rate_pct = round(avg_completion * 100, 1) if avg_completion else None
mod_block_rate = round(mod_flagged / mod_total * 100, 2) if mod_total else 0.0

header(f"StoryQuest · Local Telemetry  ({total} total sessions)")

print("\nRELIABILITY")
row("Success rate", f"{success_rate}%" if success_rate else "N/A", target=98, good_fn=lambda v: float(v.rstrip('%')) >= 98)
row("Completed sessions", completed)
row("Failed sessions", failed)
row("Moderation block rate", f"{mod_block_rate}%")

print("\nPERFORMANCE")
row("Avg total latency", f"{round(avg_total_ms/1000,1)}s" if avg_total_ms else "N/A", target=10, good_fn=lambda v: float(v.rstrip('s')) < 10)
row("Avg story generation", f"{round(avg_story_ms/1000,1)}s" if avg_story_ms else "N/A")
row("Avg TTS generation", f"{round(avg_tts_ms/1000,1)}s" if avg_tts_ms else "N/A")
row("P50 latency", f"{round(p50_ms/1000,1)}s" if p50_ms else "N/A")
row("P95 latency", f"{round(p95_ms/1000,1)}s" if p95_ms else "N/A", target=14, good_fn=lambda v: float(v.rstrip('s')) < 14)

print("\nENGAGEMENT")
row("Avg completion rate", f"{completion_rate_pct}%" if completion_rate_pct else "N/A", target=80, good_fn=lambda v: float(v.rstrip('%')) >= 80)

fully_done = db.query(func.count(PlaybackEvent.event_id)).filter(PlaybackEvent.completion_rate >= 0.95).scalar() or 0
paused = db.query(func.count(PlaybackEvent.event_id)).filter(PlaybackEvent.was_paused == True).scalar() or 0
total_plays = db.query(func.count(PlaybackEvent.event_id)).scalar() or 0
row("Fully completed (≥95%)", fully_done)
row("Paused at least once", paused)

print("\nERRORS")
errors = db.query(ErrorLog.error_type, func.count(ErrorLog.error_id)).group_by(ErrorLog.error_type).all()
if errors:
    for etype, count in errors:
        row(f"  {etype}", count)
else:
    print("  No errors recorded yet")

print(f"\n{'═' * W}\n")
db.close()
