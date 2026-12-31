"""Move the borders between the still catches with the pen's place over the palm.

    python unitree/search/borders.py cups.npz --out cups-borders.npz

Each drop is caught three times: in the pose for its heading and in the poses on
either side. Drops where only one of two neighbors works show on which side of
their border the pen belongs. A border sits at a heading, in units of one pose:

    b + shift / 40 + x * eye[0] + y * eye[1]
"""

import argparse
from time import monotonic

import arena
import numpy as np
from arena import Arena, cups, original
from catch import END, TURNS
from evolve import NONE, beat

SCALE = 40  # the camera reads the palm position in units near a meter
SLOPE = 5.0  # how fast the better pose becomes certain, per pose of heading


def place(eyes):
    """Heading in units of one pose, from 0 to 8."""
    return np.degrees(np.arctan2(eyes[:, 4], eyes[:, 3])) % 180 / 22.5


def choose(borders, eyes):
    """The pose for each camera reading: the number of borders passed."""
    at = place(eyes)[:, None] - np.arange(9)
    shift, x, y = borders[np.arange(9) % 8].T
    passed = at > shift / SCALE + eyes[:, :1] * x + eyes[:, 1:2] * y
    return (passed.sum(1) - 1) % 8


def attempt(job):
    seed, held = job
    eye = arena.referee.drop(arena.M, arena.D, seed)
    own = int(place(np.array([eye]))[0])
    kept = []
    for k in (own, (own - 1) % 8, (own + 1) % 8):
        plan = NONE, beat(original(), 48), (0, 180, *held[k][2:])
        fall, turns, *_ = arena._attempt((seed, plan, END, False))
        kept.append(fall < 0 and turns < -TURNS)
    return eye, own, kept


def fit(eyes, own, kept):
    """Logistic regression with a fixed slope, one border at a time."""
    borders = []
    for b in range(8):
        rows, right = [], []
        # Border b is the lower edge of pose b and the upper edge of the one before.
        for here, below, above in (own == b, 1, 0), ((own + 1) % 8 == b, 0, 2):
            use = here & (kept[:, below] != kept[:, above])
            at = (place(eyes[use]) - b + 4) % 8 - 4
            spot = eyes[use, :2] * SCALE - [0, 1]
            rows.append(np.c_[at, np.ones(len(at)), spot])
            right.append(kept[use, above])
        rows, right = np.concatenate(rows), np.concatenate(right)
        w, prior = np.zeros(3), np.diag([0.3, 1, 1])
        for _ in range(30):
            p = 1 / (1 + np.exp(rows[:, 1:] @ w - SLOPE * rows[:, 0]))
            slope = rows[:, 1:].T @ (right - p) + prior @ w
            curve = rows[:, 1:].T * (p * (1 - p)) @ rows[:, 1:] + prior
            w -= np.linalg.solve(curve, slope)
        shift, x, y = np.round(w / SLOPE * SCALE)
        borders.append((shift - y, x, y))
    return np.array(borders, dtype=int)


def score(borders, eyes, own, kept):
    """Share of pens kept with the chosen poses. Only the three tried poses count."""
    tried = np.c_[own, (own - 1) % 8, (own + 1) % 8]
    return (kept & (tried == choose(borders, eyes)[:, None])).any(1).mean()


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("cups")
    parser.add_argument("--out", default="cups-borders.npz")
    parser.add_argument("--drops", type=int, default=8000, help="drops to learn from")
    parser.add_argument("--seed", type=int, default=430000, help="first drop")
    args = parser.parse_args()

    crew, held, began = Arena(), cups(args.cups), monotonic()
    jobs = [(seed, held) for seed in range(args.seed, args.seed + args.drops)]
    eyes, own, kept = map(np.array, zip(*crew.pool.map(attempt, jobs, 8), strict=True))
    half = np.arange(len(own)) % 2 == 0
    for learn, judge in (half, ~half), (~half, half):
        borders = fit(eyes[learn], own[learn], kept[learn])
        before = kept[judge, 0].mean()
        after = score(borders, eyes[judge], own[judge], kept[judge])
        print(f"half the drops judge the other half: {before:.4f} -> {after:.4f} kept")
    borders = fit(eyes, own, kept)
    np.savez(args.out, **np.load(args.cups), borders=borders)
    print(f"{args.out}: {len(own)} drops, {monotonic() - began:.0f} s")


if __name__ == "__main__":
    main()
