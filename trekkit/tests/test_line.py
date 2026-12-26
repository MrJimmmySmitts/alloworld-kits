"""A line on squares: steering it, moving it, and the classic played with one."""

import unittest

from arcadekit.core import Control, Phase, replay
from trekkit.filing import Fall
from trekkit.line import Line
from trekkit.snake import Classic, SnakeGame
from trekkit.ways import ARROWS, Way, apart


class Ways(unittest.TestCase):
    """The four ways."""

    def test_each_is_right_of_the_last(self) -> None:
        assert [way.name for way in Way] == ["RIGHT", "DOWN", "LEFT", "UP"]
        assert [way.right for way in Way] == [Way.DOWN, Way.LEFT, Way.UP, Way.RIGHT]
        assert [way.back for way in Way] == [Way.LEFT, Way.UP, Way.RIGHT, Way.DOWN]
        assert [way.left for way in Way] == [Way.UP, Way.RIGHT, Way.DOWN, Way.LEFT]

    def test_steps_and_how_far(self) -> None:
        assert [way.beyond((3, 3)) for way in Way] == [(4, 3), (3, 4), (2, 3), (3, 2)]
        assert apart((1, 5), (4, 3)) == 5
        assert ARROWS[Control.UP] is Way.UP


class Steering(unittest.TestCase):
    """Turns queued, and refused."""

    def test_two_quick_turns_are_both_made(self) -> None:
        line = Line((5, 5), 3)
        assert line.turn(Way.UP)
        assert line.turn(Way.LEFT)
        assert not line.turn(Way.DOWN), "two are kept"
        for cell in ((5, 4), (4, 4), (3, 4)):
            assert line.next() == cell
            line.advance(cell)
        assert line.way is Way.LEFT

    def test_a_turn_that_changes_nothing_or_goes_back_is_ignored(self) -> None:
        line = Line((5, 5), 3)
        assert not line.turn(Way.RIGHT)
        assert not line.turn(Way.LEFT)
        assert line.turn(Way.UP)
        assert not line.turn(Way.DOWN), "back on the turn before it"

    def test_the_neck_is_where_it_came_from_not_where_it_faces(self) -> None:
        line = Line((5, 5), 3)
        line.turn(Way.UP)
        line.turn(Way.LEFT)
        assert line.next() == (5, 4)  # and something's there: it doesn't move
        line.drop_turns_back()
        assert not line.turns, "left is now its neck"
        assert not line.turn(Way.LEFT)
        assert line.turn(Way.RIGHT)

    def test_one_alone_has_no_neck(self) -> None:
        assert not Line((5, 5), 1).into_neck(Way.LEFT)
        assert Line((5, 5), 2).into_neck(Way.LEFT)

    def test_it_faces_any_way_but_back_to_set_off(self) -> None:
        line = Line((5, 5), 3)
        line.face(Way.LEFT)
        assert line.way is Way.RIGHT
        line.face(Way.UP)
        assert line.way is Way.UP


class Moving(unittest.TestCase):
    """Growing, shrinking, and meeting itself."""

    def test_its_laid_out_short_and_grows_into_the_rest(self) -> None:
        line = Line((5, 5), 6, shown=3)
        assert (list(line.cells), line.grow, line.length) == ([(5, 5), (4, 5), (3, 5)], 3, 6)
        line.advance((6, 5))
        assert (len(line.cells), line.tail, line.length) == (4, (3, 5), 6)
        assert len(Line((5, 5), 2, shown=3).cells) == 2

    def test_the_back_moves_first_unless_its_growing(self) -> None:
        line = Line((0, 0), 1)
        line.cells.extend([(1, 0), (1, 1), (0, 1)])
        assert not line.tangles((0, 1)), "its back is leaving that"
        assert line.tangles((1, 1))
        line.grow = 1
        assert line.tangles((0, 1))

    def test_it_loses_whats_to_come_first_and_never_its_head(self) -> None:
        line = Line((5, 5), 3, shown=2)
        assert line.shorten()
        assert (len(line.cells), line.grow) == (2, 0)
        assert line.shorten()
        assert not line.shorten()
        assert list(line.cells) == [(5, 5)]


def tap(game: SnakeGame, control: Control) -> None:
    game.press(control)
    game.release(control)


class Playing(unittest.TestCase):
    """The classic."""

    def setUp(self) -> None:
        self.game = SnakeGame(1, Classic(10, 8, slowest=5, fastest=3, quickens=2))

    def move(self, count: int = 1) -> None:
        for _ in range(count):
            self.game.move()

    def test_it_waits_for_an_arrow_then_moves_in_time(self) -> None:
        game = self.game
        assert (list(game.line.cells), game.width) == ([(5, 4), (4, 4), (3, 4)], 10)
        for _ in range(20):
            game.step()
        assert game.line.head == (5, 4)
        tap(game, Control.ACTION)
        assert game.phase is Phase.READY
        tap(game, Control.UP)
        for _ in range(4):
            game.step()
        assert game.line.head == (5, 4)
        game.step()
        assert game.line.head == (5, 3)

    def test_a_tap_sets_it_off_the_way_it_faces(self) -> None:
        self.game.point(1, 1)
        assert self.game.phase is Phase.PLAYING
        self.move()
        assert self.game.line.head == (6, 4)

    def test_eating_grows_it_at_once_scores_and_puts_out_more(self) -> None:
        game = self.game
        game.start()
        game.food = (6, 4)
        self.move()
        assert (game.score, len(game.line.cells)) == (1, 4)
        assert game.food not in {None, *game.line.cells}

    def test_it_quickens_to_a_limit(self) -> None:
        paces = []
        for self.game.score in (0, 1, 2, 4, 40):
            paces.append(self.game.pace)
        assert paces == [5, 5, 4, 3, 3]

    def test_the_walls_and_itself_end_it(self) -> None:
        for way, cell in ((Way.RIGHT, (10, 4)), (Way.UP, (5, -1)), (Way.DOWN, (5, 8))):
            game = SnakeGame(1, self.game.field)
            game.start()
            game.food = None
            game.line.way = way
            for _ in range(5):
                if not game.over:
                    game.move()
            assert game.fell == Fall(cell, "wall")
        game = self.game
        game.start()
        game.line.cells.extend([(2, 4), (1, 4)])
        for way in (Way.UP, Way.LEFT, Way.DOWN):
            game.food = None
            game.line.turn(way)
            game.move()
        assert game.fell == Fall((4, 4), "self")
        assert not game.won

    def test_filling_the_field_wins(self) -> None:
        game = SnakeGame(1, Classic(4, 1, length=3))
        assert game.food == (3, 0)
        game.start()
        game.move()
        assert (game.won, game.over, game.food, game.score) == (True, True, None, 1)

    def test_it_replays_exactly(self) -> None:
        game = self.game
        for tick in range(400):
            if tick % 23 == 0:
                tap(game, list(ARROWS)[tick // 23 % 4])
            game.step()
        again = replay(lambda seed: SnakeGame(seed, self.game.field), 1, game.inputs, game.ticks)
        assert (again.line.cells, again.food, again.fell) == (
            game.line.cells, game.food, game.fell)  # fmt: skip
