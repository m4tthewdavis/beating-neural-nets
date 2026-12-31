"""Compare the Rust pen-spinning policy and simulator with the Python originals."""

import argparse
import ctypes
import mmap
import os
import subprocess
import sys
from functools import partial
from multiprocessing import Pool
from pathlib import Path
from runpy import run_path
from time import perf_counter

# NumPy's AVX-512 exp and libm's differ in the last bit about once in 20 calls.
# Contacts amplify that, so make NumPy call libm, as Rust does.
os.environ.setdefault(
    "NPY_DISABLE_CPU_FEATURES",
    "AVX2 FMA3 AVX512F AVX512CD AVX512_SKX AVX512_CLX AVX512_CNL AVX512_ICL AVX512_SPR",
)

import mujoco  # noqa: E402
import numpy as np  # noqa: E402

HERE = Path(__file__).resolve().parent
OUT = HERE / "out"
sys.path.insert(0, str(HERE.parent))
import eval as reference  # noqa: E402

POLICY = HERE.parent / "365b.py"


def load():
    with np.load(HERE.parent / "scene.npz") as s:
        blob = s["mjb"].tobytes()
        friction = s["static"], s["dynamic"], s["speed"].item()
    m = mujoco.MjModel.from_binary_path("hand.mjb", {"hand.mjb": blob})
    return blob, m, mujoco.MjData(m), friction


def native(name="hand.bin", ticks=48):
    """Map a policy blob as executable memory and wrap it like play(eye)."""
    code = (HERE / name).read_bytes()
    page = mmap.mmap(-1, len(code), prot=mmap.PROT_READ | mmap.PROT_WRITE | mmap.PROT_EXEC)
    page.write(code)
    address = ctypes.addressof(ctypes.c_char.from_buffer(page))
    f64s = ctypes.POINTER(ctypes.c_double)
    call = ctypes.CFUNCTYPE(None, f64s, ctypes.c_uint32, f64s)(address)

    def play(eye):
        eye = (ctypes.c_double * 6)(*eye)
        out = np.empty((ticks, 22))
        for i in range(ticks):
            call(eye, i, out[i].ctypes.data_as(f64s))
        return [], out

    play.page = page
    return play


def export(seeds, path):
    """Write friction constants and starting states for the Rust simulator."""
    _, m, d, (static, dynamic, speed) = load()
    rows = []
    for seed in seeds:
        eye = reference.drop(m, d, seed)
        rows += [seed, *d.qpos, *eye]
    np.array([*static, *dynamic, *(static - dynamic), speed, *rows], "<f8").tofile(path)


def python_motion(seed):
    """qpos after every tick, stepped exactly as eval.py steps it."""
    _, m, d, (static, dynamic, speed) = load()
    m.dof_frictionloss[:22] = static
    _, loop = run_path(str(POLICY))["play"](reference.drop(m, d, seed))
    trace = [d.qpos.copy()]
    for tick in range(reference.TICKS):
        d.ctrl[::2] = loop[tick % 48]
        for _ in range(4):
            m.dof_frictionloss[:22] = dynamic + (static - dynamic) * np.exp(
                -((d.qvel[:22] / speed) ** 2)
            )
            mujoco.mj_step(m, d)
        trace.append(d.qpos.copy())
    return np.array(trace)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=845230)
    parser.add_argument("--trials", type=int, default=64)
    parser.add_argument("--readings", type=int, default=5000)
    args = parser.parse_args()
    seeds = range(args.seed, args.seed + args.trials)

    blob, m, d, _ = load()
    (OUT / "scene.mjb").write_bytes(blob)
    export(seeds, OUT / "drops.bin")

    source, code = POLICY.stat().st_size, (HERE / "hand.bin").stat().st_size
    print(f"Size       Python {source} bytes, Rust {code} bytes ({code / source - 1:+.0%})")

    python, rust = run_path(str(POLICY))["play"], native()
    eyes = [reference.drop(m, d, s) for s in range(args.readings)]
    same = sum(np.array_equal(python(e)[1], rust(e)[1]) for e in eyes)
    print(f"Targets    identical for {same}/{len(eyes)} camera readings")

    times = []
    for eye in eyes[:2000]:
        t = perf_counter()
        python(eye)
        times.append(perf_counter() - t)
    slow = np.median(times) * 1e6
    fast = float(subprocess.check_output([OUT / "sim", "--bench"])) / 1000
    print(f"Planning   Python {slow:.0f} us, Rust {fast:.2f} us ({slow / fast:.0f}x)")

    trace = OUT / "motion.bin"
    subprocess.run(
        [OUT / "sim", OUT / "scene.mjb", OUT / "drops.bin", "--full", "--dump", trace],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    motion = np.fromfile(trace, "<f8").reshape(len(seeds), -1, 29)
    trace.unlink()
    with Pool() as pool:
        equal = [
            np.array_equal(a, b)
            for a, b in zip(motion, pool.imap(partial(python_motion), seeds), strict=True)
        ]
    print(f"Motion     bit-identical for 60 s in {sum(equal)}/{len(equal)} drops")


if __name__ == "__main__":
    main()
