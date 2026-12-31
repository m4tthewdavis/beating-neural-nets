"""Evolve a still catch for each of eight pen headings.

    python unitree/search/catch.py --minutes 40 --out cups.npz

A pen that lands while the loop is already moving can slide off or be flung away.
Here the hand first holds still for WAIT ticks, in a pose chosen by the pen's
heading, and then starts the loop at the point that suits that heading.

A drop only scores if the pen is turning at the end. Without that, the search
finds a grip that never drops the pen because it jams it.
"""

import argparse
from time import monotonic

import arena
import numpy as np
from arena import Arena, cups, original
from evolve import JOINTS, NONE, UNIT, Evolution, beat

CUPS = 8
WIDTH = 180 / CUPS  # degrees of heading per cup
WAIT = 42  # ticks from release until the loop starts
END = 230  # ticks, long enough for about two turns
TURNS = 1.4  # the least that counts as spinning, out of the two


def heading(seed):
    return arena.heading(arena.referee.drop(arena.M, arena.D, seed))


def cup(k, x):
    """Cup `k` from 22 joint angles and the joining offset in quarter ticks."""
    pose = np.clip(np.round(x[:JOINTS]), -127, 127) * UNIT
    return k * WIDTH, (k + 1) * WIDTH, pose, np.round(x[JOINTS]) / 4, WAIT


def save(path, xs):
    cups = [cup(k, x) for k, x in enumerate(xs)]
    np.savez(path, poses=[c[2] for c in cups], offsets=[c[3] for c in cups], wait=WAIT)


def trial(crew, jobs):
    """Run (cup, drops) jobs together. Returns each one's score and catch rate."""
    loop = beat(original(), 48)
    work = [
        (int(drop), (NONE, loop, one), END, False)
        for one, drops in jobs
        for drop in drops
    ]
    fall, turns, _, balance = zip(
        *crew.pool.map(arena._attempt, work, chunksize=8), strict=True
    )
    fall, turns, balance = map(np.array, (fall, turns, balance))
    score = (fall < 0) * np.clip(-turns / 2, 0, 1) * (1 + balance)
    caught = (fall < 0) & (turns < -TURNS)
    ends = np.cumsum([len(drops) for _, drops in jobs])[:-1]
    return [
        np.array([part.mean() for part in np.split(v, ends)]) for v in (score, caught)
    ]


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--minutes", type=float, default=40)
    parser.add_argument("--out", default="cups.npz")
    parser.add_argument("--start", help="continue from an earlier result")
    parser.add_argument("--drops", type=int, default=20, help="drops per mutant")
    parser.add_argument("--step", type=float, default=4.0, help="first mutation size")
    parser.add_argument("--good", type=float, default=0.97, help="rest cups this good")
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args()

    crew, rng = Arena(), np.random.default_rng(args.seed)
    seeds = np.arange(670000, 682000)
    turned = np.array(crew.pool.map(heading, seeds.tolist(), chunksize=50))
    mine = [seeds[turned // WIDTH == k] for k in range(CUPS)]
    began = monotonic()
    if args.start:
        starts = [np.r_[c[2] / UNIT, 4 * c[3]] for c in cups(args.start)]
    else:
        tries = [np.r_[p / UNIT, 4 * o] for p in original() for o in range(0, 48, 4)]
        jobs = [(cup(k, x), mine[k][100:110]) for k in range(CUPS) for x in tries]
        best = trial(crew, jobs)[0].reshape(CUPS, -1).argmax(1)
        starts = [tries[i] for i in best]
    evos = [Evolution(x, args.step, rng, children=20) for x in starts]
    generation = 0
    while monotonic() - began < args.minutes * 60:
        if generation % 6 == 0:
            exam = [(cup(k, e.x), mine[k][:100]) for k, e in enumerate(evos)]
            _, caught = trial(crew, exam)
            busy = [k for k in range(CUPS) if caught[k] < args.good] or [*range(CUPS)]
            print(
                f"{generation:4} {monotonic() - began:5.0f} s  caught {caught.mean():.3f}: "
                + " ".join(f"{c:.2f}" for c in caught),
                flush=True,
            )
            save(args.out.replace(".npz", f"-{generation}.npz"), [e.x for e in evos])
        jobs = []
        for k in busy:
            drops = rng.choice(mine[k][100:], args.drops, replace=False)
            jobs += [(cup(k, x), drops) for x in evos[k].ask()]
        for k, scores in zip(
            busy, trial(crew, jobs)[0].reshape(len(busy), -1), strict=True
        ):
            evos[k].tell(scores)
        generation += 1
        save(args.out, [e.x for e in evos])


if __name__ == "__main__":
    main()
