# Evolve your own grip

These scripts search for pen-spinning poses that turn faster than the [365-byte policy](../365b.py). They use the same simulator and drops as [the evaluator](../eval.py), on every CPU core. Set up the environment as in [the parent README](../README.md), then run from the repository root:

~~~sh
python unitree/search/evolve.py --minutes 30 --out spin.npz
python unitree/search/catch.py --minutes 40 --out cups.npz
python unitree/search/pack.py spin.npz cups.npz unitree/mine.py
python unitree/search/check.py unitree/mine.py
~~~

`evolve.py` shortens the loop by one tick whenever 90% of long spins stay up. It saves the best poses at each speed, such as `spin-36.npz`. Continue from a saved file with `--start spin-36.npz --ticks 36`. `catch.py` evolves eight still poses that catch the pen, one for each 22.5° of heading. `pack.py` writes a policy file, and `check.py` scores it with the evaluator's own rules.

## Results

| | [Original](../365b.py) | [Eight still catches](../943b-fast.py) | [Two still catches](../801b-fast.py) | [Original catch](../653b-fast.py) | [174-byte version](../rust/) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Turns per minute, passing drops | 30.8 | 45.2 | 48.5 | **48.7** | 46.2 |
| Drops passed (seeds 845230–845357) | 111/128 | **124/128** | 108/128 | 100/128 | 80/128 |
| Drops passed (seeds 500000–500511) | 439/512 (85.7%) | **484/512 (94.5%)** | 443/512 (86.5%) | 415/512 (81.1%) | 299/512 (58.4%) |

The 943-byte policy uses a 32-tick spin, the 801-byte and 653-byte ones a 30-tick spin. These scripts write the 943-byte form.

## What made the difference

- **Catch slowly, then spin fast.** Two seconds after a catch with the original loop, pens dropped at any angle are within about 2° of each other. The fast loop only has to work from there.
- **Hold still until the pen lands.** A moving hand can fling the pen away, and pens at some headings met the loop at its weakest moment. Now the hand waits 0.84 seconds in a pose chosen by the pen's heading, then starts the loop at a point that suits the pen. This keeps 97.4% of 3,000 new drops, against about 93% with two still poses and the moving catch elsewhere.
- **Stop at 32 ticks.** Over a full minute, the 32-tick spin lost 1.2% of 256 drops after the catch and the 30-tick spin 5.5%.
- **Score balance instead of falls.** A pen caught off-center swings its long end from side to side until it tips out. Falls are rare and noisy, but the distance from the pen's middle to the point it turns about can be measured on every turn.
- **Practise near-misses.** Three quarters of the trials start two to three seconds before an earlier version dropped the pen.

## What did not

- Loops of 24 ticks reach 61.7 turns per minute, but about a quarter of settled pens fell within 30 seconds.
- Returning to the slow loop every few seconds did not steady a fast spin.
- Evolving one catch for every heading, or adding position and tilt to the starting formula, left about 10% of drops uncaught.
- Scoring a catch only on whether the pen stays up. The search found a pose that jammed the pen, so it never fell and never turned.
- Evolving the 32-tick spin for another 18 minutes. Its balance score stayed level, but it lost 15 of 377 pens over a minute, against 7 before. The balance score no longer tells good spins apart at this level.
