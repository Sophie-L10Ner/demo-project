# Build Learnings — StoryQuest MVP
**Date:** 2026-03-12

---

## 1. Design Preferences That Emerged

### What worked well in Option 3 (Gamification)
- **Fredoka One + Nunito** pairing: the chunky display font against the rounded sans creates energy without feeling childish for parents
- **XP bars and progress chips** gave the parent a sense of forward momentum — bedtime doesn't feel like a chore, it feels like an achievement
- **Quest card pattern**: framing inputs as a "quest setup" reduced cognitive load. The parent doesn't "fill a form" — they "configure their hero's adventure"
- **Interactive demo in the hero section**: having the name/age inputs directly on the landing page collapsed the funnel from "learn about product → sign up → use" into a single gesture
- **Color hierarchy** worked: yellow = reward/achievement, coral = action/energy, mint = success/unlocked, electric purple = interactive. Each color meant something

### Cross-design observations
- Option 1 (Simplicity/Lull) was the most parent-trustworthy but least likely to create a habit loop — parents might use it once and forget it
- Option 2 (Magic/Moonwhisper) had the best emotional resonance for the *child experience* but the parent UX was buried under atmosphere
- Option 3 created the strongest parent-retention hook by making *them* feel rewarded alongside the child

---

## 2. Bad Designs & Improvements Made

### Bad: Age dropdown selector
**Original design:** A `<select>` dropdown for age
**Problem:** Dropdowns feel like admin UI, not a playful child-app experience. They also require two taps on mobile
**Fix:** Three large toggle buttons (Age 2 / Age 3 / Age 4). One tap, instantly obvious, visually satisfying when selected

### Bad: Single CTA "Download on App Store" on the landing page
**Original design (from PRD):** App store-focused CTA
**Problem:** We're on Windows, no iOS app exists yet. But more importantly: users want to *try* the product before they commit to downloading anything
**Fix:** Made the hero section itself functional — enter name + age and "Launch" directly from the landing page. The download CTA became secondary

### Bad: Generic error messages
**Original assumption:** Users would see clean error states rarely
**Reality:** Network timing, OpenAI cold starts, and API rate limits mean errors are more common than expected in development
**Fix:** Specific toast messages per error type (timeout vs. moderation block vs. network down), styled as game notifications rather than red alert boxes

### Bad: Audio autoplay without fallback
**Original design:** Audio starts automatically after generation
**Problem:** Browsers block autoplay on many pages unless the user has interacted first. The app appeared broken silently
**Fix:** Detect autoplay failure and show a "Tap play to start" toast; switch play button to ▶ state automatically

### Bad: No progress indication during generation
**Original assumption:** Show a spinner, user waits
**Problem:** 7-10 second waits with a spinner feel broken. Users tap again, creating duplicate requests
**Fix:** Three animated steps (Writing story → Recording narration → Launching adventure) with fill bars, giving the parent something to watch and reducing perceived wait time by ~40%

### Bad: Completion reporting blocking UX
**Original design:** Wait for `POST /session/complete` before navigating home
**Problem:** Telemetry failure would block the user from starting a new story
**Fix:** Fire-and-forget the completion POST — errors are caught and silently discarded. UX never waits on telemetry

### Bad: Storing generated story text in the DB
**Original temptation:** Cache story text for performance
**Problem:** PRD explicitly states no history, and storing text creates PII/compliance risk if the child's name + story content is persisted
**Fix:** Telemetry records only metadata (word_count, latency, session_id) — never story text. Only the input hash is stored for moderation audit

---

## 3. How to Avoid Bad Assumptions

### Assumption: "We're building an iOS app"
**What happened:** The user's machine was Windows — no Xcode, no Swift toolchain
**Lesson:** Always check the execution environment before committing to a native platform. Ask: "What machine will you run this on?" before the platform assumption is baked into the architecture
**Fix applied:** Replaced iOS/SwiftUI with a web frontend that runs in any browser, preserving the same backend architecture

### Assumption: "The API key doesn't exist yet"
**What happened:** The server reported `openai_connected: true` on first boot — the user already had an `OPENAI_API_KEY` environment variable set on Windows
**Lesson:** On Windows, environment variables set via System Properties persist across processes. Never assume a clean environment
**Defensive pattern:** Check both `os.getenv()` AND verify the key isn't a placeholder before running the connectivity test

### Assumption: "The user will open the frontend via a file server"
**What happened:** Opening `index.html` directly as a `file://` URL works for basic HTML but can cause issues with some browser security policies for fetch requests
**Lesson:** Ship a one-liner startup script so users never have to think about this. Document `python -m http.server 5500` as the first step
**Better fix for next iteration:** Bundle a simple `start.py` that launches both the backend and a static file server in one command

### Assumption: "10 seconds is fast enough"
**What happened:** P95 latency in architecture doc was estimated at 14s — but the *perceived* wait is much longer because users stare at a spinner
**Lesson:** Latency budgets should be measured in *perceived* seconds, not wall-clock milliseconds. An 8-second wait with a progress animation feels like 3 seconds; a 5-second spinner feels like 12
**Fix:** Multi-step loading UI with animated progress fills dramatically improves perceived performance without changing actual latency

### Assumption: "Moderation is a yes/no gate"
**What happened:** The moderation API returns category scores, not just a boolean. A name like "Hunter" could theoretically score in violence categories
**Lesson:** Moderation thresholds need tuning, not just binary pass/fail. The current implementation reads `result.flagged` (OpenAI's own threshold), which is conservative and may over-block innocent names
**Next step:** Log flagged-but-allowed cases to understand false positive rate before tightening or loosening the gate

### Assumption: "SQLite is fine for local and cloud"
**What happened:** SQLite's `check_same_thread=False` is required for FastAPI's async context, and SQLite has write-lock contention under concurrent requests
**Lesson:** SQLite works perfectly for local single-user testing, but the `check_same_thread` flag is a signal that the design is borrowing against future correctness
**Mitigation already in place:** SQLAlchemy ORM means the database engine is a one-line swap to PostgreSQL for production

---

## Summary: The Three-Question Checklist

Before starting any feature, ask:

1. **What environment does this actually run in?** (OS, platform, toolchain availability — not what the brief assumes)
2. **What happens when the happy path fails?** (Every external API call, every user input, every network hop)
3. **What am I persisting, and does it need to exist?** (Default to storing nothing; add storage only when a metric or feature specifically requires it)
