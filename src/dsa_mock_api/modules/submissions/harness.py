# ruff: noqa: E501  (the JavaScript driver below is embedded source code)
"""LeetCode-style solutions: starter code and the driver that runs them.

A question with a `code_signature` (taken from the source's Python solution, see
`signature_from_python`) shows starter code such as

    class Solution:
        def twoSum(self, nums: List[int], target: int) -> List[int]:

and Run/Submit wrap the user's code in a driver. The driver reads the test
input from stdin (`nums = [2,7,11,15], target = 9`, or one value per line),
builds ListNode/TreeNode values, calls the method and prints the result the way
LeetCode shows it (`[0,1]`, `true`, `"abc"`, `2.00000`), so the existing
expected outputs match.

Supported: Python and JavaScript; parameter and return types made of int,
float, bool, str, lists of those, ListNode and TreeNode. Anything else (design
problems such as MinStack, custom Node classes) has no signature, and the
question keeps the plain stdin/stdout mode.
"""

from __future__ import annotations

import ast
import json
import re

from dsa_mock_api.common.enums import ProgrammingLanguage

HARNESS_LANGUAGES = {ProgrammingLanguage.PYTHON, ProgrammingLanguage.JAVASCRIPT}

_SCALARS = {"int", "float", "bool", "str"}


def normalize_type(annotation: str) -> str | None:
    """Map a Python annotation to a supported type string, or None."""
    text = annotation.replace(" ", "").replace("typing.", "")
    text = text.replace("List[", "list[").strip("'\"")
    optional = re.fullmatch(r"Optional\[(.+)\]", text)
    if optional:
        text = optional.group(1).strip("'\"")
    if text == "None":
        return "void"
    if text in _SCALARS or text in {"ListNode", "TreeNode"}:
        return text
    inner = re.fullmatch(r"list\[(.+)\]", text)
    if inner:
        item = normalize_type(inner.group(1))
        if item in (None, "void"):
            return None
        return f"list[{item}]"
    return None


def signature_from_python(code: str) -> dict | None:
    """Read `class Solution`'s method signature from Python solution code."""
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return None
    solution = next(
        (
            node
            for node in tree.body
            if isinstance(node, ast.ClassDef) and node.name == "Solution"
        ),
        None,
    )
    if solution is None:
        return None
    method = next(
        (
            node
            for node in solution.body
            if isinstance(node, ast.FunctionDef) and not node.name.startswith("_")
        ),
        None,
    )
    if method is None or method.args.vararg or method.args.kwarg:
        return None

    params = []
    for arg in method.args.args[1:]:  # skip self
        if arg.annotation is None:
            return None
        param_type = normalize_type(ast.unparse(arg.annotation))
        if param_type in (None, "void"):
            return None
        params.append({"name": arg.arg, "type": param_type})
    if not params:
        return None

    returns = (
        normalize_type(ast.unparse(method.returns)) if method.returns else "void"
    )
    if returns is None:
        return None
    return {"method": method.name, "params": params, "returns": returns}


# --------------------------------------------------------------------------
# Starter code
# --------------------------------------------------------------------------

_PY_LIST_NODE = """# Definition for singly-linked list.
# class ListNode:
#     def __init__(self, val=0, next=None):
#         self.val = val
#         self.next = next
"""
_PY_TREE_NODE = """# Definition for a binary tree node.
# class TreeNode:
#     def __init__(self, val=0, left=None, right=None):
#         self.val = val
#         self.left = left
#         self.right = right
"""
_JS_LIST_NODE = """/**
 * Definition for singly-linked list.
 * function ListNode(val, next) {
 *     this.val = (val===undefined ? 0 : val)
 *     this.next = (next===undefined ? null : next)
 * }
 */
"""
_JS_TREE_NODE = """/**
 * Definition for a binary tree node.
 * function TreeNode(val, left, right) {
 *     this.val = (val===undefined ? 0 : val)
 *     this.left = (left===undefined ? null : left)
 *     this.right = (right===undefined ? null : right)
 * }
 */
"""


def _uses(signature: dict, name: str) -> bool:
    types = [p["type"] for p in signature["params"]] + [signature["returns"]]
    return any(name in t for t in types)


def _python_type(t: str) -> str:
    if t == "void":
        return "None"
    if t in ("ListNode", "TreeNode"):
        return f"Optional[{t}]"
    inner = re.fullmatch(r"list\[(.+)\]", t)
    if inner:
        return f"List[{_python_type(inner.group(1))}]"
    return t


def _js_type(t: str) -> str:
    if t in ("int", "float"):
        return "number"
    if t == "bool":
        return "boolean"
    if t == "str":
        return "string"
    if t == "void":
        return "void"
    inner = re.fullmatch(r"list\[(.+)\]", t)
    if inner:
        return f"{_js_type(inner.group(1))}[]"
    return f"{t} | null" if t in ("ListNode", "TreeNode") else t


