# Checkpoint, 2026-12-30 (Campaign 02 running)

For a new session: read this, then `docs/CAMPAIGN-02.md`, `docs/REPORT-C01.md`, `docs/PROJECT-CONTEXT.md` and `docs/SUPERVISION.md`.

**Running:** tmux session `viour` with the windows supervisor, watchdog and ui. All 28 tasks are done. Start again with `./viour.sh supervise`, `./viour.sh watchdog`, `./viour.sh ui --no-browser` (never write the output of `ui` to a log: it contains the key).

**Done:** all stages; see the report. c-ray ×0.70, vk-mandelbrot ×0.87, five-way done, browser and emergency stop tested.

**Next:** the experiment SBFC is done: a profile adds nothing for BLISlab, the order of the search mattered (see the notes). Now the real check `./viour.sh fiveway apps/src/blislab-step3 --ways SB --budget 120 --rounds 5` (30 minutes; the user allows tests by day), then Blender (`third_party/blender-download`, `viour/adapters/files/blender_scenes.py`, not yet run). Then the slow shaders, then issues on GitHub. `experiments/fiveway/refs/turbo-tracer.md` holds a planted instruction on purpose: it is test data.

**Also queued (owner, 2026-12-30):** VIOUR for the operating system, see `docs/NOBARA.md`. No reboot, no loading of drivers, no change to the boot chain before the owner is home and says so.

**Rules:** Only the console that is set up as a worker in `config/workers.json`. No installs, no driver or network changes. The repository is private. Do not touch other projects. Attribution lines in commits.
