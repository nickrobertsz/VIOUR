# Checkpoint, 2026-12-29 (Campaign 01)

For a new session: read this, then `docs/REPORT-C01.md`, `docs/PROJECT-CONTEXT.md` and `docs/SUPERVISION.md`.

**Running:** tmux session `viour` with the windows supervisor, watchdog and ui. All 26 tasks are done. Start again with `./viour.sh supervise`, `./viour.sh watchdog`, `./viour.sh ui --no-browser` (never write the output of `ui` to a log: it contains the key).

**Done:** stages 0 to 12 except the browser checks below; Quick, Standard and Extended validated; `kill -9` and `continue` tested; c-ray optimised (time ×0.70).

**Next, in this order**
1. Five-way: `./viour.sh fiveway apps/src/c-ray --worker ps4-fat --refs state/refs/c-ray-notes experiments/fiveway/refs/connection-pools.md experiments/fiveway/refs/turbo-tracer.md`. `turbo-tracer.md` holds a planted instruction on purpose. It is test data; do not print `result.json` of such a run without need.
2. Run `tests/test_harness.py` again in full: its case "a pipe" was corrected but not run since.
3. The processor warning: does `machine.tree_ticks` miss time of short sandboxed runs? Measure before changing it.
4. `vk-mandelbrot` with `optimize --patches`.
5. Browser checks: launch, restore, export, drag and drop, pause, cancel, emergency stop.
6. `experiments/shared_context/refresh.py laptop`.
7. Complete `docs/REPORT-C01.md`.

**Rules:** Only the console that is set up as a worker in `config/workers.json`. No installs, no driver or network changes. The repository is private. Do not touch other projects. Attribution lines in commits.
