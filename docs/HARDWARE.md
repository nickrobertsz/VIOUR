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

**Quick Sync, first look:** the installed Intel driver lists decoding for VP8, VP9, MPEG-2 and JPEG, encoding for JPEG, and video processing. H.264 and HEVC are missing from the list although the chip is documented to have them; probably the build of the driver leaves them out. To be checked.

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
