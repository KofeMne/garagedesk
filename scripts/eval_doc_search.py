"""How often does document search find the right section? Run with:

    uv run python scripts/eval_doc_search.py

It reads eval/doc_questions.json, searches for each question and reports:
- hit@1: the right section is the first result
- hit@3: the right section is in the first three (what the agent receives)
- MRR: mean of 1/rank of the right section (1.0 = always first)
- refusals: for questions no document answers, search returns nothing
Offline: no API key needed. Results go to eval/doc_search_results.md for the report.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import config  # noqa: E402
from garagedesk import docs_qa  # noqa: E402

QUESTIONS = config.ROOT / "eval" / "doc_questions.json"
RESULTS = config.ROOT / "eval" / "doc_search_results.md"


def evaluate():
    rows, answerable, unanswerable = [], [], []
    for item in json.loads(QUESTIONS.read_text(encoding="utf-8"))["questions"]:
        found = [r["id"] for r in docs_qa.search(item["question"], k=3)]
        expected = item["expected"]
        if expected is None:
            ok = not found
            unanswerable.append(ok)
            rank = None
        else:
            rank = found.index(expected) + 1 if expected in found else None
            answerable.append(rank)
            ok = rank == 1
        rows.append((item["question"], expected, found, rank, ok))
    n = len(answerable)
    summary = {
        "questions": len(rows),
        "hit@1": sum(r == 1 for r in answerable) / n,
        "hit@3": sum(r is not None for r in answerable) / n,
        "MRR": sum(1 / r for r in answerable if r) / n,
        "refusals": f"{sum(unanswerable)}/{len(unanswerable)}",
    }
    return summary, rows


def report(summary, rows):
    lines = ["# Document search evaluation", "",
             f"{summary['questions']} questions from `eval/doc_questions.json`, "
             f"top {config.DOCS_TOP_K} sections, minimum score {config.DOCS_MIN_SCORE}.", "",
             "| Metric | Value |", "|---|---|",
             f"| hit@1 | {summary['hit@1']:.0%} |", f"| hit@3 | {summary['hit@3']:.0%} |",
             f"| MRR | {summary['MRR']:.2f} |", f"| Out-of-scope questions refused | {summary['refusals']} |", "",
             "| Question | Expected | Found (best first) | Rank |", "|---|---|---|---|"]
    for question, expected, found, rank, ok in rows:
        lines.append(f"| {question} | {expected or '(none)'} | {', '.join(found) or '(nothing)'} | "
                     f"{rank or '-'}{'' if ok else ' ✗'} |")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    summary, rows = evaluate()
    text = report(summary, rows)
    RESULTS.write_text(text, encoding="utf-8")
    print(text)
