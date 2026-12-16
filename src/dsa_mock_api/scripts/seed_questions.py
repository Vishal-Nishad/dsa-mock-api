"""Add the Blind 75, LeetCode Top Interview 150 and NeetCode 150 questions.

Safe to run again: it adds missing topics and questions, and sets each catalog
question's collection flags, title, topic, difficulty and URL from
`question_catalog.py`. Statements, examples and test cases are not touched; a new
question gets them from `import_question_details` (or when it is first opened).
Questions that are not in the catalog are left alone.

Usage:
    uv run python -m dsa_mock_api.scripts.seed_questions             # apply
    uv run python -m dsa_mock_api.scripts.seed_questions --dry-run   # show changes only
    uv run python -m dsa_mock_api.scripts.seed_questions --verify    # check catalog
Then:
    uv run python -m dsa_mock_api.scripts.import_question_details
"""

import argparse
import html
import re
from concurrent.futures import ThreadPoolExecutor

import httpx
from sqlalchemy import select

from dsa_mock_api.common.enums import Difficulty
from dsa_mock_api.core.config import settings
from dsa_mock_api.database.models import Question, Topic
from dsa_mock_api.database.session import SessionLocal
from dsa_mock_api.scripts.question_catalog import (
    BLIND_75,
    EXTRA_TOPICS,
    NEETCODE_150,
    QUESTIONS,
    TOP_INTERVIEW_150,
)
from dsa_mock_api.scripts.seed_topics import TOPICS

PENDING_DESCRIPTION = (
    "The full statement and examples are imported from the problem page "
    "when this question is first opened."
)
TOPIC_DESCRIPTIONS = {
    topic["name"]: topic["description"] for topic in [*TOPICS, *EXTRA_TOPICS]
}


def problem_url(slug: str) -> str:
    return f"https://leetcode.com/problems/{slug}/"


def check_catalog() -> None:
    """Every number, list and slug in the catalog, checked."""
    for name, numbers, size in (
        ("Blind 75", BLIND_75, 75),
        ("Top Interview 150", TOP_INTERVIEW_150, 150),
        ("NeetCode 150", NEETCODE_150, 150),
    ):
        if len(numbers) != size or len(set(numbers)) != size:
            raise SystemExit(f"{name} must list {size} different problems")
        missing = [number for number in numbers if number not in QUESTIONS]
        if missing:
            raise SystemExit(f"{name} lists problems missing from QUESTIONS: {missing}")


def seed(dry_run: bool) -> None:
    check_catalog()
    blind, top, neet = set(BLIND_75), set(TOP_INTERVIEW_150), set(NEETCODE_150)
    added = updated = 0
    with SessionLocal() as db:
        topics = {topic.name: topic for topic in db.scalars(select(Topic))}
        for name in sorted({entry[3] for entry in QUESTIONS.values()} - topics.keys()):
            print(f"+ topic {name}")
            topic = Topic(
                name=name, description=TOPIC_DESCRIPTIONS.get(name), is_active=True
            )
            db.add(topic)
            topics[name] = topic
        db.flush()

        existing = {
            question.leetcode_id: question
            for question in db.scalars(
                select(Question).where(Question.leetcode_id.in_(list(QUESTIONS)))
            )
        }
        for number, (title, slug, difficulty, topic_name) in sorted(QUESTIONS.items()):
            values = {
                "title": title,
                "difficulty": Difficulty(difficulty),
                "topic_id": topics[topic_name].id,
                "problem_url": problem_url(slug),
                "is_blind_75": number in blind,
                "is_top_150": number in top,
                "is_neetcode_150": number in neet,
            }
            question = existing.get(number)
            if question is None:
                db.add(
                    Question(
                        leetcode_id=number,
                        description=PENDING_DESCRIPTION,
                        is_active=True,
                        **values,
                    )
                )
                added += 1
                print(f"+ #{number} {title}")
                continue
            changes = {
                key: value
                for key, value in values.items()
                if getattr(question, key) != value
            }
            # Keep an imported title (the mirror's own) unless it has a number prefix.
            if (
                "title" in changes
                and question.details_imported_at
                and not re.match(r"^\d+\.\s", question.title)
            ):
                changes.pop("title")
            if changes:
                for key, value in changes.items():
                    setattr(question, key, value)
                updated += 1
                print(f"~ #{number} {question.title}: {', '.join(sorted(changes))}")

        others = db.scalars(
            select(Question).where(
                Question.leetcode_id.not_in(list(QUESTIONS))
                | Question.leetcode_id.is_(None),
                Question.is_blind_75 | Question.is_top_150 | Question.is_neetcode_150,
            )
        ).all()
        for question in others:
            print(f"! #{question.id} {question.title!r} is flagged, not in the catalog")

        if dry_run:
            db.rollback()
            print(f"\nDry run: would add {added} and update {updated} question(s).")
            return
        db.commit()
    print(f"\nAdded {added} and updated {updated} question(s).")
    print(f"Blind 75: {len(blind)}, Top 150: {len(top)}, NeetCode 150: {len(neet)}")


H1 = re.compile(
    r"<h1[^>]*>\s*<a href=[\"']?https?://(?:www\.)?leetcode\.com/problems/([\w-]+)[\"']?>(.*?)</a>",
    re.I | re.S,
)


def verify() -> None:
    """Compare every catalog slug and title with the LeetCode mirror."""
    check_catalog()
    client = httpx.Client(
        timeout=30,
        follow_redirects=True,
        transport=httpx.HTTPTransport(local_address="0.0.0.0", retries=2),
    )

    def check(number: int) -> str:
        try:
            page = client.get(settings.LEETCODE_MIRROR_URL.format(number=number)).text
        except httpx.HTTPError as exc:
            return f"could not fetch ({exc})"
        match = H1.search(page)
        if not match:
            return "no title on the mirror page"
        slug = match.group(1).lower()
        title = html.unescape(re.sub(r"<[^>]+>", "", match.group(2)))
        title = re.sub(r"^\d+\.\s*", "", title).replace("\U0001f512", "").strip()
        problems = []
        if slug != QUESTIONS[number][1]:
            problems.append(f"slug {QUESTIONS[number][1]!r} != {slug!r}")
        if title != QUESTIONS[number][0]:
            problems.append(f"title {QUESTIONS[number][0]!r} != {title!r}")
        return "; ".join(problems)

    with ThreadPoolExecutor(6) as pool:
        numbers = sorted(QUESTIONS)
        results = dict(zip(numbers, pool.map(check, numbers), strict=True))
    bad = {number: problem for number, problem in results.items() if problem}
    for number, problem in bad.items():
        print(f"#{number}: {problem}")
    print(
        f"Checked {len(results)} problems against the mirror: {len(bad)} mismatch(es)."
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--dry-run", action="store_true", help="show changes, write nothing"
    )
    parser.add_argument(
        "--verify", action="store_true", help="check the catalog on the mirror"
    )
    args = parser.parse_args()
    if args.verify:
        verify()
    else:
        seed(args.dry_run)


if __name__ == "__main__":
    main()
