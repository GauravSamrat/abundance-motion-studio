#!/usr/bin/env python3
"""AMS Academy A1 publishing pipeline (standard library only).

Canonical source lives in academy/. Every file written by this script is a
generated target and must never be edited by hand:

  docs/academy/                Offline Helpbook (Markdown pages, references, offline.html)
  academy/dist/web/            Static website bundle consumed by the public site (A2)
  academy/dist/scripts/        Narration-ready tutorial scripts
  academy/dist/video/          Video outlines + shot-list CSV files
  academy/dist/exercises/      Practice sheets

Usage:
  python scripts/academy_build.py                 # validate + regenerate all targets
  python scripts/academy_build.py --check         # validate + fail if targets are stale
  python scripts/academy_build.py --validate      # validate canonical source only
  python scripts/academy_build.py --base-url URL  # override public origin
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import html
import io
import json
import posixpath
import re
import shutil
import sys
import urllib.parse
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Iterable
from xml.sax.saxutils import escape as xml_escape

_SCRIPTS_DIR = Path(__file__).resolve().parent
if str(_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_DIR))
import academy_interactive as ai  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_VERSION = "ams.academy.schema/1"
GLOSSARY_SCHEMA = "ams.academy.glossary/1"
JSON_INDEX_SCHEMA = "ams.academy.json-index/1"
DEFAULT_BASE_URL = "https://abundanceindiastudio.web.app"
WEB_PREFIX = "/academy"

NOTICE = "<!-- DO NOT EDIT — generated from academy/content/ -->"
NOTICE_FULL = "<!-- DO NOT EDIT — generated from academy/content/ by scripts/academy_build.py -->"


class AcademyError(Exception):
    """Canonical content, schema or build problem reported to the author."""


class QuotedStr(str):
    """Marks a string that was written as a double-quoted YAML scalar."""


TYPES = ("path", "lesson", "tutorial", "project", "science")
TYPE_PLURAL = {
    "path": "paths",
    "lesson": "lessons",
    "tutorial": "tutorials",
    "project": "projects",
    "science": "science",
}
TYPE_LABELS = {
    "path": "Learning path",
    "lesson": "Lesson",
    "tutorial": "Tutorial",
    "project": "Project",
    "science": "Science bridge",
}
LEVELS = ("beginner", "intermediate", "advanced", "creator")
LEVEL_LABELS = {
    "beginner": "Beginner",
    "intermediate": "Intermediate",
    "advanced": "Advanced",
    "creator": "Creator",
}
STATUSES = ("ready", "partial", "planned")
VIDEO_STATUSES = ("planned", "recorded")
EVIDENCE_LEVELS = ("established", "standard", "model", "analogy", "mixed")
TRACKS = (
    "00-orientation",
    "01-digital-foundations",
    "02-2d-graphics-rigging",
    "03-3d-and-motion",
    "04-animation",
    "05-audio",
    "06-video-rendering",
    "07-ai-procedural",
    "08-engineering",
)

REQUIRED_HEADINGS: dict[str, list[str]] = {
    "lesson": [
        "Overview",
        "Science bridge",
        "AMS concept",
        "JSON reference",
        "Experiment",
        "Creation project",
        "Troubleshooting",
        "Sources",
    ],
    "tutorial": [
        "1. Hum kya banane wale hain?",
        "2. Required tools and assets",
        "3. Studio mein kaun sa panel kholna hai?",
        "4. Kaun si JSON properties change karni hain?",
        "5. Step-by-step demonstration",
        "6. Expected visual output",
        "7. Common mistakes",
        "8. Practice challenge",
        "9. Downloadable example project",
        "Video production (future)",
    ],
    "project": [
        "Overview",
        "Brief",
        "Deliverables",
        "Steps",
        "Checklist",
        "Troubleshooting",
        "Downloads",
    ],
    "science": [
        "Overview",
        "Science",
        "Worked example",
        "AMS connection",
        "Evidence",
        "Experiment",
        "Creation project",
        "Sources",
        "Troubleshooting",
    ],
    "path": ["Outcomes", "Path", "Prerequisite graph", "How to use", "Next"],
}
TUTORIAL_VIDEO_HEADINGS = ["Narration script", "Screen-recording plan", "Shot list"]
SHOT_COLUMNS = ["Shot", "Time", "Panel", "Action", "Expected visual", "Caption"]
SHOT_CSV_COLUMNS = ["Shot", "Time", "Panel", "Action", "Expected visual", "Caption"]

COMMON_KEYS = (
    "id",
    "slug",
    "title",
    "type",
    "level",
    "track",
    "status",
    "minutes",
    "seo_title",
    "seo_description",
    "updated",
)
TYPE_KEYS: dict[str, tuple[str, ...]] = {
    "lesson": ("prereqs", "ams", "json", "science", "tutorials", "projects"),
    "tutorial": ("lesson", "project", "tools", "assets", "downloads", "video_status", "video_seconds"),
    "project": ("path", "lessons", "tutorials", "science", "downloads"),
    "science": ("lessons", "projects", "reviewed_on", "evidence", "sources_count"),
    "path": ("outcomes", "lessons", "tutorials", "projects", "science"),
}
LIST_KEYS = (
    "prereqs",
    "ams",
    "json",
    "science",
    "tutorials",
    "projects",
    "tools",
    "assets",
    "downloads",
    "outcomes",
    "lessons",
)

SLUG_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
LESSON_ID_RE = re.compile(r"^[1-9]\d*\.[1-9]\d*$")
NUMBER_RE = re.compile(r"^-?(0|[1-9]\d*)(\.\d+)?$")
FRONTMATTER_KEY_RE = re.compile(r"^([a-z][a-z0-9_]*):(?:[ \t]+(.*))?$")
PLAIN_STRING_RE = re.compile(r"^[A-Za-z0-9_./+@()\[\]{}<>=%!?&*;'~^-]+(?:[ \t]+[A-Za-z0-9_./+@()\[\]{}<>=%!?&*;'~^-]+)*$")


# ---------------------------------------------------------------------------
# Small utilities
# ---------------------------------------------------------------------------

def esc_attr(value: Any) -> str:
    return html.escape(str(value), quote=True)


def esc_text(value: Any) -> str:
    return html.escape(str(value), quote=False)


def slugify(text: str) -> str:
    raw = text.strip().lower()
    raw = raw.replace("&", " and ")
    raw = re.sub(r"[^a-z0-9]+", "-", raw).strip("-")
    return raw[:80] or "section"


def plain_inline(text: str) -> str:
    """Strip inline Markdown markup and return readable plain text."""
    t = re.sub(r"`([^`]+)`", r"\1", text)
    t = re.sub(r"!?\[([^\]]+)\]\(([^)\s]+)\)", r"\1", t)
    t = re.sub(r"<((?:https?|mailto):[^>\s]+)>", r"\1", t)
    t = re.sub(r"\*\*([^*]+)\*\*", r"\1", t)
    t = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"\1", t)
    t = t.replace("**", "")
    return re.sub(r"\s+", " ", t).strip()


def is_external_href(href: str) -> bool:
    return bool(re.match(r"^(?:https?:|mailto:|tel:)", href)) or href.startswith("//")


def parse_date(raw: Any, key: str, where: str) -> str:
    if not isinstance(raw, QuotedStr):
        raise AcademyError(f"{where}: '{key}' must be a quoted YYYY-MM-DD string")
    if not DATE_RE.match(raw):
        raise AcademyError(f"{where}: '{key}' must look like YYYY-MM-DD, got {raw!r}")
    try:
        dt.date.fromisoformat(str(raw))
    except ValueError as exc:
        raise AcademyError(f"{where}: '{key}' is not a real calendar date: {raw!r}") from exc
    return str(raw)


def validate_repo_rel(rel: str, where: str, *, kind: str = "file") -> Path:
    if not isinstance(rel, str) or not rel.strip():
        raise AcademyError(f"{where}: invalid empty repo path")
    if "\\" in rel or rel.startswith("/") or re.match(r"^[A-Za-z]:", rel):
        raise AcademyError(f"{where}: path must be repo-relative POSIX: {rel!r}")
    norm = posixpath.normpath(rel)
    if norm != rel or norm.startswith("../") or norm == ".." or norm == ".":
        raise AcademyError(f"{where}: path must be normalised and stay inside repo: {rel!r}")
    path = ROOT_AT_LOAD[0] / norm
    if kind == "file" and not path.is_file():
        raise AcademyError(f"{where}: referenced file does not exist: {rel}")
    if kind == "any" and not path.exists():
        raise AcademyError(f"{where}: referenced file/folder does not exist: {rel}")
    return path


# The validator/reference helper resolves repo-relative paths against the root
# currently being loaded (tests load temporary fixture roots).
ROOT_AT_LOAD: list[Path] = [ROOT]


def read_text(path: Path) -> str:
    data = path.read_bytes()
    if data.startswith(b"\xef\xbb\xbf"):
        data = data[3:]
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise AcademyError(f"{path}: not valid UTF-8 ({exc})") from exc
    return text.replace("\r\n", "\n").replace("\r", "\n")


# ---------------------------------------------------------------------------
# Markdown core: masking, link scanning, block parsing, inline/block rendering
# ---------------------------------------------------------------------------

def _mask_inline_code(line: str) -> str:
    return re.sub(r"(`+)(.+?)\1", lambda m: " " * len(m.group(0)), line)


def mask_markdown(text: str) -> str:
    """Blank out fenced code and inline code spans, preserving length/newlines."""
    out: list[str] = []
    in_fence = False
    for line in text.split("\n"):
        if line.startswith("```"):
            in_fence = not in_fence
            out.append(" " * len(line))
        elif in_fence:
            out.append(" " * len(line))
        else:
            out.append(_mask_inline_code(line))
    return "\n".join(out)


LINK_RE = re.compile(r"!?\[([^\]\n]+)\]\(([^)\s]+)\)")


def iter_markdown_links(body: str) -> Iterable[re.Match[str]]:
    masked = mask_markdown(body)
    return LINK_RE.finditer(masked)


def rewrite_markdown_targets(body: str, replacer: Callable[[str], str | None]) -> str:
    """Rewrite Markdown link destinations outside code spans/fences."""
    masked = mask_markdown(body)
    pieces: list[str] = []
    last = 0
    for m in LINK_RE.finditer(masked):
        target = body[m.start(2):m.end(2)]
        new = replacer(target)
        if new is not None and new != target:
            pieces.append(body[last:m.start(2)])
            pieces.append(new)
            last = m.end(2)
    pieces.append(body[last:])
    return "".join(pieces)


def resolve_relative(source_rel: str, target: str) -> tuple[str, str]:
    """Resolve a relative Markdown target against the source file's folder."""
    path_part, _, fragment = target.partition("#")
    path_part = path_part.split("?", 1)[0]
    if path_part == "":
        raise AcademyError(f"{source_rel}: anchor-only link {target!r} is not a file link")
    decoded = urllib.parse.unquote(path_part)
    if decoded.startswith("/") or decoded.startswith("\\"):
        raise AcademyError(f"{source_rel}: link must be relative, got {target!r}")
    joined = posixpath.normpath(posixpath.join(posixpath.dirname(source_rel), decoded))
    if joined in (".", "..") or joined.startswith("../") or joined.startswith("/"):
        raise AcademyError(f"{source_rel}: link escapes the repository: {target!r}")
    return joined, fragment


@dataclass
class Block:
    kind: str
    level: int = 0
    text: str = ""
    lang: str = ""
    lines: list[str] = field(default_factory=list)
    items: list[str] = field(default_factory=list)
    ordered: bool = False
    start: int = 1
    header: list[str] = field(default_factory=list)
    rows: list[list[str]] = field(default_factory=list)


LIST_MARKER_RE = re.compile(r"^(?P<marker>[-*]|\d+\.)[ \t]+(?P<rest>.*)$")
HEADING_RE = re.compile(r"^(#{1,6})[ \t]+(.*)$")


def _list_marker(line: str) -> tuple[bool, int, str] | None:
    if not line or line[0] in " \t":
        return None
    m = LIST_MARKER_RE.match(line)
    if not m:
        return None
    marker = m.group("marker")
    ordered = marker[0].isdigit()
    start = int(marker[:-1]) if ordered else 1
    return ordered, start, m.group("rest").strip()


def split_table_row(line: str) -> list[str]:
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|") and not s.endswith("\\|"):
        s = s[:-1]
    cells: list[str] = []
    cur: list[str] = []
    i = 0
    in_code = False
    while i < len(s):
        c = s[i]
        if c == "\\" and i + 1 < len(s) and s[i + 1] == "|":
            cur.append("|")
            i += 2
            continue
        if c == "`":
            in_code = not in_code
            cur.append(c)
        elif c == "|" and not in_code:
            cells.append("".join(cur).strip())
            cur = []
        else:
            cur.append(c)
        i += 1
    cells.append("".join(cur).strip())
    return cells


def _is_table_sep(line: str) -> bool:
    s = line.strip()
    if "|" not in s or "---" not in s:
        return False
    cells = split_table_row(s)
    return bool(cells) and all(re.fullmatch(r":?-{2,}:?", c.replace(" ", "")) for c in cells)


def _is_table_start(lines: list[str], i: int) -> bool:
    return (
        i + 1 < len(lines)
        and lines[i].strip().startswith("|")
        and _is_table_sep(lines[i + 1])
    )


def _is_paragraph_break(lines: list[str], i: int) -> bool:
    line = lines[i]
    if not line.strip():
        return True
    if line.startswith("```") or line.startswith("#") or line.startswith(">"):
        return True
    if _list_marker(line) is not None:
        return True
    if _is_table_start(lines, i):
        return True
    return False


def parse_blocks(lines: list[str], where: str = "body") -> list[Block]:
    blocks: list[Block] = []
    i = 0
    n = len(lines)
    while i < n:
        line = lines[i]
        if not line.strip():
            i += 1
            continue
        if line.startswith("```"):
            lang = line[3:].strip().split()[0] if line[3:].strip() else ""
            code: list[str] = []
            j = i + 1
            while j < n and not lines[j].startswith("```"):
                code.append(lines[j])
                j += 1
            if j >= n:
                raise AcademyError(f"{where}: unclosed fenced code block")
            blocks.append(Block(kind="code", lang=lang, text="\n".join(code)))
            i = j + 1
            continue
        m = HEADING_RE.match(line)
        if m:
            blocks.append(Block(kind="heading", level=len(m.group(1)), text=m.group(2).strip()))
            i += 1
            continue
        if line.startswith(">"):
            qlines: list[str] = []
            while i < n and lines[i].startswith(">"):
                q = lines[i][1:]
                if q.startswith(" "):
                    q = q[1:]
                qlines.append(q.rstrip())
                i += 1
            blocks.append(Block(kind="quote", lines=qlines))
            continue
        if _is_table_start(lines, i):
            header = split_table_row(lines[i])
            ncols = len(header)
            i += 2
            rows: list[list[str]] = []
            while i < n and lines[i].strip().startswith("|"):
                cells = split_table_row(lines[i])
                if len(cells) != ncols:
                    raise AcademyError(
                        f"{where}: table row has {len(cells)} columns, header has {ncols}: {lines[i][:90]!r}"
                    )
                rows.append(cells)
                i += 1
            blocks.append(Block(kind="table", header=header, rows=rows))
            continue
        marker = _list_marker(line)
        if marker is not None:
            ordered, start, first = marker
            items = [first]
            i += 1
            while i < n:
                nxt = lines[i]
                if not nxt.strip():
                    k = i + 1
                    while k < n and not lines[k].strip():
                        k += 1
                    m2 = _list_marker(lines[k]) if k < n else None
                    if m2 is not None and m2[0] == ordered:
                        items.append(m2[2])
                        i = k + 1
                        continue
                    break
                m2 = _list_marker(nxt)
                if m2 is not None:
                    if m2[0] == ordered:
                        items.append(m2[2])
                        i += 1
                        continue
                    break
                if nxt[0] in " \t":
                    items[-1] = items[-1] + " " + nxt.strip()
                    i += 1
                    continue
                break
            blocks.append(Block(kind="list", ordered=ordered, start=start, items=items))
            continue
        para = [line.strip()]
        i += 1
        while i < n and not _is_paragraph_break(lines, i):
            para.append(lines[i].strip())
            i += 1
        blocks.append(Block(kind="paragraph", text=" ".join(para)))
    return blocks


def split_sections(body: str, where: str = "body") -> tuple[list[str], list[tuple[str, list[str]]]]:
    """Split a body into preamble lines and [(h2 title, section lines)]."""
    preamble: list[str] = []
    sections: list[tuple[str, list[str]]] = []
    current: list[str] = preamble
    in_fence = False
    for line in body.split("\n"):
        if line.startswith("```"):
            in_fence = not in_fence
            current.append(line)
            continue
        if not in_fence and line.startswith("## "):
            title = line[3:].strip()
            sec_lines: list[str] = []
            sections.append((title, sec_lines))
            current = sec_lines
            continue
        current.append(line)
    if in_fence:
        raise AcademyError(f"{where}: unclosed fenced code block")
    return preamble, sections


def split_h3(lines: list[str], where: str = "body") -> tuple[list[str], list[tuple[str, list[str]]]]:
    """Split lines on ### headings (outside fences); returns (pre, [(title, lines)])."""
    pre: list[str] = []
    out: list[tuple[str, list[str]]] = []
    current: list[str] = pre
    in_fence = False
    for line in lines:
        if line.startswith("```"):
            in_fence = not in_fence
            current.append(line)
            continue
        if not in_fence and line.startswith("### "):
            title = line[4:].strip()
            sec: list[str] = []
            out.append((title, sec))
            current = sec
            continue
        current.append(line)
    if in_fence:
        raise AcademyError(f"{where}: unclosed fenced code block inside ### section")
    return pre, out


def sections_to_blocks(sections: list[tuple[str, list[str]]], where: str = "body") -> list[Block]:
    return parse_blocks([line for _, lines in sections for line in lines], where)


# ---------------------------------------------------------------------------
# Strict YAML-subset frontmatter
# ---------------------------------------------------------------------------

PLAIN_TOKEN_RE = re.compile(r"^[A-Za-z0-9_.+/@-]+(?: [A-Za-z0-9_.+/@-]+)*$")


def _parse_quoted(raw: str, where: str) -> QuotedStr:
    if len(raw) < 2 or not raw.endswith('"'):
        raise AcademyError(f"{where}: unterminated double-quoted string")
    try:
        val = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise AcademyError(f"{where}: bad double-quoted string {raw!r} ({exc.msg})") from exc
    if not isinstance(val, str):
        raise AcademyError(f"{where}: quoted scalar must be a string")
    return QuotedStr(val)


