"""The variants and modes on the score bar, to pick from: buttons, or lists (Qt).

A game's variants (such as difficulties) get a button each, or a list if there are
more than :data:`BUTTONS`; its modes, a button each, or a list where the spec names
one (``mode_label``). Variants in groups (:mod:`arcadeshell.groups`) get a list of the
groups, then one of the variants in the group picked, if it has more than one.
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtWidgets import QButtonGroup, QComboBox, QHBoxLayout, QPushButton, QWidget

from arcadeshell.groups import GroupPicks, VariantGroup
from arcadeshell.qt.drop_down import DropDown
from arcadeshell.qt.style import set_kind
from arcadeshell.spec import join_variant, split_variant

BUTTONS = 5  # the most variants shown as buttons (more: a list)
LOCK = "\N{LOCK}"  # by the name of a variant whose game won't open yet

Choices = tuple[tuple[str, str], ...]


class Pickers(QWidget):
    """A game's variants and modes, the chosen ones pressed; a pick goes to the page."""

    def __init__(self, parent: QWidget | None = None) -> None:
        """Start empty; :meth:`set_variants` fills it."""
        super().__init__(parent)
        self._row = QHBoxLayout(self)
        self._row.setContentsMargins(0, 0, 0, 0)
        self._row.setSpacing(6)
        self.group_list: QComboBox | None = None  # only for variants in groups
        self.variant_buttons: dict[str, QPushButton] = {}
        self.variant_list: QComboBox | None = None  # in place of the buttons, if there are many
        self.mode_buttons: dict[str, QPushButton] = {}
        self.mode_list: QComboBox | None = None  # in place of the buttons, where it's named
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        self._mode_group = QButtonGroup(self)
        self._mode_group.setExclusive(True)
        self._variants: Choices = ()
        self._modes: Choices = ()
        self._mode_label = ""
        self._picks = GroupPicks(())
        self._lists_groups = True
        self._pick: Callable[[str], None] = lambda _variant: None
        self._chosen = ("", "")  # the variant and mode pressed
        self._shut: frozenset[str] = frozenset()

    def set_variants(
        self,
        variants: Choices,
        chosen: str,
        pick: Callable[[str], None],
        modes: Choices = (),
        *,
        groups: tuple[VariantGroup, ...] = (),
        lists_groups: bool = True,
        mode_label: str = "",
    ) -> None:
        """Show the variants and modes (none if there's only one), ``chosen`` pressed.

        ``chosen`` and what ``pick`` is given are the variant joined with its mode
        (:func:`~arcadeshell.spec.join_variant`), if the game has modes.
        Without ``lists_groups``, the groups have no list: only the variants in one show.
        """
        self._variants, self._modes, self._mode_label = variants, modes, mode_label
        self._pick = pick
        self._picks = GroupPicks(groups)
        self._lists_groups = lists_groups
        self._chosen = split_variant(chosen) if modes else (chosen, "")
        self._shut = frozenset()
        self._build()

    def show_shut(self, shut: frozenset[str]) -> None:
        """Put a lock by the name of each variant in ``shut`` (its game won't open yet)."""
        self._shut = shut
        for key, name in self._variants:
            label = f"{name} {LOCK}" if key in shut else name
            if key in self.variant_buttons:
                self.variant_buttons[key].setText(label)
            if self.variant_list is not None and (at := self.variant_list.findData(key)) >= 0:
                self.variant_list.setItemText(at, label)

    def show_chosen(self, chosen: str, *, modes: bool) -> None:
        """Press the buttons of ``chosen`` (joined with its mode, if ``modes``)."""
        before = self._picks.of(self._chosen[0])
        self._chosen = split_variant(chosen) if modes else (chosen, "")
        variant, mode = self._chosen
        if self._picks.of(variant) != before:  # (another group: its own variants)
            self._build()
            return
        self._picks.note(variant)
        if variant in self.variant_buttons:
            self.variant_buttons[variant].setChecked(True)
        if mode in self.mode_buttons:
            self.mode_buttons[mode].setChecked(True)
        for listed, key in ((self.variant_list, variant), (self.mode_list, mode)):
            if listed is not None:
                listed.setCurrentIndex(max(listed.findData(key), 0))

    # ----- picking -----

    def _choose(self, variant: str | None = None, mode: str | None = None) -> None:
        plain = self._chosen[0] if variant is None else variant
        self._pick(join_variant(plain, self._chosen[1] if mode is None else mode))

    def _choose_group(self, key: str) -> None:
        now = self._picks.of(self._chosen[0])
        if now is None or now.key != key:  # (the one it's on: play goes on)
            self._choose(variant=self._picks.variant_in(key))

    def _choose_mode(self, key: str) -> None:
        if key != self._chosen[1]:
            self._choose(mode=key)

    # ----- building -----

    def _build(self) -> None:
        self._clear()
        variant, mode = self._chosen
        self._picks.note(variant)
        shown = self._picks.shown(self._variants, variant)
        groups = tuple((group.key, group.name) for group in self._picks.groups)
        if groups and self._lists_groups:
            now = self._picks.of(variant)
            self.group_list = self._list(
                groups, now.key if now is not None else "", "What to play", self._choose_group
            )
        if len(shown) > BUTTONS or (groups and len(shown) > 1):
            self.variant_list = self._list(
                shown, variant, "A new game at this size", lambda key: self._choose(variant=key)
            )
        elif len(shown) > 1:
            for key, name in shown:
                button = self._choice(name, f"A new game at {name}", self._group)
                button.setChecked(key == variant)
                button.clicked.connect(lambda _checked=False, key=key: self._choose(variant=key))
                self.variant_buttons[key] = button
        modes = self._modes if self._picks.has_modes(variant) else ()
        if len(modes) > 1 and self._mode_label:
            self.mode_list = self._list(modes, mode, self._mode_label, self._choose_mode)
        elif len(modes) > 1:
            for key, name in modes:
                button = self._choice(name, f"A new game, {name}", self._mode_group)
                button.setChecked(key == mode)
                button.clicked.connect(lambda _checked=False, key=key: self._choose(mode=key))
                self.mode_buttons[key] = button
        self.show_shut(self._shut)

    def _list(
        self, choices: Choices, chosen: str, tip: str, pick: Callable[[str], None]
    ) -> QComboBox:
        listed = DropDown()
        for key, name in choices:
            listed.addItem(name, key)
        listed.setCurrentIndex(max(listed.findData(chosen), 0))
        listed.setToolTip(tip)
        listed.setAccessibleName(tip)
        listed.activated.connect(lambda index: pick(choices[index][0]))
        self._row.addWidget(listed)
        listed.show()  # (at once: left to the layout, only once events are next handled)
        return listed

    def _choice(self, name: str, tip: str, group: QButtonGroup) -> QPushButton:
        button = QPushButton(name)
        set_kind(button, kind="choice")
        button.setCheckable(True)
        button.setToolTip(tip)
        group.addButton(button)
        self._row.addWidget(button)
        return button

    def _clear(self) -> None:
        for group, buttons in ((self._group, self.variant_buttons),
                               (self._mode_group, self.mode_buttons)):  # fmt: skip
            for button in buttons.values():
                group.removeButton(button)
                self._drop(button)
        for listed in (self.group_list, self.variant_list, self.mode_list):
            if listed is not None:
                self._drop(listed)
        self.variant_buttons, self.mode_buttons = {}, {}
        self.group_list = self.variant_list = self.mode_list = None

    def _drop(self, widget: QWidget) -> None:
        """Take ``widget`` off at once (and delete it once its own signal is done with)."""
        self._row.removeWidget(widget)
        widget.hide()
        widget.deleteLater()
