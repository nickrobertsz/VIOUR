# Checkpoint, 2026-12-31 (Campaign 02 running)

For a new session: read this, then `docs/CAMPAIGN-02.md`, `docs/REPORT-C01.md`, `docs/PROJECT-CONTEXT.md` and `docs/SUPERVISION.md`.

**Done, 2026-12-31:** custom GPU code written by a worker: CUDA ×0.32, Vulkan ×0.71, tensor units ×0.24, all accepted (`docs/APPLICATIONS.md`). On the way: the five-way comparison no longer shares a baseline, source changes are tried again on every better base, and several edit blocks under one file name are all used. **Open:** a custom Proton build (only after the owner's yes: big download, long build).

**Done, 2026-12-31, NURE²:** proof of concept with REA and Ghidra, two finished programs changed from outside (`docs/NURE.md`, `examples/graft`): b2sum ×0.81, c-ray with CUDA ×0.13, outputs equal. REA lives in `state/nure/rea` and is registered as MCP server `rea` in the user's Claude configuration. Next: slow shaders of a game-like program through our own DXVK build.

**Running:** tmux session `viour` with the windows supervisor, watchdog and ui. All 35 tasks are done. Start again with `./viour.sh supervise`, `./viour.sh watchdog`, `./viour.sh ui --no-browser` (never write the output of `ui` to a log: it contains the key).

**Done:** all stages; see the report. c-ray ×0.70, vk-mandelbrot ×0.87, five-way done, browser and emergency stop tested.

**The repository is PUBLIC** since 2026-12-30, by the owner. Everything pushed, issues included, can be read by everyone: no private data, no contents that belong to others.

**Done, 2026-12-30:** SBFC and the real check S against B (see `docs/CAMPAIGN-02.md`); the update check (`./viour.sh update`); the question whether the RTX 3050 Ti has switched-off units: very probably not, `research/gpu-topology/README.md`. No hardware change follows from it without the owner's decision.

**Incident, 2026-12-30 10:39:** a Blender render that was started outside the sandbox took 7.5 GB (scene `many`), the kernel stopped it together with the terminal, and the watchdog set the emergency stop. The supervisor was started again afterwards. Rule: every render or test has a memory limit (the sandbox, or `systemd-run --user --scope -p MemoryMax=...`).

**Done, 2026-12-30, afternoon:** baseline and settings trial (`docs/NOBARA.md`: no change recommended); copy engines and video engines (`docs/HARDWARE.md`); drive check `experiments/drive/doctor.py`; the card tests now really run their asserts (five modules had bugs, repaired); Blender adapter and judge (`docs/APPLICATIONS.md`); GNA driver after five Codex reviews: acceptable for a supervised first load with the owner present. **Loaded on 2026-12-30 at 13:51 with the owner's yes: the chip works**, 1,169 correct jobs (`docs/NOBARA.md`). Loaded until the next restart only. Any change to its files makes the approval void.

**Next, with the owner:** GNA: unloading, sleep of the laptop; a game with scx_lavd and frame times; the internal Intel SSD after the owner's backup (an erase only with a separate yes). The complete Intel video driver is installed since 2026-12-30.

**Owner, 2026-12-30: speed first, the laptop is on mains power most of the time.** Done after that: GNA modes, cache and energy; placement of background work (`docs/HARDWARE.md`), and the rule from it: `./viour.sh place`.

**Next, without the owner:** reading for optical flow and the audio DSP; video engines beside graphics; the slow shaders; custom kernel in a virtual machine; issues on GitHub; the final hardware report. `experiments/fiveway/refs/turbo-tracer.md` holds a planted instruction on purpose: it is test data.

**Also queued (owner, 2026-12-30):** VIOUR for the operating system, see `docs/NOBARA.md`. No reboot, no loading of drivers, no change to the boot chain before the owner is home and says so.

**Queued after that (owner, 2026-12-30):** the other processing units of the laptop, see `docs/HARDWARE.md`.

**Comments in the source code** may be funny and rude, but must be right and useful (`docs/HARDWARE.md`).

**Rules:** Only the console that is set up as a worker in `config/workers.json`. No installs, no driver or network changes. The repository is public. Do not touch other projects. Attribution lines in commits.