def starter_code(signature: dict) -> dict[str, str]:
    """LeetCode-style starter code for every language with a driver."""
    method = signature["method"]
    params = signature["params"]
    returns = signature["returns"]

    py_header = (_PY_LIST_NODE if _uses(signature, "ListNode") else "") + (
        _PY_TREE_NODE if _uses(signature, "TreeNode") else ""
    )
    py_args = ", ".join(f"{p['name']}: {_python_type(p['type'])}" for p in params)
    python = (
        f"{py_header}class Solution:\n"
        f"    def {method}(self, {py_args}) -> {_python_type(returns)}:\n"
        "        \n"
    )

    js_header = (_JS_LIST_NODE if _uses(signature, "ListNode") else "") + (
        _JS_TREE_NODE if _uses(signature, "TreeNode") else ""
    )
    js_doc = "".join(
        f" * @param {{{_js_type(p['type'])}}} {p['name']}\n" for p in params
    )
    js_return = (
        " * @return {void} Do not return anything, modify "
        f"{params[0]['name']} in-place instead.\n"
        if returns == "void"
        else f" * @return {{{_js_type(returns)}}}\n"
    )
    js_args = ", ".join(p["name"] for p in params)
    javascript = (
        f"{js_header}/**\n{js_doc}{js_return} */\n"
        f"var {method} = function({js_args}) {{\n    \n}};\n"
    )
    return {"python": python, "javascript": javascript}


# --------------------------------------------------------------------------
# Drivers
# --------------------------------------------------------------------------

# One line, so the user's code starts on line 2 and error line numbers stay
# close to what they see in the editor.
_PY_PRELUDE = (
    "from typing import *; import sys, math, heapq, bisect, itertools, "
    "functools, collections, string, re; from collections import *; "
    "from heapq import *; from bisect import *; from itertools import *; "
    "from functools import *; from math import inf; exec(\"class ListNode:\\n"
    " def __init__(self, val=0, next=None):\\n  self.val = val\\n"
    "  self.next = next\\nclass TreeNode:\\n"
    " def __init__(self, val=0, left=None, right=None):\\n  self.val = val\\n"
    "  self.left = left\\n  self.right = right\\n\")\n"
)

