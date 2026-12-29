# How VIOUR measures, and what went wrong first

`./viour.sh characterize quick|standard|extended` takes at most about 5, 10 or 15 minutes. Longer modes ask the same questions with finer steps, more repetitions and more pairs. `--only dual` (or `cpu gpu if concurrency memory storage scene`) repeats single parts. Finished parts survive an interruption.

## Rules

- **Pairs in random order**, with decisions only at 6, 10, 15 and 21 pairs, nearly all of which must agree. Stopping at the first clear answer found differences between equal programs in 29 to 32 % of the simulated cases; this rule does in 2.5 to 6 %.
- **A new process every two pairs**, because a whole process can be a few percent off. The uncertainty comes from the processes, not from the single runs. In a simulation with 400 comparisons of equal programs, 1 % got a wrong "different"; when every third process was 5 % off for one side it was 9 %, so a single small difference still needs a repetition.
- **A share for the second graphics chip must win again** in a fresh comparison before it is called worth it.
- **Less than 1 % is not called a difference.**
- **Results are checked** in every test that computes something. A wrong result is an error, not a time.
- Other load, temperature and power are recorded; a disturbed measurement says so.

## Traps found on the first machine

| Observation | Cause | What VIOUR does now |
|---|---|---|
| A second graphics chip seemed to save 44 %, more than a helper that costs nothing could | The main chip lowered its clock while it rested between samples: the same job took 14 to 100 ms | A small fixed job before and after each sample shows the clock. Unsteady samples are repeated, pairs at different clocks thrown away |
| Some IF strategies were 2.8 times slower for a while, at a steady clock | Not known. It touched single shaders and went away with time or a new process | Values come from separately started processes. Where they differ, a third decides, and the value is listed as unstable |
| Reading memory was slower than copying it | Two kernels ignored their number of threads | The tests count the threads that are really created |
| "Another program used 37 % of the processor" while an application was measured, although the machine was idle afterwards | It was VIOUR's own load: the time of sandboxed programs never reached its process (36 of 14,811 ticks were seen) | The time of the sandbox is read from its control group. Its own runs now show as 1 to 2 % of others, and eight busy loops of another program as 52 % |
| 8 GB of data seemed to fit a 4 GB card | Only a friendly access pattern was measured | Three patterns; the limit comes from random access |

## Limits

- Graphics times are those of a chip at its working clock. A program that lets the chip rest can be slower.
- The helper's clock is not held steady: how it reacts to load is part of the answer.
- One machine has been measured so far (Intel processor and graphics, NVIDIA graphics). AMD, Steam Deck and Windows are untested; code paths for shared memory and one queue exist and run on the Intel chip and the software device.
