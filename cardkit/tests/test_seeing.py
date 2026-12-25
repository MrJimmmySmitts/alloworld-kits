"""Tests for what each player sees: their own, what's open, and no way to anything else."""

from __future__ import annotations

import gc
import random
import unittest

from cardkit.cards import Card, Suit, joker
from cardkit.dealing import Hands, Shares, mixed
from cardkit.packs import Pack, down_to
from cardkit.piles import Pile
from cardkit.seeing import Secrets, Seen, View
from cardkit.table import Spot, Table

PACK = Pack(reds=down_to(4), blacks=down_to(5), jokers=1)
HANDS = Shares(4, rounds=(3, 4, 3), aside=(1, 1, 1))
SECRETS = Secrets(
    {
        "hand": Seen.OWNER,
        "kitty": Seen.NOBODY,
        "put down": Seen.OWNER,
        "trick": Seen.EVERYONE,
    }
)
KITTY, TRICK = Spot("kitty"), Spot("trick")


def hand(seat: int) -> Spot:
    """Return where ``seat``'s hand is."""
    return Spot("hand", seat)


def dealt(number: int) -> Table:
    """Return 500's deal ``number``, seat 1 having played a card and put another down."""
    table = HANDS.deal(mixed(PACK.cards, number)).laid()
    held = table[hand(1)]
    return table.put(
        {
            hand(1): held.without(2),
            TRICK: Pile(held.last(1)),
            Spot("put down", 1): Pile(held.cards[-2:-1]),
        }
    )


def reached(start: object) -> list[object]:
    """Return everything that can be got to from ``start``, however it's done (but not types)."""
    found, looking = {id(start): start}, [start]
    while looking:
        for each in gc.get_referents(looking.pop()):
            if id(each) not in found and not isinstance(each, type):
                found[id(each)] = each
                looking.append(each)
    return list(found.values())


class ViewTests(unittest.TestCase):
    def test_a_player_sees_their_own_hand_and_only_how_many_the_others_hold(self) -> None:
        table = dealt(1)
        for seat in range(4):
            view = SECRETS.view(table, seat)
            self.assertEqual(view[hand(seat)], table[hand(seat)].cards)
            for other in {0, 1, 2, 3} - {seat}:
                self.assertEqual(view[hand(other)], (None,) * len(table[hand(other)]))
                self.assertEqual(view.seen(hand(other)), ())
            self.assertEqual(view[KITTY], (None,) * 3)
            self.assertEqual(view[TRICK], table[TRICK].cards)

    def test_what_one_put_down_only_they_know(self) -> None:
        table, down = dealt(1), Spot("put down", 1)
        self.assertEqual(SECRETS.view(table, 1)[down], table[down].cards)
        self.assertEqual(SECRETS.view(table, 3)[down], (None,), "not even their partner")

    def test_every_card_is_either_seen_or_unseen(self) -> None:
        for number in range(50):
            table = dealt(number)
            for seat in range(4):
                view = SECRETS.view(table, seat)
                seen = [card for _spot, cards in view.piles for card in cards if card is not None]
                self.assertEqual(sorted((*seen, *view.unseen), key=PACK.cards.index),
                                 list(PACK.cards))  # fmt: skip

    def test_the_unseen_are_in_the_packs_order_whoever_has_them(self) -> None:
        """Were they in the order they were dealt, they'd say who has which."""
        for number in range(50):
            unseen = SECRETS.view(dealt(number), 0).unseen
            self.assertEqual(list(unseen), [card for card in PACK.cards if card in unseen])

    def test_tables_that_look_the_same_give_the_same_view(self) -> None:
        """However the cards out of sight are swapped about, nothing in the view changes."""
        rolls = random.Random(5)
        for number in range(100):
            table, seat = dealt(number), number % 4
            view = SECRETS.view(table, seat)
            hidden = list(view.unseen)
            rolls.shuffle(hidden)
            swapped = {
                spot: Pile(tuple(hidden.pop() for _ in cards)) if None in cards else table[spot]
                for spot, cards in view.piles
            }
            other = table.put(swapped)
            self.assertNotEqual(other, table)
            again = SECRETS.view(other, seat)
            self.assertEqual((again, repr(again), hash(again)), (view, repr(view), hash(view)))

    def test_nothing_in_a_view_leads_to_the_table(self) -> None:
        table = dealt(1)
        view = SECRETS.view(table, 0)
        found = reached(view)
        self.assertIn(table[hand(0)].cards[0], found, "it does look through it all")
        self.assertFalse([each for each in found if isinstance(each, Table | Pile | Secrets)])
        kept = {id(pile.cards) for spot, pile in table.piles.items() if None in view[spot]}
        self.assertFalse(kept & {id(each) for each in found})
        with self.assertRaises((AttributeError, TypeError)):
            view.table = table  # type: ignore[attr-defined] # nor can one be put there

    def test_a_hand_laid_open_is_everyones_to_see(self) -> None:
        table = dealt(1)
        view = SECRETS.view(table, 0, laid_open={hand(3)})
        self.assertEqual(view.seen(hand(3)), table[hand(3)].cards)
        self.assertEqual(view[hand(2)], (None,) * 10)
        self.assertFalse(set(view.unseen) & set(table[hand(3)].cards))

    def test_a_card_face_down_is_nobodys_even_in_the_open(self) -> None:
        two, three = Card(2, Suit.CLUBS), joker()
        table = Table({TRICK: Pile((two, three), down=1), hand(0): Pile((two, three), down=1)})
        view = SECRETS.view(table, 0)
        self.assertEqual((view[TRICK], view[hand(0)]), ((None, three), (None, three)))

    def test_a_pile_nobody_thought_of_is_refused_not_shown(self) -> None:
        with self.assertRaisesRegex(ValueError, "stock"):
            SECRETS.view(Table({Spot("stock"): Pile((joker(),))}), 0)

    def test_there_is_nothing_where_theres_no_pile(self) -> None:
        self.assertEqual(View(0, (), ())[KITTY], ())


class LaidTests(unittest.TestCase):
    def test_hands_go_on_a_table_with_what_is_left(self) -> None:
        cards = PACK.cards[:7]
        table = Hands((cards[:2], cards[2:4]), (cards[4],), cards[5:]).laid()
        self.assertEqual(
            {spot: pile.cards for spot, pile in table.piles.items()},
            {hand(0): cards[:2], hand(1): cards[2:4], KITTY: cards[4:5], Spot("stock"): cards[5:]},
        )

    def test_nothing_aside_or_left_leaves_no_pile(self) -> None:
        self.assertEqual(list(Hands(((),), (), ()).laid().piles), [hand(0)])


if __name__ == "__main__":
    unittest.main()
