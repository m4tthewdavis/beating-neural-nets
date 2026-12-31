"""Write the original catch and an evolved spin as one Python policy for eval.py.

python unitree/search/pack.py spin.npz unitree/mine.py
"""

import argparse
from pathlib import Path

import numpy as np
from arena import original

CODE = (
    "def play(e):\n"
    " P=[[((ord(c)+{shift})%256-128)*.014 for c in'{text}'[i::16]]for i in range(16)]\n"
    " return[P[t//6%8]for t in range(int((((e[3]+1j*e[4])**1e-6).imag*-15278875-139.94*e[2]+18.299)%48),{handover})],"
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
    parser.add_argument("out", type=Path)
    parser.add_argument("--handover", type=int, default=144)
    args = parser.parse_args()
    fast = np.load(args.spin)
    slow = original()
    values = np.round(np.r_[slow, fast["poses"]].T.ravel() / 0.014)
    ticks = int(fast["ticks"])
    programs = (
        CODE.format(
            shift=s,
            text="".join(letter(v, s) for v in values),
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
