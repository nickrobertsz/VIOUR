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
