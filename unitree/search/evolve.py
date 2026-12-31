"""Evolve a faster pen-spinning loop.

    python unitree/search/evolve.py --minutes 15 --out spin.npz

The original poses make the catch, and the loop takes over once the pen has
settled. No gradients, demonstrations or neural nets: each generation tries 40
mutants of the current poses in the simulator and moves toward the best half.
Mutants are scored on how well they keep the pen balanced, mostly from moments
shortly before earlier versions dropped it.
"""

import argparse
from time import monotonic

import numpy as np
from arena import Arena, cups, original

POSES, JOINTS = 8, 22
SIZE = POSES * JOINTS
UNIT = 0.014  # radians; poses are stored as whole units between -127 and 127
HANDOVER = 144  # three slow loops, long enough for a caught pen to settle
NONE = np.empty((0, JOINTS))


def poses(x):
    return np.clip(np.round(x), -127, 127).reshape(POSES, JOINTS) * UNIT


def beat(table, ticks):
    """Spread eight poses over a loop of `ticks` ticks."""
    return table[np.arange(ticks) * POSES // ticks]


class Evolution:
    """Evolution strategy with one step size per number (separable CMA-ES)."""

    def __init__(self, x, step, rng, children=40):
        self.x, self.step, self.rng, self.children = (
            x.astype(float),
            step,
            rng,
            children,
        )
        n, parents = len(x), children // 2
        w = np.log(parents + 0.5) - np.log(np.arange(1, parents + 1))
        self.w = w / w.sum()
        mu = 1 / (self.w**2).sum()
        self.path_rate = (mu + 2) / (n + mu + 5)
        self.damping = 1 + self.path_rate + 2 * max(0, ((mu - 1) / (n + 1)) ** 0.5 - 1)
        self.drift_rate = (4 + mu / n) / (n + 4 + 2 * mu / n)
        self.one = 2 / ((n + 1.3) ** 2 + mu) * (n + 2) / 3
        self.many = min(
            1 - self.one, 2 * (mu - 2 + 1 / mu) / ((n + 2) ** 2 + mu) * (n + 2) / 3
        )
        self.norm = n**0.5 * (1 - 1 / (4 * n))
        self.mu, self.var = mu, np.ones(n)
        self.path, self.drift = np.zeros(n), np.zeros(n)

    def ask(self):
        z = self.rng.normal(size=(self.children // 2, len(self.x)))
        self.moves = np.r_[z, -z] * np.sqrt(self.var)
        return self.x + self.step * self.moves

    def tell(self, scores):
        best = self.moves[np.argsort(-scores)[: len(self.w)]]
        move = self.w @ best
        self.x += self.step * move
        a, b = self.path_rate, self.drift_rate
        self.path = (1 - a) * self.path + (
            a * (2 - a) * self.mu
        ) ** 0.5 * move / np.sqrt(self.var)
        self.drift = (1 - b) * self.drift + (b * (2 - b) * self.mu) ** 0.5 * move
        self.var = (1 - self.one - self.many) * self.var
        self.var += self.one * self.drift**2 + self.many * (self.w @ best**2)
        length = np.linalg.norm(self.path) / self.norm
        self.step *= np.exp(min(1, a / self.damping * (length - 1)))


def settled(arena, catch, seeds, held=(), start_tick=HANDOVER):
    """States of caught pens at the handover, to resume from."""
    falls, _, _, states = arena.run(
        [(NONE, beat(catch, 48), *held)], seeds, start_tick, keep=True
    )
    return [
        (start_tick, s) for s, fall in zip(states, falls[0], strict=True) if fall < 0
    ]


def evolve(arena, args, rng):
    """Resume from caught pens. Shorten the loop whenever the grip keeps up."""
    catch = original()
    held = cups(args.cups) if args.cups else ()
    first = np.load(args.start)["poses"] if args.start else original()
    slow = np.tile(beat(catch, 48), (HANDOVER // 48, 1))
    origins = settled(arena, catch, range(100000, 100128), held)
    evo = Evolution(first.ravel() / UNIT, args.step, rng)
    ticks, began, generation, slips = args.ticks, monotonic(), 0, []
    while monotonic() - began < args.minutes * 60:
        while generation % 8 == 0:
            # Spin for a long time and note where the pen was shortly before it slipped.
            plan = slow, beat(poses(evo.x), ticks)
            until = HANDOVER + args.exam * 50
            falls, turns, balance, states = arena.run(
                [plan], origins[:64], until, keep=True
            )
            new = [
                s
                for s, fall in zip(states, falls[0], strict=True)
                if fall >= 0 and s and s[0] >= HANDOVER
            ]
            slips = (new + slips)[:120]
            up, rate = (falls < 0).mean(), -np.median(turns) / args.exam * 60
            print(
                f"     exam: loop {ticks}, {up:.2f} up after {args.exam} s, "
                f"{rate:.1f} turns/min, balance {balance.mean():.2f}",
                flush=True,
            )
            for out in (args.out, args.out.replace(".npz", f"-{ticks}.npz")):
                np.savez(out, poses=poses(evo.x), ticks=ticks)
            if up < args.gate or ticks <= args.shortest:
                break
            ticks, slips = ticks - 1, []
        mutants = evo.ask()
        plans = [(slow, beat(poses(x), ticks)) for x in mutants]
        # Practise mostly from near-misses, which are where a grip shows its weakness.
        hard = min(len(slips), args.drops * 3 // 4)
        few = (
            [slips[i] for i in rng.choice(len(slips), hard, replace=False)]
            if hard
            else []
        )
        few += [
            origins[i]
            for i in rng.choice(len(origins), args.drops - hard, replace=False)
        ]
        length = args.seconds * 50
        until = np.array([tick + length for tick, _ in few])
        falls, turns, balance = arena.run(plans, few, until)
        # Half a turn per loop is full speed.
        share = np.clip(-turns / (0.5 * length / ticks), 0, 1)
        evo.tell((share * balance).mean(1))
        generation += 1
        up = (falls < 0).mean()
        print(
            f"{generation:4} {monotonic() - began:5.0f} s  loop {ticks}  up {up:.2f}  balance {balance.mean():.2f}  step {evo.step:.2f}",
            flush=True,
        )


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--minutes", type=float, default=15)
    parser.add_argument("--out", default="spin.npz")
    parser.add_argument(
        "--start", help="poses to start from, default: the 365-byte policy"
    )
    parser.add_argument("--cups", help="still catches to start the pens from")
    parser.add_argument("--ticks", type=int, default=40, help="first loop length")
    parser.add_argument("--shortest", type=int, default=20, help="stop shortening here")
    parser.add_argument(
        "--gate", type=float, default=0.9, help="exam score that earns a shorter loop"
    )
    parser.add_argument("--seconds", type=int, default=6, help="length of a trial")
    parser.add_argument(
        "--exam", type=int, default=30, help="length of a long spin, in seconds"
    )
    parser.add_argument("--drops", type=int, default=7, help="starts per mutant")
    parser.add_argument(
        "--step", type=float, default=2.0, help="first mutation size, in units"
    )
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args()
    evolve(Arena(), args, np.random.default_rng(args.seed))


if __name__ == "__main__":
    main()
