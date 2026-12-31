# The pen-spinning policy in Rust

[`hand.bin`](hand.bin) is the [365-byte policy](../365b.py) compiled from [Rust](policy.rs) to **287 bytes** of x86-64 machine code, pose table included. It sends the same joint targets, so the hand moves exactly as before.

| | Python | Rust |
| --- | ---: | ---: |
| Policy size | 365 bytes of source | **287 bytes** of machine code |
| Planning time per drop | 145 µs | **2.5 µs** |
| Drops passed (seeds 845230–845357) | 111/128 | 111/128 |
| Turns per minute, passing drops | 30.8 | 30.8 |
| 16 drops simulated on one core | 23.6–24.7 s | 20.2–22.3 s |

Timings are from a 4-core 2.3 GHz Xeon VM and vary by several percent between runs. The two sizes measure different things: the Python needs an interpreter, and the machine code runs on x86-64 only.

The simulator gains little because about 93% of its time is spent inside MuJoCo, which is already compiled C. `sim` also uses every core and stops a drop once the pen lands.

## Build and compare

On x86-64 Linux with Rust 1.85 or later, a C compiler and GNU ld, using the virtual environment from [the parent README](../README.md):

~~~sh
unitree/rust/build.sh
python unitree/rust/compare.py
~~~

`compare.py` checks the joint targets, then the position of every joint and the pen after each 20 ms tick for 60 seconds, bit for bit. It makes NumPy use the C library's `exp`. NumPy's AVX-512 version differs in the last bit about once in 20 calls, which is enough to change a simulated contact.

## Spinning faster

The policy holds each pose for 120 ms, so a faster language cannot speed up the hand. Playing the poses faster can, at a cost. `--tempo` applies after the first second.

~~~sh
cd unitree/rust && out/sim out/scene.mjb out/drops.bin --tempo 1.1
~~~

| Tempo | Turns per minute | Drops passed |
| ---: | ---: | ---: |
| 1× | 30.8 | 111/128 |
| 1.1× | 33.8 | 97/128 |
| 1.2× | 36.8 | 74/128 |
| 1.35× | – | 0/32 (seeds 0–31) |

## An evolved grip: 1.5 times faster in 174 bytes

[`fast.bin`](fast.bin) comes from [a second policy](fast.rs) with new poses. It is faster and smaller, and it drops the pen more often.

| | Original | Evolved |
| --- | ---: | ---: |
| Policy size | 365 bytes of Python, 287 of machine code | **174 bytes** of machine code |
| Turns per minute, passing drops | 30.8 | **46.2** |
| Drops passed (seeds 845230–845357) | **111/128** | 80/128 |
| Drops passed (seeds 500000–500511) | **439/512 (85.7%)** | 299/512 (58.4%) |

Each joint's eight poses are 4 bits each, packed into one 32-bit integer. A pose lasts four ticks, so the clock is also the number of bits to rotate: `joint.rotate_left(tick & !3)`, read as a signed number, is the next target. The starting offset is folded into the integers.

Playing the original poses 1.5 times faster fails, so the new ones were evolved in the simulator from the originals, without gradients or demonstrations. An evolution strategy adapted the poses to the new speed, then precision was reduced from 8 bits to 4 only as fast as the grip could keep up. A genetic algorithm finished the search on the 4-bit values. Candidates ran for 4 simulated seconds on seeds 100000–101499. About two thirds of the evolved policy's failures are missed catches. The rest slip later in the minute.

Run it in the Rust simulator, or in the original evaluator:

~~~sh
(cd unitree/rust && out/sim out/scene.mjb out/drops.bin --fast)
python unitree/eval.py unitree/rust/fast.py
~~~
