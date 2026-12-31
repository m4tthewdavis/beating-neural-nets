#!/bin/sh
# Build hand.bin (the policy) and out/sim (the evaluator).
# Needs rustc 1.85+, a C compiler, GNU ld and `pip install mujoco==3.15.0`.
set -eu
cd "$(dirname "$0")"
mkdir -p out
export OUT_DIR="$PWD/out"

rustc --edition 2024 --cfg blob --check-cfg 'cfg(blob)' --crate-type lib --emit obj \
  -C opt-level=s -C panic=abort -C relocation-model=pic -C force-unwind-tables=no \
  policy.rs -o out/policy.o
ld -T blob.ld --oformat binary out/policy.o -o hand.bin
echo "hand.bin: $(wc -c < hand.bin) bytes"

mujoco=$(${PYTHON:-python3} -c 'import mujoco, pathlib; print(pathlib.Path(mujoco.__file__).parent)')
cc -I"$mujoco/include" offsets.c -o out/offsets
out/offsets > out/offsets.rs
ln -sf "$mujoco"/libmujoco.so.* out/libmujoco.so
rustc --edition 2024 --check-cfg 'cfg(blob)' -C opt-level=3 -C codegen-units=1 \
  -L out -C link-arg=-Wl,-rpath,"$mujoco" sim.rs -o out/sim