def _split_flow_items(inner: str, where: str) -> list[str]:
    if inner.strip() == "":
        return []
    items: list[str] = []
    cur: list[str] = []
    in_quote = False
    escaped = False
    for ch in inner:
        if in_quote:
            cur.append(ch)
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_quote = False
        elif ch == '"':
            in_quote = True
            cur.append(ch)
        elif ch == ",":
            items.append("".join(cur).strip())
            cur = []
        elif ch in "[]{}":
            raise AcademyError(f"{where}: nested collections are not allowed in inline lists")
        else:
            cur.append(ch)
    if in_quote:
        raise AcademyError(f"{where}: unterminated quoted string in inline list")
    last = "".join(cur).strip()
    if last:
        items.append(last)
    elif items:
        raise AcademyError(f"{where}: trailing comma or empty item in inline list")
    if any(item == "" for item in items):
        raise AcademyError(f"{where}: empty item in inline list")
    return items


def _parse_plain_token(raw: str, where: str) -> Any:
    if raw in ("true", "false"):
        return raw == "true"
    if raw in ("null", "~"):
        raise AcademyError(f"{where}: null is not allowed in frontmatter; use an empty list or a quoted value")
    if NUMBER_RE.match(raw):
        return float(raw) if "." in raw else int(raw)
    if ":" in raw or "#" in raw:
        raise AcademyError(f"{where}: plain value must be quoted if it contains ':' or '#'")
    if not PLAIN_TOKEN_RE.match(raw):
        raise AcademyError(f"{where}: plain value {raw!r} must be double-quoted")
    return raw


def parse_yaml_value(raw: str, where: str) -> Any:
    raw = raw.strip()
    if not raw:
        raise AcademyError(f"{where}: empty value")
    first = raw[0]
    if first == '"':
        return _parse_quoted(raw, where)
    if first == "'":
        raise AcademyError(f"{where}: single-quoted strings are not supported; use double quotes")
    if first == "[":
        if not raw.endswith("]"):
            raise AcademyError(f"{where}: unterminated inline list")
        parts = _split_flow_items(raw[1:-1], where)
        values: list[Any] = []
        for part in parts:
            if part.startswith('"'):
                if not part.endswith('"'):
                    raise AcademyError(f"{where}: bad quoted item {part!r}")
                values.append(_parse_quoted(part, where))
            elif part[0] in "'[{&*!|>%@`":
                raise AcademyError(f"{where}: unsupported list item {part!r}")
            else:
                values.append(_parse_plain_token(part, where))
        return values
    if first in "&*!|>%@`{}],":
        raise AcademyError(f"{where}: unsupported YAML feature in value {raw!r}")
    if raw.startswith("#") or " #" in raw:
        raise AcademyError(f"{where}: comments are not allowed in frontmatter")
    if ":" in raw:
        raise AcademyError(f"{where}: plain value containing ':' must be double-quoted")
    return _parse_plain_token(raw, where)


def parse_frontmatter(text: str, where: str) -> tuple[dict[str, Any], str]:
    lines = text.split("\n")
    if not lines or lines[0].strip() != "---":
        raise AcademyError(f"{where}: file must start with '---' frontmatter line")
    end = None
    for j in range(1, len(lines)):
        if lines[j].strip() == "---":
            end = j
            break
    if end is None:
        raise AcademyError(f"{where}: frontmatter closing '---' not found")
    fm: dict[str, Any] = {}
    for offset, line in enumerate(lines[1:end], start=2):
        loc = f"{where}:{offset}"
        if "\t" in line:
            raise AcademyError(f"{loc}: tabs are not allowed in frontmatter")
        if not line.strip():
            raise AcademyError(f"{loc}: blank lines are not allowed inside frontmatter")
        if line[0] in " \t":
            raise AcademyError(f"{loc}: nested or indented mappings are not supported")
        if line.lstrip().startswith("#"):
            raise AcademyError(f"{loc}: comments are not allowed inside frontmatter")
        m = FRONTMATTER_KEY_RE.match(line)
        if not m:
            raise AcademyError(f"{loc}: expected 'key: value' (flat YAML subset)")
        key = m.group(1)
        raw = m.group(2)
        if raw is None or not raw.strip():
            raise AcademyError(f"{loc}: key {key!r} has no value")
        if key in fm:
            raise AcademyError(f"{loc}: duplicate key {key!r}")
        fm[key] = parse_yaml_value(raw.strip(), f"{loc} ({key})")
    return fm, "\n".join(lines[end + 1:])


# ---------------------------------------------------------------------------
# Content model + validation
# ---------------------------------------------------------------------------

@dataclass
class Item:
    id: str
    slug: str
    type: str
    title: str
    level: str
    track: str
    status: str
    minutes: int
    seo_title: str
    seo_description: str
    updated: str
    fm: dict[str, Any]
    source_rel: str
    body: str
    h1: str
    preamble_lines: list[str]
    sections: list[tuple[str, list[str]]]

    @property
    def plural(self) -> str:
        return TYPE_PLURAL[self.type]

    @property
    def url(self) -> str:
        return f"{WEB_PREFIX}/{self.plural}/{self.slug}"

    @property
    def route_dir(self) -> str:
        return f"{self.plural}/{self.slug}"

    @property
    def doc_rel(self) -> str:
        return f"{self.plural}/{self.slug}.md"

    @property
    def type_label(self) -> str:
        return TYPE_LABELS[self.type]

    def refs(self, key: str) -> list[str]:
        value = self.fm.get(key) or []
        return list(value)

    def section_lines(self, title: str) -> list[str]:
        for name, lines in self.sections:
            if name == title:
                return lines
        raise AcademyError(f"{self.source_rel}: missing section {title!r}")

    def section_blocks(self, title: str) -> list[Block]:
        return parse_blocks(self.section_lines(title), f"{self.source_rel} ## {title}")

    def full_blocks(self) -> list[Block]:
        blocks = parse_blocks(self.preamble_lines, self.source_rel)
        for title, lines in self.sections:
            blocks.append(Block(kind="heading", level=2, text=title))
            blocks.extend(parse_blocks(lines, f"{self.source_rel} ## {title}"))
        return blocks


@dataclass
class Canonical:
    root: Path
    items: list[Item]
    glossary: dict[str, Any]
    json_index: dict[str, Any]
    examples: list[str]
    by_id: dict[str, Item] = field(default_factory=dict)
    by_source: dict[str, Item] = field(default_factory=dict)
    by_type: dict[str, list[Item]] = field(default_factory=dict)

    def of_type(self, type_: str) -> list[Item]:
        return self.by_type.get(type_, [])

    def lesson_by_id(self, lesson_id: str) -> Item:
        return self.by_id[lesson_id]

    def tutorial_by_slug(self, slug: str) -> Item:
        for it in self.of_type("tutorial"):
            if it.slug == slug:
                return it
        raise KeyError(slug)


def _require_str(fm: dict[str, Any], key: str, where: str) -> str:
    value = fm.get(key)
    if not isinstance(value, str):
        raise AcademyError(f"{where}: '{key}' must be a string (quote text values)")
    if not value.strip():
        raise AcademyError(f"{where}: '{key}' must not be empty")
    return str(value)


def _require_int(fm: dict[str, Any], key: str, where: str, *, positive: bool = True) -> int:
    value = fm.get(key)
    if isinstance(value, bool) or not isinstance(value, int):
        raise AcademyError(f"{where}: '{key}' must be an integer")
    if positive and value <= 0:
        raise AcademyError(f"{where}: '{key}' must be > 0")
    return value


def _require_str_list(fm: dict[str, Any], key: str, where: str) -> list[str]:
    value = fm.get(key)
    if not isinstance(value, list):
        raise AcademyError(f"{where}: '{key}' must be an inline list like [a, b]")
    for idx, entry in enumerate(value):
        if not isinstance(entry, str) or not entry.strip():
            raise AcademyError(f"{where}: '{key}[{idx}]' must be a non-empty string")
    return [str(v) for v in value]


def validate_academy_rel(rel: str, where: str, root: Path, *, kind: str = "file") -> Path:
    if "\\" in rel or rel.startswith("/") or re.match(r"^[A-Za-z]:", rel):
        raise AcademyError(f"{where}: path must be academy-relative POSIX: {rel!r}")
    norm = posixpath.normpath(rel)
    if norm != rel or norm.startswith("../") or norm in ("..", "."):
        raise AcademyError(f"{where}: path must stay inside academy/: {rel!r}")
    path = root / "academy" / rel
    if kind == "file" and not path.is_file():
        raise AcademyError(f"{where}: file does not exist: academy/{rel}")
    if kind == "any" and not path.exists():
        raise AcademyError(f"{where}: file/folder does not exist: academy/{rel}")
    return path


def _headings_in_lines(lines: list[str], *, level: int | None = None) -> list[tuple[int, str]]:
    out: list[tuple[int, str]] = []
    in_fence = False
    for line in lines:
        if line.startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        m = HEADING_RE.match(line)
        if m:
            lvl = len(m.group(1))
            if level is None or lvl == level:
                out.append((lvl, m.group(2).strip()))
    if in_fence:
        raise AcademyError("unclosed fenced code block while scanning headings")
    return out


def _find_table(blocks: list[Block], header: list[str] | None = None) -> Block | None:
    for b in blocks:
        if b.kind == "table" and (header is None or b.header == header):
            return b
    return None


def _validate_tutorial_extras(item: Item, where: str) -> None:
    video_lines = item.section_lines("Video production (future)")
    pre, h3s = split_h3(video_lines, where)
    titles = [t for t, _ in h3s]
    if titles != TUTORIAL_VIDEO_HEADINGS:
        raise AcademyError(
            f"{where}: '## Video production (future)' needs ### sections {TUTORIAL_VIDEO_HEADINGS}, got {titles}"
        )
    all_h3 = [t for _, t in _headings_in_lines(item.body.split("\n"), level=3)]
    if all_h3 != TUTORIAL_VIDEO_HEADINGS:
        raise AcademyError(
            f"{where}: tutorial must contain exactly the three video ### headings {TUTORIAL_VIDEO_HEADINGS}, got {all_h3}"
        )
    # Narration script: a table with at least one data row.
    narr_blocks = parse_blocks(h3s[0][1], f"{where} ### Narration script")
    narr_table = _find_table(narr_blocks)
    if narr_table is None or not narr_table.rows:
        raise AcademyError(f"{where}: ### Narration script must contain a Markdown table with at least one row")
    if len(narr_table.header) != 3:
        raise AcademyError(f"{where}: narration table must have 3 columns (Time, On-screen, Narration)")
    # Screen-recording plan: must contain a list.
    plan_blocks = parse_blocks(h3s[1][1], f"{where} ### Screen-recording plan")
    if not any(b.kind == "list" and b.items for b in plan_blocks):
        raise AcademyError(f"{where}: ### Screen-recording plan must contain a bullet list")
    # Shot list: exact 6 columns, at least one row.
    shot_blocks = parse_blocks(h3s[2][1], f"{where} ### Shot list")
    shot_table = _find_table(shot_blocks, SHOT_COLUMNS)
    if shot_table is None:
        raise AcademyError(f"{where}: ### Shot list table must have columns {SHOT_COLUMNS}")
    if not shot_table.rows:
        raise AcademyError(f"{where}: ### Shot list must contain at least one shot row")
    for idx, row in enumerate(shot_table.rows, start=1):
        if not row[0].strip() or not row[1].strip():
            raise AcademyError(f"{where}: shot row {idx} needs Shot and Time values")
    # Practice challenge + expected output needed by the exercise sheet.
    challenge_text = "\n".join(item.section_lines("8. Practice challenge"))
    if not re.search(r"\*\*Challenge:\*\*\s+\S", challenge_text):
        raise AcademyError(f"{where}: ## 8. Practice challenge must start with '**Challenge:** ...'")
    if not re.search(r"\*\*Success criteria:\*\*\s*\n\s*(?:\d+\.|[-*])\s+\S", challenge_text):
        raise AcademyError(f"{where}: ## 8. Practice challenge needs '**Success criteria:**' followed by a list")
    expected_blocks = item.section_blocks("6. Expected visual output")
    if not any(b.kind in ("list", "table", "paragraph") for b in expected_blocks):
        raise AcademyError(f"{where}: ## 6. Expected visual output must not be empty")


def _validate_science_extras(item: Item, where: str) -> None:
    sources_blocks = item.section_blocks("Sources")
    source_items: list[str] = []
    for b in sources_blocks:
        if b.kind == "list":
            source_items.extend(b.items)
    if len(source_items) < 3:
        raise AcademyError(f"{where}: ## Sources needs at least 3 entries, found {len(source_items)}")
    if len(source_items) != item.fm["sources_count"]:
        raise AcademyError(
            f"{where}: sources_count={item.fm['sources_count']} but ## Sources has {len(source_items)} entries"
        )
    for idx, entry in enumerate(source_items, start=1):
        if not re.search(r"https?://", entry):
            raise AcademyError(f"{where}: source {idx} must include a URL")
        if not re.search(r"accessed \d{4}-\d{2}-\d{2}", entry):
            raise AcademyError(f"{where}: source {idx} must include '(accessed YYYY-MM-DD)'")
    evidence_blocks = item.section_blocks("Evidence")
    table = None
    for b in evidence_blocks:
        if b.kind == "table" and "Level" in b.header and "Claim" in b.header[0]:
            table = b
            break
    if table is None or not table.rows:
        raise AcademyError(f"{where}: ## Evidence needs a table with 'Claim' and 'Level' columns and data rows")


def _validate_item(type_: str, track_folder: str, fp: Path, rel: str, fm: dict[str, Any],
                   body: str, root: Path) -> Item:
    where = rel
    if "type" not in fm:
        raise AcademyError(f"{where}: missing frontmatter key 'type'")
    if fm["type"] != type_:
        raise AcademyError(f"{where}: frontmatter type {fm['type']!r} does not match folder type {type_!r}")
    allowed = set(COMMON_KEYS) | set(TYPE_KEYS[type_])
    missing_common = [k for k in COMMON_KEYS if k not in fm]
    missing_type = [k for k in TYPE_KEYS[type_] if k not in fm]
    unknown = sorted(k for k in fm if k not in allowed)
    if missing_common or missing_type or unknown:
        raise AcademyError(
            f"{where}: frontmatter keys problem (missing common={missing_common}, "
            f"missing type-specific={missing_type}, unknown={unknown})"
        )
    item_id = _require_str(fm, "id", where)
    slug = _require_str(fm, "slug", where)
    title = _require_str(fm, "title", where)
    level = fm["level"]
    track = _require_str(fm, "track", where)
    status = fm["status"]
    minutes = _require_int(fm, "minutes", where)
    seo_title = _require_str(fm, "seo_title", where)
    seo_description = _require_str(fm, "seo_description", where)
    updated = parse_date(fm.get("updated"), "updated", where)

    if not SLUG_RE.match(slug):
        raise AcademyError(f"{where}: invalid slug {slug!r} (lowercase letters/digits/hyphens only)")
    expected_ids = {
        "path": f"path-{slug}",
        "tutorial": f"tut-{slug}",
        "project": f"project-{slug}",
        "science": f"science-{slug}",
    }
    if type_ == "lesson":
        if not LESSON_ID_RE.match(item_id):
            raise AcademyError(f"{where}: lesson id must look like '1.1', got {item_id!r}")
    elif item_id != expected_ids[type_]:
        raise AcademyError(f"{where}: id must be {expected_ids[type_]!r}, got {item_id!r}")
    if level not in LEVELS:
        raise AcademyError(f"{where}: level must be one of {LEVELS}, got {level!r}")
    if status not in STATUSES:
        raise AcademyError(f"{where}: status must be one of {STATUSES}, got {status!r}")
    if type_ == "lesson" or track_folder:
        if track not in TRACKS:
            raise AcademyError(f"{where}: lesson track must be one of {TRACKS}, got {track!r}")
        if track != track_folder:
            raise AcademyError(f"{where}: track {track!r} does not match track folder {track_folder!r}")
    elif track not in set(TRACKS) | {"cross-track", "paths"}:
        raise AcademyError(f"{where}: track {track!r} is not a known track, 'cross-track' or 'paths'")
    if len(seo_title) > 60:
        raise AcademyError(f"{where}: seo_title is {len(seo_title)} chars (limit 60)")
    if len(seo_description) > 155:
        raise AcademyError(f"{where}: seo_description is {len(seo_description)} chars (limit 155)")

    stem = fp.stem
    if type_ == "lesson":
        if not (stem == slug or re.fullmatch(r"\d+-" + re.escape(slug), stem)):
            raise AcademyError(f"{where}: lesson filename must be '<order>-<slug>.md' (or '<slug>.md') for slug {slug!r}")
    elif stem != slug:
        raise AcademyError(f"{where}: filename must be {slug + '.md'!r} to match slug {slug!r}")

    if fp.parent != root / "academy" / "content" / TYPE_PLURAL[type_] / track_folder:
        raise AcademyError(f"{where}: file is not in its canonical content folder")

    for key in TYPE_KEYS[type_]:
        if key in LIST_KEYS:
            _require_str_list(fm, key, where)

    if type_ == "tutorial":
        _require_str(fm, "lesson", where)
        _require_str(fm, "project", where)
        if fm["video_status"] not in VIDEO_STATUSES:
            raise AcademyError(f"{where}: video_status must be one of {VIDEO_STATUSES}")
        _require_int(fm, "video_seconds", where)
    elif type_ == "project":
        _require_str(fm, "path", where)
    elif type_ == "science":
        parse_date(fm.get("reviewed_on"), "reviewed_on", where)
        if fm["evidence"] not in EVIDENCE_LEVELS:
            raise AcademyError(f"{where}: evidence must be one of {EVIDENCE_LEVELS}")
        _require_int(fm, "sources_count", where)

    for ref in _require_str_list(fm, "ams", where) if "ams" in TYPE_KEYS[type_] else []:
        validate_repo_rel(ref, f"{where} ams", kind="file")
    for ref in _require_str_list(fm, "assets", where) if "assets" in TYPE_KEYS[type_] else []:
        validate_repo_rel(ref, f"{where} assets", kind="any")
    if "downloads" in TYPE_KEYS[type_]:
        for ref in _require_str_list(fm, "downloads", where):
            validate_academy_rel(ref, f"{where} downloads", root, kind="file")

    preamble, sections = split_sections(body, where)
    titles = [t for t, _ in sections]
    required = REQUIRED_HEADINGS[type_]
    if titles != required:
        missing = [r for r in required if r not in titles]
        extra = [t for t in titles if t not in required]
        duplicate = sorted({t for t in titles if titles.count(t) > 1})
        raise AcademyError(
            f"{where}: '##' headings must be exactly (in order) {required}; "
            f"missing={missing}, extra={extra}, duplicate={duplicate}, found={titles}"
        )
    h1s = _headings_in_lines(preamble, level=1)
    if len(h1s) != 1:
        raise AcademyError(f"{where}: body must start with exactly one '# ' heading")
    first_nonblank = next((ln for ln in preamble if ln.strip()), "")
    if not first_nonblank.startswith("# "):
        raise AcademyError(f"{where}: first non-blank body line must be the '# ' title heading")
    h1 = h1s[0][1]

    # ```demo blocks: exactly one "id: <known-demo>" line, no duplicates per page.
    seen_demos: set[str] = set()
    for blk in parse_blocks(body.splitlines(), where):
        if blk.kind != "code" or blk.lang != "demo":
            continue
        spec: dict[str, str] = {}
        for raw in blk.text.splitlines():
            if not raw.strip():
                continue
            if ":" not in raw:
                raise AcademyError(f"{where}: demo block lines must be 'key: value', got {raw!r}")
            k, v = raw.split(":", 1)
            spec[k.strip()] = v.strip()
        if set(spec) != {"id"}:
            raise AcademyError(f"{where}: demo block must contain exactly 'id: <demo-id>'")
        did = spec["id"]
        if did not in ai.DEMO_IDS:
            raise AcademyError(f"{where}: unknown demo id {did!r}; available: {list(ai.DEMO_IDS)}")
        if did in seen_demos:
            raise AcademyError(f"{where}: duplicate demo id {did!r}")
        seen_demos.add(did)

    # Body links must resolve to existing files (external URLs and pure anchors skipped).
    for m in iter_markdown_links(body):
        target = m.group(2)
        if is_external_href(target) or target.startswith("#"):
            continue
        if target.startswith("/"):
            raise AcademyError(f"{where}: body link {target!r} must be relative, not site-absolute")
        resolved, _frag = resolve_relative(rel, target)
        if not (root / resolved).is_file():
            raise AcademyError(f"{where}: body link {target!r} does not resolve to an existing file ({resolved})")

    item = Item(
        id=item_id,
        slug=slug,
        type=type_,
        title=title,
        level=level,
        track=track,
        status=status,
        minutes=minutes,
        seo_title=seo_title,
        seo_description=seo_description,
        updated=updated,
        fm=fm,
        source_rel=rel,
        body=body,
        h1=h1,
        preamble_lines=preamble,
        sections=sections,
    )
    if type_ == "tutorial":
        _validate_tutorial_extras(item, where)
    elif type_ == "science":
        _validate_science_extras(item, where)
    return item


