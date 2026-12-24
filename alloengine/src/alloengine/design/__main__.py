"""Write a game's design document: ``python -m alloengine.design mygame``."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from importlib import import_module
from pathlib import Path

from alloengine.design.facts import facts
from alloengine.design.pattern import PatternError, unwritten, weave
from alloengine.design.survey import Survey, survey


def main(arguments: Sequence[str] | None = None) -> int:
    """Write (or ``--check``) the document; return 0, or 1 if it's out of date or can't be."""
    parser = argparse.ArgumentParser(prog="python -m alloengine.design", description=__doc__)
    parser.add_argument("package", help="the game's package, such as slimeinvaders")
    parser.add_argument("--doc", type=Path, default=Path("docs/design.md"), help="the document")
    parser.add_argument("--check", action="store_true", help="only say whether it's up to date")
    parser.add_argument("--page", type=Path, help="write it as a web page here too")
    asked = parser.parse_args(arguments)
    found = survey(asked.package)
    for module in found.unread:
        _say(f"Left out {module}: something it needs isn't installed.")
    old = asked.doc.read_text("utf-8") if asked.doc.is_file() else ""
    try:
        new = weave(old, found.name, facts(found))
    except PatternError as error:
        _say(f"{asked.doc}: {error}")
        return 1
    if asked.check:
        if new != old:
            _say(f"{asked.doc} is out of date: run it again without --check.")
            return 1
        return 0
    asked.doc.parent.mkdir(parents=True, exist_ok=True)
    asked.doc.write_text(new, "utf-8", newline="\n")
    left = unwritten(new)
    _say(f"Wrote {asked.doc}." + (f" Still to write: {', '.join(left)}." if left else ""))
    return _page(asked.page, new, found) if asked.page else 0


def _page(path: Path, document: str, found: Survey) -> int:
    try:
        page = import_module("alloengine.design.page").page
    except ModuleNotFoundError as error:
        if error.name != "markdown_it":
            raise
        _say("The page needs the design extra: pip install alloengine[design]")
        return 1
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(page(document, found.name, found.palettes), "utf-8", newline="\n")
    _say(f"Wrote {path}.")
    return 0


def _say(words: str) -> None:
    sys.stderr.write(words + "\n")


if __name__ == "__main__":
    raise SystemExit(main())
