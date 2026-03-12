# StoryQuest 🌙
**Personalized AI bedtime stories for kids aged 2–4.**

A fully local web app: FastAPI backend + vanilla JS frontend, powered by OpenAI GPT-4o and TTS.

---

## Quick Start

### 1. Add your OpenAI API key

```bash
cd backend
cp .env.example .env
```

Open `backend/.env` and replace `your-openai-api-key-here` with your real key:
```
OPENAI_API_KEY=sk-...your-key-here...
```

### 2. Install Python dependencies

```bash
cd backend
pip install -r requirements.txt
```

### 3. Start the backend

```bash
cd backend
python -m uvicorn main:app --reload --port 8000
```

You should see:
```
INFO: StoryQuest API is running
INFO: openai.connected
INFO: database.initialized
```

### 4. Open the frontend

Open `frontend/index.html` directly in your browser — **no server needed**.

> If you see CORS errors, serve the frontend with:
> ```bash
> cd frontend
> python -m http.server 5500
> ```
> Then visit `http://localhost:5500`

---

## How it works

```
Browser (frontend/index.html)
    │
    │  POST /api/v1/generate  { child_name, child_age }
    ▼
FastAPI (localhost:8000)
    │  → OpenAI Moderation API  (input safety check)
    │  → OpenAI GPT-4o          (story generation)
    │  → OpenAI Moderation API  (output safety check)
    │  → OpenAI TTS             (shimmer voice, MP3)
    │  → SQLite                 (telemetry written)
    │
    └─── audio/mpeg stream ──► Browser plays audio
```

---

## Project Structure

```
bedtime-storyteller/
├── backend/
│   ├── main.py                 # FastAPI app + startup
│   ├── routes/
│   │   ├── generate.py         # POST /api/v1/generate
│   │   └── session.py          # POST /session/complete, GET /health, GET /metrics
│   ├── services/
│   │   ├── story_service.py    # GPT-4o story generation
│   │   ├── tts_service.py      # OpenAI TTS synthesis
│   │   └── moderation.py       # Content safety checks
│   ├── db/
│   │   ├── database.py         # SQLAlchemy engine + session
│   │   ├── models.py           # ORM models (Session, PerformanceMetric, etc.)
│   │   └── telemetry.py        # Write helpers
│   ├── metrics.py              # CLI dashboard
│   ├── requirements.txt
│   ├── .env                    # YOUR KEY HERE (never committed)
│   └── .env.example
├── frontend/
│   ├── index.html              # App shell (3 screens)
│   ├── style.css               # All styles
│   └── app.js                  # All logic (API calls, audio, state)
├── ARCHITECTURE.md             # Full architecture & design doc
├── .gitignore
└── README.md
```

---

## API Endpoints

| Method | Path | Description |
|---|---|---|
| POST | `/api/v1/generate` | Generate story + audio (returns MP3) |
| POST | `/api/v1/session/complete` | Record playback outcome |
| GET  | `/api/v1/health` | Server + API health check |
| GET  | `/api/v1/metrics/summary` | Aggregated telemetry |
| GET  | `/docs` | Interactive API docs (Swagger) |

---

## View Metrics

After running some sessions:

```bash
cd backend
python metrics.py
```

Or visit: `http://localhost:8000/api/v1/metrics/summary`

---

## Tech Stack

| Layer | Technology |
|---|---|
| Story generation | OpenAI GPT-4o |
| Text-to-speech | OpenAI TTS (shimmer voice) |
| Content safety | OpenAI Moderation API |
| Backend | Python 3.11 + FastAPI |
| Database | SQLite (telemetry only) |
| Frontend | Vanilla HTML/CSS/JS |

---

## Security Notes

- API keys are stored **only** in `backend/.env` — never in the frontend
- `backend/.env` is git-ignored
- All inputs are sanitized server-side before reaching AI APIs
- Content moderation runs on both input and output
