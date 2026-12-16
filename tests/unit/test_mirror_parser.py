"""The LeetCode mirror parser reads statements and examples without AI."""

from dsa_mock_api.modules.questions import importer
from dsa_mock_api.modules.questions.mirror_parser import parse_mirror_problem


def page(title: str, slug: str, body: str, difficulty: str = "Medium") -> str:
    return (
        "<html><body><!-- problem:start -->"
        f"<h1 id=x><a href=https://leetcode.com/problems/{slug}>{title}</a></h1>"
        "<p class=lc-badges><span class=lc-badge><span class=lc-badge__label>Difficulty"
        f"</span><span class=lc-badge__value>{difficulty}</span></span></p>"
        "<h2 id=description>Description</h2>"
        f"<!-- description:start -->{body}<!-- description:end -->"
        "<h2>Solutions</h2></body></html>"
    )


PRE_STYLE = page(
    "50. Pow(x, n)",
    "powx-n",
    "<p>Implement <code>pow(x, n)</code>, which calculates <code>x</code> raised to "
    "the power <code>n</code> (i.e., <code>x<sup>n</sup></code>).</p>"
    "<p>&nbsp;</p>"
    # Zero-width spaces before the heading, as on some mirror pages.
    "<p><strong class=example>​​Example 1:</strong></p>"
    "<pre><strong>Input:</strong> x = 2.00000, n = 10\n"
    "<strong>Output:</strong> 1024.00000\n</pre>"
    "<p><strong class=example>Example 2:</strong></p>"
    "<img src=x.png>"
    "<pre><strong>Input:</strong> x = 2.00000, n = -2\n"
    "<strong>Output:</strong> 0.25000\n"
    "<strong>Explanation:</strong> 2<sup>-2</sup> = 1/2<sup>2</sup>"
    " = 1/4 = 0.25\n</pre>"
    "<p>&nbsp;</p><p><strong>Constraints:</strong></p>"
    "<ul><li><code>-100.0 &lt; x &lt; 100.0</code></li>"
    "<li><code>-2<sup>31</sup> &lt;= n &lt;= 2<sup>31</sup>-1</code></li></ul>",
)

PARAGRAPH_STYLE = page(
    "1. Two Sum",
    "two-sum",
    "<p>Return <em>indices of the two numbers</em> that add up to "
    "<code>target</code>.</p>"
    "<p>You may assume that each input has <strong><em>exactly</em> one "
    "solution</strong>.</p>"
    "<p><strong>Example 1:</strong></p>"
    "<p><strong>Input:</strong> <code>nums = [2,7,11,15], target = 9</code></p>"
    "<p><strong>Output:</strong> <code>[0,1]</code></p>"
    "<p><strong>Explanation:</strong></p>"
    "<p>The sum of <code>nums[0]</code> and <code>nums[1]</code> is 9.</p>"
    "<p><strong>Example 2:</strong></p>"
    "<p><strong>Input:</strong> <code>nums = [3,3], target = 6</code></p>"
    "<p><strong>Output:</strong> <code>[0,1]</code></p>"
    "<p><strong>Constraints:</strong></p>"
    "<ul><li><code>2 &lt;= nums.length &lt;= 10<sup>4</sup></code></li></ul>"
    "<p><strong>Follow-up:</strong> Can you do better than "
    "<code>O(n<sup>2</sup>)</code>?</p>",
    difficulty="Easy",
)

EXAMPLE_BLOCK_STYLE = page(
    "252. Meeting Rooms \U0001f512",
    "meeting-rooms",
    "<p>Determine if a person could attend all meetings.</p>"
    "<p><strong class=example>Example 1:</strong></p>"
    "<div class=example-block><p><strong>Input:</strong> "
    "<span class=example-io>intervals = [[0,30],[5,10],[15,20]]</span></p>"
    "<p><strong>Output:</strong> <span class=example-io>false</span></p></div>"
    "<p><strong>Constraints:</strong></p>"
    "<ul><li><code>0 &lt;= intervals.length</code></li></ul>",
    difficulty="Easy",
)

