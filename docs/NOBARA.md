# VIOUR for the operating system: queue and findings

From the owner's directive of 2026-12-30. Target: the first machine (ASUS TUF laptop, i7-11800H, Nobara 44). The method is VIOUR's own: baseline, candidates, correctness, paired measurement, rejection of regressions, evidence. The program stays general; what is special about one machine lives in `patches/` and `state/`.

## Not allowed until the owner is home and says so

No reboot, shutdown, kexec or scheduled reboot. No replacement of the running kernel, no loading, unloading or replacing of critical drivers. No change to the boot chain or the default entry. No removal of kernels, modules or initramfs images. No disruption of SSH, Tailscale or the network. Allowed: research, building, safe measurements, review, staging in isolation.

Critical parts (kernel, modules, schedulers, memory management, GRUB, initramfs, EFI, mounting, NVIDIA modules, early boot) need a review by somebody other than the author: Claude reviews Codex, Codex reviews Claude. Dory may help with research and noncritical parts. Kernel files and module folders are never renamed to make them fit.

## After a system update: `./viour.sh update`

- The supervisor looks every ten minutes for changed kernels, external modules, BIOS or microcode. It acts when two looks in a row are equal, so not in the middle of an update, and never during a measurement.
- It checks whether kernels, modules, boot files and free space belong together. What only root can read is reported as unknown.
- It tries every change in `patches/` for every installed kernel, in the sandbox and in a folder of its own: does it fit, does it build, was it built for exactly this kernel?
- **It installs nothing.** There is no command for that yet. Results are in `state/update/report.json`, files in `state/update/staged`.

| State | Meaning |
|---|---|
| READY | fits, builds, reviewed, measured on this kernel; waits for the owner |
| NEEDS NEW MEASUREMENT | fits, but the evidence is from another kernel |
| NOT REVIEWED | no independent review of exactly this version |
| BUILD FAILED, CONFLICT | the update has changed what it depends on |
| ALREADY INCLUDED | the system has it now: ours can go |
| NOT FOR THIS KERNEL, NOT FOR THIS MACHINE | left out on purpose |
| REFUSED | the description is wrong or reaches outside its folder |

A change is a folder `patches/ID` with `patch.json`: `kind` (`module`: own sources in `files/`; `source`: a `diff` against `state/sources`; `setting`: a `path` with `value` and the `default` it replaced), `author`, `critical`, `kernels` (from, up to but not including), `pci`, `review` (`by`, `verdict`, `digest`), `measured` (`kernel`, `digest`). `./viour.sh update --digest ID` prints the digest.

## Boot audit, 2026-12-30 (read only)

- Three usable kernels: 7.3.8-201 (running), 7.3.8-201.eac and 7.2.6-201. For each one the image under `/boot` is byte for byte the one that belongs to its modules, and every additional module was built for exactly that kernel.
- Leftovers: an empty module folder 7.2.4-202 and an empty boot folder `9.00`. Harmless; not removed.
- The eac kernel has no `gpu_unlock` module and no development files, and its initramfs is less than half as large as the others.
- Secure Boot is off. 81 GB are free where the kernels are.
- With administrator rights (read only, same day): the boot entries of the three kernels point to images that exist. The images of 7.2.6-201 and 7.3.8-201 contain `gpu_unlock`; the eac image does not.
- Default entry: GRUB is set to `0`, the first entry of its list. Sorted by version that should be the running 7.3.8-201; the order was worked out from the file names, not seen on the screen. (`grubby` names 7.2.6-201, from a saved entry that this setting does not use. An earlier version of this note repeated that and was wrong.)
- The internal Intel SSD (Windows partitions, none mounted) fails its own health test: wear 216 %. Nothing of ours is written there. The Samsung SSD with Linux and this project passes, wear 0 %.

## GNA 2.0

