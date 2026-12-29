# Supervision and emergency stop

## Stop everything

1. `./viour.sh stop`, or the red button in the interface.
2. If that does not work: `systemctl --user kill -s KILL viour.slice`
3. To keep everything from starting without running any VIOUR code: create the file `state/STOP`.

`./viour.sh resume` allows work again. Tasks that were interrupted go back to the queue; an interrupted job continues with `./viour.sh continue ID`.

The stop does not touch other programs: everything VIOUR starts lives in its own systemd slice. Without systemd the limits for memory and processes are missing, and the stop ends the supervisor and the current job through the STOP file.

## Other controls

| Command | Effect |
|---|---|
| `pause` / `resume` | holds everything before its next program or measurement |
| `cancel` | ends the current job cleanly |
| `recover` | moves uncommitted changes of the code to `state/quarantine` and goes back to the last commit |

## What prevents damage before it happens

- A worker (a language model) gets no shell and no tools. It answers with one file or with small edits.
- Its text is checked for forbidden calls before it is compiled.
- It is compiled and run by bubblewrap with one writable folder, no network, no home folder and its own process space, with limits for memory, processes and time. Without bubblewrap it is not run at all.
- A test that the worker did not write decides. Only then is the file committed.
- A separate watchdog process ends everything when memory runs low, when sandboxed programs together use too much, or when the supervisor is dead. It asks no model.

`python3 tests/test_supervision.py` tries all of this with harmless simulated violations, in a state folder and slice of its own.

## Blocked tasks

After five tries, or three times the same failure, a task is blocked and a ticket is written to `state/tickets`. If `VIOUR_ESCALATE` is set to a command, that command gets the ticket on its input and answers with advice as text. Advice in `cards/guidance/ID.md` puts the task back into the queue.
