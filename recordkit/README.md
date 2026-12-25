# recordkit

A game's records: a top 10 for each board it keeps (a size, a mode), ranked by the fastest
win or the highest score, kept in a save and checked when it's read. Needs `savekit`
(its `DamagedError`, so a damaged board puts the whole save aside).

- `Entry(score, seconds, won, at, name)`: one finished game. `at` is when it finished, in
  UTC (`None` for a best score carried over from before records were kept); `name` is who
  played, kept for a leaderboard and never shown on the device.
- `Ranking.FASTEST` ranks wins by time; `Ranking.HIGHEST` ranks any game that scored by
  score. Games level on time or score keep the order they were played in.
- `Board(ranking, entries)`: a board's top 10, best first. `Board.of(games, ranking)`
  makes one from any games (an app that keeps every game played); `board.place(entry)`
  says where a game would place (`None`: it wouldn't); `board.with_entry(entry)` adds it;
  `board.merged(other)` joins two boards kept apart, a game on both counting once.
- `RecordBook`: a game's boards by key, as its save holds them
  (`to_dict`/`from_dict`); `book.note(key, entry, ranking)` adds a game and returns its
  place.
- `Records(key, boards)` (`recordkit.kept`) is a book as a field of a savekit `Kept` save, only the
  boards named allowed; `older=` makes its first records of the best scores an older save kept.
- `words`: `clock_text`, `value_text`, `place_text` (`1st`, `22nd`) and `date_text`.

```python
from recordkit.book import RecordBook
from recordkit.entry import Entry, utc_now
from recordkit.ranking import Ranking

book = RecordBook.from_dict(save_data.get("records"))
place = book.note("vault.zen", Entry(0, 312.4, won=True, at=utc_now()), Ranking.FASTEST)
save_data["records"] = book.to_dict()
```

`arcadeshell` shows a board after a game that wins or places (the pop-up, with the
other boards a click away); a game's host returns the board for each variant.

## Toward leaderboards

Records stay on the device today: the apps are offline, and their privacy policy says so.
A shared leaderboard would be a change of policy first (opt-in, with what is sent stated
plainly), then a service of its own. What is here already, and what it would add:

- **Who.** `Entry.name` is kept with every game. A leaderboard needs a name the player
  chose to show, asked for at the first submission, never a device or account name taken
  without asking.
- **Which board.** A board's key is the game's own (`"vault.zen"`). Submitted, it needs
  the game's key and its version too (`"magicallocks"`, `0.5`), since a change of rules
  makes a new board, not a harder old one.
- **When.** `Entry.at` is UTC and sorts the ties; boards for a day, a week or all time
  are filters on it.
- **Joining.** `Board.merged` is the merge a leaderboard does: boards from many players
  (or one player's devices) become one, each game once. Number Go Up already makes its
  boards from every synced game's ledger entry (`Board.of`).
- **Trust.** A score from a device can be made up. arcadekit games are seeded and run in
  fixed steps, so a submission can carry its seed and inputs (arcadekit's replays) and the
  service can play it again to check the score and time before it places. Anything less
  is a board of claims.
- **Size.** A leaderboard keeps more than 10: `Board.of(games, ranking, size=100)`.
- **Hostile input.** The service must check what it's sent as a save is checked here
  (`Entry.from_dict`, `Board.from_dict`), and more: a time faster than the game allows,
  a score the replay doesn't reach.
