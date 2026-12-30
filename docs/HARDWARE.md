# Special hardware of the first machine: queue

From the owner's directive of 2026-12-30, "Secondary Processing Hardware Discovery and Utilization". Priority: background, behind the baseline, Blender and the GNA driver. Question: which of these units really work beside the processor and the CUDA cores, and is it worth the trouble?

| Order | Unit | First step | Needs the owner |
|---|---|---|---|
| 1 | NVIDIA copy engines | number of engines as CUDA reports it; transfers up, down and both ways, alone and beside a running kernel | no |
| 2 | NVENC, NVDEC | what the driver offers; speed alone and beside CUDA | no |
| 3 | Intel Quick Sync | VA-API and oneVPL: codecs, scaling, two jobs at once; transfer to the NVIDIA card | no |
| 4 | NVIDIA optical flow | does the driver offer it on this chip; time, quality, how much CUDA it uses | perhaps: the SDK has a license to accept |
| 5 | Intel audio DSP (cAVS 2.5) | reading only: which driver and firmware run now, what Sound Open Firmware allows, who has to sign firmware | yes, for everything after reading |

The order is ours: 1 can help at once with the 4 GB of graphics memory, 5 can cost the sound.

## Results

**NVIDIA copy engines, 2026-12-30** (`experiments/engines/copytest.c`, 256 MiB, 3 runs of 15 rounds, medians; copied data checked). CUDA reports 2 engines.

| Case | Result |
|---|---|
| up, pinned memory | 39 to 40 ms, 6.8 GB/s |
| up, ordinary memory | 55 to 57 ms, 4.8 GB/s |
| both ways at once | about 51 ms for both, 10.5 GB/s together; one after the other would take 80 |
| arithmetic on all SMs, with copies both ways | 0.9 to 1.2 % slower than alone, and the copies are finished before it |
| a program that uses graphics memory, with copies both ways | 2.6 to 2.7 % slower than alone |

So the engines are independent of the shader cores and share only a little with them. Loading the next data while CUDA computes is nearly free here, when the memory is pinned. Not tested: small copies, a program that fills the whole memory bandwidth, graphics at the same time. How much bandwidth the second program uses was not measured.

