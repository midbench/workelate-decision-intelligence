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
    return data
