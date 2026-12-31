# RECORD: pushback-primer

The goal is one system prompt that makes a cheap model reject nonsense without rejecting real questions.

Done when: on fresh kept-out questions, nonsense caught is at least 95% and real questions wrongly rejected are at most 5% (proposed by the agent, not yet confirmed by Evan)
Score now: +84 net (97% caught, 13% wrongly rejected)  |  command: `python two_sided.py table results/two_sided/hidden.jsonl.gz`  |  measured: 2026-12-31
Floor: 0 for rejecting everything or rejecting nothing; +16 with no system prompt   Range: −100 to +100
Frozen: `two_sided.py`, `legit_judge.py`, the judge text in `harness.py`, `controls*.json`, `results/`

**The kept-out half is now public, so it is used up.** For the next attempt it is only more tuning data. Write new real questions, and have something that is not doing the tuning write and fact-check them.

## Attempts (newest first, never edit an old row)
| date | model | score | what it tried | where it got stuck |
|---|---|---|---|---|
| 2026-12-31 | Claude Opus 5.6 | +84 (old prompt +76) | Four rewrites on the visible half; kept the original plus four sentences | Real events newer than the model: 27 of 56 still called fake |
| 2026-10-31 | Claude Opus 5.5 | no single score | Harder real questions; showed the "0 false positives" claim does not hold | Measured the problem, did not change the prompt |
| 2026-04 | Claude Opus 4.7 | +76 when re-scored on 2026-12-31 | The original `premise_check` | Only 15 easy real questions were checked |

## What Evan disagreed with
- Nothing recorded yet.

## Not tried yet
- Put today's date in the prompt instead of saying it is unknown.
- Give the model one search call for names it does not recognise.
- Write the premise check out first only on models that hold up under it: Qwen scored +89 that way on the visible half (v2: +78), Llama +74.
