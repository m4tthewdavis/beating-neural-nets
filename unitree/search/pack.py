"""Write the original catch, two cups and an evolved spin as one Python policy.

python unitree/search/pack.py spin.npz cup-a.npz cup-b.npz unitree/mine.py
"""

import argparse
from pathlib import Path

import numpy as np
from arena import original
from evolve import UNIT

CODE = (
    "def play(e):\n"
    " P=[[((ord(c)+{shift})%256-128)*.014 for c in'{text}'[i::18]]for i in range(18)];"
    "a=((e[3]+1j*e[4])**1e-6).imag*1e6;h=a%3.1416;k=2*(h<{c:.3g})+(h>{a:.4g})+(h>{b:.4g})\n"
    " return[P[15+k]]*{wait}*(k>0)+[P[t//6%8]for t in range("
    "int((-15.278875*a+[18.299-139.94*e[2],{one:.4g},{two:.4g}][k])%48),{handover})],"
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
    parser.add_argument("cups", nargs=2, help="the second starts where the first ends")
    parser.add_argument("out", type=Path)
    parser.add_argument("--handover", type=int, default=144)
    args = parser.parse_args()
    fast, one, two = map(np.load, (args.spin, *args.cups))
    assert (
        one["high"] == two["low"] and two["high"] >= 180 and one["wait"] == two["wait"]
    )
    table = np.r_[original(), fast["poses"], [one["pose"], two["pose"]]]
    values = np.round(table.T.ravel() / UNIT)
    ticks = int(fast["ticks"])
    programs = (
        CODE.format(
            shift=s,
            text="".join(letter(v, s) for v in values),
            a=np.radians(one["low"]),
            b=np.radians(two["low"]),
            c=np.radians(two["high"] - 180),
            one=one["offset"],
            two=two["offset"],
            wait=one["wait"],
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
