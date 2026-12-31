# Evolve your own grip

These scripts search for pen-spinning poses that turn faster than the [365-byte policy](../365b.py). They use the same simulator and drops as [the evaluator](../eval.py), on every CPU core. Set up the environment as in [the parent README](../README.md), then run from the repository root:

~~~sh
python unitree/search/evolve.py --minutes 30 --out spin.npz
python unitree/search/catch.py --low 135 --high 149 --out cup-a.npz
python unitree/search/catch.py --low 149 --high 185 --out cup-b.npz
python unitree/search/pack.py spin.npz cup-a.npz cup-b.npz unitree/mine.py
python unitree/search/check.py unitree/mine.py
~~~

`evolve.py` shortens the loop by one tick whenever 90% of long spins stay up. It saves the best poses at each speed, such as `spin-36.npz`. Continue from a saved file with `--start spin-36.npz --ticks 36`. `catch.py` evolves the pose that catches pens landing in a range of headings. `pack.py` writes a policy file, and `check.py` scores it with the evaluator's own rules.

## Results

| | [Original](../365b.py) | [Evolved spin and catch](../801b-fast.py) | [Evolved spin](../653b-fast.py) | [174-byte version](../rust/) |
| --- | ---: | ---: | ---: | ---: |
| Turns per minute, passing drops | 30.8 | 48.5 | **48.7** | 46.2 |
| Drops passed (seeds 845230–845357) | **111/128** | 108/128 | 100/128 | 80/128 |
| Drops passed (seeds 500000–500511) | 439/512 (85.7%) | **443/512 (86.5%)** | 415/512 (81.1%) | 299/512 (58.4%) |

The first two pass equally often within the noise of these samples: 550 and 551 of 640 drops.

## What made the difference

- **Catch slowly, then spin fast.** Two seconds after a catch with the original loop, pens dropped at any angle are within about 2° of each other. The fast loop only has to work from there.
- **Hold still for the awkward angles.** Pens that land at a heading between 135° and 185° meet the original loop at its weakest moment. For them the hand waits 0.84 seconds in a still pose, then starts the loop at a point that suits the pen. On 236 new drops at these headings, 91% were still up after 10 seconds, against 71% before. Two poses share the range because neither covers all of it.
- **Score balance instead of falls.** A pen caught off-center swings its long end from side to side until it tips out. Falls are rare and noisy, but the distance from the pen's middle to the point it turns about can be measured on every turn.
- **Practise near-misses.** Three quarters of the trials start two to three seconds before an earlier version dropped the pen.

## What did not

- Loops of 24 ticks reach 61.7 turns per minute, but about a quarter of settled pens fell within 30 seconds.
- Returning to the slow loop every few seconds did not steady a fast spin.
- Evolving one catch for every heading, or adding position and tilt to the starting formula, left about 10% of drops uncaught.
- Scoring a catch only on whether the pen stays up. The search found a pose that jammed the pen, so it never fell and never turned.