- The chip is there: PCI `0000:00:08.0`, `8086:9a11`, visible to the system, its registers have an address, in an IOMMU group of its own number (5). No driver is bound, and this kernel has none.
- The driver never became part of Linux. Intel posted five versions (2021 to 2022). Intel's own kernel tree has an older form up to 6.1. Its library is archived.
- A community port of version 5 was tested by its author on 7.3.4 with a newer chip (GNA 3.5). It names our chip, but nothing shows that it was run on one.
- It is in `patches/gna`. Reading it brought five faults, fixed in our copy (more after the first review, below): buffers stayed mapped after a failed start; a read past the end of a buffer in GMM mode; one program's free could cancel the job of another one; a wrong job counter; a race when an object is made. First loaded on 2026-12-30, see below.
- Review 1 by Codex: the fixes are sound as far as reading can tell, verdict "changes required". Fixed since: a chip that does not stop loses its access to memory before buffers are unmapped, and is not used again; removal waits for running work and later work touches no register; a job's number was read after its last reference. A test on hardware that nobody would miss does not exist here, so the first load is the owner's decision.
- Reviews 2 to 5 by Codex, same day: changes required three times, then **"acceptable for a supervised first load with the owner present"**. The approval is bound to exactly these files (`patch.json`); reports of the last two rounds in `patches/gna/reviews`. What changed:
  - *Stopping.* The original asked the chip to stop and took a bit for the answer that is 0 after a timeout anyway. Now only a clean finish counts, together with the PCI bit for pending transactions. Everything else loses its access to memory and gets a function reset. If that fails too, the device is switched off and its memory is never given to anybody else.
  - *Requests.* One rule for who owns a request, one function that cancels it. A request that had to be stopped by force is reported as an error, never as a result.
  - *Loading and removal.* The device is reset before it may touch memory; no reset, no driver. Double clean-up of the interrupt removed, addresses limited to what the page tables can hold, files are open to users only when everything else is ready.
- Cannot be settled by reading: Intel publishes no register description of this chip (searched 2026-12-30; only general datasheet pages). So it is open whether "finished" really means that the last write has arrived, whether the chip works at once after a reset, and whether it survives sleep. The IOMMU is on and limits a stray access to the buffers of the driver.
- Known and left alone: after two failed resets in a row the device stays awake until the next restart.

**First load, 2026-12-30, 13:51, on the owner's word: the chip works.** `experiments/gna/gnatest.c` talks to the driver directly, without Intel's library, so nothing can be computed by the processor in secret. The job format was read in Intel's archived library.

- Reset, interrupt, parameters (GNA 2.0, 24 KB input buffer), memory (100 buffers), automatic sleep and wake: fine, no warning of the kernel.
- 1,169 matrix jobs (16-bit factors, 32-bit sums, 64×32 to 12,288×8,192), two programs at once included: every value equal to the processor's, nothing written behind the output, and exactly 1,169 interrupts. The chip counted its own cycles for each job. That is hardware, not emulation.

| Inputs × outputs | GNA, whole job | One processor thread, only the arithmetic |
|---|---|---|
| 64 × 32 | 0.019 ms | 0.0001 ms |
| 512 × 512 | 0.21 ms | 0.012 ms |
| 2,048 × 2,048 | 3.3 ms | 0.25 ms |
| 12,288 × 8,192 | 70 ms | 8.9 ms |

