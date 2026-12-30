# Independent review — GNA DRM driver, round four

**I would keep the driver unloaded until three remaining software issues are addressed.** The changes resolve most of the previous review, including the ordinary DMA mapping and reset-locking problems. I found two issues in exceptional recovery and one in managed IRQ teardown.

I reviewed the previous report, the current sources, the changes under `patches/gna`, and the installed `7.3.8-201.nobara.fc44.x86_64` headers and `Module.symvers`. Where the headers lack implementation details, I consulted upstream Linux source. Those references cannot establish that every implementation detail is identical in Nobara's kernel.

Everything was read-only. I did not modify, build or load anything.

## 1. Assessment of M1–M6

| Finding | Assessment | Reason |
|---|---|---|
| M1 — Failed-reset containment | **Partially solved** | Coherent allocations now survive failed recovery, and probe requires reset. Exceptional recovery still has lifecycle problems. |
| M2 — Reset locking | **Solved for this device** | The locked reset is called under the device mutex with configuration access serialized. |
| M3 — GEM allocation errors | **Solved** | `gna_create_gem_object()` returns `ERR_PTR(-ENOMEM)`. |
| M4 — DMA address width | **Solved for this laptop** | Both coherent and streaming masks are restricted to 32 bits behind the IOMMU. |
| M5 — CPU access before DMA mapping | **Solved for ordinary driver-owned buffers** | Patching and GMM configuration reads precede the mapping pass. |
| M6 — DRM publication | **Solved in the driver** | Registration is the final fallible operation. The redundant unregister action is gone, and PM accounting is restored on failure. |

## 2. Must fix before first load

### F1. IRQ vectors have two cleanup owners

**Functions:** `gna_pci_probe()`, `gna_irq_vectors_init()`, `gna_irq_vectors_fini()`  
**File:** `gna_pci.c`, approximately lines 89–109 and 156–183

This is an existing problem that the previous review missed.

The driver uses `pcim_enable_device()`, followed by `pci_alloc_irq_vectors()`. It also installs its own managed action calling `pci_free_irq_vectors()`.

The installed kernel's `struct pci_dev` includes both `is_managed` and `is_msi_managed`. The upstream MSI implementation installs `pcim_msi_release()` for managed devices. The upstream documentation for `pci_free_irq_vectors()` explicitly warns about double-free issues in this combination.

