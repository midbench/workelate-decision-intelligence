"""FastAPI surface — same decision engine as the CLI."""

from __future__ import annotations

import sqlite3
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from .ai.service import ai_status, ask_ai, explain_alert
from .engine.decision import answer_question
from .loader import Dataset, load_dataset
from .presentation import build_dashboard
from .reminder_store import build_reminder_activity, connect as connect_reminder_db, record_replay
from .timeutil import parse_ts

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATA = ROOT.parent / "Renewal" / "data"
REMINDER_DB = ROOT / "reminder_state.sqlite"

DatasetSize = Literal["1000", "10000"]

app = FastAPI(title="The 5 PM Decision API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _db() -> sqlite3.Connection:
    return connect_reminder_db(REMINDER_DB)


def _attach_reminder_activity(
    dash: dict[str, Any],
    data: Dataset,
    conn: sqlite3.Connection | None = None,
) -> dict[str, Any]:
    meta = dash.get("meta") or {}
    engine = dash.get("engine") or {}
    task_id = meta.get("taskId")
    if not task_id:
        return dash
    task = data.tasks_by_id.get(task_id)
    question = data.questions_by_id.get(engine.get("q") or "")
    org = None if question is None else question.get("org")
    if task is None or not org:
        return dash

    def _build(active_conn: sqlite3.Connection) -> None:
        dash["reminderActivity"] = build_reminder_activity(
            active_conn,
            org=org,
            task=task,
            reminder_ui=dash.get("reminder") or {},
            engine_next=engine.get("next"),
            followup=engine.get("followup"),
        )

    if conn is not None:
        _build(conn)
    else:
        with _db() as owned:
            _build(owned)
    return dash


@lru_cache(maxsize=4)
def get_dataset(size: DatasetSize) -> Dataset:
    folder = DEFAULT_DATA / size / "renewal"
    if not folder.is_dir():
        raise FileNotFoundError(folder)
    return load_dataset(folder)


class DecisionRequest(BaseModel):
    dataset: DatasetSize = "1000"
    question_id: str
    # Optional override for simulated timeline; defaults to question.at
    timestamp: str | None = None


class ReplayRequest(BaseModel):
    dataset: DatasetSize = "1000"
    question_id: str | None = None
    timestamp: str | None = "16:12"
    timelineMode: str = "demo"


class DecisionResponse(BaseModel):
    q: str
    agreement: dict[str, Any] | None
    price: dict[str, Any] | None
    approval: dict[str, Any] | None
    followup: dict[str, Any] | None
    next: dict[str, Any] | None


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "the-5pm-decision"}


@app.get("/api/datasets")
def datasets() -> dict[str, Any]:
    available = []
    for size in ("1000", "10000"):
        folder = DEFAULT_DATA / size / "renewal"
        available.append(
            {
                "id": size,
                "path": str(folder),
                "present": folder.is_dir(),
                "label": "1,000 participants" if size == "1000" else "10,000 participants",
            }
        )
    return {"datasets": available}


@app.get("/api/questions")
def questions(
    dataset: DatasetSize = Query("1000"),
    task: str | None = None,
) -> dict[str, Any]:
    try:
        data = get_dataset(dataset)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    rows = data.questions
    if task:
        rows = [q for q in rows if q.get("task") == task]
    return {
        "dataset": dataset,
        "count": len(rows),
        "questions": [
            {
                "id": q["id"],
                "org": q["org"],
                "viewer": q["viewer"],
                "task": q["task"],
                "at": q["at"],
                "text": q.get("text"),
            }
            for q in rows
        ],
    }