- So here it is 8 to 18 times slower than one thread for jobs from 512 × 512 up. It waits for memory in 92 % of its cycles; the largest matrix arrives with about 2.9 GB/s. After its sleep (2 s without work) the first job takes about 12 ms.
- **Better modes, same day** (`results/modes.jsonl`, all values checked): 8-bit factors halve the time; 8 inputs that share a matrix cost hardly more than one. Together 13 to 16 billion multiplications per second instead of 1.2, waiting falls from 92 % to 3 to 13 %. That is 2.7 to 3.5 times slower than one processor thread, no longer 8 to 18.
- **The L3 cache does not help.** The chip is a part of the processor, not of the chipset, and its memory is ordinary cached memory. The same jobs with all data freshly read into the caches, or thrown out of all of them: no difference in most cases, at most about 13 % for the smallest. With one input it reads about 2.3 to 2.6 GB/s either way, so the limit is its own path to memory. This processor cannot reserve a part of the L3 for a device either (it reports control of the L2 only, and that belongs to the cores).
- **Energy** (`results/energy.json`, 4 rounds of 10 s, whole processor package, the same large 8-bit job 40 times a second): 0.4 to 0.9 W more than doing nothing on GNA, 1.6 to 2.0 W on a processor thread, so about 3.6 times less energy for the work. For a small job 100 times a second both disappear in the noise.
- While the driver is loaded, programs with graphics print `MESA: warning: Driver does not support the 0x9a11 PCI ID`: they take it for a graphics chip, and then leave it alone.
- Not tested: unloading (KWin opens every graphics device, this one too, and keeps the module in use), sleep of the whole laptop, recovery after a real hang.
- The module is loaded until the next restart and not installed.

**The plan for the first load, as it was.** Not needed for it: a restart, a change to the boot files, or a signature (Secure Boot is off). The module is loaded once by hand and is gone after a restart. Risk: the likely bad case is that the driver refuses the device or a job ends with an error. The unlikely one is that the machine hangs and has to be switched off, with the loss of unsaved work. Steps, stop at the first warning of the kernel: save everything; load without any job; read the parameters; unload and load again; make and free memory; one small known job, checked by the interrupt counter and the cycle counters; idle and wake; sleep only on another day.
- Builds for 7.3.8-201 without compiler warnings about the code (2026-12-30). Not for the eac kernel, whose development files are not installed.
- Results of the library's software mode will never be reported as GNA.

## Baseline and first settings, 2026-12-30

Programs and results: `experiments/linux`. Kernel 7.3.8-201, on mains power, 5 rounds for the baseline, 6 pairs in balanced order for each setting. Every change was made by a systemd service that undoes it; tested by killing the program in the middle. Codex reviewed it three times (changes, changes, safe to run). Afterwards all settings were back.

| Setting | Result against the stock system |
|---|---|
| scx_bpfland | same throughput and power; waking a thread is slower at the slow end (p99 two times as long between threads) |
| scx_lavd | same throughput and power; under full load threads answer each other much faster (p99 1,001 to 5 microseconds) but a timer wakes much later (p99 55 to 1,901) |
| power-saver | 60 % less throughput on all threads for 74 % less power, so 1.5 times the work for each joule; with one thread it is slower *and* less efficient; idle 7.7 to 5.2 W (processor package) |
| swappiness 60 and 180, page-cluster 3 | no difference that this test can see; its spread is large |

**Nothing here is a reason to change the stock settings.** These are small artificial loads: no game, no frame times, no real memory pressure. scx_lavd is made for games and deserves a test with frame times when the owner is there.

The stock baseline of 12:05 has no swap and pressure counters: the module that reads them was faulty and its test never ran (see `tests/cards/run_test.py`). The times and watts do not depend on it.

## Queue

1. Finish what runs: the check of the search order, then Blender.
2. GNA: build for the installed kernels; review by Codex; library in isolation; a test that proves hardware execution (device cycle counters and interrupts, not only right results).
3. **With the owner:** load the module, test, measure against the processor, including the time to get data there and back.
4. Baseline of the stock system: scheduling, memory pressure, disk, frame times, power, on the unchanged machine.
5. Settings that can be changed and put back without a boot (sched_ext schedulers, energy preference, interrupt distribution, swap). System-wide settings only after the owner has agreed.
6. Kernel configuration: build in isolation, start in a virtual machine. That says nothing about the real hardware.
7. **With the owner:** first start of an own kernel, as an additional entry beside the stock kernels.
8. Prediction with GNA, only if 3 shows a gain over the same small model on the processor.