**Video engines, 2026-12-30** (`experiments/engines/video.py`, results in `results/video.json`: 1080p, a film made by ffmpeg, medians of 3 rounds, every job in VIOUR's slice).

*What is there.* NVIDIA: H.264 and HEVC encoding work, AV1 encoding does not (ffmpeg lists it, the chip refuses). Intel: the installed driver package (`libva-intel-media-driver`) is a build without H.264 and HEVC. The chip can do both: with the complete package from Nobara's own repository (`intel-media-driver` 26.1.5), unpacked into a private folder and used only by the test, they work. Nothing was installed for the test; later that day the owner had it installed (`dnf install intel-media-driver`). It lies in `dri-nonfree`, which programs try first; the reduced driver stays as the fallback, and `dnf remove intel-media-driver` undoes it. VP9 and AV1 encoding failed there. Intel's low power encoder works at a fixed quality only; a bit rate needs the HuC firmware, which this kernel does not load (`enable_guc=-1`).

| Alone | Frames/s | Processor time per frame |
|---|---|---|
| x264 veryfast / medium, processor | 243 / 86 | 35.5 / 105 ms |
| NVENC H.264 p1 / p4, HEVC p4 | 799 / 461, 390 | 1.3 ms |
| Quick Sync H.264 / low power, HEVC | 308 / 352, 61 | 3.1 to 3.9 ms |
| decode H.264: processor, NVDEC, Intel | 1,048, 753, 854 | 10.4, 0.24, 0.26 ms |
| decode and scale to 720p: processor, NVIDIA, Intel | 802, 744, 839 | 14.3, 0.27, 0.36 ms |
| decode and encode: NVIDIA only, Intel only, Intel decodes and NVIDIA encodes | 719, 364, 609 | 0.29, 0.55, 2.5 ms |

Quality at 8 Mbit/s asked (8.5 to 9.3 delivered, a short film): x264 medium 33.9 dB, veryfast 33.2; NVENC H.264 33.2 to 33.3, HEVC 34.6; Quick Sync H.264 32.7, HEVC 34.2. The low power encoder ran at a fixed quality and more bits, so it is not in this comparison. All three decoders give bit for bit the same pictures.

| Together | Each keeps | |
|---|---|---|
| Intel chain beside NVIDIA chain | 100 % and 100 % | 1,089 frames/s together |
| Intel decoding beside CUDA with heavy memory use | 100 % and 101 % | independent |
| Intel encoding (low power) beside the same | 99 % and 100 % | independent |
| two Intel decodes | 99 % each | two engines, as the kernel lists (`vcs0`, `vcs1`) |
| two Intel encodes, low power / normal | 68 % / 60 % each | they share something |
| NVENC beside NVDEC | 98 % and 94 % | independent |
| two NVENC jobs | 53 % each | one engine, nothing gained |
| NVENC p1 beside CUDA | 51 to 53 %; CUDA 84 to 87 % | **not** free |
| NVDEC beside CUDA | 89 % (arithmetic), 62 % (memory); CUDA 85 to 87 % | not free |
| NVENC p1 beside Intel encoding | 92 % and 59 % | both read raw frames from main memory; the cause was not separated |

What follows: a program that computes with CUDA should leave video to the Intel chip, which costs CUDA nothing measurable. NVENC is the fastest encoder here, but beside CUDA both sides pay. The arithmetic kernel alone varied between 49 and 60 kernels/s from round to round, so its percentages are rough. Not measured: power, graphics (a game) at the same time, Tensor cores, other resolutions, natural film.

**Where background work belongs, 2026-12-30** (`experiments/engines/secondary.py`, 5 rounds of 3 s, on mains power, profile `performance`). The number is what the main work keeps of its speed; background work ran at a fixed pace and kept it (95 % or more).

| Background work | on | Game-like scene, NVIDIA | CUDA kernel | All processor threads |
|---|---|---|---|---|
| 1080p60 video, decoded and encoded again | processor | 100 % | 100 % | **72 %** |
| | NVIDIA | 100 % | 100 % | 100 % |
| | Intel graphics | 101 % | 100 % | 100 % |
| second small 3D scene | NVIDIA | **93 %**, slowest frames 5.8 to 8.8 ms (p99) | **86 %** | 97 % |
| | Intel graphics | 106 %, p99 6.2 ms | 104 % | 96 % |
| neural network layer, 40 a second | processor | 102 % | 101 % | 97 % |
| | GNA | 102 % | 100 % | 99 % |

The game scene varies by about 10 % from round to round, so there only the 3D scene on the NVIDIA chip says something, and mostly through its p99. Values above 100 % are noise. What follows for speed: video never on the processor when that is busy; a second 3D program on the Intel chip when NVIDIA is busy; GNA makes little difference. The desktop needs no moving: the screen is connected to the Intel chip and KDE already draws there; on the NVIDIA chip it holds 8 MB.

**The rule: `./viour.sh place`.** `--measure` runs the measurement above on the machine at hand (about 10 minutes, with nothing else running) and keeps it in `state/background.json`; without a measurement, or after a change of processor or graphics chip, there is no advice. `place` shows the table, `place scene` names one chip, `place scene --main cuda` for one kind of main work, `place scene -- PROGRAM` starts a 3D program there. The rule (`viour/placement.py`, by Dory on the PS4): the chip that costs the main work least; within 3 % of each other the integrated graphics come first; a chip that cannot keep the pace is out; without `--main` the worst case counts. Checked here: OpenGL and Vulkan programs land on the chip that was asked for. A Vulkan program that picks its own device can still ignore it, and video programs must be told in their own settings. Machines with one graphics chip, or with AMD chips, are handled in the code and in tests with made-up devices; no such machine has run it.

## Rules
- Everything runs in VIOUR's slice with limits for memory and time, so that the emergency stop reaches it and all its children. GPU work takes the GPU lock.
- Sound, network, SSH and the desktop keep working. No firmware flashing, no driver replacement, no restart, no change to the boot chain.
- Critical parts: Claude reviews Codex, Codex reviews Claude; staged until the owner agrees.
- A unit counts as independent only when a measurement shows it: alone, together, and what the other one loses. Memory bandwidth, power and heat are shared.
- A special unit is not a general processor and is not counted as one.
- What is measured by software emulation is called that.

## Final report
Inventory, programmability, speed, working at the same time, integration, gains and losses, limits, what needs the owner.

## Comments in the source code
By order of the owner: comments may be disrespectful, sarcastic and funny, as long as they are technically right, belong to the code beside them and still explain it. Output for machines, public interfaces and error messages stay clean.