@app.get("/api/timeline")
def timeline(
    dataset: DatasetSize = Query("1000"),
    task: str | None = None,
) -> dict[str, Any]:
    """Return question moments for a task (or the Pune pilot task by default)."""
    try:
        data = get_dataset(dataset)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    if task is None:
        # Pilot opening task / rollout opening task
        opener = "x29e267e6f08b" if dataset == "1000" else "x3f117b2f2c07"
        opener_q = data.questions_by_id.get(opener)
        if opener_q is None:
            raise HTTPException(status_code=404, detail="Opening question not found")
        task = opener_q["task"]

    moments = sorted(
        (q for q in data.questions if q.get("task") == task),
        key=lambda q: q["at"],
    )
    return {
        "dataset": dataset,
        "task": task,
        "moments": [
            {"question_id": q["id"], "at": q["at"], "viewer": q["viewer"]}
            for q in moments
        ],
    }


def _run_decision(req_dataset: DatasetSize, question_id: str, timestamp: str | None) -> dict[str, Any]:
    try:
        data = get_dataset(req_dataset)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    question = data.questions_by_id.get(question_id)
    if question is None:
        raise HTTPException(status_code=404, detail=f"Unknown question: {question_id}")
    as_of = parse_ts(timestamp) if timestamp else None
    return answer_question(data, question, as_of=as_of)


@app.post("/api/decision", response_model=DecisionResponse)
def decision(body: DecisionRequest) -> dict[str, Any]:
    return _run_decision(body.dataset, body.question_id, body.timestamp)


class DashboardRequest(BaseModel):
    dataset: DatasetSize = "1000"
    timestamp: str = Field(
        default="16:12",
        description="Demo HH:MM preset or ISO timestamp",
    )
    timelineMode: str = Field(default="demo", description="demo | dynamic")
    taskId: str | None = Field(default=None, description="Optional task override")


@app.post("/api/dashboard")
def dashboard(body: DashboardRequest) -> dict[str, Any]:
    """Presentation payload for the React dashboard — same engine as CLI/checker."""
    try:
        data = get_dataset(body.dataset)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    dash = build_dashboard(
        data,
        dataset=body.dataset,
        timestamp=body.timestamp,
        timeline_mode=body.timelineMode,
        task_id=body.taskId,
    )
    return _attach_reminder_activity(dash, data)


@app.get("/api/dashboard")
def dashboard_get(
    dataset: DatasetSize = Query("1000"),
    timestamp: str = Query("16:12"),
    timelineMode: str = Query("demo"),
    taskId: str | None = Query(None),
) -> dict[str, Any]:
    try:
        data = get_dataset(dataset)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    dash = build_dashboard(
        data,
        dataset=dataset,
        timestamp=timestamp,
        timeline_mode=timelineMode,
        task_id=taskId,
    )
    return _attach_reminder_activity(dash, data)


