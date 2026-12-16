"""Read a LeetCode problem straight from its mirror page (leetcode.doocs.org).

The mirror's HTML is regular: an <h1> with the title, a difficulty badge, then the
statement between `<!-- description:start -->` and `<!-- description:end -->`:
paragraphs, "Example N:" headings followed by <pre> (or `example-block` divs) with
Input / Output / Explanation, then "Constraints:" with a list, then optional
follow-up paragraphs. Parsing it in code is exact, instant and needs no AI.

`parse_mirror_problem` returns a plain dict shaped like `importer.ImportedQuestion`,
or None when the page doesn't look as expected (the importer then uses Groq).

Text format matches what the solve page renders: `code`, **bold**, x^y, one
paragraph per blank line, "- " list items. Example inputs and outputs keep their
published text exactly (they become sample test cases).
"""

import re
from html.parser import HTMLParser

TITLE = re.compile(
    r"<h1[^>]*>\s*<a href=[\"']?https?://(?:www\.)?leetcode\.com/problems/[\w-]+[\"']?\s*>(.*?)</a>",
    re.I | re.S,
)
DIFFICULTY = re.compile(r"lc-badge__value>\s*(Easy|Medium|Hard)\s*<", re.I)
EXAMPLE_HEADING = re.compile(r"^\**\s*Example\s*\d*\s*:?\s*\**$", re.I)
CONSTRAINTS_HEADING = re.compile(r"^\**\s*Constraints\s*:?\s*\**$", re.I)
EXAMPLE_PARTS = re.compile(
    r"(?:^|\n)[ \t]*Input[ \t]*:?[ \t]*(?P<input>.*?)"
    r"\n[ \t]*Output[ \t]*:?[ \t]*(?P<output>.*?)"
    r"(?:\n[ \t]*Explanation[ \t]*:?[ \t]*(?P<explanation>.*))?$",
    re.S | re.I,
)
LOCK = "\U0001f512"
ZERO_WIDTH = re.compile("[\u200b\u200c\u200d\u2060\ufeff]")
BLOCK_TAGS = {"p", "li", "pre", "h2", "h3", "h4", "blockquote"}