def _parse_json_file(path: Path, label: str) -> Any:
    try:
        return json.loads(read_text(path))
    except json.JSONDecodeError as exc:
        raise AcademyError(f"{label}: invalid JSON ({exc})") from exc


def _validate_glossary(data: Any, acad: Path) -> dict[str, Any]:
    label = "academy/glossary.json"
    if not isinstance(data, dict):
        raise AcademyError(f"{label}: top level must be an object")
    if data.get("schema") != GLOSSARY_SCHEMA:
        raise AcademyError(f"{label}: schema must be {GLOSSARY_SCHEMA!r}, got {data.get('schema')!r}")
    terms = data.get("terms")
    if not isinstance(terms, list) or not terms:
        raise AcademyError(f"{label}: 'terms' must be a non-empty array")
    for idx, term in enumerate(terms):
        loc = f"{label}: terms[{idx}]"
        if not isinstance(term, dict):
            raise AcademyError(f"{loc}: must be an object")
        allowed = {"term", "slug", "definition", "ams", "lessons", "tutorials"}
        missing = sorted(allowed - set(term))
        unknown = sorted(set(term) - allowed)
        if missing or unknown:
            raise AcademyError(f"{loc}: missing={missing}, unknown={unknown}")
        for key in ("term", "slug", "definition"):
            if not isinstance(term[key], str) or not term[key].strip():
                raise AcademyError(f"{loc}: '{key}' must be a non-empty string")
        if not SLUG_RE.match(term["slug"]):
            raise AcademyError(f"{loc}: invalid slug {term['slug']!r}")
        for key in ("ams", "lessons", "tutorials"):
            if not isinstance(term[key], list) or any(not isinstance(v, str) or not v.strip() for v in term[key]):
                raise AcademyError(f"{loc}: '{key}' must be an array of non-empty strings")
        for rel in term["ams"]:
            validate_repo_rel(rel, f"{loc} ams", kind="any")
    slugs = [t["slug"] for t in terms]
    if len(set(slugs)) != len(slugs):
        raise AcademyError(f"{label}: duplicate term slugs found")
    return data


def _validate_json_index(data: Any) -> dict[str, Any]:
    label = "academy/json-index.json"
    if not isinstance(data, dict):
        raise AcademyError(f"{label}: top level must be an object")
    if data.get("schema") != JSON_INDEX_SCHEMA:
        raise AcademyError(f"{label}: schema must be {JSON_INDEX_SCHEMA!r}, got {data.get('schema')!r}")
    props = data.get("properties")
    if not isinstance(props, list) or not props:
        raise AcademyError(f"{label}: 'properties' must be a non-empty array")
    allowed = {"path", "type", "default", "required", "range", "animatable", "module", "summary", "lessons"}
    seen: set[str] = set()
    for idx, prop in enumerate(props):
        loc = f"{label}: properties[{idx}]"
        if not isinstance(prop, dict):
            raise AcademyError(f"{loc}: must be an object")
        missing = sorted(allowed - set(prop))
        unknown = sorted(set(prop) - allowed)
        if missing or unknown:
            raise AcademyError(f"{loc}: missing={missing}, unknown={unknown}")
        for key in ("path", "type", "range", "module", "summary"):
            if not isinstance(prop[key], str) or not prop[key].strip():
                raise AcademyError(f"{loc}: '{key}' must be a non-empty string")
        if not isinstance(prop["required"], bool) or not isinstance(prop["animatable"], bool):
            raise AcademyError(f"{loc}: required/animatable must be booleans")
        if not isinstance(prop["lessons"], list) or any(not isinstance(v, str) or not v.strip() for v in prop["lessons"]):
            raise AcademyError(f"{loc}: 'lessons' must be an array of lesson ids")
        if prop["path"] in seen:
            raise AcademyError(f"{label}: duplicate property path {prop['path']!r}")
        seen.add(prop["path"])
        modules = [m.strip() for m in prop["module"].split(",")]
        if any(not m for m in modules):
            raise AcademyError(f"{loc}: bad module list {prop['module']!r}")
        for module in modules:
            validate_repo_rel(module, f"{loc} module", kind="file")
    if "legend" in data and not isinstance(data["legend"], dict):
        raise AcademyError(f"{label}: 'legend' must be an object")
    return data


def load_canonical(root: Path) -> Canonical:
    root = root.resolve()
    ROOT_AT_LOAD[0] = root
    acad = root / "academy"
    content_dir = acad / "content"
    if not acad.is_dir():
        raise AcademyError(f"{root}: academy/ folder not found")
    if not content_dir.is_dir():
        raise AcademyError("academy/content/: folder not found")
    errors: list[str] = []

    expected: list[tuple[str, str, Path]] = []
    for t in TYPES:
        plural = TYPE_PLURAL[t]
        folder = content_dir / plural
        if not folder.is_dir():
            errors.append(f"academy/content/{plural}: required folder missing")
            continue
        if t == "lesson":
            for child in sorted(folder.iterdir()):
                if not child.is_dir():
                    errors.append(f"{child.relative_to(root).as_posix()}: lessons must live in a track folder")
                    continue
                if child.name not in TRACKS:
                    errors.append(f"{child.relative_to(root).as_posix()}: unknown track folder {child.name!r}")
                    continue
                for fp in sorted(child.iterdir()):
                    if fp.is_file() and fp.suffix == ".md":
                        expected.append((t, child.name, fp))
                    else:
                        errors.append(f"{fp.relative_to(root).as_posix()}: unexpected non-lesson entry")
        else:
            for fp in sorted(folder.iterdir()):
                if fp.is_file() and fp.suffix == ".md":
                    expected.append((t, "", fp))
                else:
                    errors.append(f"{fp.relative_to(root).as_posix()}: unexpected non-content entry")
    for child in sorted(content_dir.iterdir()):
        if child.name not in TYPE_PLURAL.values():
            errors.append(f"{child.relative_to(root).as_posix()}: unknown content folder/file")
    if errors:
        raise AcademyError("\n".join(errors))

    items: list[Item] = []
    for t, track_folder, fp in expected:
        rel = fp.relative_to(root).as_posix()
        try:
            text = read_text(fp)
            fm, body = parse_frontmatter(text, rel)
            items.append(_validate_item(t, track_folder, fp, rel, fm, body, root))
        except AcademyError as exc:
            errors.append(str(exc))
    if errors:
        raise AcademyError("\n".join(errors))

    # Unique ids, slugs and content files.
    seen_ids: dict[str, str] = {}
    seen_slugs: dict[str, str] = {}
    for it in items:
        if it.id in seen_ids:
            errors.append(f"duplicate id {it.id!r}: {seen_ids[it.id]} and {it.source_rel}")
        seen_ids[it.id] = it.source_rel
        if it.slug in seen_slugs:
            errors.append(f"duplicate slug {it.slug!r}: {seen_slugs[it.slug]} and {it.source_rel}")
        seen_slugs[it.slug] = it.source_rel

    # Reference resolution: ids for lessons, slugs for the other types.
    by_id = {it.id: it for it in items}
    by_type: dict[str, list[Item]] = {t: [] for t in TYPES}
    for it in items:
        by_type[it.type].append(it)
    slug_maps: dict[str, dict[str, Item]] = {
        "tutorial": {it.slug: it for it in by_type["tutorial"]},
        "project": {it.slug: it for it in by_type["project"]},
        "science": {it.slug: it for it in by_type["science"]},
        "path": {it.slug: it for it in by_type["path"]},
    }
    ref_checks: list[tuple[str, str, str]] = [
        ("prereqs", "lesson", "id"),
        ("lessons", "lesson", "id"),
        ("tutorials", "tutorial", "slug"),
        ("projects", "project", "slug"),
        ("science", "science", "slug"),
    ]
    for it in items:
        for key, target_type, mode in ref_checks:
            if key not in TYPE_KEYS[it.type]:
                continue
            for ref in it.refs(key):
                if mode == "id":
                    ok = ref in by_id and by_id[ref].type == target_type
                else:
                    ok = ref in slug_maps[target_type]
                if not ok:
                    errors.append(f"{it.source_rel}: {key} reference {ref!r} does not resolve to a {target_type}")
        if it.type == "project":
            project_path = it.fm["path"]
            if project_path not in slug_maps["path"]:
                errors.append(f"{it.source_rel}: path reference {project_path!r} does not resolve to a path")
        if it.type == "tutorial":
            lesson_ref = it.fm["lesson"]
            if lesson_ref not in by_id or by_id[lesson_ref].type != "lesson":
                errors.append(f"{it.source_rel}: lesson reference {lesson_ref!r} does not resolve to a lesson")
            project_ref = it.fm["project"]
            if project_ref not in slug_maps["project"]:
                errors.append(f"{it.source_rel}: project reference {project_ref!r} does not resolve to a project")

    # Glossary.
    glossary: dict[str, Any] = {}
    gpath = acad / "glossary.json"
    if not gpath.is_file():
        errors.append("academy/glossary.json: file missing")
    else:
        try:
            glossary = _validate_glossary(_parse_json_file(gpath, "academy/glossary.json"), acad)
            for term in glossary["terms"]:
                for lesson_id in term["lessons"]:
                    if lesson_id not in by_id or by_id[lesson_id].type != "lesson":
                        errors.append(f"academy/glossary.json: term {term['slug']!r} lesson ref {lesson_id!r} does not resolve")
                for tut_slug in term["tutorials"]:
                    if tut_slug not in slug_maps["tutorial"]:
                        errors.append(f"academy/glossary.json: term {term['slug']!r} tutorial ref {tut_slug!r} does not resolve")
        except AcademyError as exc:
            errors.append(str(exc))

    # JSON index.
    json_index: dict[str, Any] = {}
    jpath = acad / "json-index.json"
    if not jpath.is_file():
        errors.append("academy/json-index.json: file missing")
    else:
        try:
            json_index = _validate_json_index(_parse_json_file(jpath, "academy/json-index.json"))
            for prop in json_index["properties"]:
                for lesson_id in prop["lessons"]:
                    if lesson_id not in by_id or by_id[lesson_id].type != "lesson":
                        errors.append(f"academy/json-index.json: property {prop['path']!r} lesson ref {lesson_id!r} does not resolve")
            prop_paths = {p["path"] for p in json_index["properties"]}
            for it in by_type["lesson"]:
                for json_path in it.refs("json"):
                    if json_path not in prop_paths:
                        errors.append(f"{it.source_rel}: json reference {json_path!r} is not in academy/json-index.json")
        except AcademyError as exc:
            errors.append(str(exc))

    # Examples: all files are copied to targets; every *.json must parse.
    examples: list[str] = []
    ex_dir = acad / "examples"
    if not ex_dir.is_dir():
        errors.append("academy/examples/: folder missing")
    else:
        for fp in sorted(ex_dir.rglob("*")):
            if fp.is_dir():
                continue
            if fp.suffix == ".json":
                try:
                    payload = _parse_json_file(fp, fp.relative_to(root).as_posix())
                    if not isinstance(payload, dict):
                        errors.append(f"{fp.relative_to(root).as_posix()}: example project root must be a JSON object")
                except AcademyError as exc:
                    errors.append(str(exc))
            examples.append(fp.relative_to(root).as_posix())

    if errors:
        raise AcademyError("\n".join(errors))

    items.sort(key=_item_sort_key)
    canon = Canonical(
        root=root,
        items=items,
        glossary=glossary,
        json_index=json_index,
        examples=examples,
        by_id=by_id,
        by_source={it.source_rel: it for it in items},
        by_type=by_type,
    )
    return canon


def _item_sort_key(it: Item) -> tuple[Any, ...]:
    if it.type == "lesson":
        return (1, tuple(int(part) for part in it.id.split(".")), it.slug)
    order = {"path": 0, "tutorial": 2, "project": 3, "science": 4}
    return (order[it.type], (), it.slug)


# ---------------------------------------------------------------------------
# Inline + block HTML rendering
# ---------------------------------------------------------------------------

LINK_TEXT_RE = re.compile(r"\[([^\]\n]+)\]\(([^)\s]+)\)")
AUTOLINK_RE = re.compile(r"<((?:https?|mailto:)[^>\s]+)>")


def _unique_id(base: str, used: set[str]) -> str:
    candidate = base or "section"
    if candidate not in used:
        used.add(candidate)
        return candidate
    n = 2
    while f"{candidate}-{n}" in used:
        n += 1
    out = f"{candidate}-{n}"
    used.add(out)
    return out


def _anchor_html(label_html: str, href: str, resolve: Callable[[str], str] | None) -> str:
    if is_external_href(href):
        return f'<a class="external" href="{esc_attr(href)}" target="_blank" rel="noopener noreferrer">{label_html}</a>'
    final = resolve(href) if resolve else href
    return f'<a href="{esc_attr(final)}">{label_html}</a>'


def render_inline(text: str, resolve: Callable[[str], str] | None = None) -> str:
    out: list[str] = []
    buf: list[str] = []
    i = 0
    n = len(text)

    def flush() -> None:
        if buf:
            out.append(esc_text("".join(buf)))
            buf.clear()

    while i < n:
        ch = text[i]
        if ch == "`":
            j = i
            while j < n and text[j] == "`":
                j += 1
            ticks = j - i
            k = text.find("`" * ticks, j)
            if k != -1:
                flush()
                out.append("<code>" + esc_text(text[j:k]) + "</code>")
                i = k + ticks
                continue
            buf.append(text[i:j])
            i = j
            continue
        if ch == "*":
            if text.startswith("**", i):
                k = text.find("**", i + 2)
                if k > i + 2:
                    flush()
                    out.append("<strong>" + render_inline(text[i + 2:k], resolve) + "</strong>")
                    i = k + 2
                    continue
                buf.append("**")
                i += 2
                continue
            k = text.find("*", i + 1)
            if k > i + 1:
                flush()
                out.append("<em>" + render_inline(text[i + 1:k], resolve) + "</em>")
                i = k + 1
                continue
            buf.append("*")
            i += 1
            continue
        if ch == "[":
            m = LINK_TEXT_RE.match(text, i)
            if m:
                flush()
                label_html = render_inline(m.group(1), resolve)
                out.append(_anchor_html(label_html, m.group(2), resolve))
                i = m.end()
                continue
        if ch == "<":
            m = AUTOLINK_RE.match(text, i)
            if m:
                flush()
                url = m.group(1)
                out.append(
                    f'<a class="external" href="{esc_attr(url)}" target="_blank" '
                    f'rel="noopener noreferrer">{esc_text(url)}</a>'
                )
                i = m.end()
                continue
        buf.append(ch)
        i += 1
    flush()
    return "".join(out)


TASK_RE = re.compile(r"^\[([ xX])\]\s+(.*)$")


def _demo_id_from_block(block: Block) -> str:
    m = re.search(r"^id:\s*([a-z0-9-]+)\s*$", block.text, re.M)
    if not m:
        raise AcademyError("demo block without 'id: <demo-id>'")
    return m.group(1)


