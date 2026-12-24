"""A design document as a web page of its own, in its game's colours (the ``design`` extra).

One file, that fetches nothing: it can be opened, kept or sent as it is.
"""

from __future__ import annotations

from collections.abc import Mapping
from html import escape

from markdown_it import MarkdownIt

from alloengine.design.pattern import SECTIONS, split, unmarked
from sketchkit.palette import Palette

ROLES = ("bg", "surface", "border", "text", "primary", "on_primary")
PLAIN: Mapping[str, tuple[str, str]] = {  # light, dark: for a game with no palettes
    "bg": ("#FFFFFF", "#0B0F19"),
    "surface": ("#EEF3FD", "#151C2E"),
    "border": ("#B9CBEC", "#2F3B57"),
    "text": ("#0B1630", "#E3ECFF"),
    "primary": ("#2456C8", "#5B95FF"),
    "on_primary": ("#FFFFFF", "#070C18"),
}
STYLE = """
*{box-sizing:border-box}
html{scroll-padding-top:60px}
body{margin:0;background:var(--bg);color:var(--text);
font:17px/1.55 "Nunito Sans","Segoe UI",system-ui,sans-serif}
header,nav,section{padding:clamp(24px,4vw,48px) max(5vw,16px)}
header>*,nav>div,section>*{max-width:1100px;margin-inline:auto}
header{background:var(--primary);color:var(--on_primary)}
section:nth-of-type(even){background:var(--surface)}
nav{position:sticky;top:0;padding-block:0;background:var(--bg);
border-bottom:2px solid var(--border)}
nav>div{display:flex;gap:17px;overflow-x:auto;scrollbar-width:none;white-space:nowrap}
nav a{flex:none;padding:13px 0;color:inherit;font-weight:700;font-size:14.5px;text-decoration:none}
nav a:hover{text-decoration:underline}
h1,h2,h3{font-family:Fredoka,"Segoe UI",system-ui,sans-serif;line-height:1.1}
h1{font-size:clamp(36px,6vw,52px);margin-block:0 12px}
h2{font-size:clamp(28px,4vw,38px);margin-block:0 16px}
h3{font-size:22px;margin-block:28px 8px}
header p{font-size:19px;margin-block:0}
section>p,section>ul,section>ol{max-width:1100px;padding-right:max(0px,100% - 76ch)}
li{margin-bottom:6px}
code{font:15px Consolas,ui-monospace,monospace}
.table{overflow-x:auto}
.table+.table{margin-top:24px}
table{border-collapse:collapse;width:100%}
th,td{text-align:left;vertical-align:top;padding:9px 16px 9px 0;
border-bottom:1px solid var(--border)}
"""


def page(document: str, name: str, palettes: Mapping[str, Palette]) -> str:
    """Return the design ``document`` of the game ``name`` as a page in its ``palettes``."""
    reader = MarkdownIt("commonmark", {"html": False}).enable("table")
    head, written = split(unmarked(document))
    links, bodies = [], []
    for number, section in enumerate(SECTIONS, 1):
        words = reader.render(written.get(section.title, ""))
        words = words.replace("<table>", '<div class="table"><table>')
        words = words.replace("</table>", "</table></div>")
        title = escape(section.title)
        links.append(f'<a href="#s{number}">{title}</a>')
        bodies.append(f'<section id="s{number}"><h2>{title}</h2>\n{words}</section>')
    return (
        '<!DOCTYPE html>\n<html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        f"<title>{escape(name)}: design document</title>"
        f"<style>{_colours(palettes)}{STYLE}</style></head><body>\n"
        f"<header>{reader.render(head)}</header>\n"
        f'<nav aria-label="Contents"><div>{"".join(links)}</div></nav>\n'
        f"<main>{''.join(bodies)}</main></body></html>\n"
    )


def _colours(palettes: Mapping[str, Palette]) -> str:
    light, dark = palettes.get("light"), palettes.get("dark")
    pairs = {
        role: (getattr(light, role), getattr(dark, role)) if light and dark else PLAIN[role]
        for role in ROLES
    }
    named = "".join(f"--{role}:light-dark({day},{night});" for role, (day, night) in pairs.items())
    return f":root{{color-scheme:light dark;{named}}}"
