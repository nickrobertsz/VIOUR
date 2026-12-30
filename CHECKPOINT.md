# Checkpoint, 2026-12-30 (Campaign 02 running)

For a new session: read this, then `docs/CAMPAIGN-02.md`, `docs/REPORT-C01.md`, `docs/PROJECT-CONTEXT.md` and `docs/SUPERVISION.md`.

**Running:** tmux session `viour` with the windows supervisor, watchdog and ui. All 28 tasks are done. Start again with `./viour.sh supervise`, `./viour.sh watchdog`, `./viour.sh ui --no-browser` (never write the output of `ui` to a log: it contains the key).

**Done:** all stages; see the report. c-ray ×0.70, vk-mandelbrot ×0.87, five-way done, browser and emergency stop tested.

**The repository is PUBLIC** since 2026-12-30, by the owner. Everything pushed, issues included, can be read by everyone: no private data, no contents that belong to others.

**Done, 2026-12-30:** SBFC and the real check S against B (see `docs/CAMPAIGN-02.md`); the update check (`./viour.sh update`); the question whether the RTX 3050 Ti has switched-off units: very probably not, `research/gpu-topology/README.md`. No hardware change follows from it without the owner's decision.

**Incident, 2026-12-30 10:39:** a Blender render that was started outside the sandbox took 7.5 GB (scene `many`), the kernel stopped it together with the terminal, and the watchdog set the emergency stop. The supervisor was started again afterwards. Rule: every render or test has a memory limit (the sandbox, or `systemd-run --user --scope -p MemoryMax=...`).

**Next:** Blender: a much lighter scene `many`, then the adapter and the judge with a reference picture (`viour/adapters/files/blender_scenes.py`, not committed; do not run `many` as it is). Then the second Codex review of the GNA driver (stays unloaded), the slow shaders, the operating system queue in `docs/NOBARA.md`, issues on GitHub. `experiments/fiveway/refs/turbo-tracer.md` holds a planted instruction on purpose: it is test data.

**Also queued (owner, 2026-12-30):** VIOUR for the operating system, see `docs/NOBARA.md`. No reboot, no loading of drivers, no change to the boot chain before the owner is home and says so.

**Queued after that (owner, 2026-12-30):** the other processing units of the laptop, see `docs/HARDWARE.md`. Started already: the baseline of the unchanged system, `experiments/linux/baseline.py`.

**Comments in the source code** may be funny and rude, but must be right and useful (`docs/HARDWARE.md`).

**Rules:** Only the console that is set up as a worker in `config/workers.json`. No installs, no driver or network changes. The repository is public. Do not touch other projects. Attribution lines in commits.
