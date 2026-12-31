"""Run many pen-spinning attempts at once, on every CPU core.

A plan is one timeline of joint targets, `intro` then `loop` repeated, with one
row of 22 angles per 20 ms tick. A drop joins the timeline at a tick between 0
and 47 that depends on what the camera saw, so all drops share one plan.

A plan can end with cups, `(low, high, pose, offset, wait)`. A pen whose heading is
between `low` and `high` degrees lands in that still pose, and after `wait` ticks
joins the timeline at a tick that suits its heading.
"""

import os
import sys
from collections import deque
from math import atan2, pi
from multiprocessing import Pool
from pathlib import Path

import mujoco
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import eval as referee

START = -15.278875, -139.94, 18.299  # gains for heading and height, and an offset
MIDDLE = -0.1, 0.0, 0.118  # roughly where a held pen turns, in meters
REACH = 0.04
STATE = mujoco.mjtState.mjSTATE_INTEGRATION


def original():
    """The 365-byte policy's eight poses."""
    text = (HERE.parent / "365b.py").read_text(encoding="utf-8")
    text = text[text.index("in'") + 3 : text.index("'[")]
    return np.array([(ord(c) + 26) % 226 - 127 for c in text]).reshape(22, 8).T * 0.014


def heading(eye):
    """Degrees from 0 to 180: the pen looks the same from both ends."""
    return atan2(eye[4], eye[3]) * 180 / pi % 180


def cups(path):
    """The still catches in a file from catch.py, each for an equal range of headings."""
    file = np.load(path)
    wait, width = int(file["wait"]), 180 / len(file["poses"])
    rows = enumerate(zip(file["poses"], file["offsets"], strict=True))
    return [
        (k * width, (k + 1) * width, pose, start, wait) for k, (pose, start) in rows
    ]


def join(eye, held=()):
    """The tick at which a drop joins the timeline, and the cup that holds it first."""
    turn, height, offset = START
    for cup in held:
        low, high, _, start, _ = cup
        if (heading(eye) - low) % 180 < high - low:
            return int((turn * atan2(eye[4], eye[3]) + start) % 48), cup
    return int((turn * atan2(eye[4], eye[3]) + height * eye[2] + offset) % 48), None


def _setup():
    global M, D, FRICTION, PEN
    with np.load(HERE.parent / "scene.npz") as s:
        blob = s["mjb"].tobytes()
        FRICTION = (
            s["dynamic"].astype(float),
            (s["static"] - s["dynamic"]).astype(float),
            s["speed"].item(),
        )
    M = mujoco.MjModel.from_binary_path("hand.mjb", {"hand.mjb": blob})
    D = mujoco.MjData(M)
    PEN = M.geom_size[np.flatnonzero(M.geom_bodyid == M.nbody - 1)[0], :2]


def _state():
    state = np.empty(mujoco.mj_stateSize(M, STATE))
    mujoco.mj_getState(M, D, state, STATE)
    return state


def _attempt(job):
    """(origin, plan, until, keep) -> fall tick or -1, turns, state, balance

    `origin` is a drop seed, or a (tick, state) pair to resume from. If the pen
    falls and `keep` is set, the state is a pair from two to three seconds before.

    Balance is 1 if the pen turns about its middle and 0 if it turns about a point
    REACH or more from it, averaged over every full turn. Off-balance pens wander
    further off until they tip out, long before a fall shows it.
    """
    origin, (intro, loop, *held), until, keep = job
    base, extra, speed = FRICTION
    loss, vel, qpos = M.dof_frictionloss[:22], D.qvel[:22], D.qpos
    radius, half = PEN
    loss[:] = base + extra
    if isinstance(origin, tuple):
        first, state = origin
        joins = first
        mujoco.mj_setState(M, D, state, STATE)
    else:
        joins, cup = join(referee.drop(M, D, origin), held)
        first = joins - (cup[4] if cup else 0)
    x, y, turns = 0.0, 0.0, 0.0
    trail = deque(maxlen=3)
    lap = 2 * len(loop)
    lean, balance, laps = 0.0, 0.0, max(1, (until - first) // lap)
    for tick in range(first, until):
        if keep and tick % 50 == 0:
            trail.append((tick, _state()))
        if tick < joins:
            row = cup[2]
        elif tick < len(intro):
            row = intro[tick]
        else:
            row = loop[(tick - len(intro)) % len(loop)]
        D.ctrl[::2] = row
        for _ in range(4):
            loss[:] = base + extra * np.exp(-((vel / speed) ** 2))
            mujoco.mj_step(M, D)
        w, i, j, k = qpos[25:]
        u, v, z = 1 - 2 * (j * j + k * k), 2 * (i * j + w * k), 2 * (i * k - w * j)
        if (
            qpos[24] - radius * max(0, 1 - z * z) ** 0.5 - half * abs(z) <= 0
            or D.warning.number.any()
        ):
            return tick, turns / (2 * pi), trail[0] if trail else None, balance / laps
        turns += x * v - y * u
        x, y = u, v
        # In the pen's own frame a constant offset stays put while the hand's averages out.
        lean += (
            (qpos[22] - MIDDLE[0]) * u
            + (qpos[23] - MIDDLE[1]) * v
            + (qpos[24] - MIDDLE[2]) * z
        )
        if (until - tick - 1) % lap == 0:
            if tick - first + 1 >= lap:
                balance += max(0.0, 1 - (lean / lap / REACH) ** 2)
            lean = 0.0
    return -1, turns / (2 * pi), _state() if keep else None, balance / laps


class Arena:
    def __init__(self, workers=None):
        self.pool = Pool(workers or os.cpu_count(), _setup)

    def run(self, plans, origins, until, keep=False):
        """Try every plan from every origin until timeline tick `until`,
        which may differ by origin.

        Returns fall ticks (-1 if the pen stayed up), turns and balance, each of
        shape (plans, origins), plus the final states if `keep`.
        """
        ends = np.broadcast_to(until, len(origins)).tolist()
        jobs = [
            (o, plan, end, keep)
            for plan in plans
            for o, end in zip(origins, ends, strict=True)
        ]
        out = self.pool.map(_attempt, jobs, chunksize=1)
        falls, turns, balance = (
            np.array([o[i] for o in out]).reshape(len(plans), len(origins))
            for i in (0, 1, 3)
        )
        return (
            (falls, turns, balance, [o[2] for o in out])
            if keep
            else (falls, turns, balance)
        )
