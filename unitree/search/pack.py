"""Write the original loop, eight still catches and an evolved spin as one Python policy.

python unitree/search/pack.py spin.npz cups.npz unitree/mine.py
"""

import argparse
from pathlib import Path

import numpy as np
from arena import original
from evolve import UNIT

CODE = (
    "def play(e):\n"
    " P=[[((ord(c)+{shift})%256-128)*.014 for c in'{text}'[i::24]]for i in range(24)];"
    "a=((e[3]+1j*e[4])**1e-6).imag*1e6;k=int(a%3.1416*2.546)\n"
    " return[P[16+k]]*{wait}+[P[t//6%8]for t in range("
    "int((-15.278875*a+[{offsets}][k])%48),{handover})],"
    "[P[8+t*8//{ticks}]for t in range({ticks})]\n"
)


def letter(value, shift):
    """The printable character that decodes to `value`."""
    code = (int(value) + 128 - shift) % 256
    return chr(code if 32 <= code < 127 and code not in (39, 92) else code + 256)


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("spin")
    parser.add_argument("cups")
    parser.add_argument("out", type=Path)
    parser.add_argument("--handover", type=int, default=144)
    args = parser.parse_args()
    fast, cups = np.load(args.spin), np.load(args.cups)
    table = np.r_[original(), fast["poses"], cups["poses"]]
    values = np.round(table.T.ravel() / UNIT)
    ticks = int(fast["ticks"])
    programs = (
        CODE.format(
            shift=s,
            text="".join(letter(v, s) for v in values),
            offsets=",".join(f"{o % 48:.4g}" for o in cups["offsets"]),
            wait=cups["wait"],
            handover=args.handover,
            ticks=ticks,
        )
        for s in range(256)
    )
    best = min(programs, key=lambda p: len(p.encode()))
    args.out.write_text(best, encoding="utf-8", newline="\n")
    print(f"{args.out}: {len(best.encode())} bytes, {ticks}-tick loop")


if __name__ == "__main__":
    main()