def render_blocks_html(
    blocks: list[Block],
    *,
    resolve: Callable[[str], str] | None = None,
    heading_shift: int = 0,
    id_prefix: str = "",
    used_ids: set[str] | None = None,
    first_heading_id: str | None = None,
    interactive_demos: bool = True,
) -> str:
    if used_ids is None:
        used_ids = set()
    out: list[str] = []
    first_pending = first_heading_id is not None
    for b in blocks:
        if b.kind == "heading":
            lvl = max(1, min(6, b.level + heading_shift))
            if first_pending:
                hid = first_heading_id or "section"
                used_ids.add(hid)
                first_pending = False
            else:
                hid = _unique_id(id_prefix + slugify(plain_inline(b.text)), used_ids)
            out.append(f'<h{lvl} id="{esc_attr(hid)}">{render_inline(b.text, resolve)}</h{lvl}>')
        elif b.kind == "paragraph":
            out.append(f"<p>{render_inline(b.text, resolve)}</p>")
        elif b.kind == "quote":
            parts = [render_inline(line, resolve) for line in b.lines if line.strip()]
            if parts:
                out.append("<blockquote><p>" + "<br>\n".join(parts) + "</p></blockquote>")
        elif b.kind == "list":
            tag = "ol" if b.ordered else "ul"
            start_attr = f' start="{b.start}"' if b.ordered and b.start != 1 else ""
            out.append(f"<{tag}{start_attr}>")
            for raw in b.items:
                task = TASK_RE.match(raw)
                if task:
                    checked = " checked" if task.group(1).lower() == "x" else ""
                    out.append(
                        '<li class="task"><label><input type="checkbox" disabled'
                        + checked
                        + f'> <span>{render_inline(task.group(2), resolve)}</span></label></li>'
                    )
                else:
                    out.append(f"<li>{render_inline(raw, resolve)}</li>")
            out.append(f"</{tag}>")
        elif b.kind == "table":
            out.append('<div class="table-wrap"><table><thead><tr>')
            for cell in b.header:
                out.append(f'<th scope="col">{render_inline(cell, resolve)}</th>')
            out.append("</tr></thead><tbody>")
            for row in b.rows:
                out.append("<tr>")
                for cell in row:
                    out.append(f"<td>{render_inline(cell, resolve)}</td>")
                out.append("</tr>")
            out.append("</tbody></table></div>")
        elif b.kind == "code":
            if b.lang == "demo":
                if interactive_demos:
                    out.append(ai.interactive_demo_html(_demo_id_from_block(b)))
                else:
                    out.append(ai.offline_demo_html(_demo_id_from_block(b)))
                continue
            cls = f' class="language-{esc_attr(b.lang)}"' if b.lang else ""
            out.append(f'<pre tabindex="0"><code{cls}>{esc_text(b.text)}</code></pre>')
        else:
            raise AcademyError(f"unknown block kind {b.kind!r}")
    return "\n".join(out)


def blocks_plain_text(blocks: list[Block]) -> str:
    parts: list[str] = []
    for b in blocks:
        if b.kind in ("heading", "paragraph"):
            parts.append(plain_inline(b.text))
        elif b.kind == "quote":
            parts.extend(plain_inline(x) for x in b.lines if x.strip())
        elif b.kind == "list":
            for item in b.items:
                t = TASK_RE.sub(lambda m: m.group(2), item)
                parts.append(plain_inline(t))
        elif b.kind == "table":
            parts.extend(plain_inline(c) for c in b.header)
            for row in b.rows:
                parts.extend(plain_inline(c) for c in row)
        elif b.kind == "code":
            if b.lang == "demo":
                continue
            parts.append(b.text)
    return re.sub(r"\s+", " ", " ".join(parts)).strip()


# ---------------------------------------------------------------------------
# Target mapping: canonical source -> docs Helpbook / web bundle / offline.html
# ---------------------------------------------------------------------------

def web_public_url(web_rel: str) -> str:
    return f"{WEB_PREFIX}/{web_rel.lstrip('/')}"


def _prepend_notice_if_markdown(rel: str, data: bytes) -> bytes:
    if rel.endswith(".md"):
        return (NOTICE + "\n\n").encode("utf-8") + data.lstrip(b"\xef\xbb\xbf")
    return data


class TargetMaps:
    """Resolves canonical repo-relative link targets for every output surface."""

    def __init__(self, canon: Canonical):
        self.canon = canon
        self.root = canon.root
        self.docs_extra: dict[str, bytes] = {}
        self.web_extra: dict[str, bytes] = {}
        self._seed_copies()

    def _seed_copies(self) -> None:
        for src_rel in self.canon.examples:
            tail = src_rel[len("academy/examples/"):]
            data = (self.root / src_rel).read_bytes()
            self.docs_extra[f"examples/{tail}"] = data
            self.web_extra[f"downloads/examples/{tail}"] = data
        schema = self.root / "academy" / "CONTENT-SCHEMA.md"
        if schema.is_file():
            data = _prepend_notice_if_markdown("CONTENT-SCHEMA.md", schema.read_bytes())
            self.docs_extra["CONTENT-SCHEMA.md"] = data
            self.web_extra["downloads/CONTENT-SCHEMA.md"] = data
        # Any frontmatter download must be copied too (examples are already seeded).
        for it in self.canon.items:
            for rel in it.refs("downloads"):
                self.docs_target_for("academy/" + rel)
                self.web_target_for("academy/" + rel)
        # A4: recorded tutorial videos live under academy/media/tutorials/<slug>/.
        for it in self.canon.of_type("tutorial"):
            if not _tutorial_is_recorded(it):
                continue
            rel = ai.tutorial_video_rel(it.slug)
            source = self.root / "academy" / rel
            if not source.is_file():
                raise AcademyError(
                    f"{it.source_rel}: video_status is 'recorded' but academy/{rel} is missing; "
                    "run scripts/academy_video.py"
                )
            self.web_extra[rel] = source.read_bytes()

    def _copy_bytes(self, source_rel: str) -> bytes:
        data = (self.root / source_rel).read_bytes()
        if source_rel == "academy/CONTENT-SCHEMA.md" or source_rel.endswith(".md"):
            return (NOTICE + "\n\n").encode("utf-8") + data.lstrip(b"\xef\xbb\xbf")
        return data

    def docs_target_for(self, resolved_rel: str) -> str:
        it = self.canon.by_source.get(resolved_rel)
        if it is not None:
            return it.doc_rel
        if resolved_rel == "academy/glossary.json":
            return "GLOSSARY.md"
        if resolved_rel == "academy/json-index.json":
            return "JSON-INDEX.md"
        if resolved_rel == "academy/README.md":
            return "README.md"
        if resolved_rel == "academy/CONTENT-SCHEMA.md":
            return "CONTENT-SCHEMA.md"
        if resolved_rel.startswith("academy/examples/"):
            tail = resolved_rel[len("academy/examples/"):]
            target = f"examples/{tail}"
        elif resolved_rel.startswith("academy/"):
            target = "downloads/" + resolved_rel[len("academy/"):]
        else:
            target = "_files/" + resolved_rel
        if target not in self.docs_extra and target != "README.md":
            self.docs_extra[target] = self._copy_bytes(resolved_rel)
        return target

    def web_target_for(self, resolved_rel: str) -> str:
        it = self.canon.by_source.get(resolved_rel)
        if it is not None:
            return f"{it.plural}/{it.slug}/index.html"
        if resolved_rel == "academy/glossary.json":
            return "glossary/index.html"
        if resolved_rel == "academy/json-index.json":
            return "json-reference/index.html"
        if resolved_rel == "academy/README.md":
            return "index.html"
        if resolved_rel == "academy/CONTENT-SCHEMA.md":
            return "library/index.html"
        if resolved_rel.startswith("academy/examples/"):
            target = "downloads/examples/" + resolved_rel[len("academy/examples/"):]
        elif resolved_rel.startswith("academy/"):
            target = "downloads/" + resolved_rel[len("academy/"):]
        else:
            target = "downloads/_files/" + resolved_rel
        if target not in self.web_extra:
            self.web_extra[target] = self._copy_bytes(resolved_rel)
        return target

    def docs_href(self, source_rel: str, current_doc_rel: str, href: str) -> str:
        if is_external_href(href) or href.startswith("#"):
            return href
        resolved, frag = resolve_relative(source_rel, href)
        target = self.docs_target_for(resolved)
        rel = posixpath.relpath(target, posixpath.dirname(current_doc_rel) or ".")
        return rel + (("#" + frag) if frag else "")

    def web_href(self, source_rel: str, href: str) -> str:
        if is_external_href(href) or href.startswith("#"):
            return href
        resolved, frag = resolve_relative(source_rel, href)
        it = self.canon.by_source.get(resolved)
        if it is not None:
            base = it.url
        elif resolved == "academy/glossary.json":
            base = f"{WEB_PREFIX}/glossary"
        elif resolved == "academy/json-index.json":
            base = f"{WEB_PREFIX}/json-reference"
        elif resolved == "academy/README.md":
            base = WEB_PREFIX
        elif resolved == "academy/CONTENT-SCHEMA.md":
            base = f"{WEB_PREFIX}/library"
        else:
            base = web_public_url(self.web_target_for(resolved))
        return base + (("#" + frag) if frag else "")

    def offline_href(self, source_rel: str, href: str) -> str:
        if is_external_href(href) or href.startswith("#"):
            return href
        resolved, frag = resolve_relative(source_rel, href)
        it = self.canon.by_source.get(resolved)
        if it is not None:
            base = f"#page-{it.plural}-{it.slug}"
            return base + (("#" + frag) if frag else "")
        if resolved == "academy/glossary.json":
            return "#glossary"
        if resolved == "academy/json-index.json":
            return "#json-reference"
        if resolved == "academy/README.md":
            return "#home"
        target = self.docs_target_for(resolved)
        return target + (("#" + frag) if frag else "")

    def web_downloads(self, it: Item) -> list[str]:
        return [web_public_url(f"downloads/{rel}") for rel in it.refs("downloads")]

    def rewrite_body_for_docs(self, item: Item) -> str:
        return rewrite_markdown_targets(
            item.body,
            lambda target: None if (is_external_href(target) or target.startswith("#"))
            else self.docs_href(item.source_rel, item.doc_rel, target),
        )

    def rewrite_body_for_web_mirror(self, item: Item) -> str:
        return rewrite_markdown_targets(
            item.body,
            lambda target: None if (is_external_href(target) or target.startswith("#"))
            else self.web_href(item.source_rel, target),
        )


# ---------------------------------------------------------------------------
# HTML shell, CSS, JSON-LD
# ---------------------------------------------------------------------------

BASE_CSS = r"""
:root{color-scheme:dark;--bg:#141110;--bg2:#1b1613;--panel:#211b17;--line:#3b2f25;--ink:#f5eedd;--sub:#ead9c2;--muted:#b9a58e;--gold:#d6a84e;--gold2:#f0cd8a;--focus:#ffd98a;--radius:14px;--max:76rem}
*{box-sizing:border-box}
html{scroll-behavior:smooth}
body{margin:0;background:radial-gradient(1100px 560px at 88% -8%,#2b2017 0,transparent 62%),var(--bg);color:var(--ink);font:16px/1.66 system-ui,-apple-system,"Segoe UI",Roboto,"Noto Sans",sans-serif;-webkit-text-size-adjust:100%}
img{max-width:100%;height:auto}
a{color:var(--gold2);text-decoration-thickness:.08em;text-underline-offset:.18em}
a:hover{color:#fff3d6}
a:focus-visible,button:focus-visible,input:focus-visible,summary:focus-visible,[tabindex]:focus-visible{outline:3px solid var(--focus);outline-offset:3px;border-radius:6px}
.wrap{width:min(100% - 2rem,var(--max));margin-inline:auto}
.skip-link{position:absolute;left:1rem;top:-4rem;z-index:100;background:var(--gold);color:#1a1208;padding:.6rem 1rem;border-radius:8px;font-weight:700}
.skip-link:focus{top:1rem}
.site-header{position:sticky;top:0;z-index:20;background:rgba(20,17,16,.94);backdrop-filter:blur(8px);border-bottom:1px solid var(--line)}
.header-row{display:flex;flex-wrap:wrap;align-items:center;gap:.6rem 1.2rem;padding:.7rem 0}
.brand{display:flex;align-items:center;gap:.65rem;color:var(--ink);text-decoration:none;font-weight:700;letter-spacing:.01em}
.brand-mark{display:grid;place-items:center;width:2.1rem;height:2.1rem;border-radius:10px;background:linear-gradient(145deg,var(--gold),#8e6424);color:#1a1208;font-family:Georgia,serif;font-size:1.15rem}
.brand small{display:block;font-weight:500;color:var(--muted);font-size:.74rem;letter-spacing:.06em;text-transform:uppercase}
.site-nav{display:flex;flex-wrap:wrap;gap:.2rem .4rem;margin-left:auto}
.site-nav a{color:var(--sub);text-decoration:none;padding:.4rem .65rem;border-radius:999px;font-size:.93rem}
.site-nav a:hover{background:#2a221c;color:#fff}
.site-nav a[aria-current="page"]{background:#31261c;color:var(--gold2);font-weight:600}
main{display:block;padding:1.5rem 0 3rem}
.crumbs{font-size:.85rem;color:var(--muted);margin:0 0 1rem}
.crumbs ol{list-style:none;display:flex;flex-wrap:wrap;gap:.35rem;margin:0;padding:0}
.crumbs li+li::before{content:"›";margin-right:.35rem;color:#8d7a66}
.crumbs a{color:var(--sub)}
.kicker{color:var(--gold);font-size:.78rem;letter-spacing:.14em;text-transform:uppercase;font-weight:700;margin:0 0 .35rem}
h1,h2,h3,h4{font-family:Georgia,"Times New Roman",serif;line-height:1.22;color:var(--ink);margin:2rem 0 .65rem;text-wrap:balance}
h1{font-size:clamp(1.75rem,5vw,2.7rem);margin-top:.2rem}
h2{font-size:clamp(1.32rem,3.4vw,1.75rem);padding-top:.4rem;border-top:1px solid var(--line)}
h3{font-size:1.16rem;color:var(--gold2)}
h4{font-size:1.02rem;color:var(--sub)}
p{margin:.65rem 0}
.lead{font-size:1.1rem;color:var(--sub);max-width:62ch}
.muted{color:var(--muted)}
.hero{padding:2rem 0 1rem}
.hero .lead{font-size:1.15rem}
.pills{display:flex;flex-wrap:wrap;gap:.45rem;margin:.8rem 0 0;padding:0;list-style:none}
.pill{display:inline-flex;align-items:center;gap:.3rem;background:#2a211b;border:1px solid var(--line);color:var(--sub);border-radius:999px;padding:.22rem .7rem;font-size:.82rem;line-height:1.5}
.pill.gold{border-color:#6f5427;color:var(--gold2)}
.grid{display:grid;grid-template-columns:1fr;gap:1rem;margin:1rem 0 2rem}
@media(min-width:680px){.grid{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(min-width:1040px){.grid.cols-3{grid-template-columns:repeat(3,minmax(0,1fr))}}
.card{display:flex;flex-direction:column;gap:.45rem;background:linear-gradient(180deg,var(--panel),#1a1512);border:1px solid var(--line);border-radius:var(--radius);padding:1.05rem 1.1rem}
.card h3{margin:.1rem 0 0;font-size:1.14rem}
.card h3 a{color:var(--ink);text-decoration:none}
.card h3 a:hover{color:var(--gold2);text-decoration:underline}
.card p{margin:.15rem 0;color:var(--sub)}
.card .more{margin-top:auto;padding-top:.5rem;font-weight:600}
.card .meta{color:var(--muted);font-size:.82rem}
.doc{max-width:82ch}
.doc>.pills{margin-top:0}
blockquote{margin:1rem 0;padding:.7rem 1rem;border-left:3px solid var(--gold);background:#1d1713;border-radius:0 10px 10px 0;color:var(--sub)}
blockquote p{margin:0}
code{font-family:ui-monospace,SFMono-Regular,Consolas,"Liberation Mono",monospace;font-size:.9em;background:#2c231c;color:#f7e8cf;padding:.1em .36em;border-radius:5px;overflow-wrap:anywhere}
pre{background:#0f0d0c;border:1px solid var(--line);border-radius:12px;padding:1rem;overflow-x:auto;line-height:1.55}
pre code{background:none;padding:0;font-size:.86rem;white-space:pre;overflow-wrap:normal}
.table-wrap{overflow-x:auto;margin:1rem 0;border:1px solid var(--line);border-radius:12px;background:#191411}
table{border-collapse:collapse;width:100%;font-size:.92rem}
th,td{text-align:left;vertical-align:top;padding:.55rem .7rem;border-bottom:1px solid #2e251e}
th{background:#241c16;color:var(--gold2);font-weight:600;white-space:nowrap}
tr:last-child td{border-bottom:0}
td code{white-space:nowrap}
ol,ul{padding-left:1.35rem}
li{margin:.3rem 0}
li.task{list-style:none;margin-left:-1.3rem}
li.task label{display:flex;gap:.55rem;align-items:flex-start}
li.task input{margin-top:.32rem;accent-color:var(--gold)}
.related,.downloads{margin-top:2.2rem;padding:1rem 1.1rem;background:#1a1512;border:1px solid var(--line);border-radius:var(--radius)}
.related h2,.downloads h2{margin:0 0 .5rem;border:0;padding:0;font-size:1.2rem}
.link-list{list-style:none;padding:0;margin:.3rem 0;display:grid;gap:.35rem}
.link-list li{display:flex;flex-wrap:wrap;gap:.4rem .7rem;align-items:baseline}
.tag{display:inline-block;font-size:.72rem;letter-spacing:.06em;text-transform:uppercase;color:var(--gold);border:1px solid #5b4626;border-radius:5px;padding:.05rem .4rem;white-space:nowrap}
.source-note{margin-top:1.4rem;color:var(--muted);font-size:.82rem}
.section-head{display:flex;flex-wrap:wrap;align-items:baseline;justify-content:space-between;gap:.5rem;margin-top:2.4rem;border-top:1px solid var(--line)}
.section-head h2{border:0;margin:0;padding-top:.8rem}
.section-head .count{color:var(--muted);font-size:.86rem}
.term,.prop{background:#1a1512;border:1px solid var(--line);border-radius:12px;padding:1rem 1.1rem;margin:.9rem 0;scroll-margin-top:6rem}
.term h2,.term h3,.prop h3,.prop h4{margin:0 0 .3rem;border:0;padding:0}
.prop dl{display:grid;grid-template-columns:1fr;gap:.3rem .9rem;margin:.6rem 0 0}
@media(min-width:640px){.prop dl{grid-template-columns:repeat(2,minmax(0,1fr))}}
.prop dl>div{background:#211a15;border-radius:8px;padding:.4rem .6rem}
.prop dt{font-size:.72rem;letter-spacing:.08em;text-transform:uppercase;color:var(--gold)}
.prop dd{margin:0;color:var(--sub);font-size:.9rem;overflow-wrap:anywhere}
.letter-nav{display:flex;flex-wrap:wrap;gap:.35rem;margin:1rem 0;padding:0;list-style:none}
.letter-nav a{display:inline-block;min-width:2rem;text-align:center;padding:.25rem .45rem;border:1px solid var(--line);border-radius:8px;text-decoration:none;background:#1d1713}
.legend{background:#1a1512;border:1px solid var(--line);border-radius:12px;padding:.7rem 1rem;margin:1rem 0}
.legend summary{cursor:pointer;color:var(--gold2);font-weight:600}
.search-box{display:flex;flex-wrap:wrap;gap:.6rem;align-items:flex-end;margin:1rem 0;padding:1rem;background:#1a1512;border:1px solid var(--line);border-radius:var(--radius)}
.search-box label{display:block;font-weight:600;margin-bottom:.25rem}
.search-box input{flex:1 1 18rem;min-width:0;background:#0f0d0c;color:var(--ink);border:1px solid #4a3b2c;border-radius:10px;padding:.7rem .85rem;font:inherit}
.btn{background:var(--gold);color:#1a1208;border:0;border-radius:10px;padding:.7rem 1rem;font:inherit;font-weight:700;cursor:pointer}
.results{list-style:none;padding:0;margin:1rem 0;display:grid;gap:.7rem}
.results li{background:#1a1512;border:1px solid var(--line);border-radius:12px;padding:.8rem 1rem}
.results h3{margin:0 0 .2rem;font-size:1.05rem}
.snippet{color:var(--sub);font-size:.92rem;margin:.25rem 0 0}
.hit{background:#4a3a18;color:#fff3d6;padding:0 .12em;border-radius:3px}
.site-footer{border-top:1px solid var(--line);background:#100d0c;padding:1.6rem 0 2.2rem;color:var(--muted);font-size:.88rem}
.site-footer p{margin:.3rem 0}
.fine{font-size:.8rem}
.offline-nav{display:flex;flex-wrap:wrap;gap:.25rem .5rem;margin-left:auto}
.offline-nav a{color:var(--sub);text-decoration:none;padding:.35rem .6rem;border-radius:999px;font-size:.9rem}
.offline-nav a:hover{background:#2a221c}
.offline-section{padding-top:.5rem}
.page{margin:0 0 2.5rem;padding:0 0 1rem;border-bottom:1px solid var(--line);scroll-margin-top:5rem}
.page:last-of-type{border-bottom:0}
.page-links{font-size:.86rem;margin-top:1rem}
.to-top{font-size:.82rem}
.page-nav{background:#1a1512;border:1px solid var(--line);border-radius:var(--radius);padding:1rem 1.1rem;margin:1rem 0}
.page-nav h2{margin:0 0 .4rem;border:0;padding:0;font-size:1.15rem}
.page-nav ol,.page-nav ul{columns:1;margin:.2rem 0}
@media(min-width:760px){.page-nav ul.cols{columns:2}}
.home-hero h1{font-size:clamp(2.2rem,7vw,3.4rem)}
.stat-strip{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:.6rem;margin:1rem 0 1.5rem;padding:0;list-style:none}
@media(min-width:680px){.stat-strip{grid-template-columns:repeat(4,minmax(0,1fr))}}
.stat-strip li{background:#1a1512;border:1px solid var(--line);border-radius:12px;padding:.7rem .8rem}
.stat-strip strong{display:block;font-size:1.35rem;color:var(--gold2);font-family:Georgia,serif}
.stat-strip span{font-size:.82rem;color:var(--muted)}
@media(prefers-reduced-motion:reduce){html{scroll-behavior:auto}*{animation:none!important;transition:none!important}}
@media print{.site-header,.site-footer,.skip-link,.page-links{display:none}body{background:#fff;color:#000}a{color:#000}}
""".strip() + "\n" + ai.INTERACTIVE_CSS + "\n"


