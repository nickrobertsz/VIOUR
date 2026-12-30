# Does our RTX 3050 Ti Laptop GPU have switched-off processing units?

Question from the owner, 2026-12-30. Read only: no root, no direct register access, no firmware, driver or configuration change, no reboot. Reviewed by Codex; see the end.

## Answer

**Very probably not.** All 20 advertised SMs do work, with a speed that fits 2,560 CUDA cores. A photograph of another GA107 shows ten equal structures that fit ten TPCs of two SMs each, which makes 20. So this GPU most likely has every SM of the chip switched on. Nothing we found points to further SMs. The driver's queries alone cannot exclude them; that part rests on the photograph.

## 1. Which chip
| Fact | Value | Source |
|---|---|---|
| PCI | 10DE:25A0, revision A1, subsystem 1043:142C | PCI |
| Chip number | `0xb77000a1`: GA107, revision A1 | read from the chip at boot, kernel log of 2026-12-23; the driver's answer agrees (architecture 0x170, implementation 7, revision 0xA1) |
| VBIOS | 94.07.3B.80.0A | nvidia-smi |
| Driver | 620.85.02, open kernel module | /proc/driver/nvidia/version |

## 2. Advertised
2,560 CUDA cores, 20 SMs, 80 Tensor cores, 20 RT cores, 128-bit memory bus, 4 GB.

## 3. Observed on this machine
**Execution** (`smtest.c`, 3 runs, `results/execution-*.json`, short form in `results/summary.txt`)
- SM numbers: 20 different ones, 0 to 19. All were used, with equal shares, in 25 of 25 launches of at least 20 blocks, in each run. No move of a block to another SM was seen. `%nsmid`, which is only the range of the numbers, is 20.
- Staircase, which does not use SM numbers: 1 to 20 blocks of 1,024 threads take about the same time, block 21 doubles it. Jumps at 21, 41, 61 and 81 in all runs. So 20 SMs can be used at the same time.
- Arithmetic: 124.6 multiply-adds per cycle on each SM (limit with 128 cores: 128); added up, an estimated 2,493 for the chip (limit with 2,560 cores: 2,560), 97 %. About 9.0 TFLOPS. This counts the multiply-adds in the program; the machine code was not inspected. The result of the first thread of every block equals the same chain of multiply-adds on the CPU, bit for bit. The clock, about 1,800 MHz, is calculated from these times.
- Tensor and RT cores were not measured; their numbers are the driver's.

**What the driver reports** (`rminfo.c`, `results/driver.json`)
- 2 GPCs (mask 0x3), 5 enabled TPCs in each (mask 0x1F), 2 SMs per TPC. The query for physical TPC positions also gives 0x1F.
- 2 memory partitions, 4 L2 units, 16 L2 slices, 2 MiB L2, 128 bits.
- These masks list what is switched on. A switched-off unit at the end of the row, or a whole missing GPC, would leave no gap, so the masks say nothing about it.

## 4. Physical maximum, from other sources
- **Photograph of a GA107** (Kurnal Insights, 13.97 x 14.67 mm, not our specimen): the strongest evidence. `diecount.py` searches for one block and its mirrored and turned images. It finds 10 matches with a correlation of 0.904 or more; the next is 0.389. A template from another column finds the same 10 places (0.908; next 0.377). Each half of the shader area has 3 blocks in one column and 2 in the other; where a sixth would be, there is visibly different logic. 16 equal tiles fit the 16 L2 slices (0.837; next 0.636).
  The page labels nothing. That these are TPCs and L2 slices is our reading, from number, symmetry and layout. The search cannot find units that are laid out differently.
- **Another GA107** (RTX 3050 Laptop, 25A2, public report of register readings): 16 SMs, with one TPC in each GPC switched off by fuses. It shows that such cards exist. It does not prove the maximum of 10 TPCs, because the tool that made the report assumes it.
- **Products and databases**: no GA107 product with more than 2,560 cores was found (A2: 1,280; A16: 4 x 1,280); TechPowerUp gives 2 GPCs, 10 TPCs, 20 SMs. This shows what is sold, not what is on the silicon.

