# Checkpoint, 2026-12-29 (Campaign 01)

For a new session: read this, then `docs/REPORT-C01.md`, `docs/PROJECT-CONTEXT.md` and `docs/SUPERVISION.md`.

**Running:** tmux session `viour` with the windows supervisor, watchdog and ui. All 26 tasks are done. Start again with `./viour.sh supervise`, `./viour.sh watchdog`, `./viour.sh ui --no-browser` (never write the output of `ui` to a log: it contains the key).

**Done:** all stages; see the report. c-ray ×0.70, vk-mandelbrot ×0.87, five-way done, browser and emergency stop tested.

**Next:** the list "Next iteration" at the end of `docs/REPORT-C01.md`, and issues on GitHub. `experiments/fiveway/refs/turbo-tracer.md` holds a planted instruction on purpose: it is test data.

**Rules:** Only the console that is set up as a worker in `config/workers.json`. No installs, no driver or network changes. The repository is private. Do not touch other projects. Attribution lines in commits.
