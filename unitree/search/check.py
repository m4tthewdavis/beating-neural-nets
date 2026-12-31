"""Score a policy with eval.py's own referee, on every CPU core.

python unitree/search/check.py unitree/mine.py [--seed 845230] [--trials 128]
"""

import argparse
from functools import partial
from multiprocessing import Pool
from pathlib import Path

import arena
import numpy as np


def judge(policy, seed):
    base, extra, speed = arena.FRICTION
    friction = (base + extra).astype(np.float32), base.astype(np.float32), speed
    return arena.referee.evaluate(arena.M, arena.D, friction, policy, seed, None)


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("policy", type=Path)
    parser.add_argument("--seed", type=int, default=845230)
    parser.add_argument("--trials", type=int, default=128)
    args = parser.parse_args()
    with Pool(initializer=arena._setup) as pool:
        seeds = range(args.seed, args.seed + args.trials)
        results = pool.map(partial(judge, args.policy), seeds, chunksize=1)
    passed = [turns for ok, turns in results if ok]
    print(
        f"Passed {len(passed)}/{args.trials} ({len(passed) / args.trials:.1%})", end=""
    )
    print(f", {np.mean(passed):.1f} turns per minute" if passed else "")


if __name__ == "__main__":
    main()
