"""Import details (statement, constraints, examples) for questions that lack them.

Opening a question imports its details on demand, but that can take a minute
and LeetCode sometimes blocks automated reads. Run this once after adding
questions so every question is ready before anyone opens it. It works through
the questions one at a time, waits between them (Groq's free limit is about
8K tokens a minute) and retries a blocked question later.

Usage:
    uv run python -m dsa_mock_api.scripts.import_question_details
    uv run python -m dsa_mock_api.scripts.import_question_details --ids 11 12

    # Only add LeetCode-style starter code (class Solution) to questions that
    # were imported before it existed. Reads the mirror only, no Groq.
    uv run python -m dsa_mock_api.scripts.import_question_details --starter-code
"""

import argparse
import time

from sqlalchemy import select

from dsa_mock_api.database.models import Question
from dsa_mock_api.database.session import SessionLocal
from dsa_mock_api.modules.questions.importer import (
    apply_code_signature,
    import_question_details,
)


def add_starter_code(ids: list[int] | None) -> None:
    with SessionLocal() as db:
        statement = (
            select(Question)
            .where(
                Question.is_active.is_(True),
                Question.leetcode_id.is_not(None),
                Question.code_signature.is_(None),
            )
            .order_by(Question.id)
        )
        if ids:
            statement = statement.where(Question.id.in_(ids))
        questions = list(db.scalars(statement).all())
        if not questions:
            print("Every LeetCode question already has starter code.")
            return
        added = 0
        for question in questions:
            apply_code_signature(question)
            if question.code_signature:
                added += 1
                method = question.code_signature["method"]
                print(f"[ok] #{question.id} {question.title!r}: {method}()")
            else:
                print(
                    f"[skip] #{question.id} {question.title!r}: no supported "
                    "class Solution signature (stays in stdin mode)"
                )
            db.commit()
        print(f"\nAdded starter code to {added} of {len(questions)} question(s).")


def _pending_question_ids(ids: list[int] | None) -> list[int]:
    with SessionLocal() as db:
        statement = (
            select(Question.id)
            .where(
                Question.is_active.is_(True),
                Question.problem_url.is_not(None),
                Question.details_imported_at.is_(None),
            )
            .order_by(Question.id)
        )
        if ids:
            statement = statement.where(Question.id.in_(ids))
        return list(db.scalars(statement).all())


def _import_one(question_id: int) -> tuple[bool, str]:
    with SessionLocal() as db:
        question = db.get(Question, question_id)
        if question is None:
            return False, "not found"
        try:
            import_question_details(db, question)
            db.commit()
        except Exception as exc:  # noqa: BLE001 - report and keep going
            db.rollback()
            return False, str(getattr(exc, "detail", exc))
        examples = sum(1 for case in question.test_cases if case.is_sample)
        return True, f"{question.title!r}, {examples} example(s)"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--ids", type=int, nargs="*", help="only these question ids")
    parser.add_argument(
        "--rounds", type=int, default=3, help="passes over failed questions (default 3)"
    )
    parser.add_argument(
        "--pause",
        type=float,
        default=10.0,
        help="seconds between questions (default 10)",
    )
    parser.add_argument(
        "--round-wait",
        type=float,
        default=120.0,
        help="seconds to wait before retrying failed questions (default 120)",
    )
    parser.add_argument(
        "--starter-code",
        action="store_true",
        help="only add LeetCode-style starter code to already imported questions",
    )
    args = parser.parse_args()

    if args.starter_code:
        add_starter_code(args.ids)
        return

    pending = _pending_question_ids(args.ids)
    if not pending:
        print("Every question already has its details imported.")
        return
    print(f"{len(pending)} question(s) to import: {pending}")

    for round_number in range(1, args.rounds + 1):
        if round_number > 1:
            print(f"\nWaiting {args.round_wait:.0f}s before retrying {pending} ...")
            time.sleep(args.round_wait)
        failed: list[int] = []
        for index, question_id in enumerate(pending):
            if index:
                time.sleep(args.pause)
            started = time.monotonic()
            ok, message = _import_one(question_id)
            took = time.monotonic() - started
            label = "ok" if ok else "FAILED"
            print(f"[{label}] #{question_id} in {took:.0f}s: {message}", flush=True)
            if not ok:
                failed.append(question_id)
        pending = failed
        if not pending:
            break

    if pending:
        print(
            f"\nStill missing after {args.rounds} round(s): {pending}. "
            "Run again later."
        )
    else:
        print("\nAll done.")


if __name__ == "__main__":
    main()
