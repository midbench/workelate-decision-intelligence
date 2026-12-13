"""Parse typed fields from agreement and quotation text (GUIDE.md)."""

from __future__ import annotations

import re
from dataclasses import dataclass

LINE_RE = re.compile(
    r"^(?P<label>[^\n|]+)\|\s*INR\s*(?P<amount>[\d,]+)\s*\|\s*(?P<term>\w+)\s*$",
    re.MULTILINE,
)
SCHEDULE_RE = re.compile(r"Schedule\s+(\S+)\.")
SENDER_RE = re.compile(r"Only offers from\s+(\S+)\s+count\.")
DESK_RE = re.compile(r"Write to\s+(\S+)\s+before\s+(\S+)\s+to keep")
RIDER_TITLE_RE = re.compile(r"Rider\s+([A-Z0-9]+)")
CHANGE_RE = re.compile(r"Change\s+([A-Z0-9]+)\.")


@dataclass(frozen=True)
class MoneyLine:
    label: str
    amount: int
    term: str  # month | year | once


@dataclass(frozen=True)
class AgreementTerms:
    lot: str
    supplier_sender: str
    desk: str
    cutoff: str
    lines: tuple[MoneyLine, ...]


def parse_inr(raw: str) -> int:
    return int(raw.replace(",", ""))


def parse_money_lines(text: str) -> list[MoneyLine]:
    lines: list[MoneyLine] = []
    for match in LINE_RE.finditer(text):
        lines.append(
            MoneyLine(
                label=match.group("label").strip(),
                amount=parse_inr(match.group("amount")),
                term=match.group("term").strip().lower(),
            )
        )
    return lines


def annualise(amount: int, term: str) -> int:
    term = term.lower()
    if term == "month":
        return amount * 12
    if term == "year":
        return amount
    if term == "once":
        return amount
    raise ValueError(f"Unknown term: {term}")


def find_line(lines: list[MoneyLine] | tuple[MoneyLine, ...], label: str) -> MoneyLine | None:
    for line in lines:
        if line.label == label:
            return line
    return None


def parse_agreement_text(text: str) -> AgreementTerms:
    lot_m = SCHEDULE_RE.search(text)
    sender_m = SENDER_RE.search(text)
    desk_m = DESK_RE.search(text)
    if not lot_m or not sender_m or not desk_m:
        raise ValueError("Agreement text missing lot, supplier sender or desk/cutoff")
    return AgreementTerms(
        lot=lot_m.group(1),
        supplier_sender=sender_m.group(1),
        desk=desk_m.group(1),
        cutoff=desk_m.group(2),
        lines=tuple(parse_money_lines(text)),
    )


def amendment_series_key(title: str, text: str, docket: str | None, doc_id: str) -> str:
    """Group riders that replace earlier copies of the same series."""
    title_m = RIDER_TITLE_RE.search(title or "")
    if title_m:
        return f"Rider {title_m.group(1)}"
    change_m = CHANGE_RE.search(text or "")
    if change_m:
        return f"Change {change_m.group(1)}"
    if docket:
        return f"docket:{docket}"
    return f"id:{doc_id}"