See the [PCI MSI managed release implementation](https://codebrowser.dev/linux/linux/drivers/pci/msi/msi.c.html#69) and [PCI IRQ vector API](https://raw.githubusercontent.com/torvalds/linux/master/drivers/pci/msi/api.c).

**Concrete sequence**

1. `pcim_enable_device()` enables managed PCI operation.
2. MSI allocation registers the PCI subsystem's vector cleanup.
3. `gna_irq_vectors_init()` registers a second vector cleanup.
4. A later probe operation fails, or the driver is removed.
5. The driver's action calls `pci_free_irq_vectors()`.
6. PCI managed cleanup subsequently calls it again.

The same duplicate ownership occurs if the driver's `devm_add_action()` fails and it performs immediate vector cleanup.

**Consequence:** Duplicate vector teardown. Some implementations will tolerate the second disable because the MSI enable flags have already been cleared. I would not rely on that behavior, particularly given the explicit upstream API warning.

**Smallest fix:** Remove `gna_irq_vectors_fini()` and the driver's associated `devm_add_action()`. Keep managed PCI enablement and let PCI own vector release.

For example, the initialization helper can become:

```c
static int gna_irq_vectors_init(struct pci_dev *pcidev)
{
	int ret;

	ret = pci_alloc_irq_vectors(pcidev, 1, 1,
				    PCI_IRQ_MSI | PCI_IRQ_MSIX);
	return ret < 0 ? ret : 0;
}
```

Keep `devm_request_irq()` as it is. Its later registration gives the IRQ handler the appropriate earlier teardown position.

**Class: Must fix before first load.**

### F2. Failed quiescence can still produce a successful WAIT result

**Functions:** `gna_request_process()`, `gna_quiesce()`, `gna_request_update_status()`  
**File:** `gna_request.c`, approximately lines 147–243

The final completion check is a real improvement. However, the result returned to userspace is calculated before the driver establishes whether the hardware has stopped.

**Concrete sequence**

1. The interrupt arrives.
2. The final status contains `GNA_STS_SCORE_COMPLETED` and no error.
3. `gna_request_update_status()` assigns zero to the request status.
4. `gna_abort_hw()` times out, or `gna_pci_idle()` fails.
5. `pci_try_reset_function()` fails.
6. The driver marks the device broken and retains all buffer mappings.
7. The worker publishes `DONE` without changing the zero request status.
8. `gna_wait_ioctl()` returns success.

**Consequence:** An application can be told that its result is ready while the driver itself considers further hardware access to those buffers possible. The application may read or reuse the mapped objects immediately.

Retaining GEM references preserves their allocation lifetime. It does not prevent userspace from accessing its existing mappings.

**Smallest fix:** Override a successful status before entering the failed-quiescence path.

```c
if (!gna_quiesce(gna_priv, finished)) {
	if (!score_request->status)
		score_request->status = -EIO;

	gna_priv->broken = true;
	/* Existing containment follows. */
```

I would also conservatively return an error when normal completion fails its drain checks and recovery requires a successful reset. That requires distinguishing normal completion, recovered completion and unrecoverable failure in `gna_quiesce()`.

Preserve an existing `-ETIMEDOUT` or other meaningful hardware error.

**Class: Must fix before first load.**

### F3. Runtime autosuspend remains enabled after terminal recovery failure

**Functions:** `gna_request_process()`, `gna_pm_fini()`, `gna_runtime_suspend()`, `gna_runtime_resume()`  
**Files:** `gna_request.c`, `gna_device.c`

The failed-reset branch does this:

```c
gna_priv->broken = true;
/* Retain GEM references. */
pm_runtime_put_autosuspend(gna_dev(gna_priv));
goto exit;
```

That deserves separate treatment from successful completion.

**Concrete sequence**

1. A request fails to quiesce.
2. The function reset fails.
3. The driver retains the descriptor, page tables and streaming mappings because it cannot establish that DMA has stopped.
4. It releases its runtime-PM usage reference through the autosuspend helper.
5. With no other usage references, runtime PM may suspend the PCI function.
6. Removal subsequently attempts to resume it before attempting another reset.

The runtime callbacks only read and log a register. They do not establish a device-specific containment protocol for a malfunctioning accelerator.

**Consequence:** The driver deliberately preserves DMA resources while simultaneously allowing a power-state transition on hardware whose execution state is unknown. Whether that transition is harmless on this particular GNA requires hardware knowledge. The software can avoid introducing that uncertainty.

The runtime-PM reference count itself is balanced in the current implementation. The issue is the policy applied to the terminal failure state.

**Smallest fix:** Retain the successful request's runtime-PM reference when entering `broken`, record that ownership explicitly, and release the extra reference during removal after the final recovery attempt while removal's own PM reference is held.

Alternatively, implement an explicit terminal runtime-PM prohibition with correctly paired cleanup. Avoid introducing an unmatched `pm_runtime_get_sync()` or policy reference.

This does not guarantee safety through system sleep. It eliminates ordinary runtime autosuspend from the terminal recovery path.

**Class: Must fix before first load.**

## 3. Detailed lifecycle review

### 3.1 Coherent allocation and devres ordering

**Functions:** `gna_mmu_init()`, `gna_mmu_fini()`, `gna_probe()`

The revised allocation strategy is sound for the ordinary and partial-allocation paths.

The relevant acquisition order is approximately:

1. Managed PCI enablement.
2. Managed BAR mapping.
3. MSI vectors.
4. Driver's additional vector cleanup, currently redundant.
5. `devm_drm_dev_alloc()`.
6. `devm_add_action(..., gna_mmu_fini, ...)`.
7. Descriptor and page-table allocations.
8. DRM-managed workqueue.
9. Managed IRQ handler.
10. Runtime PM initialization.
11. DRM registration.

The important distinction is between `devm` resources attached to the PCI device and `drmm` resources attached to the DRM device.

On ordinary release, the IRQ handler is removed before the MMU cleanup action. The MMU action runs before the managed DRM reference is surrendered. Therefore, `gna_mmu_fini()` can still access the embedded `gna_device` and the DRM-managed page-table pointer arrays.

Open DRM files can postpone final DRM destruction. That does not invalidate the earlier MMU action.

| Failure point | Cleanup assessment |
|---|---|
| MMU action registration fails | No coherent allocation has occurred. |
| Descriptor allocation fails | Zero-initialized pointers make cleanup harmless. |
| DMA address array allocation fails | Descriptor is freed. |
| Page-table pointer array allocation fails | The loop is skipped and descriptor is freed. |
| Page-table allocation fails partway | Previously allocated tables are freed exactly once. |
| Workqueue creation fails | Coherent resources are released through the existing MMU action. |
| IRQ handler registration fails | MMU and DRM cleanup remain available. |
| DRM registration fails | PM is restored, then managed resources unwind. |
| Normal removal | MMU resources are released after hardware shutdown. |
| Removal with unresolved `broken` | Coherent allocations are deliberately retained. |

I found **no coherent-memory double free** in this implementation.

The `drmm_kcalloc()` for page-table pointers is particularly important. It makes the partial allocation loop safe even though the complete number of intended tables has already been recorded.

The duplicate MSI cleanup in F1 is a separate issue.

### 3.2 Mapping balance when failure occurs halfway through scoring

**Functions:** `gna_score()`, `gna_map_buffer()`, `gna_request_process()`, `gna_gem_object_put_pages_sgt()`

The new two-pass scoring preparation is substantially better.

The first pass applies patches. Configuration preparation follows. The second pass obtains DMA mappings and populates the device page tables.

Consider five buffers with failure on the third.

| Buffer | State when the error occurs | Outer cleanup |
|---|---|---|
| 1 | Successfully mapped and added | Unmapped, SGT freed, page reference released |
| 2 | Successfully mapped and added | Same |
| 3 | Mapping helper fails | Helper unwinds its unsuccessful acquisition |
| 4 | Never mapped | Null SGT, no action |
| 5 | Never mapped | Null SGT, no action |

If the third buffer obtains an SGT successfully but `gna_mmu_add()` subsequently fails, that buffer also receives normal cleanup.

The upstream shmem implementation assigns the cached SGT only after successful DMA mapping and unwinds unsuccessful acquisition. The driver's unmap direction and attributes agree with that implementation.

See [DRM shmem SGT acquisition](https://codebrowser.dev/linux/linux/drivers/gpu/drm/drm_gem_shmem_helper.c.html#740).

`gna_mmu_clear()` also clears partially populated page tables before another request can run on the ordered queue.

**Conclusion:** I found no ordinary partial-mapping leak, second unmap or double page-reference release.

The conclusion assumes the current driver-owned shmem object model. Introducing PRIME imports or other independent users of cached mappings would require revisiting the ownership assumptions.

### 3.3 Runtime-PM usage counts

The installed `include/linux/pm_runtime.h` confirms that `pm_runtime_put_autosuspend()` marks the device last busy before releasing its reference. The previous recommendation about updating the timestamp is satisfied.

| Path | Accounting |
|---|---|
| Successful probe | Initial PCI usage reference relinquished through `pm_runtime_put_noidle()` |
| Probe failure before PM initialization | No driver relinquishment to reverse |
| DRM registration failure | `gna_pm_fini()` restores the relinquished reference |
| Successful request resume | One usage reference acquired |
| Failed request resume | `pm_runtime_resume_and_get()` handles the failed acquisition |
| Preparation failure | Successful acquisition released |
| Normal completion | Reference released with updated autosuspend timestamp |
| Failed reset | Reference currently released, subject to F3 |
| Removal | `gna_pm_fini()` restores the initial PCI reference |
| Failed removal resume | `pm_runtime_get_sync()` still increments the usage count |

The PCI core's own temporary removal reference is separate. Its removal implementation acquires a temporary reference, invokes the driver's removal callback, releases that temporary reference, and subsequently reverses the original probe accounting.

See [PCI driver removal and runtime PM](https://raw.githubusercontent.com/torvalds/linux/master/drivers/pci/pci-driver.c).

**Conclusion:** I found no ordinary runtime-PM count imbalance in the submitted changes.

The driver also calls `pm_runtime_allow()` and `pm_runtime_forbid()` as a policy pair. Those calls do not preserve an independently customized initial userspace PM policy in every case. That is worth documenting.

### 3.4 Reset from probe and remove

**Functions:** `gna_pci_probe()`, `gna_pci_reset()`, `gna_pci_remove()`, `gna_quiesce()`

For the specified `8086:9a11` function, with no upstream bridge, the new locking arrangement is appropriate.

The probe and remove callbacks execute under driver-core device serialization. `gna_pci_reset()` acquires the separate configuration-access lock and calls the locked reset API.

The locked reset implementation asserts device-lock ownership and performs save, disable, reset and restore. It does not recursively acquire the ordinary device mutex.

See [PCI function reset implementation](https://raw.githubusercontent.com/torvalds/linux/master/drivers/pci/pci.c).

The worker uses `pci_try_reset_function()`. That remains important because removal can hold the device mutex while waiting for the worker's DRM critical section.

I found no new lock cycle from the probe reset on the stated laptop configuration.

The reported reset-method ordering `af_flr pm` also supports the intended recovery strategy. The PCI core controls method selection and fallback. A successful return does not independently identify which method actually succeeded.

### 3.5 DRM registration failure

The registration change removes the previous driver-created window in which successful registration could be followed by allocation failure.

There is a subtle distinction here. DRM registration itself can expose a render minor before completing every internal registration operation.

The current upstream implementation explicitly handles this possibility through `drm_dev_synchronize_unplug()` on the registration-error path. This synchronizes outstanding `drm_dev_enter()` sections and prevents subsequent hardware entry.

See [DRM registration and failure unwinding](https://raw.githubusercontent.com/torvalds/linux/master/drivers/gpu/drm/drm_drv.c).

The scoring worker correctly enters the DRM critical section before accessing hardware.

I accept M6 against that implementation. The installed headers alone cannot establish the exact internal registration-error implementation in Nobara's build.

### 3.6 Removal while requests or files remain open

The ordinary sequence is credible:

1. Restore runtime-PM ownership.
2. Unplug the DRM device.
3. Wait for outstanding DRM hardware-access sections.
4. Flush queued work.
5. Clear bus mastering.
6. Examine pending transactions.
7. Attempt reset if recovery remains outstanding.
8. Allow managed teardown.

A queued scoring worker that starts after unplug fails `drm_dev_enter()` and avoids hardware access.

The DRM-managed workqueue can survive PCI removal while an open file holds the DRM device alive. This is consistent with the request and GEM cleanup work remaining software-only after unplug.

The revised `gna_wait_ioctl()` also serializes final cancellation and list removal through `gna_request_cancel()`. I found no new double put from that change.

## 4. Nice-to-have findings

### N1. Set bus mastering explicitly off before the probe reset

**Function:** `gna_pci_probe()`

**Sequence:** Firmware, an earlier driver or an unusual prior recovery leaves the PCI command register with bus mastering enabled. Probe enables the device and proceeds to a reset that saves and restores PCI state.

**Consequence:** The statement that memory access is enabled only after successful reset is stronger than the code establishes. The reset helper restores saved configuration.

**Smallest fix:** Call `pci_clear_master(pcidev)` immediately after successful PCI enablement and before the reset. Retain the existing `pci_set_master()` after successful reset.

The previous driver's normal failed-recovery path already clears mastering, which reduces the concern on the expected rebind path.

**Class: Nice to have.** I would include this inexpensive change alongside the required fixes.

### N2. Retained GEM mappings cannot be reclaimed after successful removal recovery

**Functions:** `gna_request_process()`, `gna_pci_remove()`

**Sequence:** Worker reset fails, extra GEM references are acquired, and the request releases its buffer list. Removal later succeeds in resetting the function and clears `broken`.

**Consequence:** Coherent allocations can now be freed, but the extra GEM references and their streaming mappings have no retained recovery list from which to release them.

This can happen when the worker's try-reset fails merely because removal already owns the device mutex.

**Smallest fix:** Retain a device-owned list of quarantined object references. After successful removal reset, release their SGT mappings and references. Keep them retained only when the terminal reset fails.

The existing choice favors containment over reclamation. It is conservative for a single supervised test, but repeated failed recovery and rebinding could accumulate substantial memory.

**Class: Nice to have.**

### N3. Validate page count as well as scatter-list exhaustion

**Function:** `gna_mmu_add()`

**Sequence:** A nonempty SGT contains fewer DMA pages than the GEM object's advertised page count. The iteration reaches the end of its segments and takes the `filled` path.

**Consequence:** The current check detects exhaustion of the hardware address space with source data remaining. It does not independently establish that the source represented the entire expected GEM object.

The ordinary DRM shmem helper should provide a complete mapping, so I do not consider this a demonstrated failure of the current normal path.

**Smallest fix:** Count inserted pages and compare against `drmshmemo->base.size >> PAGE_SHIFT`. Reject unexpected segment alignment or length if supporting additional mapping providers later.

**Class: Nice to have.**

### N4. Use the exported shmem SGT cleanup helper where appropriate

**Function:** `gna_gem_object_put_pages_sgt()`

The installed `Module.symvers` confirms that `__drm_gem_shmem_free_sgt_locked` is GPL-exported on this kernel.

**Sequence:** A future kernel changes cached SGT cleanup details while the driver continues duplicating the old implementation manually.

**Consequence:** The manually maintained cleanup can diverge from shmem ownership conventions.

**Smallest fix:** Check the exact target implementation of the helper and use it under the reservation lock where its contract matches the current mapping ownership. Preserve the separate page-reference release if required by that implementation.

I would not change a currently balanced path without confirming those semantics.

**Class: Nice to have.**

### N5. Request-ID wraparound is still implicit

**Function:** `gna_request_create()`

**Sequence:** The 64-bit atomic counter eventually wraps and returns zero.

**Consequence:** The identifier convention becomes ambiguous if zero is treated as a sentinel elsewhere. Practical occurrence on this laptop is negligible.

**Smallest fix:** Document the wraparound behavior or skip zero.

**Class: Nice to have.**

### N6. The recovery timeout does not bound the complete recovery duration

**Functions:** `gna_request_process()`, `gna_quiesce()`

**Sequence:** The ten-second completion wait expires, followed by pending-transaction handling, reset delays and PCI state restoration.

**Consequence:** Close, removal or system freezing can take longer than ten seconds. The comment comparing the timeout directly with the system sleep timeout overstates the guarantee.

**Smallest fix:** Describe ten seconds as the scoring wait timeout. Measure total recovery latency during supervised testing.

**Class: Nice to have.**

## 5. Previous nice-to-have checklist

| Item | Result |
|---|---|
| Require final completion status | Implemented |
| Set `dev_busy` immediately before starting hardware | Implemented |
| Explain asynchronous GEM handle deletion | Implemented |
| Document or reserve request-ID wraparound | Outstanding |
| Propagate MMU population errors | Implemented, with N3 qualification |
| Accept only 1, 2, 4 and 8-byte patch widths | Implemented |
| Update autosuspend timestamp at completion | Implemented |
| Restrict interrupts to MSI/MSI-X | Implemented |
| Handle worker resume failure | Implemented |
| Handle removal resume failure | Improved |
| Reduce scoring timeout to ten seconds | Implemented |
| Examine AF transaction-pending status | Implemented |

The removal comment referring to reliance on a `drmm` unregister action is now historical. I would simplify it during cleanup.

## 6. Cannot be settled without Intel documentation or hardware

These remain genuine uncertainties after the software fixes.

| Function or subsystem | Concrete uncertainty | Consequence and smallest resolution |
|---|---|---|
| `gna_quiesce()` | A successful status, completion clearance and AF TP clearance are observed. Does this establish complete DMA retirement? | A late device write could affect a reused mapping. Obtain the hardware ordering guarantee or validate the supported completion sequence on hardware. |
| `gna_pci_idle()` | AF TP becomes clear while accelerator-specific internal work may still exist. | PCI transaction status alone cannot establish every internal engine condition. Confirm the GNA completion contract. |
| `gna_pci_reset()` | PCI reports successful AF FLR or PM reset. | Device-specific state may require initialization beyond PCI configuration restoration. Validate the first request following reset. |
| `gna_interrupt()` | A reset or resume occurs before the next request. | Interrupt routing or device interrupt state might fail to resume correctly. Observe MSI counters and completion latency. |
| `gna_runtime_suspend()` and `gna_runtime_resume()` | The device enters a low-power state and returns. | The callbacks read a register but perform no explicit engine restoration. Test repeated idle/resume cycles. |
| System sleep | The freezable queue drains before sleep. | Software ordering does not establish hardware-state restoration. Test system sleep separately. |
| Terminal failed reset and IOMMU lifetime | The driver retains DMA allocations across unbind. | Retained allocations alone do not guarantee permanent preservation of the original IOMMU domain or IOVA assignments. Confirm platform containment behavior. |
| DMA width outside the specified laptop configuration | The driver chooses 44 bits without an active IOMMU. | The representation supports 44 bits, but the hardware limit remains unverified. Keep initial testing on the specified IOMMU configuration. |

The active DMA-FQ domain is valuable protection. Its deferred invalidation behavior also means that absence of an immediate IOMMU fault is insufficient evidence that every device transaction finished at the intended time.

The reported absence of an upstream bridge removes one complication from reset locking. It also leaves fewer independent recovery options if the function itself cannot be reset.

## 7. Supervised first-load plan

After correcting F1–F3, I would proceed in stages with the owner physically present.

### Stage 1 — Establish a baseline

Before loading:

- Save outstanding work.
- Keep the laptop on external power.
- Confirm the running kernel and module version match.
- Record the PCI command register, power state, reset methods and driver binding.
- Record the existing MSI interrupt counters and kernel log.
- Confirm IOMMU translation remains active.
- Have a recovery boot option available.

Avoid starting GNA userspace applications automatically.

### Stage 2 — Load without submitting work

Watch the live kernel log during the initial load.

In particular, look for:

- Function-reset failure.
- PCI configuration-access warnings.
- Lockdep reports, if enabled.
- MSI allocation or registration failures.
- DMA or IOMMU errors.
- DRM registration errors.
- Unexpected interrupt activity without a submitted request.

Confirm that the expected DRM nodes appear and that the device has the expected PCI binding.

**Stop at the first warning indicating a locking, DMA, reset or resource-lifetime problem.**

### Stage 3 — Exercise unloaded-to-loaded lifecycle

Before giving the accelerator any inference workload:

1. Open the DRM device.
2. Read the supported parameters.
3. Close the file.
4. Remove the module normally.
5. Inspect the kernel log.
6. Reload once.

This tests a significant portion of the newly changed code without initiating score DMA. It is particularly relevant to F1, managed-resource ordering, reset from probe and PM accounting.

### Stage 4 — Test memory operations

Create a small GEM object, map it, verify CPU access, release the handle and close the file.

Repeat with several ordinary object sizes.

Watch memory usage, DRM warnings and workqueue diagnostics.

### Stage 5 — Submit one known-good inference

Use a small previously validated workload with an independently known output.

Check, in order:

1. Submission succeeds.
2. The expected MSI counter increases.
3. WAIT completes promptly.
4. Hardware status indicates completion.
5. Output matches the known result.
6. No reset warning appears.
7. No DMA remapping fault appears during or after completion.

A correct result accompanied by a recovery reset should still be treated as a failed initial validation.

### Stage 6 — Exercise reuse and runtime PM

Run several sequential requests, first with the same buffers and then with fresh buffers.

Afterwards, allow the device to remain idle beyond its autosuspend delay. Check the actual runtime status and issue another known-good request.

Watch for:

- Missing interrupts after resume.
- First-request failures after idle.
- Unexpectedly increasing request latency.
- Incorrect results with reused buffers.
- Persistent runtime-PM activity.
- IOMMU faults or accumulating memory usage.

### Stage 7 — Test removal and sleep separately

Only after ordinary inference and runtime PM are stable:

- Test close with outstanding ordinary work.
- Test idle removal with an open DRM file.
- Test ordinary removal after processing work.
- Test a system suspend/resume cycle with the accelerator idle.

I would leave deliberate hardware timeout and reset-failure testing for a separate session. Those paths have the highest potential to require a reboot or leave deliberately retained allocations.

### If terminal recovery fails

If the driver reports that hardware did not stop and buffers remain mapped:

1. Stop submitting work.
2. Preserve the kernel log and PCI status.
3. Avoid repeated unload/reload attempts.
4. Avoid system suspend.
5. Perform an orderly shutdown when practical.

A complete power cycle may be necessary if the integrated function remains unresponsive.

## 8. Remaining risk assessment

Even after the software corrections, a supervised load still carries some risk.

| Risk | Most relevant stage |
|---|---|
| Failed AF reset or unusable function | Initial probe |
| PCI or MSI teardown warning | First removal |
| Runtime-PM malfunction | Idle and resume |
| Missed interrupt or ten-second wait | First inference |
| Incorrect output from incomplete hardware initialization | First inference or post-reset operation |
| Late DMA or IOMMU fault | Completion and buffer reuse |
| Retained memory following failed recovery | Exceptional recovery |
| System hang requiring reboot | Hardware reset, DMA failure or sleep transition |

The warning-free `W=1` build is useful evidence of source and header compatibility. It cannot resolve these lifecycle and hardware questions.

## 9. Final assessment

The fourth round is materially closer to first-load readiness. I accept the ordinary MMU allocation unwind, partial DMA mapping cleanup, reset locking on the specified laptop, GEM constructor correction, DMA mask selection, two-pass CPU preparation and PM reference accounting.

I would request three narrowly scoped corrections:

1. Remove duplicate managed MSI-vector cleanup.
2. Prevent successful WAIT results when hardware quiescence failed.
3. Keep terminally broken hardware out of ordinary runtime autosuspend until removal recovery.

I would also explicitly clear bus mastering before the probe reset while making those changes.

The remaining concerns are **not exclusively documentation or hardware questions yet**. Once the three software findings are resolved, the principal outstanding uncertainties should be the accelerator's actual completion, reset and power-management behavior.

VERDICT: changes required.