"""SQLite reminder proposal store — idempotency + audit for presentation UI.

Does not change the deterministic Decision Engine. One proposal row per org+task.
Replay attempts and prevented duplicates are persisted so the UI can prove
idempotency. No email is ever sent from this module.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def connect(db_path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    ensure_schema(conn)
    return conn


def ensure_schema(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS reminder_proposals (
            org TEXT NOT NULL,
            task TEXT NOT NULL,
            fingerprint TEXT NOT NULL,
            reminder TEXT NOT NULL,
            ring TEXT,
            ledger TEXT,
            PRIMARY KEY (org, task)
        )
        """
    )
    cols = {row[1] for row in conn.execute("PRAGMA table_info(reminder_proposals)")}
    migrations = {
        "created_at": "TEXT",
        "updated_at": "TEXT",
        "replay_attempts": "INTEGER NOT NULL DEFAULT 0",
        "duplicate_attempts_prevented": "INTEGER NOT NULL DEFAULT 0",
        "last_outcome": "TEXT",
        "last_replay_at": "TEXT",
    }
    for name, decl in migrations.items():
        if name not in cols:
            conn.execute(f"ALTER TABLE reminder_proposals ADD COLUMN {name} {decl}")

    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS reminder_replay_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            org TEXT NOT NULL,
            task TEXT NOT NULL,
            at TEXT NOT NULL,
            outcome TEXT NOT NULL,
            fingerprint TEXT,
            reminder TEXT,
            ring TEXT,
            ledger TEXT,
            message TEXT,
            dataset TEXT,
            timestamp_key TEXT
        )
        """
    )
    conn.commit()


def record_replay(
    conn: sqlite3.Connection,
    *,
    org: str,
    task_id: str,
    fingerprint: str,
    reminder: str | None,
    ring: str | None,
    ledger: str | None,
    dataset: str | None = None,
    timestamp_key: str | None = None,
) -> dict[str, Any]:
    """
    Upsert one proposal per org+task. Identical fingerprint → reuse (idempotent).
    Returns activity stats for the UI.
    """
    now = _utc_now()
    rem = reminder or "none"
    existing = conn.execute(
        "SELECT * FROM reminder_proposals WHERE org=? AND task=?",
        (org, task_id),
    ).fetchone()

    if existing is not None and existing["fingerprint"] == fingerprint:
        attempts = int(existing["replay_attempts"] or 0) + 1
        prevented = int(existing["duplicate_attempts_prevented"] or 0) + 1
        conn.execute(
            """
            UPDATE reminder_proposals
            SET replay_attempts=?,
                duplicate_attempts_prevented=?,
                last_outcome='reused',
                last_replay_at=?,
                updated_at=COALESCE(updated_at, ?)
            WHERE org=? AND task=?
            """,
            (attempts, prevented, now, existing["created_at"] or now, org, task_id),
        )
        outcome = "reused"
        message = (
            "Replay complete. Existing reminder proposal reused; no duplicate record created."
        )
        created_at = existing["created_at"] or now
        records_created = 1
    elif existing is None:
        conn.execute(
            """
            INSERT INTO reminder_proposals(
              org, task, fingerprint, reminder, ring, ledger,
              created_at, updated_at, replay_attempts, duplicate_attempts_prevented,
              last_outcome, last_replay_at
            ) VALUES (?,?,?,?,?,?,?,?,1,0,'recorded',?)
            """,
            (org, task_id, fingerprint, rem, ring, ledger, now, now, now),
        )
        outcome = "recorded"
        message = (
            "Replay complete. Reminder proposal recorded once per organisation and task."
        )
        attempts = 1
        prevented = 0
        created_at = now
        records_created = 1
    else:
        attempts = int(existing["replay_attempts"] or 0) + 1
        prevented = int(existing["duplicate_attempts_prevented"] or 0)
        created_at = existing["created_at"] or now
        conn.execute(
            """
            UPDATE reminder_proposals
            SET fingerprint=?, reminder=?, ring=?, ledger=?,
                replay_attempts=?, last_outcome='updated', last_replay_at=?,
                updated_at=?, created_at=COALESCE(created_at, ?)
            WHERE org=? AND task=?
            """,
            (
                fingerprint,
                rem,
                ring,
                ledger,
                attempts,
                now,
                now,
                created_at,
                org,
                task_id,
            ),
        )
        outcome = "updated"
        message = (
            "Replay complete. Reminder proposal updated for a changed fingerprint "
            "(still one row per organisation and task)."
        )
        records_created = 1

    conn.execute(
        """
        INSERT INTO reminder_replay_events(
          org, task, at, outcome, fingerprint, reminder, ring, ledger, message, dataset, timestamp_key
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?)
        """,
        (
            org,
            task_id,
            now,
            outcome,
            fingerprint,
            rem,
            ring,
            ledger,
            message,
            dataset,
            timestamp_key,
        ),
    )
    conn.commit()

    return {
        "outcome": outcome,
        "message": message,
        "duplicatesCreated": False,  # never create a second row for the same org+task
        "replayAttempts": attempts,
        "duplicateAttemptsPrevented": prevented,
        "recordsCreated": records_created,
        "createdAt": created_at,
        "lastReplayAt": now,
        "proposalId": f"{org}:{task_id}",
    }


def get_proposal(conn: sqlite3.Connection, *, org: str, task_id: str) -> dict[str, Any] | None:
    row = conn.execute(
        "SELECT * FROM reminder_proposals WHERE org=? AND task=?",
        (org, task_id),
    ).fetchone()
    if row is None:
        return None
    return dict(row)


def get_events(
    conn: sqlite3.Connection,
    *,
    org: str,
    task_id: str,
    limit: int = 40,
) -> list[dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT * FROM reminder_replay_events
        WHERE org=? AND task=?
        ORDER BY id DESC
        LIMIT ?
        """,
        (org, task_id, limit),
    ).fetchall()
    return [dict(r) for r in rows]


