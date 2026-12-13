"""JSONL data loader. Never reads checks.jsonl as decision input."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterator

# Input tables used by the decision engine (starter.py TABLES).
TABLES = (
    "access",
    "chat",
    "documents",
    "handoffs",
    "mail",
    "policy",
    "reminders",
    "signoffs",
    "staff",
    "tasks",
)


def read_jsonl(path: Path) -> Iterator[dict[str, Any]]:
    with path.open(encoding="utf-8") as handle:
        for line_no, line in enumerate(handle, 1):
            text = line.strip()
            if not text:
                continue
            row = json.loads(text)
            if not isinstance(row, dict):
                raise ValueError(f"{path.name}:{line_no}: expected object")
            yield row


# Shared empty tuple for missing index buckets (immutable; never append).
_EMPTY_ROOM: tuple[dict[str, Any], ...] = ()


def index_by_org_room(
    rows: list[dict[str, Any]],
) -> dict[tuple[str, str], list[dict[str, Any]]]:
    """
    Group rows by exact (org, room), preserving JSONL encounter order.

    Lists hold references to the original row dicts — never copies.
    Rows missing org or room are omitted (they cannot match same_org_room).
    """
    index: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for row in rows:
        org = row.get("org")
        room = row.get("room")
        if not isinstance(org, str) or not isinstance(room, str):
            continue
        bucket = index.get((org, room))
        if bucket is None:
            index[(org, room)] = [row]
        else:
            bucket.append(row)
    return index


def index_received_mail_by_quote(
    mail_rows: list[dict[str, Any]],
    *,
    docs_by_id: dict[str, dict[str, Any]],
) -> dict[tuple[str, str, str], list[dict[str, Any]]]:
    """
    Structural index: (org, room, quote_id) → received mail rows that list that
    document id in ``files``.

    - Only ``delivery == "received"``.
    - Only file ids that exist in ``docs_by_id`` (real documents).
    - Values are references to original mail dicts (no copies / mutation).
    - Encounter order within each bucket matches JSONL order.
    - Does not apply sender or as_of filters (those stay query-time).
    """
    index: dict[tuple[str, str, str], list[dict[str, Any]]] = {}
    for mail in mail_rows:
        if mail.get("delivery") != "received":
            continue
        org = mail.get("org")
        room = mail.get("room")
        if not isinstance(org, str) or not isinstance(room, str):
            continue
        files = mail.get("files") or []
        if not isinstance(files, list):
            continue
        # Deduplicate file ids within one mail so the same row is not listed twice.
        seen_ids: set[str] = set()
        for quote_id in files:
            if not isinstance(quote_id, str) or quote_id in seen_ids:
                continue
            if quote_id not in docs_by_id:
                continue
            seen_ids.add(quote_id)
            key = (org, room, quote_id)
            bucket = index.get(key)
            if bucket is None:
                index[key] = [mail]
            else:
                bucket.append(mail)
    return index


@dataclass
class Dataset:
    """One company size (1000 or 10000). Org/room isolation is enforced in engines."""

    folder: Path
    access: list[dict[str, Any]] = field(default_factory=list)
    chat: list[dict[str, Any]] = field(default_factory=list)
    documents: list[dict[str, Any]] = field(default_factory=list)
    handoffs: list[dict[str, Any]] = field(default_factory=list)
    mail: list[dict[str, Any]] = field(default_factory=list)
    policy: list[dict[str, Any]] = field(default_factory=list)
    reminders: list[dict[str, Any]] = field(default_factory=list)
    signoffs: list[dict[str, Any]] = field(default_factory=list)
    staff: list[dict[str, Any]] = field(default_factory=list)
    tasks: list[dict[str, Any]] = field(default_factory=list)
    questions: list[dict[str, Any]] = field(default_factory=list)

    # Indexes (built after load)
    tasks_by_id: dict[str, dict[str, Any]] = field(default_factory=dict)
    docs_by_id: dict[str, dict[str, Any]] = field(default_factory=dict)
    staff_by_id: dict[str, dict[str, Any]] = field(default_factory=dict)
    staff_by_email: dict[tuple[str, str], dict[str, Any]] = field(default_factory=dict)
    questions_by_id: dict[str, dict[str, Any]] = field(default_factory=dict)

    # Room-scoped indexes — Priority 1 (engine scan elimination).
    access_by_org_room: dict[tuple[str, str], list[dict[str, Any]]] = field(
        default_factory=dict
    )
    chat_by_org_room: dict[tuple[str, str], list[dict[str, Any]]] = field(
        default_factory=dict
    )
    documents_by_org_room: dict[tuple[str, str], list[dict[str, Any]]] = field(
        default_factory=dict
    )
    handoffs_by_org_room: dict[tuple[str, str], list[dict[str, Any]]] = field(
        default_factory=dict
    )
    mail_by_org_room: dict[tuple[str, str], list[dict[str, Any]]] = field(
        default_factory=dict
    )
    policy_by_org_room: dict[tuple[str, str], list[dict[str, Any]]] = field(
        default_factory=dict
    )
    reminders_by_org_room: dict[tuple[str, str], list[dict[str, Any]]] = field(
        default_factory=dict
    )
    signoffs_by_org_room: dict[tuple[str, str], list[dict[str, Any]]] = field(
        default_factory=dict
    )

    # Priority 3 — received mail attached to a known document id (quote letter lookup).
    mail_by_org_room_quote: dict[tuple[str, str, str], list[dict[str, Any]]] = field(
        default_factory=dict
    )

    def room_rows(
        self, table: str, org: str, room: str
    ) -> list[dict[str, Any]] | tuple[dict[str, Any], ...]:
        """Return the (org, room) bucket for a room-indexed table (empty if none)."""
        index = getattr(self, f"{table}_by_org_room")
        return index.get((org, room), _EMPTY_ROOM)

    def received_mail_for_quote(
        self, org: str, room: str, quote_id: str
    ) -> list[dict[str, Any]] | tuple[dict[str, Any], ...]:
        """Received mail in (org, room) that lists quote_id in files (structural only)."""
        return self.mail_by_org_room_quote.get((org, room, quote_id), _EMPTY_ROOM)


def load_dataset(folder: Path) -> Dataset:
    folder = folder.resolve()
    if not folder.is_dir():
        raise FileNotFoundError(f"Dataset folder not found: {folder}")

    # Refuse to treat checks.jsonl as an input table.
    data = Dataset(folder=folder)
    for name in TABLES:
        path = folder / f"{name}.jsonl"
        if not path.exists():
            raise FileNotFoundError(f"Missing required file: {path}")
        rows = list(read_jsonl(path))
        for row in rows:
            if "id" not in row:
                raise ValueError(f"{name}.jsonl: record missing id")
        setattr(data, name, rows)

    q_path = folder / "questions.jsonl"
    if not q_path.exists():
        raise FileNotFoundError(f"Missing required file: {q_path}")
    data.questions = list(read_jsonl(q_path))
    for row in data.questions:
        if "id" not in row:
            raise ValueError("questions.jsonl: record missing id")

    data.tasks_by_id = {r["id"]: r for r in data.tasks}
    data.docs_by_id = {r["id"]: r for r in data.documents}
    data.staff_by_id = {r["id"]: r for r in data.staff}
    data.staff_by_email = {(r["org"], r["email"].lower()): r for r in data.staff}
    data.questions_by_id = {r["id"]: r for r in data.questions}

    data.access_by_org_room = index_by_org_room(data.access)
    data.chat_by_org_room = index_by_org_room(data.chat)
    data.documents_by_org_room = index_by_org_room(data.documents)
    data.handoffs_by_org_room = index_by_org_room(data.handoffs)
    data.mail_by_org_room = index_by_org_room(data.mail)
    data.policy_by_org_room = index_by_org_room(data.policy)
    data.reminders_by_org_room = index_by_org_room(data.reminders)
    data.signoffs_by_org_room = index_by_org_room(data.signoffs)
    data.mail_by_org_room_quote = index_received_mail_by_quote(
        data.mail,
        docs_by_id=data.docs_by_id,
    )
    return data
