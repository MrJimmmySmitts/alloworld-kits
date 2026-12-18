# glitchkit

Breaks a game stages on purpose, so nothing in it truly breaks. No toolkit, no
dependencies.

- `numbers`: whole numbers of a fixed size. A `Kind` is so many bits, signed or not
  (`INT8`, `UINT8` … `INT64`, `UINT64`, or your own of 1 to 64 bits); a `Fixed` is a
  number of one. Its `+ - * //` and negation wrap round as a computer's do, and each
  result says whether it `overflowed`. Quotients go toward zero, as in C, and dividing
  by zero is no crash: the result is the number divided, marked `by_zero`. `to(kind)`
  casts. `Kind.read(typed)` takes anything a player typed: a number too big wraps (and
  says so), anything else is `None`, and nothing typed is slow to read.
- `spam.SpamMeter`: hears `press()` and `tick(seconds)` on the game's own clock. Its
  `rate` is presses a second over the last `window` seconds; kept at `need` for `hold`
  seconds, it overloads (`tick` says so once, `overloaded` stays until `reset()`).
  `level` (0 to 1) is for a gauge, `peak` and `presses` for the Sorcerer to remark on.
  It remembers at most 512 presses, so no spam makes it slow.

```python
from glitchkit.numbers import UINT8
from glitchkit.spam import SpamMeter

gold = UINT8.read(typed_by_the_player)  # "256" is 0 gold, and overflowed
if gold is not None and gold.overflowed:
    ...  # the Sorcerer didn't expect that

meter = SpamMeter(need=12, hold=1.5)
# in a screen: key() → meter.press(); tick(seconds) → if meter.tick(seconds): break through
```

Python's own whole numbers never overflow, and a real flood of input is capped by
menukit's flow, so these act the breaks out: exactly, cheaply and safely.
