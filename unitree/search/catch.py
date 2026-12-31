"""Evolve a cup: a still pose that catches the pens the original loop tends to miss.

    python unitree/search/catch.py --low 150 --high 185 --minutes 12 --out cup-b.npz

Pens that lie roughly along the fingers meet the loop at its weakest moment and
slide off. For them the hand holds still for WAIT ticks, then starts the loop at
the point that suits the pen's heading. One cup is evolved per range of headings.

A drop only scores if the pen is turning at the end. Without that, the search
finds a grip that never drops the pen because it jams it.
"""

import argparse
from time import monotonic

import arena
import numpy as np
from arena import Arena, original
from evolve import JOINTS, NONE, UNIT, Evolution, beat

WAIT = 42  # ticks from release until the loop starts
END = 230  # ticks, long enough for about two turns
TURNS = 1.4  # the least that counts as spinning, out of the two


def heading(seed):
    return arena.heading(arena.referee.drop(arena.M, arena.D, seed))


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--low", type=float, default=150, help="first heading, degrees")
    parser.add_argument(
        "--high", type=float, default=185, help="last heading; may pass 180"
    )
    parser.add_argument("--minutes", type=float, default=12)
    parser.add_argument("--out", default="cup.npz")
    parser.add_argument("--start", help="another cup to start from")
    parser.add_argument("--drops", type=int, default=24, help="drops per mutant")
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args()

    def cup(x):
        """22 joint angles, then the joining offset in quarter ticks."""
        pose = np.clip(np.round(x[:JOINTS]), -127, 127) * UNIT
        return args.low, args.high, pose, x[JOINTS] / 4, WAIT

    crew, rng = Arena(), np.random.default_rng(args.seed)
    seeds = np.arange(640000, 646000)
    turned = np.array(crew.pool.map(heading, seeds.tolist(), chunksize=50))
    seeds = seeds[(turned - args.low) % 180 < args.high - args.low]
    exam, pool = seeds[:200].tolist(), seeds[200:]
    loop = beat(original(), 48)

    def trial(xs, drops):
        falls, turns, balance = crew.run([(NONE, loop, cup(x)) for x in xs], drops, END)
        spun = np.clip(-turns / 2, 0, 1)
        return (falls < 0) * spun * (1 + balance), (falls < 0) & (turns < -TURNS)

    falls, turns, _ = crew.run([(NONE, loop)], exam, END)
    print(
        f"original loop: {((falls < 0) & (turns < -TURNS)).mean():.3f} caught",
        flush=True,
    )
    began = monotonic()
    poses = [np.load(args.start)["pose"]] if args.start else original()
    starts = [np.r_[pose / UNIT, 4 * o] for pose in poses for o in range(0, 48, 4)]
    scores, _ = trial(starts, pool[: args.drops].tolist())
    evo, generation = (
        Evolution(starts[scores.mean(1).argmax()], 6.0, rng, children=28),
        0,
    )
    while monotonic() - began < args.minutes * 60:
        drops = rng.choice(pool, args.drops, replace=False).tolist()
        scores, _ = trial(evo.ask(), drops)
        evo.tell(scores.mean(1))
        generation += 1
        if generation % 4 == 0:
            _, caught = trial([evo.x], exam)
            print(
                f"{generation:4} {monotonic() - began:5.0f} s  exam: {caught.mean():.3f} caught",
                flush=True,
            )
            names = "low", "high", "pose", "offset", "wait"
            np.savez(args.out, **dict(zip(names, cup(evo.x), strict=True)))


if __name__ == "__main__":
    main()
