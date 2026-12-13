"""
CLI: accept a dataset directory containing questions.jsonl and write JSONL answers.

Examples:
  python -m app.cli ../Renewal/data/1000/renewal -o pilot.jsonl
  python -m app.cli ../Renewal/data/10000/renewal -o rollout.jsonl
"""

from __future__ import annotations

import argparse
import json
import resource
import sys
import time
from pathlib import Path

from .loader import load_dataset
from .engine.decision import answer_all, answer_question


def peak_rss_mib() -> float:
    usage = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    # macOS reports bytes; Linux reports kilobytes.
    if sys.platform == "darwin":
        return usage / (1024 * 1024)
    return usage / 1024


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "folder",
        type=Path,
        help="Directory containing questions.jsonl and WorkElate JSONL tables",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        help="Write JSONL to this file (default: stdout)",
    )
    parser.add_argument(
        "--inspect",
        action="store_true",
        help="Print table counts and exit",
    )
    parser.add_argument(
        "--question",
        help="Answer a single question id (debug)",
    )
    parser.add_argument(
        "--stats",
        action="store_true",
        help="Print runtime and peak RSS to stderr",
    )
    args = parser.parse_args(argv)

    started = time.perf_counter()
    data = load_dataset(args.folder)

    if args.inspect:
        for name in (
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
            "questions",
        ):
            print(name, len(getattr(data, name)))
        return 0

    if args.question:
        question = data.questions_by_id.get(args.question)
        if question is None:
            print(f"Unknown question id: {args.question}", file=sys.stderr)
            return 2
        rows = [answer_question(data, question)]
    else:
        rows = answer_all(data)

    out_lines = [json.dumps(row, ensure_ascii=False, allow_nan=False) for row in rows]
    text = "\n".join(out_lines) + ("\n" if out_lines else "")

    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)

    if args.stats:
        elapsed = time.perf_counter() - started
        print(
            f"questions={len(rows)} seconds={elapsed:.3f} peak_rss_mib={peak_rss_mib():.1f}",
            file=sys.stderr,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