DEFAULT_WEB_NAV = [
    ("Home", WEB_PREFIX, "home"),
    ("Glossary", f"{WEB_PREFIX}/glossary", "glossary"),
    ("JSON reference", f"{WEB_PREFIX}/json-reference", "json"),
    ("Search", f"{WEB_PREFIX}/search", "search"),
    ("Library", f"{WEB_PREFIX}/library", "library"),
]


def html_shell(
    *,
    title: str,
    description: str,
    canonical: str | None,
    body_html: str,
    jsonld: list[dict[str, Any]] | None = None,
    current: str = "",
    og_type: str = "article",
    nav: list[tuple[str, str, str]] | None = None,
    lang: str = "hi-Latn",
    body_id: str | None = None,
    extra_head: str = "",
    footer_note: str = "",
    noindex: bool = False,
    brand_href: str = WEB_PREFIX,
    app_js: str = "",
    page_id: str = "",
    page_type: str = "",
) -> str:
    nav = DEFAULT_WEB_NAV if nav is None else nav
    head: list[str] = [
        "<!DOCTYPE html>",
        NOTICE,
        f'<html lang="{esc_attr(lang)}">',
        "<head>",
        '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        f"<title>{esc_text(title)}</title>",
        f'<meta name="description" content="{esc_attr(description)}">',
    ]
    if canonical:
        head.append(f'<link rel="canonical" href="{esc_attr(canonical)}">')
        head.append('<meta property="og:site_name" content="AMS Academy">')
        head.append(f'<meta property="og:type" content="{esc_attr(og_type)}">')
        head.append(f'<meta property="og:title" content="{esc_attr(title)}">')
        head.append(f'<meta property="og:description" content="{esc_attr(description)}">')
        head.append(f'<meta property="og:url" content="{esc_attr(canonical)}">')
        head.append('<meta property="og:locale" content="hi_IN">')
        head.append('<meta name="twitter:card" content="summary">')
        head.append(f'<meta name="twitter:title" content="{esc_attr(title)}">')
        head.append(f'<meta name="twitter:description" content="{esc_attr(description)}">')
    if noindex:
        head.append('<meta name="robots" content="noindex">')
    head.append('<meta name="theme-color" content="#141110">')
    head.append("<style>\n" + BASE_CSS + "</style>")
    for idx, obj in enumerate(jsonld or []):
        payload = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
        head.append(f'<script type="application/ld+json" data-jsonld="{idx}">{payload}</script>')
    if extra_head:
        head.append(extra_head)
    head.append("</head>")
    nav_links = []
    for label, href, key in nav:
        current_attr = ' aria-current="page"' if key == current else ""
        nav_links.append(f'<a href="{esc_attr(href)}"{current_attr}>{esc_text(label)}</a>')
    nav_html = "".join(nav_links)
    body_attr = f' id="{esc_attr(body_id)}"' if body_id else ""
    if app_js:
        body_attr += f' data-ams-page="{esc_attr(page_id or "home")}" data-ams-type="{esc_attr(page_type or "home")}"'
    footer_extra = f"<p>{footer_note}</p>" if footer_note else ""
    app_html = [app_js] if app_js else []
    return "\n".join(
        head
        + [
            f"<body{body_attr}>",
            '<a class="skip-link" href="#main">Seedha content par jao</a>',
            '<header class="site-header"><div class="wrap header-row">',
            f'<a class="brand" href="{esc_attr(brand_href)}"><span class="brand-mark" aria-hidden="true">A</span>'
            "<span><strong>AMS Academy</strong><small>Abundance India Studio</small></span></a>",
            f'<nav class="site-nav" aria-label="Academy">{nav_html}</nav>',
            "</div></header>",
            '<main id="main" tabindex="-1">',
            body_html,
            "</main>",
            '<footer class="site-footer"><div class="wrap">',
            "<p><strong>AMS Academy</strong> — Abundance India Studio · Understand the science. Master the tools. Create anything.</p>",
            '<p class="fine">Generated from <code>academy/</code> by <code>scripts/academy_build.py</code> — generated pages ko manually edit mat karo.</p>',
            footer_extra,
            "</div></footer>",
            *app_html,
            "</body>",
            "</html>",
            "",
        ]
    )


def jsonld_breadcrumb(base_url: str, crumbs: list[tuple[str, str]]) -> dict[str, Any]:
    return {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": idx, "name": name, "item": base_url + path}
            for idx, (name, path) in enumerate(crumbs, start=1)
        ],
    }


def jsonld_content(item: Item, base_url: str) -> dict[str, Any]:
    common: dict[str, Any] = {
        "@context": "https://schema.org",
        "@type": "Course" if item.type == "path" else "LearningResource",
        "name": item.title,
        "description": item.seo_description,
        "url": base_url + item.url,
        "inLanguage": "hi-IN",
        "educationalLevel": item.level,
        "timeRequired": f"PT{item.minutes}M",
        "dateModified": item.updated,
        "isAccessibleForFree": True,
        "provider": {"@type": "Organization", "name": "Abundance India Studio", "url": base_url},
    }
    if item.type == "path":
        common["learningResourceType"] = "Learning path"
        common["teaches"] = item.refs("outcomes")
    else:
        common["learningResourceType"] = TYPE_LABELS[item.type]
    return common


# ---------------------------------------------------------------------------
# Reference pages: glossary + JSON property index
# ---------------------------------------------------------------------------

def md_code(value: Any) -> str:
    s = str(value)
    if "`" in s:
        return "`` " + s + " ``"
    return "`" + s + "`"


def glossary_terms(canon: Canonical) -> list[dict[str, Any]]:
    return sorted(canon.glossary["terms"], key=lambda t: (t["term"].casefold(), t["slug"]))


def _lesson_link_md(canon: Canonical, lesson_id: str, link_builder: Callable[[Item], str]) -> str:
    it = canon.by_id[lesson_id]
    return f"[{lesson_id} — {it.title}]({link_builder(it)})"


def _tutorial_link_md(canon: Canonical, slug: str, link_builder: Callable[[Item], str]) -> str:
    it = canon.tutorial_by_slug(slug)
    return f"[{it.title}]({link_builder(it)})"


def build_glossary_body(
    canon: Canonical,
    *,
    lesson_href: Callable[[Item], str],
    tutorial_href: Callable[[Item], str],
    heading_level: int = 1,
    id_prefix: str = "term-",
) -> str:
    terms = glossary_terms(canon)
    h = heading_level
    first_by_letter: dict[str, str] = {}
    for t in terms:
        letter = t["term"][0].upper()
        if not ("A" <= letter <= "Z"):
            letter = "#"
        first_by_letter.setdefault(letter, id_prefix + t["slug"])
    updated = canon.glossary.get("updated", "")
    parts: list[str] = [
        f'<header><p class="kicker">Reference</p><h{h} id="{esc_attr(id_prefix)}top">Glossary</h{h}>'
        f'<p class="lead">{len(terms)} Academy terms — simple Hinglish definitions, real AMS files aur linked lessons/tutorials ke saath.</p>'
        f'<p class="muted">Source: <code>academy/glossary.json</code> · updated {esc_text(updated)}</p></header>'
    ]
    letters = "".join(
        f'<li><a href="#{esc_attr(first_by_letter[L])}" aria-label="Terms starting with {esc_attr(L)}">{esc_text(L)}</a></li>'
        for L in sorted(first_by_letter)
    )
    parts.append(f'<nav aria-label="Alphabetical index"><ul class="letter-nav">{letters}</ul></nav>')
    for t in terms:
        tid = id_prefix + t["slug"]
        refs: list[str] = []
        if t["ams"]:
            refs.append("AMS: " + " ".join(f"<code>{esc_text(a)}</code>" for a in t["ams"]))
        if t["lessons"]:
            links = " · ".join(
                f'<a href="{esc_attr(lesson_href(canon.by_id[lid]))}">{esc_text(lid)} — {esc_text(canon.by_id[lid].title)}</a>'
                for lid in t["lessons"]
            )
            refs.append("Lessons: " + links)
        if t["tutorials"]:
            links = " · ".join(
                f'<a href="{esc_attr(tutorial_href(canon.tutorial_by_slug(slug)))}">{esc_text(canon.tutorial_by_slug(slug).title)}</a>'
                for slug in t["tutorials"]
            )
            refs.append("Tutorials: " + links)
        ref_html = "".join(f'<p class="meta">{r}</p>' for r in refs)
        parts.append(
            f'<article class="term" id="{esc_attr(tid)}"><h{h + 1}>{esc_text(t["term"])}</h{h + 1}>'
            f'<p>{esc_text(t["definition"])}</p>{ref_html}</article>'
        )
    return "\n".join(parts)


def build_glossary_markdown(canon: Canonical, link_builder: Callable[[Item], str]) -> str:
    terms = glossary_terms(canon)
    updated = canon.glossary.get("updated", "")
    letters: list[str] = []
    for t in terms:
        letter = t["term"][0].upper()
        if not ("A" <= letter <= "Z"):
            letter = "#"
        if letter not in letters:
            letters.append(letter)
    lines: list[str] = [
        NOTICE,
        "",
        "# Glossary — Academy terms",
        "",
        f"> {len(terms)} terms · source `academy/glossary.json` · updated {updated}",
        "",
        "**Jump to:** " + " · ".join(
            (f"[Other](#other)" if L == "#" else f"[{L}](#{L.lower()})") for L in sorted(letters)
        ),
        "",
    ]
    for letter in sorted(letters):
        lines += ["## Other" if letter == "#" else f"## {letter}", ""]
        for t in terms:
            first = t["term"][0].upper()
            if not ("A" <= first <= "Z"):
                first = "#"
            if first != letter:
                continue
            lines += [f"### {t['term']}", "", t["definition"], ""]
            if t["ams"]:
                lines.append("- **AMS:** " + ", ".join(f"`{a}`" for a in t["ams"]))
            if t["lessons"]:
                lines.append("- **Lessons:** " + " · ".join(_lesson_link_md(canon, lid, link_builder) for lid in t["lessons"]))
            if t["tutorials"]:
                lines.append("- **Tutorials:** " + " · ".join(_tutorial_link_md(canon, slug, link_builder) for slug in t["tutorials"]))
            lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def json_property_groups(canon: Canonical) -> list[tuple[str, list[dict[str, Any]]]]:
    groups: list[tuple[str, list[dict[str, Any]]]] = []
    index: dict[str, list[dict[str, Any]]] = {}
    for prop in canon.json_index["properties"]:
        root = prop["path"].split(".", 1)[0]
        if root not in index:
            index[root] = []
            groups.append((root, index[root]))
        index[root].append(prop)
    return groups


def _prop_bool(value: bool) -> str:
    return "yes" if value else "no"


def _default_text(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(", ", ": "))


def build_json_reference_body(
    canon: Canonical,
    *,
    lesson_href: Callable[[Item], str],
    heading_level: int = 1,
    group_prefix: str = "group-",
    prop_prefix: str = "prop-",
) -> str:
    groups = json_property_groups(canon)
    props = canon.json_index["properties"]
    h = heading_level
    updated = canon.json_index.get("updated", "")
    legend = canon.json_index.get("legend") or {}
    used_prop_ids: set[str] = set()
    group_ids: list[tuple[str, str, int]] = []
    for root, items in groups:
        gid = group_prefix + slugify(root)
        group_ids.append((root, gid, len(items)))
    parts: list[str] = [
        f'<header><p class="kicker">Reference</p><h{h} id="{esc_attr(prop_prefix)}top">JSON Reference</h{h}>'
        f'<p class="lead">{len(props)} properties in {len(groups)} groups — real canonical fields for project, brand, scenes, '
        "`ad_scene` elements (rig/photo/text), `rig.json` aur `poses.json`.</p>"
        f'<p class="muted">Source: <code>academy/json-index.json</code> · updated {esc_text(updated)}</p></header>'
    ]
    if legend:
        legend_rows = "".join(
            f"<tr><td><code>{esc_text(k)}</code></td><td>{esc_text(legend[k])}</td></tr>" for k in legend
        )
        parts.append(
            '<details class="legend"><summary>Legend — field meanings</summary><div class="table-wrap"><table>'
            f'<thead><tr><th scope="col">Field</th><th scope="col">Meaning</th></tr></thead><tbody>{legend_rows}</tbody>'
            "</table></div></details>"
        )
    nav_links = "".join(
        f'<li><a href="#{esc_attr(gid)}">{esc_text(root)} <span class="muted">({count})</span></a></li>'
        for root, gid, count in group_ids
    )
    parts.append(f'<nav aria-label="Property groups"><p class="kicker">Jump to group</p><ul class="letter-nav">{nav_links}</ul></nav>')
    for root, items in groups:
        gid = next(g for r, g, _ in group_ids if r == root)
        parts.append(f'<h{h + 1} id="{esc_attr(gid)}">{esc_text(root)}</h{h + 1}>')
        for prop in items:
            pid = _unique_id(prop_prefix + slugify(prop["path"]), used_prop_ids)
            lesson_links = ""
            if prop["lessons"]:
                lesson_links = (
                    '<p class="meta">Lessons: '
                    + " · ".join(
                        f'<a href="{esc_attr(lesson_href(canon.by_id[lid]))}">{esc_text(lid)} — {esc_text(canon.by_id[lid].title)}</a>'
                        for lid in prop["lessons"]
                    )
                    + "</p>"
                )
            parts.append(
                f'<article class="prop" id="{esc_attr(pid)}"><h{h + 2}><code>{esc_text(prop["path"])}</code></h{h + 2}>'
                f'<p>{esc_text(prop["summary"])}</p><dl>'
                f'<div><dt>Type</dt><dd>{esc_text(prop["type"])}</dd></div>'
                f'<div><dt>Default</dt><dd><code>{esc_text(_default_text(prop["default"]))}</code></dd></div>'
                f'<div><dt>Required</dt><dd>{_prop_bool(prop["required"])}</dd></div>'
                f'<div><dt>Animatable</dt><dd>{_prop_bool(prop["animatable"])}</dd></div>'
                f'<div><dt>Range / rule</dt><dd>{esc_text(prop["range"])}</dd></div>'
                f'<div><dt>Module</dt><dd><code>{esc_text(prop["module"])}</code></dd></div>'
                f"</dl>{lesson_links}</article>"
            )
    return "\n".join(parts)


