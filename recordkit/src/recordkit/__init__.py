"""recordkit: a game's records, a top 10 for each of its boards (no toolkit).

* :mod:`recordkit.entry` - one finished game: its score, how long it took,
  whether it was won, when, and by whom (:class:`~recordkit.entry.Entry`).
* :mod:`recordkit.ranking` - what makes one game better than another: the
  fastest win, or the highest score (:class:`~recordkit.ranking.Ranking`).
* :mod:`recordkit.board` - one board's top 10 (a size, a mode: whatever the game
  keeps apart), and where a new game would place on it
  (:class:`~recordkit.board.Board`).
* :mod:`recordkit.book` - every board a game keeps, as it goes in a save, checked
  when it's read (:class:`~recordkit.book.RecordBook`).
* :mod:`recordkit.words` - a record as the player reads it: a time, a score, a
  place, a date.

Records stay on the device. ``README.md`` has notes on what a shared leaderboard
would add, and what each part here already does towards one.
"""
