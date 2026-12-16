"""Manually check question import against live sources (Jina Reader + Groq).

Runs the exact code path the API uses when a question is opened for the first
time, but prints the result instead of saving it. Nothing is written to the
database.

Usage (from the project root, with GROQ_API_KEY set in .env):

    uv run python scripts/check_question_import.py
    uv run python scripts/check_question_import.py <problem-url> [<problem-url> ...]

Each URL costs one Groq request (free tier: 1,000/day, 8K tokens/minute) and,
for LeetCode, one Jina Reader request (20/minute without a key).
"""

import sys
import time

from dsa_mock_api.core.config import settings
from dsa_mock_api.modules.questions import importer

DEFAULT_URLS = [
    "https://leetcode.com/problems/two-sum/description/",
    "https://www.geeksforgeeks.org/problems/subarray-with-given-sum-1587115621/1",
]


def check(url: str) -> bool:
    print(f"\n=== {url}")
    normalized = importer.normalize_problem_url(url)

    started = time.monotonic()
    page = importer.fetch_problem_page(normalized)
    print(f"Fetched {len(page)} chars in {time.monotonic() - started:.1f}s")

    # Reuse the fetched page instead of downloading it a second time.
    original_fetch = importer.fetch_problem_page
    importer.fetch_problem_page = lambda _url: page
    try:
        started = time.monotonic()
        question = importer.retrieve_question_details(normalized)
    finally:
        importer.fetch_problem_page = original_fetch
    print(f"Groq extraction took {time.monotonic() - started:.1f}s")

    print(f"Title:       {question.title}")
    print(f"Difficulty:  {question.difficulty}")
    print("Constraints:")
    for item in question.constraints or ["(none)"]:
        print(f"  - {item}")
    print(f"Examples ({len(question.examples)}):")
    for number, example in enumerate(question.examples, start=1):
        print(f"  {number}. input:  {example.input!r}")
        print(f"     output: {example.output!r}")
    return True


def main() -> int:
    if not settings.GROQ_API_KEY:
        print("GROQ_API_KEY is missing from .env")
        return 1

    urls = sys.argv[1:] or DEFAULT_URLS
    failures = 0
    for index, url in enumerate(urls):
        if index:
            time.sleep(5)  # stay well inside Groq's per-minute token limit
        try:
            check(url)
        except Exception as exc:  # report and continue with the next URL
            failures += 1
            print(f"FAILED: {getattr(exc, 'detail', exc)}")

    print(f"\n{len(urls) - failures}/{len(urls)} imports succeeded")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
