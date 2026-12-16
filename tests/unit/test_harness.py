"""LeetCode-style signatures, starter code and drivers (runs Python locally)."""

import subprocess
import sys

from dsa_mock_api.common.enums import ProgrammingLanguage
from dsa_mock_api.modules.submissions.harness import (
    normalize_type,
    signature_from_python,
    starter_code,
    uses_harness,
    wrap_source,
)

MERGE = """# Definition for singly-linked list.
# class ListNode: ...
class Solution:
    def mergeTwoLists(
        self, list1: Optional[ListNode], list2: Optional[ListNode]
    ) -> Optional[ListNode]:
        dummy = cur = ListNode()
        while list1 and list2:
            if list1.val <= list2.val:
                cur.next, list1 = list1, list1.next
            else:
                cur.next, list2 = list2, list2.next
            cur = cur.next
        cur.next = list1 or list2
        return dummy.next
"""

LEVEL_ORDER = """class Solution:
    def levelOrder(self, root: Optional[TreeNode]) -> list[list[int]]:
        out, level = [], [root] if root else []
        while level:
            out.append([n.val for n in level])
            level = [c for n in level for c in (n.left, n.right) if c]
        return out
"""


def run_python(code: str, stdin: str) -> str:
    result = subprocess.run(
        [sys.executable, "-c", code],
        input=stdin,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 0, result.stderr
    return result.stdout.strip()


def test_signature_from_python_reads_types():
    assert signature_from_python(MERGE) == {
        "method": "mergeTwoLists",
        "params": [
            {"name": "list1", "type": "ListNode"},
            {"name": "list2", "type": "ListNode"},
        ],
        "returns": "ListNode",
    }


def test_unsupported_signatures_keep_stdin_mode():
    design = "class MinStack:\n    def push(self, val: int) -> None:\n        pass\n"
    graph = (
        "class Solution:\n"
        "    def cloneGraph(self, node: Optional['Node']) -> Optional['Node']:\n"
        "        pass\n"
    )
    assert signature_from_python(design) is None
    assert signature_from_python(graph) is None
    assert normalize_type("List[List[str]]") == "list[list[str]]"
    assert normalize_type("Dict[int, int]") is None


def test_starter_code_matches_leetcode_style():
    code = starter_code(signature_from_python(MERGE))
    assert "# class ListNode:" in code["python"]
    assert (
        "def mergeTwoLists(self, list1: Optional[ListNode], "
        "list2: Optional[ListNode]) -> Optional[ListNode]:"
    ) in code["python"]
    assert "var mergeTwoLists = function(list1, list2) {" in code["javascript"]
    assert "@return {ListNode | null}" in code["javascript"]


def test_python_driver_builds_lists_and_trees():
    merge = wrap_source(
        ProgrammingLanguage.PYTHON, MERGE, signature_from_python(MERGE)
    )
    assert run_python(merge, "list1 = [1,2,4], list2 = [1,3,4]") == "[1,1,2,3,4,4]"

    level = wrap_source(
        ProgrammingLanguage.PYTHON, LEVEL_ORDER, signature_from_python(LEVEL_ORDER)
    )
    assert run_python(level, "root = [3,9,20,null,null,15,7]") == "[[3],[9,20],[15,7]]"
    # One value per line (LeetCode's raw test-case format) also works.
    assert run_python(level, "[1,2]") == "[[1],[2]]"


def test_python_driver_formats_like_leetcode():
    code = (
        "class Solution:\n"
        "    def f(self, nums: List[int], k: int) -> float:\n"
        "        return sum(nums) / k\n"
    )
    wrapped = wrap_source(ProgrammingLanguage.PYTHON, code, signature_from_python(code))
    assert run_python(wrapped, "nums = [1,2,3], k = 2") == "3.00000"

    in_place = (
        "class Solution:\n"
        "    def reverse(self, s: List[str]) -> None:\n"
        "        s.reverse()\n"
    )
    wrapped = wrap_source(
        ProgrammingLanguage.PYTHON, in_place, signature_from_python(in_place)
    )
    assert run_python(wrapped, 's = ["h","i"]') == '["i","h"]'


def test_only_leetcode_style_code_is_wrapped():
    signature = signature_from_python(MERGE)
    assert uses_harness(ProgrammingLanguage.PYTHON, MERGE, signature)
    assert not uses_harness(
        ProgrammingLanguage.PYTHON, "print(input()[::-1])", signature
    )
    assert not uses_harness(ProgrammingLanguage.JAVA, "class Solution {}", signature)
    assert not uses_harness(ProgrammingLanguage.PYTHON, MERGE, None)


def test_python_driver_handles_cycles_page_junk_and_any_order():
    from dsa_mock_api.modules.submissions.harness import (
        answer_order_is_free,
        canonical_expected_output,
    )

    has_cycle = (
        "class Solution:\n"
        "    def hasCycle(self, head: Optional[ListNode]) -> bool:\n"
        "        slow = fast = head\n"
        "        while fast and fast.next:\n"
        "            slow, fast = slow.next, fast.next.next\n"
        "            if slow is fast:\n"
        "                return True\n"
        "        return False\n"
    )
    wrapped = wrap_source(
        ProgrammingLanguage.PYTHON, has_cycle, signature_from_python(has_cycle)
    )
    assert run_python(wrapped, "head = [3,2,0,-4], pos = 1") == "true"
    assert run_python(wrapped, "head = [1], pos = -1") == "false"

    max_product = (
        "class Solution:\n"
        "    def maxProduct(self, nums: List[int]) -> int:\n"
        "        return max(nums)\n"
    )
    wrapped = wrap_source(
        ProgrammingLanguage.PYTHON, max_product, signature_from_python(max_product)
    )
    # Text scraped from the page before the input is ignored.
    assert run_python(wrapped, "OriginalC++ nums = [2,3,-2,4]") == "4"

    group = (
        "class Solution:\n"
        "    def groupAnagrams(self, strs: List[str]) -> List[List[str]]:\n"
        "        return [['tan', 'nat'], ['bat']]\n"
    )
    signature = {**signature_from_python(group), "unordered": True}
    wrapped = wrap_source(ProgrammingLanguage.PYTHON, group, signature)
    expected = canonical_expected_output('[["bat"],["nat","tan"]]')
    assert run_python(wrapped, 'strs = ["bat","tan","nat"]') == expected
    assert answer_order_is_free("You can return the answer in any order.")
    assert answer_order_is_free("The solution set must not contain duplicates.")
    assert not answer_order_is_free("Return the list sorted in ascending order.")
