"""How much better one skill of machine plays 500 than another: ``task skills``.

Plays the same deals twice, each pair having each side's cards, so luck mostly cancels out, and
says how many points a hand the lesser loses by. Then whole matches: how often a player of
``--player`` skill, with a partner of ``--partner``, beats a pair of each. Every deal's fixed, so
it says the same each time.
"""

import argparse
import random
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from itertools import pairwise
from math import sqrt
from statistics import fmean, pstdev

from cardkit.five_hundred import FIVE_HUNDRED, PAIRS, SCORING, SECRETS
from cardkit.machine import Machine
from cardkit.scoring import Match
from cardkit.sight import Sight

LONGEST = 40  # hands: a match that isn't over by then isn't won


def played(number, first, machines, rolls):
    """Return the last stage of a hand, ``machines`` in the four seats."""
    stage = FIVE_HUNDRED.begin(number, first)
    while (seat := stage.turn) is not None:
        stage = stage.after(machines[seat].choose(Sight.of(stage, seat, SECRETS), rolls))
    return stage


def edge(skills, number):
    """Return how many points a hand the first skill makes over the second, both ways round."""
    ours, theirs = (Machine.skilled(SCORING, skill) for skill in skills)
    total = 0
    for sign, seats in ((1, (ours, theirs) * 2), (-1, (theirs, ours) * 2)):
        match = Match(PAIRS, SCORING, starter=number % 4)
        first = number % 4
        match = match.after(played(number, first, seats, random.Random(number)))
        total += sign * (match.scores[0] - match.scores[1])
    return total / 2


def wins(skills, seed):
    """Return whether the player and partner beat the pair, by their three ``skills``."""
    player, partner, pair = (Machine.skilled(SCORING, skill) for skill in skills)
    match, rolls = Match(PAIRS, SCORING, starter=seed % 4), random.Random(seed)
    while match.winner is None and match.dealt < LONGEST:
        number = seed * 1000 + match.dealt
        match = match.after(played(number, match.first, (player, pair, partner, pair), rolls))
    return match.winner == 0


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("skills", nargs="*", type=float, default=[0, 0.25, 0.5, 0.75, 1])
    parser.add_argument("--player", type=float, default=0.5)
    parser.add_argument("--partner", type=float, default=1.0)
    parser.add_argument("--deals", type=int, default=60)
    parser.add_argument("--matches", type=int, default=24)
    given = parser.parse_args()
    with ProcessPoolExecutor(max_workers=12) as pool:
        for low, high in pairwise(given.skills):
            found = list(pool.map(partial(edge, (low, high)), range(given.deals), chunksize=2))
            give = pstdev(found) / sqrt(len(found))
            print(f"{low:g} against {high:g}: {fmean(found):+.0f} a hand, give or take {give:.0f}")
        for skill in given.skills:
            trio = (given.player, given.partner, skill)
            won = sum(pool.map(partial(wins, trio), range(given.matches)))
            print(f"beats a pair of {skill:g}: {won} matches of {given.matches}")


if __name__ == "__main__":
    main()
