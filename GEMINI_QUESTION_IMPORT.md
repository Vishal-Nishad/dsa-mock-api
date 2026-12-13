# Gemini question import

This patch adds two admin-only backend endpoints. It uses the existing `questions`
and `question_test_cases` tables; no database migration is required.

## Configure

Keep the key in the backend `.env` only:

```env
GEMINI_API_KEY=your_google_ai_studio_key
GEMINI_MODEL=gemini-3.5-flash-lite
```

Install the SDK in the backend virtual environment:

```powershell
python -m pip install google-genai
```

Do not enable Google Cloud billing or add a payment method for this integration.
The API call uses Gemini URL Context only; it does not use Search grounding.

## Create a question directly from a URL

`POST /api/v1/questions/import` (ADMIN with `questions:create`)

```json
{
  "problem_url": "https://leetcode.com/problems/two-sum/description/",
  "topic_id": 1,
  "leetcode_id": 1,
  "is_blind_75": true,
  "is_top_150": true
}
```

The backend normalizes LeetCode `/description/` URLs, asks Gemini to extract the
page's title, description, constraints, difficulty, and publicly displayed
examples, then stores the question and sample cases in PostgreSQL.

## Refresh an existing question

`POST /api/v1/questions/{question_id}/import-details`
(ADMIN with `questions:update`). The existing question must have `problem_url`.

The refresh replaces its public sample cases only when Gemini returns at least one
example. Other test cases are left untouched. Imported examples are always stored
as `is_sample=true`, `is_hidden=false`; this integration does not create hidden tests.

## Important

- Extraction is limited to what URL Context can access on the supplied page.
- The importer asks Gemini not to invent examples and to preserve powers such as
  `10^4` and `10^9`. Always review mathematical constraints and examples against
  the original page; model extraction is not guaranteed to be exact.
- A question is not created if Gemini cannot return a recognized difficulty.
- The returned question response includes the existing public sample test-case
  fields. The schema currently has no dedicated field for example explanations
  or image assets, so those are not persisted by this patch.
