# Evolve your own grip

These scripts search for pen-spinning poses that turn faster than the [365-byte policy](../365b.py). They use the same simulator and drops as [the evaluator](../eval.py), on every CPU core. Set up the environment as in [the parent README](../README.md), then run from the repository root:

~~~sh
python unitree/search/evolve.py --minutes 30 --out spin.npz
python unitree/search/catch.py --minutes 40 --out cups.npz
python unitree/search/borders.py cups.npz --out cups-borders.npz
python unitree/search/pack.py spin.npz cups-borders.npz unitree/mine.py
python unitree/search/check.py unitree/mine.py
~~~

`evolve.py` shortens the loop by one tick whenever 90% of long spins stay up. It saves the best poses at each speed, such as `spin-36.npz`. Continue from a saved file with `--start spin-36.npz --ticks 36`. `catch.py` evolves eight still poses that catch the pen, one for each 22.5° of heading. `borders.py` (optional, about 12 minutes on four cores) moves the borders between those headings with the pen's place over the palm. `pack.py` writes a policy file, and `check.py` scores it with the evaluator's own rules.

## Results

| | [Original](../365b.py) | [Eight catches, chosen by heading and place](../1054b-fast.py) | [Eight catches, by heading](../943b-fast.py) | [Two still catches](../801b-fast.py) | [Original catch](../653b-fast.py) | [174-byte version](../rust/) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Turns per minute, passing drops | 30.8 | 45.2 | 45.2 | 48.5 | **48.7** | 46.2 |
| Drops passed (seeds 845230–845357) | 111/128 | **125/128** | 124/128 | 108/128 | 100/128 | 80/128 |
| Drops passed (seeds 500000–500511) | 439/512 (85.7%) | **486/512 (94.9%)** | 484/512 (94.5%) | 443/512 (86.5%) | 415/512 (81.1%) | 299/512 (58.4%) |

The 1,054-byte and 943-byte policies use a 32-tick spin, the 801-byte and 653-byte ones a 30-tick spin. These scripts write the 1,054-byte form, or the 943-byte form if you skip `borders.py`.

## What made the difference

- **Catch slowly, then spin fast.** Two seconds after a catch with the original loop, pens dropped at any angle are within about 2° of each other. The fast loop only has to work from there.
- **Hold still until the pen lands.** A moving hand can fling the pen away, and pens at some headings met the loop at its weakest moment. Now the hand waits 0.84 seconds in a pose chosen by the pen's heading, then starts the loop at a point that suits the pen. This keeps 97.4% of 3,000 new drops, against about 93% with two still poses and the moving catch elsewhere.
- **Look at the place too.** Most catch failures come from a few hard drops, near a border between two poses. Letting the camera's horizontal position move each border kept 7,777 of 8,000 new pens through the catch, against 7,753 by heading alone. It rescued 93 pens and lost 69 others, so the gain is small and could still be partly luck. Height and tilt added nothing.
- **Stop at 32 ticks.** Over a full minute, the 32-tick spin lost 1.2% of 256 drops after the catch and the 30-tick spin 5.5%.
- **Score balance instead of falls.** A pen caught off-center swings its long end from side to side until it tips out. Falls are rare and noisy, but the distance from the pen's middle to the point it turns about can be measured on every turn.
- **Practise near-misses.** Three quarters of the trials start two to three seconds before an earlier version dropped the pen.

## What did not

- Loops of 24 ticks reach 61.7 turns per minute, but about a quarter of settled pens fell within 30 seconds.
- Returning to the slow loop every few seconds did not steady a fast spin.
- Evolving one catch for every heading, or adding position and tilt to the starting formula, left about 10% of drops uncaught.
- Scoring a catch only on whether the pen stays up. The search found a pose that jammed the pen, so it never fell and never turned.
- Evolving the 32-tick spin for another 18 minutes. Its balance score stayed level, but it lost 15 of 377 pens over a minute, against 7 before. The balance score no longer tells good spins apart at this level.
- Letting the hand keep watching. Outside the one-look rules, the hand got a new noisy camera reading every tick, with the evaluator's fixed error for the whole drop and fresh jitter each time. It steered the fingers against departures from the pen's own usual path, and dropped to the slow loop for two turns when a fall looked likely. On the same 1,024 new drops, the 943-byte poses passed 960 without watching, 959 with steering and 962 with steering and slowing down.
  - Late falls are sudden. In nine replayed falls, a tiny nudge 1 second before saved 94% of the pens, and one 0.6 seconds before saved 8%.
  - Reacting has a price. Freezing a pen that was spinning well lost it 37–49% of the time.
  - Better sight would not fix the catch. Choosing the best of three still poses for each drop kept about 97.4% of 8,000 pens with the noisy camera and 97.8% with perfect vision, against 96.8% with the pose for the pen's heading.
