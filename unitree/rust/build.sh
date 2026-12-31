#!/bin/sh
# Build hand.bin and fast.bin (the policies) and out/sim (the evaluator).
# Needs rustc 1.85+, a C compiler, GNU ld and `pip install mujoco==3.15.0`.
set -eu
cd "$(dirname "$0")"
mkdir -p out
export OUT_DIR="$PWD/out"

# blob NAME SOURCE OPT_LEVEL
blob() {
  rustc --edition 2024 --cfg blob --check-cfg 'cfg(blob)' --crate-type lib --emit obj \
    -C opt-level="$3" -C panic=abort -C relocation-model=pic -C force-unwind-tables=no \
    "$2" -o "out/$1.o"
  ld -T blob.ld --oformat binary "out/$1.o" -o "$1.bin"
  echo "$1.bin: $(wc -c < "$1.bin") bytes"
}
blob hand policy.rs s
blob fast fast.rs z

mujoco=$(${PYTHON:-python3} -c 'import mujoco, pathlib; print(pathlib.Path(mujoco.__file__).parent)')
cc -I"$mujoco/include" offsets.c -o out/offsets
out/offsets > out/offsets.rs
ln -sf "$mujoco"/libmujoco.so.* out/libmujoco.so
rustc --edition 2024 --check-cfg 'cfg(blob)' -C opt-level=3 -C codegen-units=1 \
  -L out -C link-arg=-Wl,-rpath,"$mujoco" sim.rs -o out/sim
