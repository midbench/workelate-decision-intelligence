# The 5 PM Decision — Backend

Deterministic FastAPI + CLI decision engine for the WorkElate Renewal track.
Business rules follow `Renewal/GUIDE.md`. The same engine powers CLI output and the API.

## Setup

```sh
cd w_backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## CLI (official outputs)

```sh
# From w_backend/
PYTHONPATH=. python -m app.cli ../Renewal/data/1000/renewal -o ../Renewal/pilot.jsonl --stats
PYTHONPATH=. python -m app.cli ../Renewal/data/10000/renewal -o ../Renewal/rollout.jsonl --stats

# Official checker
cd ../Renewal
python3 check.py renewal 1000 pilot.jsonl
python3 check.py renewal 10000 rollout.jsonl
```

One-shot command that accepts any dataset folder:

```sh
PYTHONPATH=. python -m app.cli /path/to/folder/with/questions.jsonl -o answers.jsonl
```

## API

```sh
cd w_backend
PYTHONPATH=. uvicorn app.main:app --reload --port 8000
```

Endpoints:

- `GET /api/health`
- `GET /api/datasets`
- `GET /api/questions?dataset=1000`
- `GET /api/timeline?dataset=1000`
- `POST /api/decision` `{ "dataset":"1000", "question_id":"x29e267e6f08b" }`
- `GET|POST /api/dashboard` `dataset` + `timestamp` (`16:12` … `17:01`)
- `POST /api/replay` — same engine; no email; no duplicate reminder proposals

## Optional Gemini explanation layer

Gemini explains engine output only. It cannot change checker decisions.

```sh
cp .env.example .env
# Edit .env and set GEMINI_API_KEY=...
# Optional: GEMINI_MODEL=gemini-2.5-flash
```

Endpoints:

- `GET /api/ai/status`
- `POST /api/ai/ask` `{ "dataset":"1000", "timestamp":"16:12", "question":"Are our 12 buses secured?" }`

If the key is missing or Gemini fails, the dashboard and decision engine continue normally.

```sh
# Automated AI-layer tests (mocked Gemini; no live key required)
PYTHONPATH=. pytest tests -q
# Include full 10k fingerprint sweep
PYTHONPATH=. pytest tests -q -m "" 
```

## Safety

- Never sends email, signs contracts, or places bookings
- Never reads `checks.jsonl` as decision input
- Organisation and room isolation enforced
- Future records excluded via question/`as_of` clock
- Supplier drafts are capacity-only (no prices/approvals/limits)
- Gemini never overrides deterministic engine outputs