_PY_DRIVER = r'''

# ---- driver (added by the judge) ----
import json as _j, sys as _s, re as _r
from collections import deque as _dq

_SIG = _j.loads(__SIGNATURE__)


_NAME = _r.compile(r"([A-Za-z_]\w*)\s*=(?!=)\s*")


def _pairs(raw):
    """Top-level `name = value` pairs; text outside them (page junk) is ignored."""
    found, depth, quote, i = [], 0, None, 0
    while i < len(raw):
        ch = raw[i]
        if quote:
            if ch == "\\":
                i += 2
                continue
            if ch == quote:
                quote = None
        elif ch in "\"'":
            quote = ch
        elif ch in "[{(":
            depth += 1
        elif ch in "]})":
            depth -= 1
        elif depth == 0 and (i == 0 or not (raw[i - 1].isalnum() or raw[i - 1] == "_")):
            m = _NAME.match(raw, i)
            if m:
                found.append((m.group(1), i, m.end()))
                i = m.end()
                continue
        i += 1
    pairs = {}
    for k, (name, _, value_start) in enumerate(found):
        end = found[k + 1][1] if k + 1 < len(found) else len(raw)
        pairs[name] = raw[value_start:end].strip().rstrip(",").strip()
    return pairs


def _split_args(raw, names):
    raw = raw.strip()
    pairs = _pairs(raw)
    if all(name in pairs for name in names):
        return [pairs[name] for name in names], pairs
    lines = [line.strip() for line in raw.splitlines() if line.strip()]
    if len(lines) != len(names):
        raise ValueError("Could not read the test input: " + raw[:200])
    return lines, {}


def _parse(text):
    try:
        return _j.loads(text)
    except ValueError:
        import ast as _ast
        fixed = _r.sub(r"\btrue\b", "True", text)
        fixed = _r.sub(r"\bfalse\b", "False", fixed)
        fixed = _r.sub(r"\bnull\b", "None", fixed)
        return _ast.literal_eval(fixed)


def _build(value, t):
    if t == "ListNode":
        head = cur = ListNode()
        for v in value or []:
            cur.next = ListNode(v)
            cur = cur.next
        return head.next
    if t == "TreeNode":
        if not value or value[0] is None:
            return None
        root = TreeNode(value[0])
        queue, i = _dq([root]), 1
        while queue and i < len(value):
            node = queue.popleft()
            if i < len(value) and value[i] is not None:
                node.left = TreeNode(value[i])
                queue.append(node.left)
            i += 1
            if i < len(value) and value[i] is not None:
                node.right = TreeNode(value[i])
                queue.append(node.right)
            i += 1
        return root
    if t.startswith("list[") and value is not None:
        return [_build(v, t[5:-1]) for v in value]
    if t == "float" and value is not None:
        return float(value)
    return value


def _plain(value, t):
    if t == "ListNode":
        out = []
        while value is not None:
            out.append(value.val)
            value = value.next
        return out
    if t == "TreeNode":
        out, queue = [], _dq([value])
        while queue:
            node = queue.popleft()
            if node is None:
                out.append(None)
                continue
            out.append(node.val)
            queue.append(node.left)
            queue.append(node.right)
        while out and out[-1] is None:
            out.pop()
        return out
    if t.startswith("list[") and value is not None:
        return [_plain(v, t[5:-1]) for v in value]
    return value


def _sorted_deep(value):
    if isinstance(value, list):
        items = [_sorted_deep(v) for v in value]
        return sorted(items, key=lambda v: _j.dumps(v, separators=(",", ":")))
    return value


def _show(value, t):
    if t == "float" and isinstance(value, (int, float)) and not isinstance(value, bool):
        return "%.5f" % value
    value = _plain(value, t)
    if _SIG.get("unordered"):
        value = _sorted_deep(value)
    return _j.dumps(value, separators=(",", ":"), ensure_ascii=False)


def _main():
    params = _SIG["params"]
    names = [p["name"] for p in params]
    raw_values, pairs = _split_args(_s.stdin.read(), names)
    args = [_build(_parse(v), p["type"]) for v, p in zip(raw_values, params)]
    # Linked List Cycle style input: `pos` links the tail back to node `pos`.
    if "pos" in pairs and "pos" not in names:
        pos = _parse(pairs["pos"])
        index = next((i for i, p in enumerate(params) if p["type"] == "ListNode"), None)
        if index is not None and isinstance(pos, int) and pos >= 0 and args[index]:
            node, tail, target = args[index], None, None
            i = 0
            while node is not None:
                if i == pos:
                    target = node
                tail, node, i = node, node.next, i + 1
            if target is not None:
                tail.next = target
    method = getattr(Solution(), _SIG["method"])
    result = method(*args)
    if _SIG["returns"] == "void":
        print(_show(args[0], params[0]["type"]))
    else:
        print(_show(result, _SIG["returns"]))


_main()
'''