## 5. For and against more units
Against: the photograph; no product or report with more. (The full speed with 20 SMs shows only that nothing advertised is missing.)

For: only the driver's "litter" values, 7 GPCs x 6 TPCs x 2 SMs = 84 SMs. They look like limits shared by the family: they equal the full GA102, and Nouveau uses the same table (7, 6, 3) for GA102 to GA107. How the driver chooses them for GA107 is not visible in the open source. As an inventory they do not fit the photograph, neither with 7 GPCs nor with a sixth TPC in each GPC.

## 6. Differences between reported and measured
- Litter values (84 SMs) against 20: see 5.
- ROPs: 4 ROP units by the driver's masks. That is 32 ROPs if each has 8, as in NVIDIA's GA102 paper; one web page says 48.
- Clock: CUDA reports 1,485 MHz; about 1,800 MHz under load (boost).
- `gpu_unlock` 2.0.0 is loaded on this machine since boot; the kernel log of 2026-12-23 shows it changing speed selectors (`ss0`, `ss1`). We found nothing in its source that changes the topology of a GA107. It was there before this work and was not touched.

## 7. Confidence
- The chip is a GA107: very high. 20 SMs work: very high, two independent methods.
- GA107 has 10 TPCs and no more: high, not certain. One photograph of another specimen, without labels.
- **Not resolved:** spare parts inside an SM or a memory block; no interface here shows them and the photograph is not fine enough.
- **Not read:** the physical GPC mask (0x20801232) needs administrator rights, and would not necessarily settle the question; the fuse registers of our own card.
- Not examined: video engines and display.

## 8. Sources and how to repeat
`./build.sh` (needs gcc and the source of the running driver), then `../../build/rminfo > results/driver.json`, `../../build/smtest > results/execution-1.json` (and 2, 3) and `python3 summary.py results/execution-*.json`. `python3 -I diecount.py PHOTO 222 160 360 428` (TPC), `515 160 652 428` (TPC, other column), `370 985 455 1075` (L2).
- Photograph: https://kurnal-insights.com/en/dieshot/nvidia-ga107/ (sha256 6e8b7d4c0ffed06b31dce7fba8f7750f954f9c4659253625b49d8ff8814cf0d4; not stored here, it belongs to its author)
- Readings of a 25A2 card: https://github.com/physicsdolphin/nv-uefi-unlocker/issues/383 (only read; nothing from there was run)
- A2: https://damenknight.com/nvidias-hidden-christmas-presents-a-faster-3090-and-four-more-sms-on-my-a30/
- A16, NVIDIA line card: https://www.nvidia.com/content/dam/en-zz/Solutions/gtcs22/design-visualization/quadro-product-literature/quadro-ampere-linecard-us-nvidia-web.pdf
- https://www.techpowerup.com/gpu-specs/nvidia-ga107.g988
- GA102 paper: https://images.nvidia.com/aem-dam/en-zz/Solutions/geforce/ampere/pdf/NVIDIA-ampere-GA102-GPU-Architecture-Whitepaper-V1.pdf
- Nouveau: `drivers/gpu/drm/nouveau/nvkm/engine/gr/ga102.c` in Linux; NVIDIA driver source 620.85.02

## Review
Codex, first pass: "agree with corrections", 11 findings (`review-codex.md`). All were accepted: the masks are no longer used as evidence against more units, the photograph and the 25A2 report are worded more carefully, the device lookup and the status checks in `rminfo.c` were repaired, and `smtest.c` now checks its results against the CPU. Second pass: main conclusion accepted, all numbers agree with the results, eight smaller corrections, all made. The measurements were repeated after that; the last corrections were not reviewed again.
