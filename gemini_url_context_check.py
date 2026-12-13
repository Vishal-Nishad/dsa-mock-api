
import os
import sys

from dotenv import load_dotenv
from google import genai

load_dotenv()

API_KEY = os.getenv("GEMINI_API_KEY")
MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")

if not API_KEY:
    raise RuntimeError("GEMINI_API_KEY is missing from .env")

client = genai.Client(api_key=API_KEY)


def test_basic_api():
    print("\n--- TEST 1: Basic Gemini API ---")

    response = client.models.generate_content(
        model=MODEL,
        contents="Reply with exactly: GEMINI_API_WORKING",
    )

    print("Response:", response.text)
    print("BASIC API: SUCCESS")


def test_url_context(url):
    print("\n--- TEST 2: URL Context ---")
    print("Testing URL:", url)

    interaction = client.interactions.create(
        model=MODEL,
        input=(
            "Read this programming problem page: "
            f"{url}\n\n"
            "Extract the following information strictly from the page:\n"
            "1. Problem title\n"
            "2. Problem description\n"
            "3. Constraints\n"
            "4. Every publicly displayed example input and output\n"
            "5. Explanation for each example, if available\n\n"
            "Do not invent missing information. Clearly say NOT FOUND "
            "for anything unavailable on the page."
        ),
        tools=[{"type": "url_context"}],
        store=False,
    )

    print("\nGemini response:")
    print(interaction.output_text)

    print("\nURL retrieval details:")
    for step in interaction.steps:
        if step.type == "url_context_result":
            print(step)


if __name__ == "__main__":
    question_url = (
        sys.argv[1]
        if len(sys.argv) > 1
        else "https://leetcode.com/problems/two-sum/description/"
    )

    try:
        test_basic_api()
        test_url_context(question_url)

        print("\nALL TESTS COMPLETED")

    except Exception as exc:
        print("\nTEST FAILED")
        print(type(exc).__name__, str(exc))
