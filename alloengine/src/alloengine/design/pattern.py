"""The set pattern of a design document, and filling it in: :func:`weave` (no toolkit).

The document is Markdown: a title, then the :data:`SECTIONS`, always these and in this order. A
part the game fills in stands between two marks, and is replaced each time; everything else is
its maker's, and stays as it's written. Headings of their own go under a section, as ``###``.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass

TO_WRITE = "*To write:"
END = "<!-- engine: end -->"


class PatternError(ValueError):
    """The document doesn't keep to the pattern; the message says where."""


@dataclass(frozen=True)
class Section:
    """One section: its heading, what its maker is asked for, and what the game fills in."""

    title: str
    asks: str = ""  # ("": nothing, the game says it all)
    fact: str = ""  # ("": nothing, its maker says it all)


SECTIONS = (
    Section("What it is", "what you do in it, and what makes it this game and no other."),
    Section("The world", "who you are, where you are, and what's gone wrong there."),
    Section("How it plays", "what a player does from moment to moment, and what ends a game.",
            "controls"),
    Section("What's in it", "the enemies, powers and levels, and what each asks of the player."),
    Section("What it's made of", fact="roles"),
    Section("How it looks and sounds", "its style, its colours and its sounds, and why."),
    Section("What was decided", "the choices that could have gone another way, and why."),
    Section("Where it stands", "what's built, and what playing it has shown.", "kits"),
    Section("What's next", "what comes next, and what's still undecided."),
)  # fmt: skip
TITLES = tuple(section.title for section in SECTIONS)


def weave(old: str, name: str, facts: Mapping[str, str]) -> str:
    """Return the document ``old`` (``""``: a new one) for ``name``, its ``facts`` filled in.

    Raises:
        PatternError: if ``old`` has a section that isn't the pattern's, one twice, or a mark
            without its end.
    """
    head, written = split(old)
    parts = [head or f"# {name}\n\n{TO_WRITE} the game in one line.*"]
    for section in SECTIONS:
        body = written.get(section.title, "")
        if not body and section.asks:
            body = f"{TO_WRITE} {section.asks}*"
        if section.fact:
            body = _fill(body, section.fact, facts[section.fact])
        parts.append(f"## {section.title}\n\n{body}")
    return "\n\n".join(parts) + "\n"


def split(text: str) -> tuple[str, dict[str, str]]:
    """Return what's before the first section, and each section's words by its title.

    Raises:
        PatternError: if a section isn't the pattern's, or is there twice.
    """
    head: list[str] = []
    found: dict[str, list[str]] = {}
    lines = head
    fenced = False
    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            fenced = not fenced
        if fenced or not line.startswith("## "):
            lines.append(line)
            continue
        title = line[3:].strip()
        if title not in TITLES:
            raise PatternError(
                f"“{title}” isn't one of the sections ({', '.join(TITLES)})."
                " Put it inside one of them, as a ### heading."
            )
        if title in found:
            raise PatternError(f"“{title}” is there twice.")
        lines = found[title] = []
    return "\n".join(head).strip(), {
        title: "\n".join(body).strip() for title, body in found.items()
    }


def unwritten(text: str) -> tuple[str, ...]:
    """Return the sections of the document ``text`` its maker has still to write."""
    _head, written = split(text)
    return tuple(title for title in TITLES if TO_WRITE in written.get(title, TO_WRITE))


def _fill(body: str, fact: str, said: str) -> str:
    start = f"<!-- engine: {fact} -->"
    block = f"{start}\n{said}\n{END}"
    if start not in body:
        return f"{body}\n\n{block}".strip()
    before, _start, rest = body.partition(start)
    _old, end, after = rest.partition(END)
    if not end:
        raise PatternError(f"The part marked “{start}” has lost its end, “{END}”.")
    return before + block + after


def unmarked(text: str) -> str:
    """Return ``text`` without the marks round what the game filled in."""
    return re.sub(r"^<!-- engine: \w+ -->$", "", text, flags=re.MULTILINE)