class _Blocks(HTMLParser):
    """Split the statement into (kind, text) blocks with light Markdown inline."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.blocks: list[tuple[str, str]] = []
        self.kind: str | None = None
        self.parts: list[str] = []
        self.div_depth = 0
        self.example_div = 0  # div depth of an open example-block, 0 if none
        self.markers: list[str] = []  # closing marker per open inline tag

    # A block is plain text (no Markdown) inside <pre> and example blocks.
    def _plain(self) -> bool:
        return self.kind in {"pre", "example"}

    def _flush(self) -> None:
        if self.kind is not None:
            self.blocks.append((self.kind, "".join(self.parts)))
        self.kind = None
        self.parts = []

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag == "div":
            self.div_depth += 1
            if not self.example_div and "example-block" in (
                attributes.get("class") or ""
            ):
                self._flush()
                self.kind = "example"
                self.example_div = self.div_depth
            return
        if self.example_div:
            if tag in {"p", "br", "li", "pre"}:
                self.parts.append("\n")
            return
        if tag in BLOCK_TAGS:
            self._flush()
            self.kind = tag
            return
        if tag == "br":
            self.parts.append("\n")
            return
        if self.kind is None:
            self.kind = "p"
        marker = ""
        if not self._plain():
            marker = {"code": "`", "strong": "**", "b": "**"}.get(tag, "")
        if tag == "sup":
            marker = ""
            self.parts.append("^")
        elif tag == "sub":
            self.parts.append("_")
        self.parts.append(marker)
        if tag in {
            "code",
            "strong",
            "b",
            "sup",
            "sub",
            "em",
            "i",
            "span",
            "a",
            "font",
            "u",
        }:
            self.markers.append(marker)

    def handle_endtag(self, tag):
        if tag == "div":
            if self.example_div and self.div_depth == self.example_div:
                self._flush()
                self.example_div = 0
            self.div_depth -= 1
            return
        if self.example_div:
            return
        if tag in BLOCK_TAGS:
            if self.kind == tag:
                self._flush()
            return
        if tag in {
            "code",
            "strong",
            "b",
            "sup",
            "sub",
            "em",
            "i",
            "span",
            "a",
            "font",
            "u",
        }:
            if self.markers:
                self.parts.append(self.markers.pop())

    def handle_data(self, data):
        if self.kind is None:
            if not data.strip():
                return
            self.kind = "p"
        self.parts.append(data)

    def close(self):
        super().close()
        self._flush()


def _inline(text: str) -> str:
    """Collapse whitespace and tidy Markdown markers in a paragraph."""
    text = ZERO_WIDTH.sub("", text).replace("\xa0", " ")
    text = re.sub(r"\s+", " ", text).strip()
    text = re.sub(r"\*\*\s*\*\*", "", text)  # empty bold
    text = re.sub(r"``", "", text)  # empty code
    text = re.sub(
        r"\*\*(\s*)([^*]*?)(\s*)\*\*", r"\1**\2**\3", text
    )  # spaces outside bold
    text = re.sub(r"`(\s*)([^`]*?)(\s*)`", r"\1`\2`\3", text)
    return re.sub(r"\s+", " ", text).strip()


def _plain_text(text: str) -> str:
    text = ZERO_WIDTH.sub("", text)
    lines = [line.replace("\xa0", " ").rstrip() for line in text.split("\n")]
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()
    return "\n".join(lines)


def _strip_markdown(text: str) -> str:
    return text.replace("**", "").replace("`", "")


def _clean_value(text: str) -> str:
    lines = [line.strip() for line in text.strip().split("\n")]
    return "\n".join(line for line in lines if line)


def _example(text: str) -> dict | None:
    match = EXAMPLE_PARTS.search(_plain_text(text))
    if not match:
        return None
    value_in = _clean_value(match.group("input"))
    value_out = _clean_value(match.group("output"))
    if not value_in or not value_out:
        return None
    explanation = match.group("explanation")
    explanation = re.sub(r"\s+", " ", explanation).strip() if explanation else None
    return {"input": value_in, "output": value_out, "explanation": explanation or None}


def parse_mirror_problem(html: str) -> dict | None:
    """Title, description, constraints, difficulty and examples from a mirror page."""
    start = html.find("<!-- problem:start -->")
    body_start = html.find("<!-- description:start -->", start)
    body_end = html.find("<!-- description:end -->", body_start)
    if start < 0 or body_start < 0 or body_end < 0:
        return None

    title_match = TITLE.search(html, start, body_start)
    if not title_match:
        return None
    title = re.sub(r"<[^>]+>", "", title_match.group(1))
    title = _inline(title.replace(LOCK, ""))
    title = re.sub(r"^\d+\.\s*", "", title)
    difficulty_match = DIFFICULTY.search(html, start, body_start)

    parser = _Blocks()
    parser.feed(html[body_start:body_end])
    parser.close()

    description: list[tuple[str, str]] = []  # (kind, text) for joining
    examples: list[dict] = []
    constraints: list[str] = []
    # One example at a time: <pre>/example-block text, or else its paragraphs
    # ("**Input:** `...`" / "**Output:** `...`" written as <p>).
    block_texts: list[str] = []
    paragraph_texts: list[str] = []

    def finish_example() -> None:
        source = block_texts or paragraph_texts
        if source:
            example = _example("\n".join(source))
            if example:
                examples.append(example)
        block_texts.clear()
        paragraph_texts.clear()

    section = "description"
    for kind, raw in parser.blocks:
        if kind in {"pre", "example"}:
            text = _plain_text(raw)
        else:
            text = _inline(raw)
        if not text:
            continue
        heading = _strip_markdown(text).strip()
        if kind not in {"pre", "example", "li"} and EXAMPLE_HEADING.match(heading):
            finish_example()
            section = "examples"
            continue
        if kind not in {"pre", "example", "li"} and CONSTRAINTS_HEADING.match(heading):
            finish_example()
            section = "constraints"
            continue

        if section == "examples":
            if kind in {"pre", "example"}:
                block_texts.append(text)
            else:
                paragraph_texts.append(_strip_markdown(text))
            continue
        if section == "constraints":
            if kind == "li":
                constraints.append(_strip_markdown(text))
                continue
            section = "after"  # follow-up text after the constraint list
        description.append((kind, text))

    finish_example()
    if not description:
        return None
    lines: list[str] = []
    previous_kind = None
    for kind, text in description:
        if kind == "li":
            item = f"- {text}"
            lines.append(("\n" if previous_kind == "li" else "\n\n") + item)
        elif kind == "pre":
            lines.append("\n\n" + text)
        else:
            lines.append("\n\n" + text)
        previous_kind = kind
    body = "".join(lines).strip()

    return {
        "title": title,
        "description": body,
        "constraints": constraints,
        "difficulty": difficulty_match.group(1).upper() if difficulty_match else None,
        "examples": examples,
    }