def build_json_reference_markdown(canon: Canonical, link_builder: Callable[[Item], str]) -> str:
    groups = json_property_groups(canon)
    props = canon.json_index["properties"]
    updated = canon.json_index.get("updated", "")
    legend = canon.json_index.get("legend") or {}
    lines: list[str] = [
        NOTICE,
        "",
        "# JSON Reference",
        "",
        f"> {len(props)} properties in {len(groups)} groups · source `academy/json-index.json` · updated {updated}",
        "",
        "## Legend",
        "",
        "| Field | Meaning |",
        "|---|---|",
    ]
    for k, v in legend.items():
        lines.append(f"| `{k}` | {str(v).replace('|', chr(92) + '|')} |")
    lines += ["", "## Groups", ""]
    for root, items in groups:
        lines.append(
            f"- [{md_code(root)}](#group-{slugify(root)}) — {len(items)} "
            + ("property" if len(items) == 1 else "properties")
        )
    lines.append("")
    for root, items in groups:
        lines += [f'<a id="group-{slugify(root)}"></a>', "", f"## {root}", ""]
        for prop in items:
            lines += [
                f"### {md_code(prop['path'])}",
                "",
                f"- **Type:** {md_code(prop['type'])}",
                f"- **Default:** {md_code(_default_text(prop['default']))}",
                f"- **Required:** {_prop_bool(prop['required'])}",
                f"- **Range / rule:** {prop['range']}",
                f"- **Animatable:** {_prop_bool(prop['animatable'])}",
                f"- **Module:** {md_code(prop['module'])}",
                f"- **Summary:** {prop['summary']}",
            ]
            if prop["lessons"]:
                lines.append("- **Lessons:** " + " · ".join(_lesson_link_md(canon, lid, link_builder) for lid in prop["lessons"]))
            lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def build_web_glossary_page(canon: Canonical, base_url: str) -> str:
    n = len(glossary_terms(canon))
    title = "Glossary — AMS Academy"
    description = f"{n} Academy terms: affine transform, rigging, keyframes, luminance, sRGB aur zyada — simple Hinglish definitions, real AMS files ke saath."
    body = '<article class="doc reference">' + build_glossary_body(
        canon,
        lesson_href=lambda it: it.url,
        tutorial_href=lambda it: it.url,
        heading_level=1,
        id_prefix="term-",
    )
    body += (
        '\n<p class="source-note">Generated from <code>academy/glossary.json</code> · '
        f'<a href="{WEB_PREFIX}/glossary/index.md">Markdown mirror</a></p></article>'
    )
    canonical = base_url + f"{WEB_PREFIX}/glossary"
    jsonld = [
        {
            "@context": "https://schema.org",
            "@type": "DefinedTermSet",
            "name": "AMS Academy Glossary",
            "description": description,
            "url": canonical,
            "hasDefinedTerm": [
                {"@type": "DefinedTerm", "name": t["term"], "url": canonical + "#term-" + t["slug"]}
                for t in glossary_terms(canon)
            ],
        },
        jsonld_breadcrumb(base_url, [("Academy", WEB_PREFIX), ("Glossary", f"{WEB_PREFIX}/glossary")]),
    ]
    return html_shell(
        title=title,
        description=description,
        canonical=canonical,
        body_html=body,
        jsonld=jsonld,
        current="glossary",
        og_type="website",
        app_js=ai.app_script(canon),
        page_id="glossary",
        page_type="reference",
    )


def build_web_json_reference_page(canon: Canonical, base_url: str) -> str:
    n = len(canon.json_index["properties"])
    groups_n = len(json_property_groups(canon))
    title = "JSON Reference — AMS Academy"
    description = f"AMS project JSON ke {n} properties ({groups_n} groups): type, default, required, range, animatable aur module — real canonical fields."
    body = '<article class="doc reference">' + build_json_reference_body(
        canon,
        lesson_href=lambda it: it.url,
        heading_level=1,
        group_prefix="group-",
        prop_prefix="prop-",
    )
    body += (
        '\n<p class="source-note">Generated from <code>academy/json-index.json</code> · '
        f'<a href="{WEB_PREFIX}/json-reference/index.md">Markdown mirror</a></p></article>'
    )
    canonical = base_url + f"{WEB_PREFIX}/json-reference"
    jsonld = [
        {
            "@context": "https://schema.org",
            "@type": "TechArticle",
            "headline": "AMS JSON Reference",
            "description": description,
            "url": canonical,
            "inLanguage": "hi-IN",
            "dateModified": canon.json_index.get("updated", ""),
            "author": {"@type": "Organization", "name": "Abundance India Studio"},
        },
        jsonld_breadcrumb(base_url, [("Academy", WEB_PREFIX), ("JSON reference", f"{WEB_PREFIX}/json-reference")]),
    ]
    return html_shell(
        title=title,
        description=description,
        canonical=canonical,
        body_html=body,
        jsonld=jsonld,
        current="json",
        og_type="website",
        app_js=ai.app_script(canon),
        page_id="json-reference",
        page_type="reference",
    )


# ---------------------------------------------------------------------------
# Content pages + related/downloads helpers
# ---------------------------------------------------------------------------

STATUS_LABELS = {"ready": "Ready", "partial": "Partial", "planned": "Planned"}
STATUS_ICONS = {"ready": "✅", "partial": "🟡", "planned": "⬜"}


def related_groups(canon: Canonical, item: Item) -> list[tuple[str, list[Item]]]:
    groups: list[tuple[str, list[Item]]] = []
    if item.type == "tutorial":
        lesson = canon.by_id.get(item.fm["lesson"])
        project = None
        for p in canon.of_type("project"):
            if p.slug == item.fm["project"]:
                project = p
        if lesson:
            groups.append(("Lesson", [lesson]))
        if project:
            groups.append(("Project", [project]))
        return groups
    spec = {
        "lesson": [("Prerequisites", "prereqs"), ("Science bridges", "science"), ("Tutorials", "tutorials"), ("Projects", "projects")],
        "project": [("Learning path", "path"), ("Lessons", "lessons"), ("Tutorials", "tutorials"), ("Science bridges", "science")],
        "science": [("Lessons", "lessons"), ("Projects", "projects")],
        "path": [("Lessons", "lessons"), ("Tutorials", "tutorials"), ("Projects", "projects"), ("Science bridges", "science")],
    }.get(item.type, [])
    tutorial_map = {t.slug: t for t in canon.of_type("tutorial")}
    project_map = {p.slug: p for p in canon.of_type("project")}
    science_map = {s.slug: s for s in canon.of_type("science")}
    path_map = {p.slug: p for p in canon.of_type("path")}
    for label, key in spec:
        refs = [item.fm[key]] if key in ("path",) and item.fm.get(key) else item.refs(key)
        resolved: list[Item] = []
        for ref in refs:
            target: Item | None = None
            if key in ("prereqs", "lessons"):
                target = canon.by_id.get(ref)
            elif key == "tutorials":
                target = tutorial_map.get(ref)
            elif key == "projects":
                target = project_map.get(ref)
            elif key == "science":
                target = science_map.get(ref)
            elif key == "path":
                target = path_map.get(ref)
            if target is not None and target not in resolved:
                resolved.append(target)
        if resolved:
            groups.append((label, resolved))
    return groups


def build_related_html(canon: Canonical, item: Item, href_for: Callable[[Item], str]) -> str:
    groups = related_groups(canon, item)
    if not groups:
        return ""
    parts = ['<section class="related" aria-labelledby="related-title"><h2 id="related-title">Related</h2>']
    for label, targets in groups:
        parts.append(f"<h3>{esc_text(label)}</h3><ul class=\"link-list\">")
        for target in targets:
            parts.append(
                f'<li><span class="tag">{esc_text(target.type_label)}</span> '
                f'<a href="{esc_attr(href_for(target))}">{esc_text(target.title)}</a> '
                f'<span class="muted">· {target.minutes} min</span></li>'
            )
        parts.append("</ul>")
    parts.append("</section>")
    return "\n".join(parts)


def build_downloads_html(canon: Canonical, item: Item, href_for: Callable[[str], str]) -> str:
    links: list[str] = []
    for rel in item.refs("downloads"):
        size = (canon.root / "academy" / rel).stat().st_size
        links.append(
            f'<li><a href="{esc_attr(href_for(rel))}" download>{esc_text(posixpath.basename(rel))}</a> '
            f'<span class="muted">· {esc_text(rel)} · {size:,} bytes</span></li>'
        )
    if not links:
        return ""
    return (
        '<section class="downloads" aria-labelledby="downloads-title"><h2 id="downloads-title">Downloads</h2>'
        f'<ul class="link-list">{"".join(links)}</ul></section>'
    )


def download_href_web(rel: str) -> str:
    return web_public_url(f"downloads/{rel}")


def download_href_docs(rel: str) -> str:
    if rel.startswith("examples/"):
        return rel
    if rel == "CONTENT-SCHEMA.md":
        return "CONTENT-SCHEMA.md"
    return f"downloads/{rel}"


def render_item_blocks(canon: Canonical, maps: TargetMaps, item: Item, mode: str,
                       used_ids: set[str] | None = None, base_shift: int = 1) -> str:
    blocks = item.full_blocks()
    src = item.source_rel
    if mode == "web":
        return render_blocks_html(blocks, resolve=lambda href: maps.web_href(src, href))
    if mode == "offline":
        return render_blocks_html(
            blocks,
            resolve=lambda href: maps.offline_href(src, href),
            heading_shift=base_shift,
            id_prefix=f"page-{item.plural}-{item.slug}-",
            first_heading_id=f"page-{item.plural}-{item.slug}",
            used_ids=used_ids,
            interactive_demos=False,
        )
    raise ValueError(mode)


def build_content_page(canon: Canonical, maps: TargetMaps, item: Item, base_url: str) -> str:
    body_parts = [
        f'<article class="doc" data-type="{esc_attr(item.type)}">',
        '<nav class="crumbs" aria-label="Breadcrumb"><ol>'
        f'<li><a href="{WEB_PREFIX}">Academy</a></li>'
        f"<li>{esc_text(item.type_label)}</li>"
        f'<li aria-current="page">{esc_text(item.title)}</li></ol></nav>',
        ai.learning_toolbar(canon, item),
    ]
    if item.type == "tutorial" and item.fm.get("video_status") == "recorded":
        body_parts.append(ai.tutorial_video_html(item, int(item.fm["video_seconds"])))
    body_parts.append(render_item_blocks(canon, maps, item, "web"))
    related = build_related_html(canon, item, lambda target: target.url)
    downloads = build_downloads_html(canon, item, download_href_web)
    if related:
        body_parts.append(related)
    if downloads:
        body_parts.append(downloads)
    mirror_url = f"{WEB_PREFIX}/{item.plural}/{item.slug}/index.md"
    body_parts.append(
        '<p class="source-note">Generated from '
        f"<code>{esc_text(item.source_rel)}</code> · Updated {esc_text(item.updated)} · "
        f'<a href="{esc_attr(mirror_url)}">Markdown mirror</a></p>'
    )
    body_parts.append("</article>")
    canonical = base_url + item.url
    jsonld = [
        jsonld_content(item, base_url),
        jsonld_breadcrumb(base_url, [("Academy", WEB_PREFIX), (item.title, item.url)]),
    ]
    if item.type == "tutorial" and item.fm.get("video_status") == "recorded":
        jsonld.append(ai.video_jsonld(item, base_url, int(item.fm["video_seconds"])))
    return html_shell(
        title=item.seo_title,
        description=item.seo_description,
        canonical=canonical,
        body_html="\n".join(body_parts),
        jsonld=jsonld,
        og_type="article",
        app_js=ai.app_script(canon),
        page_id=item.id,
        page_type=item.type,
    )


def build_mirror_markdown(canon: Canonical, maps: TargetMaps, item: Item) -> str:
    body = maps.rewrite_body_for_web_mirror(item).strip("\n")
    return NOTICE + "\n\n" + body + "\n"


def build_docs_markdown(canon: Canonical, maps: TargetMaps, item: Item) -> str:
    body = maps.rewrite_body_for_docs(item).strip("\n")
    return NOTICE + "\n\n" + body + "\n"


# ---------------------------------------------------------------------------
# Library + search + home pages
# ---------------------------------------------------------------------------

def describe_example(canon: Canonical, rel: str) -> str:
    if not (rel.startswith("examples/") and rel.endswith(".json")):
        return ""
    try:
        data = json.loads(read_text(canon.root / "academy" / rel))
    except (AcademyError, json.JSONDecodeError):
        return ""
    if not isinstance(data, dict):
        return ""
    project = data.get("project") if isinstance(data.get("project"), dict) else {}
    scenes = data.get("scenes") if isinstance(data.get("scenes"), list) else []
    parts: list[str] = []
    width, height = project.get("width"), project.get("height")
    if isinstance(width, int) and isinstance(height, int):
        parts.append(f"{width}×{height}")
    fps = project.get("fps")
    if isinstance(fps, (int, float)) and not isinstance(fps, bool):
        fps_text = f"{fps:g}" if isinstance(fps, float) else str(fps)
        parts.append(f"{fps_text} fps")
    try:
        duration = sum(float(s.get("duration", 0)) for s in scenes if isinstance(s, dict))
    except (TypeError, ValueError):
        duration = 0.0
    if duration > 0:
        parts.append(f"{duration:g} s")
        if isinstance(fps, (int, float)) and not isinstance(fps, bool) and fps > 0:
            parts.append(f"{round(duration * fps)} frames")
    docs_scenes = [s for s in scenes if isinstance(s, dict)]
    if docs_scenes:
        count = len(docs_scenes)
        parts.append(f"{count} scene" + ("" if count == 1 else "s"))
        elements = sum(len(s.get("elements") or []) for s in docs_scenes)
        parts.append(f"{elements} elements")
    return " · ".join(parts)


def library_entries(canon: Canonical) -> list[dict[str, Any]]:
    rels: set[str] = set()
    for it in canon.items:
        for rel in it.refs("downloads"):
            rels.add(rel)
    for src in canon.examples:
        rels.add(src[len("academy/"):])
    if (canon.root / "academy" / "CONTENT-SCHEMA.md").is_file():
        rels.add("CONTENT-SCHEMA.md")
    entries: list[dict[str, Any]] = []
    for rel in sorted(rels, key=lambda r: (0 if r.startswith("examples/") else 1, r)):
        path = canon.root / "academy" / rel
        if not path.is_file():
            continue
        refs = [it for it in canon.items if rel in it.refs("downloads")]
        if rel == "CONTENT-SCHEMA.md":
            desc = "Content contract & publishing schema (canonical source copy)."
            kind = "Canonical contract"
        elif rel.endswith(".json"):
            desc = describe_example(canon, rel)
            kind = "Sample project"
        else:
            desc = ""
            kind = "Download"
        entries.append({
            "rel": rel,
            "size": path.stat().st_size,
            "kind": kind,
            "desc": desc,
            "refs": refs,
        })
    return entries


def build_library_body(
    canon: Canonical,
    *,
    download_href: Callable[[str], str],
    page_href: Callable[[Item], str],
    heading_level: int = 1,
    id_prefix: str = "lib-",
) -> str:
    entries = library_entries(canon)
    h = heading_level
    parts: list[str] = [
        f'<header><p class="kicker">Library</p><h{h} id="{esc_attr(id_prefix)}top">Library &amp; downloads</h{h}>'
        '<p class="lead">Academy ke downloadable sample projects, starter files aur canonical contract — '
        "sab public downloads ke through copy hote hain.</p></header>"
    ]
    for entry in entries:
        rel = entry["rel"]
        eid = id_prefix + slugify(rel)
        name = posixpath.basename(rel)
        meta_bits = [f'<code>{esc_text(rel)}</code>', esc_text(entry["kind"]), f'{entry["size"]:,} bytes']
        if entry["desc"]:
            meta_bits.insert(1, esc_text(entry["desc"]))
        refs_html = ""
        if entry["refs"]:
            refs_html = (
                '<p class="meta">Used in: '
                + " · ".join(f'<a href="{esc_attr(page_href(it))}">{esc_text(it.title)}</a>' for it in entry["refs"])
                + "</p>"
            )
        parts.append(
            f'<article class="term" id="{esc_attr(eid)}"><h{h + 1}><a href="{esc_attr(download_href(rel))}" download>{esc_text(name)}</a></h{h + 1}>'
            f'<p class="meta">{" · ".join(meta_bits)}</p>{refs_html}</article>'
        )
    if not entries:
        parts.append("<p>Abhi koi downloadable file nahi hai.</p>")
    return "\n".join(parts)


def build_library_markdown(canon: Canonical) -> str:
    lines = [
        NOTICE,
        "",
        "# Library & downloads",
        "",
        "| File | Kind | Details | Size | Used in |",
        "|---|---|---|---|---|",
    ]
    for entry in library_entries(canon):
        rel = entry["rel"]
        href = web_public_url(f"downloads/{rel}")
        refs = ", ".join(f"[{it.title}]({it.url})" for it in entry["refs"]) or "—"
        details = entry["desc"] or entry["kind"]
        lines.append(
            f"| [{posixpath.basename(rel)}]({href}) (`{rel}`) | {entry['kind']} | {details} | {entry['size']:,} bytes | {refs} |"
        )
    return "\n".join(lines) + "\n"


def build_web_library_page(canon: Canonical, base_url: str) -> str:
    entries = library_entries(canon)
    title = "Library & downloads — AMS Academy"
    description = "Academy ke downloadable sample projects, starter files aur canonical content contract — sab ek jagah, direct download links ke saath."
    body = '<article class="doc reference">' + build_library_body(
        canon,
        download_href=download_href_web,
        page_href=lambda it: it.url,
        heading_level=1,
        id_prefix="lib-",
    )
    body += (
        '\n<p class="source-note">Generated from <code>academy/</code> by <code>scripts/academy_build.py</code> · '
        f'<a href="{WEB_PREFIX}/library/index.md">Markdown mirror</a></p></article>'
    )
    canonical = base_url + f"{WEB_PREFIX}/library"
    jsonld = [
        {
            "@context": "https://schema.org",
            "@type": "CollectionPage",
            "name": "AMS Academy Library & downloads",
            "description": description,
            "url": canonical,
        },
        jsonld_breadcrumb(base_url, [("Academy", WEB_PREFIX), ("Library", f"{WEB_PREFIX}/library")]),
    ]
    return html_shell(
        title=title,
        description=description,
        canonical=canonical,
        body_html=body,
        jsonld=jsonld,
        current="library",
        og_type="website",
        app_js=ai.app_script(canon),
        page_id="library",
        page_type="reference",
    )


