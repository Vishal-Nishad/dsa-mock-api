
import os
import sys
from html.parser import HTMLParser

import httpx
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("GROQ_API_KEY")
MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
API_URL = "https://api.groq.com/openai/v1/chat/completions"

if not API_KEY:
    raise RuntimeError("GROQ_API_KEY is missing from .env")


class PageTextExtractor(HTMLParser):
    """Extract readable text from HTML."""

    SKIP_TAGS = {"script", "style", "noscript", "svg"}

    def __init__(self):
        super().__init__()
        self.skip_depth = 0
        self.text_parts = []

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP_TAGS:
            self.skip_depth += 1

    def handle_endtag(self, tag):
        if tag in self.SKIP_TAGS and self.skip_depth > 0:
            self.skip_depth -= 1

    def handle_data(self, data):
        if not self.skip_depth:
            text = data.strip()
            if text:
                self.text_parts.append(text)


def call_groq(messages):
    """Send a chat completion request to Groq."""

    response = httpx.post(
        API_URL,
        headers={
            "Authorization": f"Bearer {API_KEY}",
            "Content-Type": "application/json",
        },
        json={
            "model": MODEL,
            "messages": messages,
            "temperature": 0,
            "max_tokens": 3000,
        },
        timeout=60,
    )

    if response.status_code != 200:
        raise RuntimeError(
            f"Groq API error ({response.status_code}): {response.text}"
        )

    data = response.json()
    return data["choices"][0]["message"]["content"]


def test_basic_api():
    print("\n--- TEST 1: Basic Groq API ---")
    print("Model:", MODEL)

    result = call_groq([
        {
            "role": "user",
            "content": "Reply with exactly: GROQ_API_WORKING",
        }
    ])

    print("Response:", result)

    if "GROQ_API_WORKING" not in result:
        raise RuntimeError("Groq responded, but the expected text was missing.")

    print("BASIC API: SUCCESS")



def fetch_page_text(url):
    """Fetch a public problem page, with a reader fallback."""

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 Chrome/120.0 Safari/537.36"
        )
    }

    print("\nTrying direct webpage access...")

    try:
        response = httpx.get(
            url,
            headers=headers,
            follow_redirects=True,
            timeout=30,
        )
        response.raise_for_status()

        parser = PageTextExtractor()
        parser.feed(response.text)
        page_text = "\n".join(parser.text_parts)

        if len(page_text) >= 100:
            print("Direct webpage access: SUCCESS")
            return page_text[:30000]

    except httpx.HTTPError as exc:
        print("Direct access failed:", exc)

    print("\nTrying Jina Reader fallback...")

    reader_url = f"https://r.jina.ai/{url}"

    response = httpx.get(
        reader_url,
        headers={"Accept": "text/plain"},
        timeout=60,
    )
    response.raise_for_status()

    page_text = response.text.strip()

    if len(page_text) < 100:
        raise RuntimeError("Reader returned insufficient webpage content.")

    print("Jina Reader access: SUCCESS")
    return page_text[:30000]



def test_problem_extraction(url):
    print("\n--- TEST 2: Problem Page Extraction ---")

    page_text = fetch_page_text(url)

    print(f"Extracted {len(page_text)} characters from webpage.")

    result = call_groq([
        {
            "role": "system",
            "content": (
                "You extract programming problem information from source text. "
                "Use only information explicitly present in the supplied text. "
                "Never invent problem details, constraints, or examples. "
                "Preserve mathematical notation exactly, including powers "
                "such as 10^4 and 10^9. "
                "If information is unavailable, write NOT FOUND."
            ),
        },
        {
            "role": "user",
            "content": (
                "Extract the following information from this webpage text:\n"
                "1. Problem title\n"
                "2. Problem description\n"
                "3. Constraints\n"
                "4. Every publicly displayed example input and output\n"
                "5. Example explanations, if available\n\n"
                "Clearly mark anything unavailable as NOT FOUND.\n\n"
                "WEBPAGE TEXT:\n"
                f"{page_text}"
            ),
        },
    ])

    print("\nGroq extraction response:\n")
    print(result)

    print("\nPROBLEM EXTRACTION: SUCCESS")


if __name__ == "__main__":
    question_url = (
        sys.argv[1]
        if len(sys.argv) > 1
        else "https://leetcode.com/problems/two-sum/description/"
    )

    try:
        test_basic_api()
        test_problem_extraction(question_url)

        print("\nALL TESTS COMPLETED SUCCESSFULLY")

    except Exception as exc:
        print("\nTEST FAILED")
        print(type(exc).__name__, str(exc))
