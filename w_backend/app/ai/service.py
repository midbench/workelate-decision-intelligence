"""AI ask orchestration — loads engine context independently; never mutates decisions."""

from __future__ import annotations

import logging
from typing import Any

from ..loader import Dataset
from ..presentation import build_dashboard
from .config import get_gemini_settings
from .context import build_ai_context
from .gemini_client import GenerateFn, generate_explanation
from .rate_limit import RateLimiter

logger = logging.getLogger(__name__)

_rate_limiter: RateLimiter | None = None


def _limiter() -> RateLimiter:
    global _rate_limiter
    settings = get_gemini_settings()
    if _rate_limiter is None or _rate_limiter.max_calls != settings.max_requests_per_minute:
        _rate_limiter = RateLimiter(settings.max_requests_per_minute)
    return _rate_limiter


def ai_status() -> dict[str, Any]:
    settings = get_gemini_settings()
    return {
        "ai_available": settings.enabled,
        "model": settings.model if settings.enabled else None,
        "message": (
            "Gemini explanation layer ready"
            if settings.enabled
            else "AI assistant unavailable — GEMINI_API_KEY is not configured"
        ),
    }


def _unavailable(
    *,
    reason: str,
    suggested_next_action: str | None,
) -> dict[str, Any]:
    return {
        "answer": f"AI assistant unavailable. {reason} The deterministic dashboard remains available.",
        "supporting_evidence_ids": [],
        "suggested_next_action": suggested_next_action,
        "ai_available": False,
    }


def _sanitize_response(
    raw: dict[str, Any],
    *,
    allowed_ids: set[str],
    engine_action: str | None,
) -> dict[str, Any]:
    answer = raw.get("answer")
    if not isinstance(answer, str) or not answer.strip():
        raise ValueError("Missing answer")

    evidence = raw.get("supporting_evidence_ids") or []
    if not isinstance(evidence, list):
        raise ValueError("supporting_evidence_ids must be a list")

    cleaned_ids: list[str] = []
    for item in evidence:
        if not isinstance(item, str):
            continue
        if item in allowed_ids and item not in cleaned_ids:
            cleaned_ids.append(item)
        # Drop invented IDs silently — never present as verified.

    # Always prefer the deterministic next action.
    suggested = engine_action
    model_suggested = raw.get("suggested_next_action")
    if (
        suggested is None
        and isinstance(model_suggested, str)
        and model_suggested
        in {"closed", "escalate", "pause_contact", "review_price", "request_hold"}
    ):
        suggested = model_suggested

    return {
        "answer": answer.strip(),
        "supporting_evidence_ids": cleaned_ids,
        "suggested_next_action": suggested,
        "ai_available": True,
    }


def ask_ai(
    *,
    data: Dataset,
    dataset: str,
    timestamp: str,
    question: str,
    timeline_mode: str = "demo",
    history: list[dict[str, str]] | None = None,
    generate_fn: GenerateFn | None = None,
) -> dict[str, Any]:
    """
    Answer a natural-language question about the current decision snapshot.

    Always reloads context from the deterministic engine. Does not send email,
    create reminders, or write SQLite state. Optional history is prior Q&A in
    the same client thread only — never treated as authoritative facts.
    """
    question = (question or "").strip()
    if not question:
        return _unavailable(
            reason="No question was provided.",
            suggested_next_action=None,
        )

    dashboard = build_dashboard(
        data,
        dataset=dataset,
        timestamp=timestamp,
        timeline_mode=timeline_mode,
    )
    engine = dashboard.get("engine") or {}
    engine_action = None
    nxt = engine.get("next")
    if isinstance(nxt, dict):
        engine_action = nxt.get("action")

    settings = get_gemini_settings()
    # Injected generate_fn is for tests / local stubs; live path requires a key.
    if generate_fn is None and not settings.enabled:
        return _unavailable(
            reason="GEMINI_API_KEY is missing.",
            suggested_next_action=engine_action,
        )

    if generate_fn is None and not _limiter().allow():
        return _unavailable(
            reason="Rate limit reached. Try again shortly.",
            suggested_next_action=engine_action,
        )

    context = build_ai_context(dashboard)
    allowed_ids = set(context.get("allowed_evidence_ids") or [])

    try:
        raw = generate_explanation(
            question=question,
            context=context,
            settings=settings,
            generate_fn=generate_fn,
            history=history,
        )
        return _sanitize_response(
            raw,
            allowed_ids=allowed_ids,
            engine_action=engine_action,
        )
    except Exception as exc:  # noqa: BLE001 — AI failures must never break the app
        # Never log secrets; message only.
        logger.warning("Gemini ask failed: %s", type(exc).__name__)
        return _unavailable(
            reason="The AI service timed out or returned an invalid response.",
            suggested_next_action=engine_action,
        )


