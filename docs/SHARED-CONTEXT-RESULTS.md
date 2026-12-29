# Several Dory agents and one shared context

Measured on 2026-12-29 with `experiments/shared_context/run.py`. Four roles (or two) write four small C++ headers for the same project. The numbers they need stand only in the shared specification. A test program decides whether a header is right; each role may repair twice. Raw rows: `state/shared_context.jsonl` (not in the repository).

Each row is **one run**. With four tasks in a run, one more or one fewer solved task moves "tasks per minute" by 25 %, so only large differences mean something.

| Way | What it is |
|---|---|
| A | one agent, one conversation, task after task |
| B | independent sessions, each with its own copy of the context |
| C | several roles inside one conversation |
| D | branches from one shared beginning (the system turn), taking turns |
| E | the same branches, each finished with its repairs before the next starts |

## PS4 (Garlic engine, one sequence at a time)

| Run | A | B | C | D | E |
|---|---|---|---|---|---|
| 2 agents, short context: solved tasks per minute (solved) | 0.83 (1/2) | 0.78 (2/2) | 0.80 (1/2) | 2.33 (2/2) | 2.33 (2/2) |
| 4 agents, short context | 0.95 (3/4) | 0.68 (4/4) | 1.62 (3/4) | 2.09 (4/4) | **2.31 (4/4)** |
| 4 agents, long context (40 sections) | 0.77 (3/4) | not run | not run | 0.72 (3/4) | **1.00 (4/4)** |

- B reads the whole context again for each agent: 0 of 15,699 prompt tokens came from the cache. E read 1,830 of 10,135 new.
- **This is not parallel work.** With 2, 3 and 4 requests sent at once the console wrote for one agent at a time (0 s of overlapping output) and was slower than taking turns: 1.60, 1.09 and 1.30 tasks per minute.
- The engine keeps the state at the end of the system turn. What all agents share must therefore stand in the *system* turn, word for word the same.

## Laptop (llama.cpp, RTX 3050 Ti)

| Run | A | B | C | D | E |
|---|---|---|---|---|---|
| one slot, 4 agents | 2.35 (4/4) | 3.31 (4/4) | 1.46 (3/4) | 3.45 (4/4) | 2.86 (4/4) |
| 4 slots, 4 requests at once | | 3.72 (4/4) | | 2.78 (3/4) | |
| 4 slots with one common cache | | | | **7.63 (4/4)** | |

- 2 and 3 slots gave 2.86 (3/4) and 2.70 (3/4).
- Requests at once really overlap here (writing times overlap by many seconds), but with separate slots the total time hardly fell: 64.8 s against 69.7 s.
- The common cache was twice as fast in its single run. That is a promising result, not a proven one: it has not been repeated.
- Reading is fast on this machine (about 870 tokens per second), so sharing the beginning matters less than on the console.

## Quality

Contamination between roles (another role's name in an answer) was 0 in every run. In long conversations (A and C) a role more often ended without a working header. Facts from the specification were nearly always found; the failures were mistakes in the code, not lost facts.

## Refresh of the context, and an agent that dies

Four repairs from the same broken headers (`experiments/shared_context/refresh.py`), PS4:

| Way | Solved | Tries | Seconds | Prompt tokens (mean) |
|---|---|---|---|---|
| the long conversation goes on | 4/4 | 5 | 219 | 3,658 |
| new session from the checked package | 4/4 | 5 | 116 | 3,310 |
| the connection is cut while the agent writes, then a new session | 4/4 | 5 | 123 | 3,310 |

- No fact was lost and nothing was mixed up in any way.
- In the third row the time until the cut is not included: 80 s in total were lost with the four interrupted answers.
- **Laptop:** 42 s, 39 s and 44 s for the same three ways, 3 of 4 solved each time (always the same task failed), 9 s lost with the cut answers. Reading is fast there, so a refresh saves nothing worth mentioning.
- One run of each way with four tasks: enough to show that the refresh works, not enough for an exact factor.

## What VIOUR does with it

1. One versioned project context stands in the system turn of every task (`docs/PROJECT-CONTEXT.md`).
2. One task is finished, with its repairs, before the next one starts (way E).
3. PS4 and laptop work on different tasks at the same time. That is the real parallelism of this setup.
4. A repair sees the task, the last code and its error, not the whole history.
