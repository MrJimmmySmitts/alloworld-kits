"""Tests for what a game says for a moment."""

import unittest

from arcadekit.notices import Notice


class NoticeTests(unittest.TestCase):
    def test_it_shows_for_its_seconds(self) -> None:
        notice = Notice(seconds=1)
        assert notice.showing(0) == ""
        notice.say("Saved!", 100)
        assert [notice.showing(tick) for tick in (100, 219, 220)] == ["Saved!", "Saved!", ""]

    def test_something_else_said_takes_its_place(self) -> None:
        notice = Notice()
        notice.say("Saved!", 100)
        notice.say("Floor 2", 100)
        assert notice.showing(100) == "Floor 2"

    def test_something_said_at_the_same_moment_is_added(self) -> None:
        notice = Notice()
        notice.say("Ambush", 100)
        notice.also("The stairs open", 100)
        assert notice.showing(100) == "Ambush · The stairs open"

    def test_after_that_moment_or_with_nothing_said_its_by_itself(self) -> None:
        notice = Notice()
        notice.also("One", 0)
        assert notice.showing(0) == "One"
        notice.also("Two", 1)
        assert notice.showing(1) == "Two"


if __name__ == "__main__":
    unittest.main()
