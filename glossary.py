"""Glossary matching, term highlighting, and terminal panel rendering."""

import json
import re
import os
import shutil

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

GREEN = "\033[92m"
CYAN  = "\033[96m"
BOLD  = "\033[1m"
DIM   = "\033[2m"
RESET = "\033[0m"

_ANSI_RE = re.compile(r"\033\[[0-9;]*m")

_entries  = None
_patterns = None   # list of (compiled_regex, entry)


def _load():
    global _entries, _patterns
    with open(os.path.join(BASE_DIR, "glossary.json"), encoding="utf-8") as f:
        _entries = json.load(f)

    _patterns = []
    for entry in _entries:
        terms = (
            [entry["term"]]
            + entry.get("acronyms_en", [])
            + entry.get("aliases_en",  [])
            + ([entry["term_es"]] if entry.get("term_es") else [])
            + entry.get("acronyms_es", [])
            + entry.get("aliases_es",  [])
        )
        # Deduplicate and sort longest-first so longer aliases match before shorter ones
        terms = sorted({t for t in terms if t}, key=len, reverse=True)
        pat = re.compile(
            r"(?<!\w)(" + "|".join(re.escape(t) for t in terms) + r")(?!\w)",
            re.IGNORECASE,
        )
        _patterns.append((pat, entry))


def find_matches(text: str) -> list:
    """Return a list of glossary entries whose terms appear in text."""
    if _patterns is None:
        _load()
    seen, matched = set(), []
    for pat, entry in _patterns:
        if pat.search(text) and entry["id"] not in seen:
            matched.append(entry)
            seen.add(entry["id"])
    return matched


def highlight(text: str, orig_color: str) -> str:
    """Wrap matched terms in green, then restore orig_color."""
    if _patterns is None:
        _load()
    for pat, _ in _patterns:
        text = pat.sub(
            lambda m: f"{GREEN}{BOLD}{m.group()}{RESET}{orig_color}",
            text,
        )
    return text


# ── Panel rendering ────────────────────────────────────────────────────────

def _visible(s: str) -> int:
    """Length of s after stripping ANSI escape codes."""
    return len(_ANSI_RE.sub("", s))


def _pad(s: str, width: int) -> str:
    return s + " " * max(0, width - _visible(s))


def _wrap(text: str, width: int) -> list[str]:
    """Word-wrap plain text into lines of at most width characters."""
    words, cur, lines = text.split(), "", []
    for word in words:
        if cur and len(cur) + 1 + len(word) > width:
            lines.append(cur)
            cur = word
        else:
            cur = f"{cur} {word}".strip()
    if cur:
        lines.append(cur)
    return lines


def render_panel(entries: list) -> str:
    cols  = min(shutil.get_terminal_size((80, 24)).columns, 82)
    inner = cols - 2          # width between the │ borders
    cell  = inner - 2         # content width (one space margin each side)

    top = f"┌─ Glossary {'─' * (inner - 11)}┐"
    sep = f"├{'─' * inner}┤"
    bot = f"└{'─' * inner}┘"

    def row(content: str) -> str:
        return f"│ {_pad(content, cell)} │"

    lines = [top]

    for i, e in enumerate(entries):
        if i > 0:
            lines.append(sep)

        cat      = e.get("category", "").upper()
        term     = e["term"]
        acr_en   = ", ".join(e.get("acronyms_en", []))
        acr_str  = f"  ({acr_en})" if acr_en else ""
        header   = f"{CYAN}{BOLD}{term}{acr_str}{RESET}  {DIM}[{cat}]{RESET}"
        lines.append(row(header))

        defn = e.get("definition", "")
        for ln in _wrap(defn, cell):
            lines.append(row(ln))

        term_es = e.get("term_es", "")
        acr_es  = ", ".join(e.get("acronyms_es", []))
        acr_es_str = f"  ({acr_es})" if acr_es else ""
        if term_es:
            lines.append(row(f"ES: {BOLD}{term_es}{acr_es_str}{RESET}"))

    lines.append(bot)
    return "\n".join(lines)