_JS_DRIVER = r'''

// ---- driver (added by the judge) ----
function ListNode(val, next) { this.val = (val === undefined ? 0 : val); this.next = (next === undefined ? null : next); }
function TreeNode(val, left, right) { this.val = (val === undefined ? 0 : val); this.left = (left === undefined ? null : left); this.right = (right === undefined ? null : right); }
(() => {
  const SIG = __SIGNATURE__;
  const escapeRe = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  function pairsOf(raw) {
    const found = []; let depth = 0, quote = null, i = 0;
    const nameRe = /([A-Za-z_]\w*)\s*=(?!=)\s*/y;
    while (i < raw.length) {
      const ch = raw[i];
      if (quote) {
        if (ch === "\\") { i += 2; continue; }
        if (ch === quote) quote = null;
      } else if (ch === '"' || ch === "'") quote = ch;
      else if ("[{(".includes(ch)) depth++;
      else if ("]})".includes(ch)) depth--;
      else if (depth === 0 && (i === 0 || !/\w/.test(raw[i - 1]))) {
        nameRe.lastIndex = i;
        const m = nameRe.exec(raw);
        if (m) { found.push([m[1], i, i + m[0].length]); i += m[0].length; continue; }
      }
      i++;
    }
    const pairs = {};
    found.forEach(([name, , start], k) => {
      const end = k + 1 < found.length ? found[k + 1][1] : raw.length;
      pairs[name] = raw.slice(start, end).trim().replace(/,$/, "").trim();
    });
    return pairs;
  }
  function splitArgs(raw, names) {
    raw = raw.trim();
    const pairs = pairsOf(raw);
    if (names.every((n) => n in pairs)) return [names.map((n) => pairs[n]), pairs];
    const lines = raw.split(/\r?\n/).map((l) => l.trim()).filter(Boolean);
    if (lines.length !== names.length) throw new Error("Could not read the test input: " + raw.slice(0, 200));
    return [lines, {}];
  }
  function build(value, t) {
    if (t === "ListNode") {
      const head = new ListNode(); let cur = head;
      for (const v of value || []) { cur.next = new ListNode(v); cur = cur.next; }
      return head.next;
    }
    if (t === "TreeNode") {
      if (!value || !value.length || value[0] === null) return null;
      const root = new TreeNode(value[0]); const queue = [root]; let i = 1, q = 0;
      while (q < queue.length && i < value.length) {
        const node = queue[q++];
        if (i < value.length && value[i] !== null) { node.left = new TreeNode(value[i]); queue.push(node.left); }
        i++;
        if (i < value.length && value[i] !== null) { node.right = new TreeNode(value[i]); queue.push(node.right); }
        i++;
      }
      return root;
    }
    if (t.startsWith("list[") && value !== null) return value.map((v) => build(v, t.slice(5, -1)));
    return value;
  }
  function plain(value, t) {
    if (t === "ListNode") { const out = []; while (value) { out.push(value.val); value = value.next; } return out; }
    if (t === "TreeNode") {
      const out = []; const queue = [value]; let q = 0;
      while (q < queue.length) { const node = queue[q++]; if (!node) { out.push(null); continue; } out.push(node.val); queue.push(node.left, node.right); }
      while (out.length && out[out.length - 1] === null) out.pop();
      return out;
    }
    if (t.startsWith("list[") && value !== null && value !== undefined) return value.map((v) => plain(v, t.slice(5, -1)));
    return value === undefined ? null : value;
  }
  function sortedDeep(value) {
    if (!Array.isArray(value)) return value;
    return value.map(sortedDeep).sort((a, b) => {
      const x = JSON.stringify(a), y = JSON.stringify(b);
      return x < y ? -1 : x > y ? 1 : 0;
    });
  }
  function show(value, t) {
    if (t === "float" && typeof value === "number") return value.toFixed(5);
    let out = plain(value, t);
    if (SIG.unordered) out = sortedDeep(out);
    return JSON.stringify(out);
  }
  const input = require("fs").readFileSync(0, "utf8");
  const params = SIG.params;
  const names = params.map((p) => p.name);
  const [rawValues, pairs] = splitArgs(input, names);
  const args = rawValues.map((v, i) => build(JSON.parse(v), params[i].type));
  if ("pos" in pairs && !names.includes("pos")) {
    const pos = JSON.parse(pairs.pos);
    const index = params.findIndex((p) => p.type === "ListNode");
    if (index >= 0 && Number.isInteger(pos) && pos >= 0 && args[index]) {
      let node = args[index], tail = null, target = null, i = 0;
      while (node) { if (i === pos) target = node; tail = node; node = node.next; i++; }
      if (target) tail.next = target;
    }
  }
  if (typeof eval(SIG.method) !== "function") throw new Error("Define the function " + SIG.method);
  const result = eval(SIG.method)(...args);
  console.log(SIG.returns === "void" ? show(args[0], params[0].type) : show(result, SIG.returns));
})();
'''


ANY_ORDER_PHRASES = ("any order", "solution set", "order does not matter")


def answer_order_is_free(description: str | None) -> bool:
    """LeetCode's wording when every ordering of the answer is right: "in any
    order", or "the solution set" (3Sum, Subsets, Combination Sum)."""
    text = (description or "").lower()
    return any(phrase in text for phrase in ANY_ORDER_PHRASES)


def _sorted_deep(value):
    if isinstance(value, list):
        items = [_sorted_deep(v) for v in value]
        return sorted(items, key=lambda v: json.dumps(v, separators=(",", ":")))
    return value


def canonical_expected_output(expected: str) -> str:
    """Expected output in the same sorted form the driver prints for
    any-order answers. Left unchanged if it is not a JSON list."""
    try:
        value = json.loads(expected)
    except ValueError:
        return expected
    if not isinstance(value, list):
        return expected
    return json.dumps(_sorted_deep(value), separators=(",", ":"), ensure_ascii=False)


def uses_harness(
    language: ProgrammingLanguage, source_code: str, signature: dict | None
) -> bool:
    """Wrap only LeetCode-style code; a full stdin program still runs as-is."""
    if not signature or language not in HARNESS_LANGUAGES:
        return False
    if language == ProgrammingLanguage.PYTHON:
        return re.search(r"^\s*class\s+Solution\b", source_code, re.M) is not None
    return re.search(rf"\b{re.escape(signature['method'])}\b", source_code) is not None


def wrap_source(
    language: ProgrammingLanguage, source_code: str, signature: dict
) -> str:
    signature_json = json.dumps(signature)
    if language == ProgrammingLanguage.PYTHON:
        return (
            _PY_PRELUDE
            + source_code
            + _PY_DRIVER.replace("__SIGNATURE__", repr(signature_json))
        )
    if language == ProgrammingLanguage.JAVASCRIPT:
        return source_code + _JS_DRIVER.replace("__SIGNATURE__", signature_json)
    raise ValueError(f"No driver for {language}")
