import pytest
from fastapi import HTTPException

# retrieve_question_details is bound at import time: conftest replaces
# importer.retrieve_question_details in every test to block live calls.
from dsa_mock_api.modules.questions.importer import (
    ImportedQuestion,
    _extract_json,
    normalize_problem_url,
)
from dsa_mock_api.modules.questions.importer import (
    fetch_code_signature as real_fetch_code_signature,
)
from dsa_mock_api.modules.questions.importer import (
    retrieve_question_details as real_retrieve_question_details,
)


def test_normalize_leetcode_description_url():
    assert normalize_problem_url(
        "https://leetcode.com/problems/two-sum/description/"
    ) == "https://leetcode.com/problems/two-sum/"


def test_extract_json_accepts_markdown_fence():
    assert _extract_json('```json\n{"title": "Two Sum"}\n```') == {
        "title": "Two Sum"
    }


def test_extract_json_rejects_invalid_response():
    with pytest.raises(HTTPException) as error:
        _extract_json("not json")
    assert error.value.status_code == 502


def test_imported_question_preserves_power_notation():
    question = ImportedQuestion(
        title="Two Sum",
        description="Problem statement",
        constraints=["2 <= nums.length <= 10^4", "-10^9 <= nums[i] <= 10^9"],
    )
    assert "10^4" in question.constraints[0]
    assert "10^9" in question.constraints[1]


# --- Page fetching (direct fetch, Jina Reader fallback) ----------------------

import httpx  # noqa: E402

from dsa_mock_api.modules.questions import importer  # noqa: E402

LEETCODE_SELECTED_HTML = """<html><body>
<title>Two Sum - LeetCode</title>
<div class="text-difficulty-easy">Easy</div>
<div data-track-load="description_content">
<p>Given an array of integers&#160;<code>nums</code> and an integer <code>target</code>.</p>
<pre><strong>Input:</strong> nums = [2,7,11,15], target = 9
<strong>Output:</strong> [0,1]</pre>
<ul><li><code>2 &lt;= nums.length &lt;= 10<sup>4</sup></code></li>
<li><code>-10<sup>9</sup> &lt;= nums[i] &lt;= 10<sup>9</sup></code></li></ul>
</div></body></html>"""  # noqa: E501


class FakeResponse:
    def __init__(self, text, status_code=200, url="https://example.test"):
        self.text = text
        self.status_code = status_code
        self._url = url

    def raise_for_status(self):
        if self.status_code >= 400:
            request = httpx.Request("GET", self._url)
            raise httpx.HTTPStatusError(
                "error",
                request=request,
                response=httpx.Response(self.status_code, request=request),
            )


def test_parser_keeps_exponents_and_inline_text():
    parser = importer.ProblemPageParser()
    parser.feed(LEETCODE_SELECTED_HTML)
    text = parser.get_content()

    assert "2 <= nums.length <= 10^4" in text
    assert "-10^9 <= nums[i] <= 10^9" in text
    assert "Given an array of integers nums and an integer target." in text
    assert "Input: nums = [2,7,11,15], target = 9" in text


def test_leetcode_goes_straight_to_reader_with_selector(monkeypatch):
    requests = []

    def fake_get(url, headers=None, timeout=None):
        requests.append((url, headers))
        return FakeResponse(LEETCODE_SELECTED_HTML)

    def direct_fetch_not_allowed(url):
        raise AssertionError("LeetCode must not be fetched directly")

    monkeypatch.setattr(importer.httpx, "get", fake_get)
    monkeypatch.setattr(importer, "_fetch_direct", direct_fetch_not_allowed)

    content = importer.fetch_problem_page("https://leetcode.com/problems/two-sum/")

    url, headers = requests[0]
    assert url == "https://r.jina.ai/https://leetcode.com/problems/two-sum/description/"
    assert headers["X-Return-Format"] == "html"
    assert "description_content" in headers["X-Target-Selector"]
    assert "10^4" in content


def test_falls_back_to_reader_when_direct_fetch_is_unusable(monkeypatch):
    monkeypatch.setattr(importer, "_fetch_direct", lambda url: None)
    monkeypatch.setattr(
        importer.httpx,
        "get",
        lambda url, headers=None, timeout=None: FakeResponse("Problem text " * 20),
    )

    content = importer.fetch_problem_page("https://www.geeksforgeeks.org/problems/x/1")

    assert content.startswith("PAGE TEXT:\nProblem text")


def test_direct_fetch_is_used_when_it_works(monkeypatch):
    monkeypatch.setattr(importer, "_fetch_direct", lambda url: "PAGE TEXT:\ndirect")

    def reader_not_allowed(*args, **kwargs):
        raise AssertionError("Reader must not be used when direct fetch works")

    monkeypatch.setattr(importer, "_fetch_via_reader", reader_not_allowed)

    url = "https://www.geeksforgeeks.org/problems/x/1"
    assert importer.fetch_problem_page(url) == "PAGE TEXT:\ndirect"


