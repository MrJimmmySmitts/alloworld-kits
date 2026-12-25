"""cardkit: a card game's parts, with no toolkit and no dependencies.

* :mod:`cardkit.cards` - a :class:`~cardkit.cards.Card`, its :class:`~cardkit.cards.Suit`
  (red or black) and rank, and a whole :func:`~cardkit.cards.deck`.
* :mod:`cardkit.packs` - a :class:`~cardkit.packs.Pack`: short ones, and jokers.
* :mod:`cardkit.dealing` - :func:`~cardkit.dealing.shuffled`: a deck in the order its
  number says, the same on every device and every version of Python, and
  :class:`~cardkit.dealing.Shares`: hands dealt from it.
* :mod:`cardkit.piles` - a :class:`~cardkit.piles.Pile` (some of its cards face down),
  never changed but replaced, so a game keeps old ones to undo with.
* :mod:`cardkit.seeing` - what each player sees of the table, and no more: a
  :class:`~cardkit.seeing.View`.
* :mod:`cardkit.stages` - what a hand goes through, a choice at a time;
  :mod:`cardkit.bids` and :mod:`cardkit.bidding` - bidding for it, and taking the kitty.
* :mod:`cardkit.trumps` - which card beats which, bowers and joker among them;
  :mod:`cardkit.tricks` - a hand of tricks, played in turn.
* :mod:`cardkit.scoring` - what a hand scores, and a match to so many points.
* :mod:`cardkit.machine` - a machine player, given only its own :mod:`cardkit.sight`: it
  imagines the rest and plays each out (:mod:`cardkit.playout`, by :mod:`cardkit.habits`).
* :mod:`cardkit.trickgame` - a whole match against them, on the screen.
* :mod:`cardkit.runs` - which cards go on which: in suit going up, or down in turns of
  red and black, and how long a run is.
* :mod:`cardkit.fan` - where each card of a column sits, squeezed to fit its room.
* :mod:`cardkit.solitaire` - a solitaire described by the rules on its piles
  (:mod:`cardkit.placing`), and a round of one.
* :mod:`cardkit.game` - a deal of one, played: all a game needs but its look.
"""
