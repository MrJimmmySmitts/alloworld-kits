# cardkit

A card game's parts, with no toolkit and no dependencies: solitaires first, but nothing
here knows a game's rules.

- `cardkit.cards`: `Card(rank, suit)` (`red`, `letter`, `court`), `Suit`, and `deck()`,
  all 52.
- `cardkit.dealing`: `shuffled(number)`, a deck shuffled by its number: the same number is
  the same deal on every device and version of Python, so a game can ship a list of deals
  it knows can be won.
- `cardkit.piles`: `Pile(cards, down)`, the first `down` cards face down. It's never
  changed but replaced (`without`, `with_cards`, `turned_up`), so undoing a move is putting
  the old piles back.
- `cardkit.runs`: `next_in_suit` (building a suit up from its ace), `alternates` (down, in
  turns of red and black) and `run_length`.
- `cardkit.fan`: `fan()`, where each card of an overlapping column starts, squeezed to fit
  its room.

```python
cards = shuffled(1234)
column = Pile(tuple(cards[:3]), down=2)
moved = column.last(1)
column = column.without(1).turned_up()
```

To let the player drag cards, set `drags` on the game's `arcadeshell` spec.

Install for development: `python -m pip install -e cardkit`. Tests:
`python -m pytest cardkit/tests`.
