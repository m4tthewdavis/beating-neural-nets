"""Run fast.bin under the original evaluator: python unitree/eval.py unitree/rust/fast.py"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from compare import native  # noqa: E402

play = native("fast.bin", ticks=32)
