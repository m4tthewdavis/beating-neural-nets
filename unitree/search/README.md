# Evolve your own grip

These scripts search for pen-spinning poses that turn faster than the [365-byte policy](../365b.py). They use the same simulator and drops as [the evaluator](../eval.py), on every CPU core. Set up the environment as in [the parent README](../README.md), then run from the repository root:

~~~sh
python unitree/search/evolve.py --minutes 30 --out spin.npz
python unitree/search/pack.py spin.npz unitree/mine.py
python unitree/search/check.py unitree/mine.py
~~~

`evolve.py` shortens the loop by one tick whenever 90% of long spins stay up. It saves the best poses at each speed, such as `spin-36.npz`. Continue from a saved file with `--start spin-36.npz --ticks 36`. `pack.py` writes a policy file, and `check.py` scores it with the evaluator's own rules.

## Results

| | [Original](../365b.py) | [Evolved spin](../653b-fast.py) | [174-byte version](../rust/) |
| --- | ---: | ---: | ---: |
| Turns per minute, passing drops | 30.8 | **48.7** | 46.2 |
| Drops passed (seeds 845230–845357) | **111/128** | 100/128 | 80/128 |
| Drops passed (seeds 500000–500511) | **439/512 (85.7%)** | 415/512 (81.1%) | 299/512 (58.4%) |

## What made the difference

- **Catch slowly, then spin fast.** Two seconds after a catch with the original loop, pens dropped at any angle are within about 2° of each other. The fast loop only has to work from there.
- **Score balance instead of falls.** A pen caught off-center swings its long end from side to side until it tips out. Falls are rare and noisy, but the distance from the pen's middle to the point it turns about can be measured on every turn.
- **Practise near-misses.** Three quarters of the trials start two to three seconds before an earlier version dropped the pen.

## What did not

- Loops of 24 ticks reach 61.7 turns per minute, but about a quarter of settled pens fell within 30 seconds.
- Returning to the slow loop every few seconds did not steady a fast spin.
- Evolving the catch, holding still until the pen lands and adding position and tilt to the starting formula each left about 10% of drops uncaught. More than half of these pens land at a heading between 131° and 180°. That is now the largest loss.
