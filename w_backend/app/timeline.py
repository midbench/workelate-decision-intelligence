"""Presentation-only timeline checkpoints (demo presets + data-driven dynamic)."""

from __future__ import annotations

from typing import Any, Literal

from .loader import Dataset
from .parse_text import parse_agreement_text
from .timeutil import IST, parse_ts, to_ist_minute

TimelineMode = Literal["demo", "dynamic"]

# Official Pune demo checkpoints (HH:MM keys kept for API compatibility).
DEMO_PRESETS: dict[str, str] = {
    "16:12": "2026-12-14T16:12+05:30",
    "16:24": "2026-12-14T16:24+05:30",
    "16:36": "2026-12-14T16:36+05:30",
    "16:43": "2026-12-14T16:43+05:30",
    "16:48": "2026-12-14T16:48+05:30",
    "17:01": "2026-12-14T17:01+05:30",
}

OPENERS = {
    "1000": "x29e267e6f08b",
    "10000": "x3f117b2f2c07",
}


def format_clock_label(iso: str) -> str:
    """Human clock label in IST, e.g. 4:20 PM."""
    dt = parse_ts(iso).astimezone(IST)
    hour12 = dt.hour % 12 or 12
    suffix = "AM" if dt.hour < 12 else "PM"
    return f"{hour12}:{dt.minute:02d} {suffix}"


def normalize_timestamp(timestamp: str) -> str:
    """
    Accept demo HH:MM keys or full ISO timestamps.
    Returns IST-minute ISO used as as_of for the engine.
    """
    raw = (timestamp or "").strip()
    if not raw:
        raise ValueError("timestamp is required")
    if raw in DEMO_PRESETS:
        return DEMO_PRESETS[raw]
    # Bare HH:MM outside the demo map is not supported — require ISO.
    if "T" not in raw and raw.count(":") == 1 and len(raw) <= 5:
        if raw in DEMO_PRESETS:
            return DEMO_PRESETS[raw]
        raise ValueError(f"Unknown demo clock {raw!r}; use ISO or a demo preset")
    return to_ist_minute(parse_ts(raw))


def resolve_opener_task_id(data: Dataset, *, dataset: str) -> str:
    opener = data.questions_by_id[OPENERS[dataset]]
    return opener["task"]


def agreement_cutoff_for_task(data: Dataset, task: dict[str, Any]) -> str | None:
    """Parse supplier cut-off from the task source agreement text (no invention)."""
    source_id = task.get("source")
    if not source_id:
        return None
    doc = data.docs_by_id.get(source_id)
    if doc is None:
        return None
    try:
        terms = parse_agreement_text(doc.get("text") or "")
    except ValueError:
        return None
    return to_ist_minute(parse_ts(terms.cutoff))


def _same_org_room(row: dict[str, Any], org: str, room: str) -> bool:
    return row.get("org") == org and row.get("room") == room


def collect_dynamic_clocks(
    data: Dataset,
    *,
    task: dict[str, Any],
) -> list[str]:
    """
    Unique IST-minute timestamps supported by the dataset for this task:
    - question.at for the task
    - same-org/room event.at on the cut-off calendar day (and question days)
    - agreement cut-off when present in source text
    """
    org = task["org"]
    room = task["room"]
    task_id = task["id"]

    clocks: set[str] = set()

    for q in data.questions:
        if q.get("task") == task_id:
            clocks.add(to_ist_minute(parse_ts(q["at"])))

    cutoff = agreement_cutoff_for_task(data, task)
    if cutoff:
        clocks.add(cutoff)

    # Decision-day filter: IST dates covered by task questions + cutoff.
    days = {parse_ts(c).astimezone(IST).date() for c in clocks}

    for collection in (
        data.documents,
        data.mail,
        data.chat,
        data.signoffs,
        data.handoffs,
        data.reminders,
    ):
        for row in collection:
            if not _same_org_room(row, org, room):
                continue
            at = row.get("at")
            if not at:
                continue
            try:
                iso = to_ist_minute(parse_ts(at))
            except ValueError:
                continue
            if parse_ts(iso).astimezone(IST).date() in days:
                clocks.add(iso)

    return sorted(clocks, key=lambda c: parse_ts(c))


def build_checkpoints(
    data: Dataset,
    *,
    dataset: str,
    mode: TimelineMode = "demo",
    task_id: str | None = None,
) -> list[dict[str, Any]]:
    """Return ordered checkpoint descriptors for the UI."""
    task_id = task_id or resolve_opener_task_id(data, dataset=dataset)
    task = data.tasks_by_id[task_id]

    if mode == "demo":
        items = []
        for key, iso in DEMO_PRESETS.items():
            items.append(
                {
                    "value": iso,
                    "key": key,
                    "label": format_clock_label(iso),
                    "kind": "demo",
                }
            )
        return items

    clocks = collect_dynamic_clocks(data, task=task)
    cutoff = agreement_cutoff_for_task(data, task)
    items = []
    for iso in clocks:
        kind = "cutoff" if cutoff and iso == cutoff else "event"
        # Prefer demo key when this ISO matches a Pune preset (compat).
        key = next((k for k, v in DEMO_PRESETS.items() if v == iso), None)
        items.append(
            {
                "value": iso,
                "key": key,
                "label": format_clock_label(iso),
                "kind": kind if key is None else "demo",
            }
        )
    return items


def previous_checkpoint(clock: str, ordered_clocks: list[str]) -> str | None:
    """Previous ISO clock in the active ordered list, or None."""
    if clock not in ordered_clocks:
        # Snap to nearest prior supported clock for diff purposes.
        as_of = parse_ts(clock)
        prior = [c for c in ordered_clocks if parse_ts(c) < as_of]
        return prior[-1] if prior else None
    idx = ordered_clocks.index(clock)
    return None if idx == 0 else ordered_clocks[idx - 1]
