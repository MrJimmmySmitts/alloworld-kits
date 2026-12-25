"""What the engine can say of a game, in Markdown: :func:`facts` (no toolkit)."""

from __future__ import annotations

from alloengine.design.survey import Cast, Kind, Survey
from arcadeshell.spec import key_label

ROLE_SAYS = {
    "Entity": "What's there",
    "Behaviour": "Where they go next",
    "Action": "What's done",
    "Effect": "What's on someone for a while",
    "Rule": "What's in force, told of each moment",
    "Piece": "What's on the screen",
}


def facts(found: Survey) -> dict[str, str]:
    """Return the parts of the document the game fills in, by name."""
    return {"controls": controls(found), "roles": roles(found), "kits": kits(found)}


def controls(found: Survey) -> str:
    """Return how the game is worked: the spec's own words, the keys, and its variants."""
    spec = found.spec
    if spec is None:
        return "The game has no `GameSpec` yet, so its controls aren't known."
    lines = [f"- {_capital(part)}" for part in spec.controls.split("  ·  ") if part]
    keys: dict[str, list[str]] = {}
    for key, control in spec.keys.items():
        keys.setdefault(_words(control.name), []).append(key_label(key))
    if spec.mouse_button is not None:
        keys.setdefault(_words(spec.mouse_button.name), []).append("Left click")
    keys.setdefault("Pause", []).append(spec.pause_label)
    if lines:
        lines.append("")
    lines += ["| Control | Keys |", "| --- | --- |"]
    lines += [
        f"| {control} | {_cell(', '.join(dict.fromkeys(names)))} |"
        for control, names in keys.items()
    ]
    for title, choices in (("Variants", spec.variants), ("Modes", spec.modes)):
        if choices:
            lines += ["", f"{title}: {', '.join(name for _key, name in choices)}."]
    return "### Controls\n\n" + "\n".join(lines)


def roles(found: Survey) -> str:
    """Return every element of the game by the role it plays, each under what it inherits from."""
    return "\n\n".join(_cast(cast) for cast in found.casts)


def kits(found: Survey) -> str:
    """Return the engine and the kits the game's code uses."""
    named = ["AlloEngine" if kit == "alloengine" else kit for kit in found.kits]
    return f"Made with: {', '.join(named) or 'none of the kits'}."


def _cast(cast: Cast) -> str:
    lines = [f"### {cast.role}: {ROLE_SAYS[cast.role].lower()}", ""]
    ours = {kind.path for kind in cast.kinds}
    named = {kind.name for kind in cast.kinds}
    for kind in cast.kinds:
        if kind.parent_path not in ours:
            lines += _branch(kind, cast, 0)
    if len(lines) > 2:
        lines.append("")
    for made, names in cast.ready.items():
        if names and not (made in named and _just(made, names)):
            lines += [f"Each a `{made}`: {', '.join(names)}.", ""]
    if cast.borrowed:
        lines += [f"The engine's own: {', '.join(f'`{name}`' for name in cast.borrowed)}.", ""]
    if len(lines) == 2:
        lines.append("None of its own.")
    return "\n".join(lines).strip()


def _just(made: str, names: list[str]) -> bool:
    """Return whether the only one made is named as its class, which the list above has said."""
    return [name.replace(" ", "").lower() for name in names] == [made.lower()]


def _branch(kind: Kind, cast: Cast, depth: int) -> list[str]:
    says = f": {kind.says}" if kind.says else ""
    of = "" if depth or kind.parent == cast.role else f" (a kind of `{kind.parent}`)"
    lines = [f"{'  ' * depth}- **{kind.name}**{of}{says}"]
    for other in cast.kinds:
        if other.parent_path == kind.path:
            lines += _branch(other, cast, depth + 1)
    return lines


def _words(name: str) -> str:
    return name.replace("_", " ").capitalize()


def _capital(text: str) -> str:
    return text[:1].upper() + text[1:]


def _cell(text: str) -> str:
    return text.replace("|", "\\|")