DESIGN_STYLE = page(
    "155. Min Stack",
    "min-stack",
    "<p>Implement the <code>MinStack</code> class:</p>"
    "<ul><li><code>MinStack()</code> initializes the stack object.</li>"
    "<li><code>int getMin()</code> retrieves the minimum element.</li></ul>"
    "<p><strong class=example>Example 1:</strong></p>"
    "<pre><strong>Input</strong>\n"
    '["MinStack","push","getMin"]\n[[],[-2],[]]\n\n'
    "<strong>Output</strong>\n[null,null,-2]\n\n"
    "<strong>Explanation</strong>\nMinStack minStack = new MinStack();\n</pre>"
    "<p><strong>Constraints:</strong></p>"
    "<ul><li>At most <code>3 * 10<sup>4</sup></code> calls.</li></ul>",
)


def test_pre_examples_superscripts_and_zero_width_headings():
    parsed = parse_mirror_problem(PRE_STYLE)

    assert parsed["title"] == "Pow(x, n)"
    assert parsed["difficulty"] == "MEDIUM"
    assert parsed["description"] == (
        "Implement `pow(x, n)`, which calculates `x` raised to the power `n` "
        "(i.e., `x^n`)."
    )
    assert parsed["constraints"] == ["-100.0 < x < 100.0", "-2^31 <= n <= 2^31-1"]
    assert parsed["examples"] == [
        {"input": "x = 2.00000, n = 10", "output": "1024.00000", "explanation": None},
        {
            "input": "x = 2.00000, n = -2",
            "output": "0.25000",
            "explanation": "2^-2 = 1/2^2 = 1/4 = 0.25",
        },
    ]


def test_paragraph_examples_and_follow_up():
    parsed = parse_mirror_problem(PARAGRAPH_STYLE)

    assert parsed["title"] == "Two Sum"
    assert parsed["difficulty"] == "EASY"
    assert [(e["input"], e["output"]) for e in parsed["examples"]] == [
        ("nums = [2,7,11,15], target = 9", "[0,1]"),
        ("nums = [3,3], target = 6", "[0,1]"),
    ]
    assert (
        parsed["examples"][0]["explanation"] == "The sum of nums[0] and nums[1] is 9."
    )
    assert parsed["constraints"] == ["2 <= nums.length <= 10^4"]
    assert "**exactly one solution**" in parsed["description"]
    assert parsed["description"].endswith(
        "**Follow-up:** Can you do better than `O(n^2)`?"
    )


def test_example_blocks_and_premium_title():
    parsed = parse_mirror_problem(EXAMPLE_BLOCK_STYLE)

    assert parsed["title"] == "Meeting Rooms"
    assert parsed["examples"] == [
        {
            "input": "intervals = [[0,30],[5,10],[15,20]]",
            "output": "false",
            "explanation": None,
        }
    ]


def test_design_problem_keeps_multiline_input_and_lists():
    parsed = parse_mirror_problem(DESIGN_STYLE)

    assert parsed["description"] == (
        "Implement the `MinStack` class:\n\n"
        "- `MinStack()` initializes the stack object.\n"
        "- `int getMin()` retrieves the minimum element."
    )
    assert (
        parsed["examples"][0]["input"] == '["MinStack","push","getMin"]\n[[],[-2],[]]'
    )
    assert parsed["examples"][0]["output"] == "[null,null,-2]"
    assert parsed["constraints"] == ["At most 3 * 10^4 calls."]


def test_unexpected_page_returns_none():
    assert parse_mirror_problem("<html>nothing here</html>") is None


def test_leetcode_import_uses_the_mirror_without_groq(monkeypatch):
    monkeypatch.setattr(importer, "_mirror_page", lambda url, leetcode_id: PRE_STYLE)
    monkeypatch.setattr(importer.settings, "GROQ_API_KEY", "")

    details = importer._details_from_mirror("https://leetcode.com/problems/powx-n/", 50)

    assert details is not None
    assert details.title == "Pow(x, n)"
    assert len(details.examples) == 2


def test_other_sites_do_not_use_the_mirror(monkeypatch):
    monkeypatch.setattr(importer, "_mirror_page", lambda url, leetcode_id: PRE_STYLE)

    url = "https://www.geeksforgeeks.org/problems/two-sum/1"
    assert importer._details_from_mirror(url, 1) is None