SEARCH_JS = r"""
(function () {
  var form = document.getElementById('academy-search-form');
  var input = document.getElementById('q');
  var status = document.getElementById('search-status');
  var list = document.getElementById('search-results');
  var all = document.getElementById('all-pages');
  var index = null;
  function esc(s) {
    return String(s).replace(/[&<>"']/g, function (c) {
      return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c];
    });
  }
  function render() {
    if (!index) { return; }
    var q = (input.value || '').trim().toLowerCase();
    list.innerHTML = '';
    if (!q) {
      status.textContent = 'Type karke search karo — ya neeche saare pages dekho.';
      all.hidden = false;
      return;
    }
    var terms = q.split(/\s+/).filter(Boolean);
    var hits = [];
    index.forEach(function (e) {
      var heads = (e.headings || []).join(' ').toLowerCase();
      var hay = (e.title + ' ' + heads + ' ' + e.text).toLowerCase();
      if (!terms.every(function (t) { return hay.indexOf(t) !== -1; })) { return; }
      var score = 0;
      terms.forEach(function (t) {
        if (e.title.toLowerCase().indexOf(t) !== -1) { score += 8; }
        if (heads.indexOf(t) !== -1) { score += 4; }
        score += 1;
      });
      hits.push({e: e, s: score});
    });
    hits.sort(function (a, b) { return b.s - a.s || a.e.title.localeCompare(b.e.title); });
    all.hidden = true;
    if (!hits.length) {
      status.textContent = 'Koi match nahi mila: "' + q + '".';
      return;
    }
    status.textContent = hits.length + ' result' + (hits.length === 1 ? '' : 's') + ' — "' + q + '"';
    hits.slice(0, 20).forEach(function (h) {
      var e = h.e;
      var li = document.createElement('li');
      var h3 = document.createElement('h3');
      var a = document.createElement('a');
      a.href = e.url;
      a.textContent = e.title;
      h3.appendChild(a);
      li.appendChild(h3);
      var meta = document.createElement('p');
      meta.className = 'meta muted';
      meta.textContent = e.type + ' · ' + e.level;
      li.appendChild(meta);
      var snip = document.createElement('p');
      snip.className = 'snippet';
      snip.textContent = e.text.slice(0, 190) + '…';
      li.appendChild(snip);
      list.appendChild(li);
    });
  }
  function load() {
    fetch('/academy/search-index.json')
      .then(function (r) { if (!r.ok) { throw new Error('HTTP ' + r.status); } return r.json(); })
      .then(function (data) {
        index = data;
        status.textContent = 'Search ready — ' + index.length + ' pages indexed.';
        render();
      })
      .catch(function () {
        status.textContent = 'Search index load nahi hua — neeche static list use karo.';
        all.hidden = false;
      });
  }
  form.addEventListener('submit', function (ev) { ev.preventDefault(); render(); });
  input.addEventListener('input', render);
  var params = new URLSearchParams(window.location.search);
  if (params.get('q')) { input.value = params.get('q'); }
  load();
})();
""".strip()


def build_web_search_page(canon: Canonical, base_url: str) -> str:
    title = "Search — AMS Academy"
    description = "Academy lessons, tutorials, projects aur science bridges mein search karo — static client-side index, koi tracking nahi."
    rows = []
    for it in canon.items:
        rows.append(
            f'<li><span class="tag">{esc_text(it.type_label)}</span> '
            f'<a href="{esc_attr(it.url)}">{esc_text(it.title)}</a>'
            f'<div class="muted">{esc_text(it.seo_description)}</div></li>'
        )
    body = (
        '<article class="doc search-page">\n'
        '<p class="kicker">Search</p>\n<h1>Search Academy</h1>\n'
        '<p class="lead">Lessons, tutorials, projects aur science bridges mein keyword se dhoondho — '
        "index static hai aur browser mein hi filter hota hai.</p>\n"
        f'<form id="academy-search-form" class="search-box" role="search" action="{WEB_PREFIX}/search" method="get">'
        '<div><label for="q">Search term</label>'
        '<input id="q" name="q" type="search" placeholder="e.g. keyframes, sRGB, rig, render" autocomplete="off" spellcheck="false"></div>'
        '<button class="btn" type="submit">Search</button></form>\n'
        '<p id="search-status" class="muted" role="status" aria-live="polite">Search index load ho raha hai…</p>\n'
        '<ol id="search-results" class="results" aria-label="Search results"></ol>\n'
        '<noscript><p class="muted">JavaScript off hai — neeche poora static index hai.</p></noscript>\n'
        '<section id="all-pages" aria-labelledby="all-pages-title">'
        f'<h2 id="all-pages-title">All pages <span class="muted">({len(rows)})</span></h2>'
        f'<ul class="link-list">{"".join(rows)}</ul></section>\n'
        "</article>\n"
        f"<script>\n{SEARCH_JS}\n</script>"
    )
    canonical = base_url + f"{WEB_PREFIX}/search"
    jsonld = [jsonld_breadcrumb(base_url, [("Academy", WEB_PREFIX), ("Search", f"{WEB_PREFIX}/search")])]
    return html_shell(
        title=title,
        description=description,
        canonical=canonical,
        body_html=body,
        jsonld=jsonld,
        current="search",
        og_type="website",
        app_js=ai.app_script(canon),
        page_id="search",
        page_type="reference",
    )


def _status_text(it: Item) -> str:
    icon = STATUS_ICONS.get(it.status, "")
    label = STATUS_LABELS.get(it.status, it.status)
    return (icon + " " + label).strip()


def _content_card(it: Item) -> str:
    kicker = f"{it.type_label} {it.id}" if it.type == "lesson" else it.type_label
    meta = f"{LEVEL_LABELS[it.level]} · {it.minutes} min · {_status_text(it)}"
    return (
        f'<article class="card" data-type="{esc_attr(it.type)}">'
        f'<p class="kicker">{esc_text(kicker)}</p>'
        f'<h3><a href="{esc_attr(it.url)}">{esc_text(it.title)}</a></h3>'
        f'<p>{esc_text(it.seo_description)}</p>'
        f'<p class="meta">{esc_text(meta)}</p>'
        f'<p class="more"><a href="{esc_attr(it.url)}">Open {esc_text(it.type_label.lower())} <span aria-hidden="true">→</span></a></p>'
        "</article>"
    )


def _home_section(title: str, anchor: str, items: list[Item]) -> str:
    if not items:
        return ""
    cards = "\n".join(_content_card(it) for it in items)
    return (
        f'<section aria-labelledby="{anchor}-title">'
        f'<div class="section-head"><h2 id="{anchor}-title">{esc_text(title)}</h2>'
        f'<span class="count">{len(items)} item{"s" if len(items) != 1 else ""}</span></div>'
        f'<div class="grid">{cards}</div></section>'
    )


def build_web_home_page(canon: Canonical, base_url: str) -> str:
    title = "AMS Academy — Abundance India Studio"
    description = "Abundance Motion Studio Academy — Hinglish lessons, Studio tutorials, creation projects aur science bridges se pixels, rigging aur animation seekho."
    n_terms = len(glossary_terms(canon))
    n_props = len(canon.json_index["properties"])
    n_downloads = len(library_entries(canon))
    body_parts: list[str] = [
        '<section class="home-hero">',
        '<p class="kicker">Abundance India Studio · Creative Technology Academy</p>',
        "<h1>Understand the science.<br>Master the tools.<br>Create anything.</h1>",
        '<p class="lead">AMS Academy mein pehle concept aur science samjho, phir Studio mein practice karo, '
        "phir apna asli creation project banao — sab Hinglish mein, real Abundance Motion Studio files ke saath.</p>",
        '<ul class="stat-strip">'
        f'<li><strong>{len(canon.of_type("lesson"))}</strong><span>Lessons</span></li>'
        f'<li><strong>{len(canon.of_type("tutorial"))}</strong><span>Tutorials</span></li>'
        f'<li><strong>{len(canon.of_type("project"))}</strong><span>Creation projects</span></li>'
        f'<li><strong>{n_terms}</strong><span>Glossary terms</span></li>'
        "</ul>",
        "</section>",
        ai.home_progress_panel(canon),
        _home_section("Learning paths", "paths", canon.of_type("path")),
        _home_section("Lessons", "lessons", canon.of_type("lesson")),
        _home_section("Studio tutorials", "tutorials", canon.of_type("tutorial")),
        _home_section("Creation projects", "projects", canon.of_type("project")),
        _home_section("Science bridges", "science", canon.of_type("science")),
        '<section aria-labelledby="reference-title"><div class="section-head"><h2 id="reference-title">Reference &amp; tools</h2></div><div class="grid cols-3">',
        f'<article class="card"><p class="kicker">Reference</p><h3><a href="{WEB_PREFIX}/glossary">Glossary</a></h3>'
        f"<p>{n_terms} terms — affine transforms se sRGB luminance tak, real AMS files ke saath.</p>"
        f'<p class="more"><a href="{WEB_PREFIX}/glossary">Open glossary <span aria-hidden="true">→</span></a></p></article>',
        f'<article class="card"><p class="kicker">Reference</p><h3><a href="{WEB_PREFIX}/json-reference">JSON reference</a></h3>'
        f"<p>{n_props} project JSON properties — type, default, required, range aur animatable.</p>"
        f'<p class="more"><a href="{WEB_PREFIX}/json-reference">Open JSON reference <span aria-hidden="true">→</span></a></p></article>',
        f'<article class="card"><p class="kicker">Tool</p><h3><a href="{WEB_PREFIX}/search">Search</a></h3>'
        "<p>Static client-side search — lessons, tutorials, projects aur science bridges mein turant dhoondho.</p>"
        f'<p class="more"><a href="{WEB_PREFIX}/search">Search Academy <span aria-hidden="true">→</span></a></p></article>',
        f'<article class="card"><p class="kicker">Downloads</p><h3><a href="{WEB_PREFIX}/library">Library</a></h3>'
        f"<p>{n_downloads} downloadable files — sample projects, starter JSON aur canonical content contract.</p>"
        f'<p class="more"><a href="{WEB_PREFIX}/library">Open library <span aria-hidden="true">→</span></a></p></article>',
        "</div></section>",
    ]
    canonical = base_url + WEB_PREFIX
    jsonld = [
        {
            "@context": "https://schema.org",
            "@type": "WebSite",
            "name": "AMS Academy",
            "alternateName": "Abundance India Studio — Creative Technology Academy",
            "url": canonical,
            "inLanguage": "hi-IN",
            "potentialAction": {
                "@type": "SearchAction",
                "target": base_url + WEB_PREFIX + "/search?q={search_term_string}",
                "query-input": "required name=search_term_string",
            },
            "publisher": {"@type": "Organization", "name": "Abundance India Studio", "url": base_url},
        },
        jsonld_breadcrumb(base_url, [("Academy", WEB_PREFIX)]),
    ]
    return html_shell(
        title=title,
        description=description,
        canonical=canonical,
        body_html="\n".join(body_parts),
        jsonld=jsonld,
        current="home",
        og_type="website",
        app_js=ai.app_script(canon),
        page_id="home",
        page_type="home",
    )


# ---------------------------------------------------------------------------
# Machine-readable web contract files
# ---------------------------------------------------------------------------

def build_pages_json(canon: Canonical, maps: TargetMaps) -> str:
    rows: list[dict[str, Any]] = []
    for it in canon.items:
        if it.type == "lesson":
            prereqs = it.refs("prereqs")
        elif it.type == "tutorial":
            prereqs = [it.fm["lesson"]]
        elif it.type in ("project", "science"):
            prereqs = it.refs("lessons")
        else:
            prereqs = []
        rows.append({
            "id": it.id,
            "slug": it.slug,
            "type": it.type,
            "title": it.title,
            "level": it.level,
            "track": it.track,
            "status": it.status,
            "minutes": it.minutes,
            "url": it.url,
            "seo_title": it.seo_title,
            "seo_description": it.seo_description,
            "prereqs": prereqs,
            "downloads": maps.web_downloads(it),
            "updated": it.updated,
        })
    return json.dumps(rows, ensure_ascii=False, indent=2) + "\n"


def build_search_index_json(canon: Canonical) -> str:
    rows: list[dict[str, Any]] = []
    for it in canon.items:
        blocks = it.full_blocks()
        headings = [plain_inline(b.text) for b in blocks if b.kind == "heading" and b.level >= 2]
        rows.append({
            "id": it.id,
            "title": it.title,
            "url": it.url,
            "type": it.type,
            "level": it.level,
            "headings": headings,
            "text": blocks_plain_text(blocks),
        })
    return json.dumps(rows, ensure_ascii=False, indent=2) + "\n"


def build_sitemap_xml(canon: Canonical, base_url: str) -> str:
    entries: list[tuple[str, str | None]] = [(WEB_PREFIX, None)]
    entries += [(it.url, it.updated) for it in canon.items]
    entries += [
        (f"{WEB_PREFIX}/glossary", None),
        (f"{WEB_PREFIX}/json-reference", None),
        (f"{WEB_PREFIX}/search", None),
        (f"{WEB_PREFIX}/library", None),
    ]
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        NOTICE,
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
    ]
    for path, lastmod in entries:
        lines.append("  <url>")
        lines.append(f"    <loc>{xml_escape(base_url + path)}</loc>")
        if lastmod:
            lines.append(f"    <lastmod>{xml_escape(lastmod)}</lastmod>")
        lines.append("  </url>")
    lines.append("</urlset>")
    return "\n".join(lines) + "\n"


def build_robots_txt(base_url: str) -> str:
    return (
        "# DO NOT EDIT — generated from academy/content/ by scripts/academy_build.py\n"
        "User-agent: *\n"
        "Allow: /academy\n"
        f"Sitemap: {base_url}/academy/sitemap.xml\n"
    )


# ---------------------------------------------------------------------------
# Offline Helpbook: README + single-file offline.html
# ---------------------------------------------------------------------------

OFFLINE_NAV = [
    ("Home", "#home", "home"),
    ("Paths", "#paths", "paths"),
    ("Lessons", "#lessons", "lessons"),
    ("Tutorials", "#tutorials", "tutorials"),
    ("Projects", "#projects", "projects"),
    ("Science", "#science", "science"),
    ("Glossary", "#glossary", "glossary"),
    ("JSON", "#json-reference", "json"),
    ("Library", "#library", "library"),
]


def _status_md(it: Item) -> str:
    return f"{STATUS_ICONS.get(it.status, '')} {STATUS_LABELS.get(it.status, it.status)}".strip()


def build_docs_readme(canon: Canonical, maps: TargetMaps) -> str:
    lines: list[str] = [
        NOTICE,
        "",
        "# AMS Academy — Offline Helpbook",
        "",
        "> Generated from `academy/content/` by `scripts/academy_build.py` — is target ko manually edit mat karo. "
        "Canonical content `academy/` mein hai.",
        "",
    ]
    first_path = next(iter(canon.of_type("path")), None)
    start = []
    if first_path is not None:
        start.append(f"[{first_path.title}]({first_path.doc_rel})")
    start += ["[Single-file HTML: offline.html](offline.html)", "[Glossary](GLOSSARY.md)", "[JSON reference](JSON-INDEX.md)"]
    lines += ["**Start here:** " + " · ".join(start), ""]
    if first_path is not None:
        lines += [
            f"> **Recommended path:** [{first_path.title}]({first_path.doc_rel}) — {first_path.status}, "
            f"{LEVEL_LABELS[first_path.level]}, ~{first_path.minutes} min",
            "",
        ]
    lines += ["## Learning path", ""]
    for it in canon.of_type("path"):
        lines.append(f"- [{it.title}]({it.doc_rel}) — {LEVEL_LABELS[it.level]} · ~{it.minutes} min · {_status_md(it)} — {it.seo_description}")
    lines += ["", "## Lessons", ""]
    lessons = canon.of_type("lesson")
    if lessons:
        lines += ["| Lesson | Title | Level | Time | Status |", "|---|---|---|---|---|"]
        for it in lessons:
            title = it.title.replace("|", "\\|")
            lines.append(
                f"| {it.id} | [{title}]({it.doc_rel}) | {LEVEL_LABELS[it.level]} | {it.minutes} min | {_status_md(it)} |"
            )
    else:
        lines.append("Abhi koi lesson nahi hai.")
    lines += ["", "## Tutorials", ""]
    for it in canon.of_type("tutorial"):
        lines.append(f"- [{it.title}]({it.doc_rel}) — {LEVEL_LABELS[it.level]} · ~{it.minutes} min · {_status_md(it)} — {it.seo_description}")
    lines += ["", "## Projects", ""]
    for it in canon.of_type("project"):
        lines.append(f"- [{it.title}]({it.doc_rel}) — {LEVEL_LABELS[it.level]} · ~{it.minutes} min · {_status_md(it)} — {it.seo_description}")
    lines += ["", "## Science bridges", ""]
    for it in canon.of_type("science"):
        reviewed = it.fm.get("reviewed_on", "")
        lines.append(
            f"- [{it.title}]({it.doc_rel}) — {LEVEL_LABELS[it.level]} · ~{it.minutes} min · {_status_md(it)} · "
            f"reviewed {reviewed} — {it.seo_description}"
        )
    lines += ["", "## Reference", ""]
    lines.append(f"- [Glossary](GLOSSARY.md) — {len(glossary_terms(canon))} terms")
    lines.append(f"- [JSON reference](JSON-INDEX.md) — {len(canon.json_index['properties'])} properties")
    if "CONTENT-SCHEMA.md" in maps.docs_extra:
        lines.append("- [Content schema](CONTENT-SCHEMA.md) — canonical content contract")
    lines.append("- [offline.html](offline.html) — single-file HTML Helpbook (sab pages ek file mein)")
    lines += ["", "## Downloads", ""]
    for entry in library_entries(canon):
        rel = entry["rel"]
        href = "CONTENT-SCHEMA.md" if rel == "CONTENT-SCHEMA.md" else ("examples/" + rel[len("examples/"):] if rel.startswith("examples/") else "downloads/" + rel)
        detail = " · ".join(x for x in [entry["kind"], entry["desc"], f"{entry['size']:,} bytes"] if x)
        lines.append(f"- [{posixpath.basename(rel)}]({href}) — {detail} (`academy/{rel}`)")
    lines += [
        "",
        "## Regenerate / verify",
        "",
        "Repo root se chalao (stdlib Python only):",
        "",
        "```powershell",
        "python scripts/academy_build.py           # validate + regenerate all targets",
        "python scripts/academy_build.py --check   # fail if generated targets are stale",
        "```",
        "",
        "Generated headers ke bina koi file edit mat karo — `--check` stale target pakad leta hai.",
        "",
    ]
    return "\n".join(lines)