def test_page_text_is_capped_for_groq_token_limit(monkeypatch):
    monkeypatch.setattr(importer, "_fetch_direct", lambda url: "x" * 50_000)
    monkeypatch.setattr(importer.settings, "QUESTION_IMPORT_MAX_PAGE_CHARS", 1000)

    assert len(importer.fetch_problem_page("https://example.com/problem")) == 1000


def test_reader_rate_limit_returns_clear_error(monkeypatch):
    monkeypatch.setattr(importer, "_fetch_direct", lambda url: None)
    monkeypatch.setattr(
        importer.httpx,
        "get",
        lambda url, headers=None, timeout=None: FakeResponse("", status_code=429),
    )

    with pytest.raises(HTTPException) as error:
        importer.fetch_problem_page("https://example.com/problem")

    assert error.value.status_code == 502
    assert "rate limit" in error.value.detail


def test_gfg_problem_is_read_from_embedded_page_data():
    import json

    data = {
        "props": {"pageProps": {"initialState": {"problemData": {"allData": {
            "probData": {
                "problem_name": "Indexes of Subarray Sum",
                "difficulty": "Medium",
                "problem_question": (
                    "<p>Given an array <strong>arr[]</strong>.</p>"
                    "<pre><strong>Input: </strong>arr[] = [1, 2, 3], target = 3\n"
                    "<strong>Output: </strong>[1, 2]</pre>"
                ),
                "constraints_display": "1 ≤ arr.size() ≤ 10^6",
            }
        }}}}}
    }
    html = (
        "<html><body><nav>Courses</nav>"
        '<script id="__NEXT_DATA__" type="application/json">'
        f"{json.dumps(data)}</script>"
        "</body></html>"
    )

    content = importer._extract_gfg_problem(html)

    assert "TITLE: Indexes of Subarray Sum" in content
    assert "DIFFICULTY: Medium" in content
    assert "Input: arr[] = [1, 2, 3], target = 3" in content
    assert "1 ≤ arr.size() ≤ 10^6" in content
    assert "Courses" not in content


def test_non_gfg_page_is_not_treated_as_gfg():
    assert importer._extract_gfg_problem("<html><body><p>Hi</p></body></html>") is None


def test_parser_ignores_non_json_ld_scripts():
    parser = importer.ProblemPageParser()
    parser.feed(
        '<p>Visible</p><script>var app = {"huge": "bundle"};</script>'
        '<script type="application/ld+json">{"@type": "Thing"}</script>'
    )

    assert parser.get_content() == "Visible"
    assert parser.json_ld == ['{"@type": "Thing"}']


CHALLENGE_HTML = (
    "<html><head></head><body><title>Just a moment...</title></body></html>"
    + " " * 200
)


def test_reader_retries_past_cloudflare_challenge(monkeypatch):
    responses = [CHALLENGE_HTML, CHALLENGE_HTML, LEETCODE_SELECTED_HTML]
    requests = []

    def fake_get(url, headers=None, timeout=None):
        requests.append(headers)
        return FakeResponse(responses.pop(0))

    monkeypatch.setattr(importer.httpx, "get", fake_get)

    content = importer.fetch_problem_page("https://leetcode.com/problems/two-sum/")

    assert "10^4" in content
    assert len(requests) == 3
    assert requests[1]["X-No-Cache"] == "true"


def test_reader_falls_back_to_plain_text_when_html_is_blocked(monkeypatch):
    plain = "Two Sum. Constraints: 2 <= nums.length <= 104 " * 5
    responses = [CHALLENGE_HTML, CHALLENGE_HTML, CHALLENGE_HTML, plain]
    requests = []

    def fake_get(url, headers=None, timeout=None):
        requests.append(headers)
        return FakeResponse(responses.pop(0))

    monkeypatch.setattr(importer.httpx, "get", fake_get)

    content = importer.fetch_problem_page("https://leetcode.com/problems/two-sum/")

    assert content.startswith("PAGE TEXT:\nTwo Sum.")
    assert "X-Target-Selector" not in requests[-1]


def test_reader_gives_clear_error_when_every_attempt_is_blocked(monkeypatch):
    monkeypatch.setattr(
        importer.httpx,
        "get",
        lambda url, headers=None, timeout=None: FakeResponse(CHALLENGE_HTML),
    )

    with pytest.raises(HTTPException) as error:
        importer.fetch_problem_page("https://leetcode.com/problems/two-sum/")

    assert error.value.status_code == 502
    assert "blocked" in error.value.detail