def explain_alert(
    *,
    data: Dataset,
    dataset: str,
    timestamp: str,
    alert_id: str,
    timeline_mode: str = "demo",
    generate_fn: GenerateFn | None = None,
) -> dict[str, Any]:
    """
    Optional Gemini explanation of an already-generated proactive alert.

    Never called on dashboard open. Does not change severity, status or facts.
    Falls back safely when Gemini is unavailable.
    """
    dashboard = build_dashboard(
        data,
        dataset=dataset,
        timestamp=timestamp,
        timeline_mode=timeline_mode,
    )
    alerts = dashboard.get("alerts") or {}
    engine = dashboard.get("engine") or {}
    engine_action = None
    nxt = engine.get("next")
    if isinstance(nxt, dict):
        engine_action = nxt.get("action")

    pool = []
    for key in ("active", "resolved"):
        pool.extend(alerts.get(key) or [])
    if alerts.get("primary"):
        pool.append(alerts["primary"])

    alert = next((row for row in pool if row.get("id") == alert_id), None)
    if alert is None:
        return {
            "answer": "That alert is not present for this checkpoint.",
            "supporting_evidence_ids": [],
            "suggested_next_action": engine_action,
            "ai_available": False,
            "alert": None,
        }

    # Deterministic fallback — dashboard must work without Gemini.
    deterministic = (
        f"{alert.get('title')}. {alert.get('description')} "
        f"Impact: {alert.get('businessImpact')} "
        f"Recommended action: {alert.get('recommendedAction')} "
        f"Reason: {alert.get('reason')}"
    ).strip()

    settings = get_gemini_settings()
    if generate_fn is None and not settings.enabled:
        return {
            "answer": deterministic,
            "supporting_evidence_ids": list(alert.get("evidenceIds") or []),
            "suggested_next_action": engine_action,
            "ai_available": False,
            "alert": alert,
        }

    if generate_fn is None and not _limiter().allow():
        return {
            "answer": deterministic,
            "supporting_evidence_ids": list(alert.get("evidenceIds") or []),
            "suggested_next_action": engine_action,
            "ai_available": False,
            "alert": alert,
        }

    context = build_ai_context(dashboard)
    context["explain_alert"] = alert
    allowed_ids = set(context.get("allowed_evidence_ids") or [])
    question = (
        "Explain this proactive decision alert in 2-4 concise sentences for an "
        "operations lead. Use only the alert object and verified engine facts. "
        "Do not change severity or invent evidence. "
        f"Alert id: {alert_id}"
    )

    try:
        raw = generate_explanation(
            question=question,
            context=context,
            settings=settings,
            generate_fn=generate_fn,
        )
        sanitized = _sanitize_response(
            raw,
            allowed_ids=allowed_ids,
            engine_action=engine_action,
        )
        # Prefer alert evidence when model returns none.
        if not sanitized["supporting_evidence_ids"]:
            sanitized["supporting_evidence_ids"] = [
                eid
                for eid in (alert.get("evidenceIds") or [])
                if eid in allowed_ids
            ]
        sanitized["alert"] = alert
        return sanitized
    except Exception as exc:  # noqa: BLE001
        logger.warning("Gemini alert explain failed: %s", type(exc).__name__)
        return {
            "answer": deterministic,
            "supporting_evidence_ids": list(alert.get("evidenceIds") or []),
            "suggested_next_action": engine_action,
            "ai_available": False,
            "alert": alert,
        }