@app.post("/api/replay")
def replay(body: ReplayRequest) -> dict[str, Any]:
    """
    Replay an unchanged decision. Does not send email. Uses SQLite so a duplicate
    replay for the same org+task keeps a single visible reminder proposal.
    """
    data = get_dataset(body.dataset)
    if body.question_id:
        question = data.questions_by_id.get(body.question_id)
        if question is None:
            raise HTTPException(status_code=404, detail=f"Unknown question: {body.question_id}")
        as_of = parse_ts(body.timestamp) if body.timestamp and "T" in body.timestamp else None
        result = answer_question(data, question, as_of=as_of)
        dash = None
    else:
        dash = build_dashboard(
            data,
            dataset=body.dataset,
            timestamp=body.timestamp or "16:12",
            timeline_mode=body.timelineMode,
        )
        result = dash["engine"]
        question = data.questions_by_id[result["q"]]

    nxt = result.get("next")
    task = data.tasks_by_id[question["task"]]
    org = question["org"]
    task_id = task["id"]

    fingerprint = (
        f"{result.get('q')}|{body.timestamp or question['at']}|"
        f"{None if nxt is None else nxt.get('reminder')}|"
        f"{None if nxt is None else nxt.get('ring')}|"
        f"{None if nxt is None else nxt.get('ledger')}"
    )

    with _db() as conn:
        replay_stats = record_replay(
            conn,
            org=org,
            task_id=task_id,
            fingerprint=fingerprint,
            reminder=None if nxt is None else nxt.get("reminder"),
            ring=None if nxt is None else nxt.get("ring"),
            ledger=None if nxt is None else nxt.get("ledger"),
            dataset=body.dataset,
            timestamp_key=body.timestamp or question.get("at"),
        )
        message = replay_stats["message"]
        duplicates_created = bool(replay_stats["duplicatesCreated"])
        if dash is not None:
            dash = _attach_reminder_activity(dash, data, conn=conn)
            activity = dash.get("reminderActivity")
        else:
            activity = build_reminder_activity(
                conn,
                org=org,
                task=task,
                reminder_ui={},
                engine_next=nxt,
                followup=result.get("followup"),
            )

    reminder = None if dash is None else dash.get("reminder")
    if reminder is None and nxt is not None:
        reminder = {
            "action": nxt.get("reminder") if nxt.get("reminder") in ("create", "keep", "replace", "cancel") else "cancel",
            "statusLabel": str(nxt.get("reminder")),
            "recipient": "",
            "subject": "",
            "rationale": message,
            "replaySafe": True,
        }

    return {
        "success": True,
        "message": message,
        "duplicatesCreated": duplicates_created,
        "decision": result,
        "reminder": reminder,
        "dashboard": dash,
        "reminderActivity": activity,
        "idempotency": {
            "outcome": replay_stats["outcome"],
            "replayAttempts": replay_stats["replayAttempts"],
            "recordsCreated": replay_stats["recordsCreated"],
            "duplicateAttemptsPrevented": replay_stats["duplicateAttemptsPrevented"],
            "reusedExisting": replay_stats["outcome"] == "reused",
        },
    }


class ConversationTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(..., min_length=1, max_length=4000)


class AskAIRequest(BaseModel):
    dataset: DatasetSize = "1000"
    timestamp: str = Field(
        default="16:12",
        description="Demo HH:MM preset or ISO timestamp",
    )
    timelineMode: str = Field(default="demo", description="demo | dynamic")
    question: str = Field(..., min_length=1, max_length=2000)
    history: list[ConversationTurn] = Field(
        default_factory=list,
        description="Optional prior turns in this client conversation thread",
        max_length=12,
    )


class AskAIResponse(BaseModel):
    answer: str
    supporting_evidence_ids: list[str]
    suggested_next_action: str | None
    ai_available: bool


@app.get("/api/ai/status")
def gemini_status() -> dict[str, Any]:
    """Whether the optional Gemini explanation layer is configured."""
    return ai_status()


@app.post("/api/ai/ask", response_model=AskAIResponse)
def gemini_ask(body: AskAIRequest) -> dict[str, Any]:
    """
    Optional Gemini explanation of the current engine snapshot.
    Reloads decision context from the deterministic engine — never trusts
    frontend-supplied financials, approvals or evidence. Does not send email
    or create reminders.
    """
    try:
        data = get_dataset(body.dataset)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return ask_ai(
        data=data,
        dataset=body.dataset,
        timestamp=body.timestamp,
        question=body.question,
        timeline_mode=body.timelineMode,
        history=[turn.model_dump() for turn in body.history],
    )


class ExplainAlertRequest(BaseModel):
    dataset: DatasetSize = "1000"
    timestamp: str = Field(default="16:12")
    timelineMode: str = Field(default="demo")
    alertId: str = Field(..., min_length=1, max_length=200)


@app.post("/api/ai/explain-alert")
def gemini_explain_alert(body: ExplainAlertRequest) -> dict[str, Any]:
    """
    Optional on-demand explanation of a deterministic proactive alert.
    Never invoked automatically when the dashboard opens.
    """
    try:
        data = get_dataset(body.dataset)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return explain_alert(
        data=data,
        dataset=body.dataset,
        timestamp=body.timestamp,
        alert_id=body.alertId,
        timeline_mode=body.timelineMode,
    )


def create_app() -> FastAPI:
    return app
