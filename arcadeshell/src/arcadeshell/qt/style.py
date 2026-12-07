"""Marking widgets for an app's stylesheet (Qt)."""

from __future__ import annotations

from PySide6.QtWidgets import QWidget


def set_kind(widget: QWidget, **properties: object) -> None:
    """Set style properties (such as ``kind="primary"``) and apply the stylesheet again."""
    for name, value in properties.items():
        widget.setProperty(name, value)
    style = widget.style()
    style.unpolish(widget)
    style.polish(widget)