MIRROR_HTML = """<html><body><nav>site navigation</nav>
<!-- problem:start --><h1 id=1-two-sum>
<a href=https://leetcode.com/problems/two-sum>1. Two Sum</a></h1>
<p class=lc-badges><span class=lc-badge__label>Difficulty</span>
<span class=lc-badge__value>Easy</span></p>
<h2 id=description>Description</h2> <!-- description:start -->
<p>Given an array of integers <code>nums</code> and an integer <code>target</code>,
return indices of the two numbers such that they add up to target.</p>
<p><strong class=example>Example 1:</strong></p>
<pre><strong>Input:</strong> nums = [2,7,11,15], target = 9
<strong>Output:</strong> [0,1]</pre>
<p><strong>Constraints:</strong></p>
<ul><li><code>2 &lt;= nums.length &lt;= 10<sup>4</sup></code></li></ul>
<!-- description:end --><h2 id=solutions>Solutions</h2><pre>class Solution: ...</pre>
<!-- problem:end --></body></html>"""


def test_leetcode_mirror_is_used_first_when_number_is_known(monkeypatch):
    requested = []

    def fake_get(url, headers=None, timeout=None, follow_redirects=False):
        requested.append(url)
        return FakeResponse(MIRROR_HTML)

    monkeypatch.setattr(importer.httpx, "get", fake_get)

    content = importer.fetch_problem_page(
        "https://leetcode.com/problems/two-sum/", leetcode_id=1
    )

    assert requested == ["https://leetcode.doocs.org/en/lc/1/"]
    assert "Example 1" in content and "10^4" in content and "Easy" in content
    assert "class Solution" not in content and "site navigation" not in content


def test_leetcode_mirror_for_a_different_problem_is_ignored(monkeypatch):
    requested = []

    def fake_get(url, headers=None, timeout=None, follow_redirects=False):
        requested.append(url)
        if "doocs" in url:
            return FakeResponse(MIRROR_HTML)  # links to two-sum
        return FakeResponse(LEETCODE_SELECTED_HTML)

    monkeypatch.setattr(importer.httpx, "get", fake_get)

    importer.fetch_problem_page(
        "https://leetcode.com/problems/three-sum/", leetcode_id=1
    )

    assert "r.jina.ai" in requested[1]


def test_leetcode_mirror_failure_falls_back_to_reader(monkeypatch):
    requested = []

    def fake_get(url, headers=None, timeout=None, follow_redirects=False):
        requested.append(url)
        if "doocs" in url:
            return FakeResponse("not found", status_code=404)
        return FakeResponse(LEETCODE_SELECTED_HTML)

    monkeypatch.setattr(importer.httpx, "get", fake_get)

    content = importer.fetch_problem_page(
        "https://leetcode.com/problems/two-sum/", leetcode_id=1
    )

    assert "10^4" in content
    assert "r.jina.ai" in requested[1]


def test_groq_413_is_reported_as_retry_later(monkeypatch):
    monkeypatch.setattr(importer.settings, "GROQ_API_KEY", "test-key")
    monkeypatch.setattr(
        importer, "fetch_problem_page", lambda url, leetcode_id=None: "PAGE TEXT:\nx"
    )
    monkeypatch.setattr(
        importer.httpx,
        "post",
        lambda *args, **kwargs: FakeResponse("too large", status_code=413),
    )

    with pytest.raises(HTTPException) as error:
        real_retrieve_question_details("https://leetcode.com/problems/two-sum/")

    assert error.value.status_code == 429
    assert "minute" in error.value.detail


MIRROR_WITH_SOLUTION = MIRROR_HTML.replace(
    "<!-- problem:end -->",
    "<!-- solution:start --><td class=code><div><pre><span></span><code>"
    "<span class=k>class</span> <span class=nc>Solution</span>:\n"
    "    <span class=k>def</span> twoSum(self, nums: list[int], target: int)"
    " -&gt; list[int]:\n        <span class=k>return</span> []\n"
    "</code></pre></div></td><!-- solution:end --><!-- problem:end -->",
)


def test_code_signature_is_read_from_mirror_python_solution(monkeypatch):
    monkeypatch.setattr(
        importer.httpx,
        "get",
        lambda url, headers=None, timeout=None, follow_redirects=False: FakeResponse(
            MIRROR_WITH_SOLUTION
        ),
    )

    signature = real_fetch_code_signature(
        "https://leetcode.com/problems/two-sum/", 1
    )

    assert signature == {
        "method": "twoSum",
        "params": [
            {"name": "nums", "type": "list[int]"},
            {"name": "target", "type": "int"},
        ],
        "returns": "list[int]",
    }