def build_reminder_activity(
    conn: sqlite3.Connection,
    *,
    org: str,
    task: dict[str, Any],
    reminder_ui: dict[str, Any],
    engine_next: dict[str, Any] | None,
    followup: dict[str, Any] | None,
) -> dict[str, Any]:
    """Compose presentation activity from SQLite + current engine snapshot."""
    task_id = task["id"]
    proposal = get_proposal(conn, org=org, task_id=task_id)
    events = get_events(conn, org=org, task_id=task_id)

    receipt = None if followup is None else followup.get("receipt")
    engine_reminder = None if engine_next is None else engine_next.get("reminder")
    engine_action = None if engine_next is None else engine_next.get("action")

    if receipt or engine_action == "closed":
        status = "resolved"
        status_detail = (
            "Reservation secured (qualifying HOLD receipt verified). "
            "Reminder proposal is resolved/stopped for this checkpoint."
        )
    elif engine_reminder in {"cancel", "none"} or engine_action == "escalate":
        status = "stopped"
        status_detail = (
            "Engine reminder is cancel/none (or window expired). "
            "No active follow-up ring for this checkpoint."
        )
    elif proposal is not None:
        status = "created"
        status_detail = (
            "A single reminder proposal row exists for this organisation and task."
        )
    elif engine_reminder in {"create", "keep", "replace"}:
        status = "pending"
        status_detail = (
            "Engine proposes a reminder, but no SQLite proposal has been recorded yet. "
            "Use Replay to persist the proposal."
        )
    else:
        status = "pending"
        status_detail = "No reminder proposal recorded for this organisation and task."

    history = [
        {
            "id": str(ev["id"]),
            "at": ev["at"],
            "outcome": ev["outcome"],
            "fingerprint": ev.get("fingerprint"),
            "reminder": ev.get("reminder"),
            "ring": ev.get("ring"),
            "ledger": ev.get("ledger"),
            "message": ev.get("message"),
            "dataset": ev.get("dataset"),
            "timestampKey": ev.get("timestamp_key"),
            "reusedExisting": ev["outcome"] == "reused",
        }
        for ev in events
    ]

    return {
        "title": reminder_ui.get("subject") or "Internal reminder — supplier hold window",
        "taskId": task_id,
        "taskTitle": task.get("title") or task.get("summary") or task_id,
        "recipient": reminder_ui.get("recipient") or "—",
        "triggerReason": reminder_ui.get("rationale")
        or f"Engine reminder={engine_reminder}; action={engine_action}",
        "reminderId": (None if proposal is None else proposal.get("ledger"))
        or (None if engine_next is None else engine_next.get("ledger"))
        or (None if proposal is None else f"{org}:{task_id}"),
        "proposalId": None if proposal is None else f"{org}:{task_id}",
        "engineReminder": engine_reminder,
        "engineAction": engine_action,
        "ring": None if proposal is None else proposal.get("ring"),
        "status": status,
        "statusDetail": status_detail,
        "createdAt": None if proposal is None else proposal.get("created_at"),
        "updatedAt": None if proposal is None else proposal.get("updated_at"),
        "lastReplayAt": None if proposal is None else proposal.get("last_replay_at"),
        "emailDelivery": {
            "status": "not_sent",
            "detail": (
                "Reminder proposals are internal SQLite records only. "
                "No outbound email is sent by WorkElate; 'sent' is never shown without delivery evidence."
            ),
        },
        "idempotency": {
            "replayAttempts": 0 if proposal is None else int(proposal.get("replay_attempts") or 0),
            "recordsCreated": 0 if proposal is None else 1,
            "duplicateAttemptsPrevented": 0
            if proposal is None
            else int(proposal.get("duplicate_attempts_prevented") or 0),
            "lastOutcome": None if proposal is None else proposal.get("last_outcome"),
            "singleRowPerOrgTask": True,
            "note": (
                "One reminder_proposals row per org+task. Identical fingerprints reuse the row; "
                "changed fingerprints update the same row."
            ),
        },
        "history": history,
        "persisted": proposal is not None,
    }