def build_offline_html(canon: Canonical, maps: TargetMaps, base_url: str) -> str:
    used_ids: set[str] = {"home", "top"}
    n_terms = len(glossary_terms(canon))
    n_props = len(canon.json_index["properties"])
    n_downloads = len(library_entries(canon))
    toc_links: list[str] = []
    for t in TYPES:
        for it in canon.of_type(t):
            toc_links.append(
                f'<li><span class="tag">{esc_text(it.type_label)}</span> '
                f'<a href="#page-{it.plural}-{it.slug}">{esc_text(it.title)}</a></li>'
            )
    toc_links.append(f'<li><a href="#glossary">Glossary</a> — {n_terms} terms</li>')
    toc_links.append(f'<li><a href="#json-reference">JSON reference</a> — {n_props} properties</li>')
    toc_links.append(f'<li><a href="#library">Library &amp; downloads</a> — {n_downloads} files</li>')
    parts: list[str] = [
        '<section class="page home-hero" id="home" aria-labelledby="home-title">',
        '<p class="kicker">Abundance India Studio · Offline Helpbook</p>',
        '<h1 id="home-title">AMS Academy</h1>',
        '<p class="lead">Understand the science. Master the tools. Create anything. — Poora Academy content ek hi HTML file mein: '
        "lessons, tutorials, projects, science bridges, glossary aur JSON reference. Internet ki zaroorat nahi.</p>",
        '<ul class="stat-strip">'
        f'<li><strong>{len(canon.of_type("path"))}</strong><span>Learning path</span></li>'
        f'<li><strong>{len(canon.of_type("lesson"))}</strong><span>Lessons</span></li>'
        f'<li><strong>{len(canon.of_type("tutorial"))}</strong><span>Tutorials</span></li>'
        f'<li><strong>{len(canon.of_type("project"))}</strong><span>Projects</span></li>'
        "</ul>",
        '<nav class="page-nav" aria-label="Offline contents"><h2>Contents</h2><ul class="link-list">'
        + "".join(toc_links)
        + "</ul></nav>",
        '<p class="muted">Har page ki Markdown copy bhi saath ke folder mein hai (jaise <code>lessons/</code>, '
        "<code>tutorials/</code>) aur download links <code>examples/</code> se kaam karte hain.</p>",
        "</section>",
    ]
    titles = {
        "path": ("paths", "Learning path"),
        "lesson": ("lessons", "Lessons"),
        "tutorial": ("tutorials", "Tutorials"),
        "project": ("projects", "Projects"),
        "science": ("science", "Science bridges"),
    }
    for t in TYPES:
        items = canon.of_type(t)
        if not items:
            continue
        anchor, label = titles[t]
        group = [f'<h2>{esc_text(label)} <span class="muted">({len(items)})</span></h2>']
        for it in items:
            page_html = render_item_blocks(canon, maps, it, "offline", used_ids=used_ids, base_shift=2)
            group.append(
                f'<section class="page" aria-labelledby="page-{it.plural}-{it.slug}">\n{page_html}\n'
                f'<p class="page-links"><a href="{esc_attr(it.doc_rel)}">Markdown page</a> · <a href="#top">Top</a></p></section>'
            )
        parts.append(
            f'<section class="offline-section" id="{anchor}" aria-label="{esc_attr(label)}">' + "\n".join(group) + "</section>"
        )
    offline_page_href = lambda it: f"#page-{it.plural}-{it.slug}"
    parts.append(
        '<section class="page" id="glossary" aria-labelledby="glossary-top">\n'
        + build_glossary_body(
            canon,
            lesson_href=offline_page_href,
            tutorial_href=offline_page_href,
            heading_level=2,
            id_prefix="glossary-",
        )
        + '\n<p class="page-links"><a href="GLOSSARY.md">Markdown page</a> · <a href="#top">Top</a></p></section>'
    )
    parts.append(
        '<section class="page" id="json-reference" aria-labelledby="json-prop-top">\n'
        + build_json_reference_body(
            canon,
            lesson_href=offline_page_href,
            heading_level=2,
            group_prefix="json-group-",
            prop_prefix="json-prop-",
        )
        + '\n<p class="page-links"><a href="JSON-INDEX.md">Markdown page</a> · <a href="#top">Top</a></p></section>'
    )
    parts.append(
        '<section class="page" id="library" aria-labelledby="lib-top">\n'
        + build_library_body(
            canon,
            download_href=download_href_docs,
            page_href=offline_page_href,
            heading_level=2,
            id_prefix="lib-",
        )
        + '\n<p class="page-links"><a href="#top">Top</a></p></section>'
    )
    return html_shell(
        title="AMS Academy — Offline Helpbook",
        description="AMS Academy Offline Helpbook — lessons, tutorials, projects, science bridges, glossary aur JSON reference ek single HTML file mein.",
        canonical=None,
        body_html="\n".join(parts),
        jsonld=[],
        nav=OFFLINE_NAV,
        body_id="top",
        brand_href="#home",
        footer_note="Offline Helpbook — saath ki Markdown files aur <code>offline.html</code> ek hi canonical <code>academy/</code> source se generated hain.",
        noindex=True,
    )


# ---------------------------------------------------------------------------
# Tutorial derivatives: narration script, video outline + CSV, practice sheet
# ---------------------------------------------------------------------------

def _tutorial_context(canon: Canonical, it: Item) -> tuple[Item, Item]:
    lesson = canon.by_id[it.fm["lesson"]]
    project = next(p for p in canon.of_type("project") if p.slug == it.fm["project"])
    return lesson, project


def _tutorial_video_parts(it: Item) -> dict[str, list[str]]:
    _pre, h3s = split_h3(it.section_lines("Video production (future)"), it.source_rel)
    return {title: lines for title, lines in h3s}


def _video_table(it: Item, h3_title: str) -> Block:
    parts = _tutorial_video_parts(it)
    if h3_title not in parts:
        raise AcademyError(f"{it.source_rel}: missing ### {h3_title} block")
    blocks = parse_blocks(parts[h3_title], f"{it.source_rel} ### {h3_title}")
    header = SHOT_COLUMNS if h3_title == "Shot list" else None
    table = _find_table(blocks, header) if header else _find_table(blocks)
    if table is None:
        raise AcademyError(f"{it.source_rel}: ### {h3_title} table missing")
    return table


def _format_target_length(it: Item) -> str:
    seconds = int(it.fm["video_seconds"])
    minutes = seconds / 60.0
    mins_text = f"{minutes:.1f}".rstrip("0").rstrip(".")
    return f"~{mins_text} min ({seconds} s)"


def _video_status_md(it: Item) -> str:
    status = it.fm["video_status"]
    return "✅ recorded" if status == "recorded" else "⬜ planned"


def _tutorial_is_recorded(it: Item) -> bool:
    return it.type == "tutorial" and it.fm.get("video_status") == "recorded"


def _parse_clock(text: str) -> int:
    parts = [int(p) for p in text.strip().split(":")]
    if len(parts) == 2:
        return parts[0] * 60 + parts[1]
    if len(parts) == 3:
        return parts[0] * 3600 + parts[1] * 60 + parts[2]
    raise AcademyError(f"invalid time {text!r}")


def _vtt_ts(seconds: int) -> str:
    hours, rem = divmod(seconds, 3600)
    minutes, secs = divmod(rem, 60)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}.000"


def build_tutorial_vtt(it: Item) -> str:
    """WebVTT caption track from the canonical narration table (A4)."""
    table = _video_table(it, "Narration script")
    lines = ["WEBVTT", ""]
    for idx, row in enumerate(table.rows, start=1):
        if len(row) != 3:
            raise AcademyError(f"{it.source_rel}: narration row {idx} must have 3 cells")
        span = row[0].strip()
        m = re.fullmatch(r"(\d+:\d{2}(?::\d{2})?)\s*[-\u2013]\s*(\d+:\d{2}(?::\d{2})?)", span)
        if not m:
            raise AcademyError(f"{it.source_rel}: narration time {span!r} must look like 0:00-0:15")
        start, end = _parse_clock(m.group(1)), _parse_clock(m.group(2))
        if end <= start:
            raise AcademyError(f"{it.source_rel}: narration row {idx} has non-increasing time {span!r}")
        text = plain_inline(row[2]).replace("-->", "->")
        if not text:
            raise AcademyError(f"{it.source_rel}: narration row {idx} has empty narration")
        lines += [str(idx), f"{_vtt_ts(start)} --> {_vtt_ts(end)}", text, ""]
    if len(lines) == 2:
        raise AcademyError(f"{it.source_rel}: narration table has no rows")
    return "\n".join(lines).rstrip() + "\n"


def _tutorial_header_lines(canon: Canonical, it: Item) -> list[str]:
    lesson, project = _tutorial_context(canon, it)
    return [
        f"> **Tutorial:** [{it.title}]({it.url}) · **Lesson:** [{lesson.id} — {lesson.title}]({lesson.url}) · "
        f"**Project:** [{project.title}]({project.url})",
        f"> **Video status:** {_video_status_md(it)} · **Target length:** {_format_target_length(it)} · "
        f"**Tutorial source:** `{it.source_rel}`",
    ]


def build_tutorial_script_md(canon: Canonical, it: Item) -> str:
    parts = _tutorial_video_parts(it)
    table = _video_table(it, "Narration script")
    steps_md = "\n".join(it.section_lines("5. Step-by-step demonstration")).strip("\n")
    plan_md = "\n".join(parts["Screen-recording plan"]).strip("\n")
    lines: list[str] = [NOTICE, "", f"# Narration script — {it.title}", ""]
    lines += _tutorial_header_lines(canon, it)
    lines += ["", "## Narration script", "", "| Time | On-screen | Narration (Hinglish) |", "|---|---|---|"]
    for row in table.rows:
        lines.append("| " + " | ".join(cell.replace("|", "\\|") for cell in row) + " |")
    lines += ["", "## Step cues (tutorial walkthrough)", "", steps_md, ""]
    lines += ["## Recording plan", "", plan_md, ""]
    lines += ["## Tools, assets & downloads", ""]
    for tool in it.refs("tools"):
        lines.append(f"- **Tool:** `{tool}`")
    for asset in it.refs("assets"):
        lines.append(f"- **Asset:** `{asset}`")
    for rel in it.refs("downloads"):
        lines.append(f"- **Download:** [{posixpath.basename(rel)}]({download_href_web(rel)}) (`academy/{rel}`)")
    lines += [
        "",
        f"Video outline: [`video/{it.slug}.md`](../video/{it.slug}.md) · "
        f"Shot list CSV: [`video/{it.slug}.shots.csv`](../video/{it.slug}.shots.csv) · "
        f"Practice sheet: [`exercises/{it.slug}.md`](../exercises/{it.slug}.md)",
        "",
    ]
    return "\n".join(lines)


def build_tutorial_video_md(canon: Canonical, it: Item) -> str:
    parts = _tutorial_video_parts(it)
    lines: list[str] = [NOTICE, "", f"# Video outline — {it.title}", ""]
    lines += _tutorial_header_lines(canon, it)
    lines += [
        f"> **Related:** [Narration script](../scripts/{it.slug}.md) · [Shot list CSV]({it.slug}.shots.csv) · "
        f"[Practice sheet](../exercises/{it.slug}.md)",
        "",
    ]
    for title in TUTORIAL_VIDEO_HEADINGS:
        lines += [f"## {title}", "", "\n".join(parts[title]).strip("\n"), ""]
    return "\n".join(lines).rstrip() + "\n"


def build_tutorial_shots_csv(it: Item) -> str:
    table = _video_table(it, "Shot list")
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(SHOT_CSV_COLUMNS)
    for row in table.rows:
        writer.writerow([plain_inline(cell) for cell in row])
    return out.getvalue()


def build_exercise_md(canon: Canonical, it: Item) -> str:
    raw = "\n".join(it.section_lines("8. Practice challenge"))
    m = re.search(
        r"\*\*Challenge:\*\*\s*(.*?)\s*\*\*Success criteria:\*\*\s*(.*?)(?:\s*\*\*Bonus:\*\*\s*(.*))?\Z",
        raw,
        re.S,
    )
    if not m:
        raise AcademyError(f"{it.source_rel}: practice challenge must contain **Challenge:** and **Success criteria:**")
    challenge = m.group(1).strip()
    criteria = m.group(2).strip()
    bonus = (m.group(3) or "").strip()
    expected = "\n".join(it.section_lines("6. Expected visual output")).strip("\n")
    lines: list[str] = [NOTICE, "", f"# Practice sheet — {it.title}", ""]
    lines += _tutorial_header_lines(canon, it)
    lines += [
        f"> **Level:** {LEVEL_LABELS[it.level]} · **Time:** ~{it.minutes} min · **Generated by:** `scripts/academy_build.py`",
        "",
        "## Challenge",
        "",
        challenge,
        "",
        "## Success criteria",
        "",
        criteria,
        "",
    ]
    if bonus:
        lines += ["## Bonus", "", bonus, ""]
    lines += ["## Expected output", "", expected, ""]
    lines += ["## Starter project & downloads", ""]
    for rel in it.refs("downloads"):
        lines.append(f"- **Download:** [{posixpath.basename(rel)}]({download_href_web(rel)}) (starter copy — `academy/{rel}`)")
    if not it.refs("downloads"):
        lines.append("- Koi downloadable starter file nahi; lesson ke sample se practice karo.")
    for tool in it.refs("tools"):
        lines.append(f"- **Tool:** `{tool}`")
    lines += [
        "",
        "Starter ko `projects/` mein copy karke practice karo; `academy/examples/` ka original file untouched rehta hai.",
        "",
    ]
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Build everything in memory, compare, write
# ---------------------------------------------------------------------------

def normalize_base_url(base_url: str) -> str:
    base = (base_url or "").strip().rstrip("/")
    if not re.match(r"^https?://[^/\s?#]+(?:/[^\s?#]*)?$", base):
        raise AcademyError(f"invalid --base-url {base_url!r}; expected http(s)://host[:port][/prefix]")
    return base


def build_outputs(canon: Canonical, base_url: str) -> dict[str, str | bytes]:
    base = normalize_base_url(base_url)
    maps = TargetMaps(canon)
    files: dict[str, str | bytes] = {}
    web = "academy/dist/web"

    # Web pages
    files[f"{web}/index.html"] = build_web_home_page(canon, base)
    for it in canon.items:
        files[f"{web}/{it.route_dir}/index.html"] = build_content_page(canon, maps, it, base)
        files[f"{web}/{it.route_dir}/index.md"] = build_mirror_markdown(canon, maps, it)
    files[f"{web}/glossary/index.html"] = build_web_glossary_page(canon, base)
    files[f"{web}/glossary/index.md"] = build_glossary_markdown(canon, lambda it: it.url)
    files[f"{web}/json-reference/index.html"] = build_web_json_reference_page(canon, base)
    files[f"{web}/json-reference/index.md"] = build_json_reference_markdown(canon, lambda it: it.url)
    files[f"{web}/search/index.html"] = build_web_search_page(canon, base)
    files[f"{web}/library/index.html"] = build_web_library_page(canon, base)
    files[f"{web}/library/index.md"] = build_library_markdown(canon)
    files[f"{web}/pages.json"] = build_pages_json(canon, maps)
    files[f"{web}/search-index.json"] = build_search_index_json(canon)
    files[f"{web}/sitemap.xml"] = build_sitemap_xml(canon, base)
    files[f"{web}/robots.txt"] = build_robots_txt(base)

    # Tutorial production outputs
    for it in canon.of_type("tutorial"):
        files[f"academy/dist/scripts/{it.slug}.md"] = build_tutorial_script_md(canon, it)
        files[f"academy/dist/video/{it.slug}.md"] = build_tutorial_video_md(canon, it)
        files[f"academy/dist/video/{it.slug}.shots.csv"] = build_tutorial_shots_csv(it)
        files[f"academy/dist/exercises/{it.slug}.md"] = build_exercise_md(canon, it)
        if _tutorial_is_recorded(it):
            files[f"{web}/{ai.tutorial_captions_rel(it.slug)}"] = build_tutorial_vtt(it)

    # Offline Helpbook
    files["docs/academy/README.md"] = build_docs_readme(canon, maps)
    for it in canon.items:
        files[f"docs/academy/{it.doc_rel}"] = build_docs_markdown(canon, maps, it)
    files["docs/academy/GLOSSARY.md"] = build_glossary_markdown(canon, lambda it: it.doc_rel)
    files["docs/academy/JSON-INDEX.md"] = build_json_reference_markdown(canon, lambda it: it.doc_rel)
    files["docs/academy/offline.html"] = build_offline_html(canon, maps, base)

    # Copied downloads / referenced files (registered while rendering links)
    for target_rel, data in sorted(maps.docs_extra.items()):
        files[f"docs/academy/{target_rel}"] = data
    for target_rel, data in sorted(maps.web_extra.items()):
        files[f"{web}/{target_rel}"] = data
    return files


def _as_bytes(data: str | bytes) -> bytes:
    return data if isinstance(data, bytes) else data.encode("utf-8")


def compare_targets(root: Path, files: dict[str, str | bytes]) -> list[str]:
    existing: dict[str, Path] = {}
    for target in (root / "docs" / "academy", root / "academy" / "dist"):
        if target.exists():
            for fp in sorted(target.rglob("*")):
                if fp.is_file():
                    existing[fp.relative_to(root).as_posix()] = fp
    problems: list[str] = []
    for rel in sorted(files):
        if rel not in existing:
            problems.append(f"missing: {rel}")
        elif existing[rel].read_bytes() != _as_bytes(files[rel]):
            problems.append(f"changed: {rel}")
    for rel in sorted(existing):
        if rel not in files:
            problems.append(f"stale (not generated): {rel}")
    return problems


def write_outputs(root: Path, files: dict[str, str | bytes]) -> None:
    targets = (root / "docs" / "academy", root / "academy" / "dist")
    for target in targets:
        if target.exists():
            shutil.rmtree(target)
    for rel in sorted(files):
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(_as_bytes(files[rel]))


def summary_line(canon: Canonical) -> str:
    counts = ", ".join(f"{len(canon.of_type(t))} {TYPE_PLURAL[t]}" for t in TYPES)
    return (
        f"{len(canon.items)} items ({counts}); {len(glossary_terms(canon))} glossary terms; "
        f"{len(canon.json_index['properties'])} JSON properties; {len(canon.examples)} example files"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="academy_build.py",
        description="AMS Academy A1 publishing pipeline (stdlib only): validate canonical academy/ source and generate all targets.",
    )
    parser.add_argument("--root", default=str(ROOT), help="repository root (default: repo containing this script)")
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL, help=f"public website origin (default: {DEFAULT_BASE_URL})")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="validate and fail if generated targets differ from canonical source (writes nothing)")
    mode.add_argument("--validate", action="store_true", help="validate canonical source only (writes nothing)")
    args = parser.parse_args(argv)
    root = Path(args.root).resolve()
    try:
        base = normalize_base_url(args.base_url)
        canon = load_canonical(root)
        if args.validate:
            print(f"Academy OK: {summary_line(canon)}")
            return 0
        files = build_outputs(canon, base)
        if args.check:
            problems = compare_targets(root, files)
            if problems:
                print("Academy drift detected — regenerate with `python scripts/academy_build.py`:", file=sys.stderr)
                for line in problems[:40]:
                    print(f"  {line}", file=sys.stderr)
                if len(problems) > 40:
                    print(f"  … and {len(problems) - 40} more", file=sys.stderr)
                return 1
            print(f"Academy check OK: {summary_line(canon)}; {len(files)} generated files match canonical source")
            return 0
        write_outputs(root, files)
        print(f"Academy built: {summary_line(canon)}; wrote {len(files)} files under docs/academy/ and academy/dist/")
        return 0
    except AcademyError as exc:
        print("Academy validation failed:", file=sys.stderr)
        for line in str(exc).splitlines():
            print(f"  {line}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
