# GNA driver review — round five

Reviewed the uncommitted changes under `patches/gna`, the current sources, the fourth review and the installed Linux 7.3.8 headers. Target is the owner's `8086:9a11` laptop. Everything was read-only. I did not build or load the driver.

**No remaining must-fix findings for a supervised first load.**

## 1. Verification of the six corrections

| Finding | Assessment |
|---|---|
| F1 — IRQ vector cleanup | **Resolved.** PCI owns managed vector cleanup. The driver's duplicate cleanup is gone. |
| F2 — Failed quiescence reporting success | **Resolved.** Both successful recovery reset and failed recovery override an otherwise successful status with `-EIO`. Existing errors are preserved. |
| F3 — Runtime PM while broken | **Resolved for containment.** The worker retains its reference. Successful removal recovery releases it exactly once. One exceptional accounting issue remains below. |
| N1 — Bus mastering before probe reset | **Resolved.** `pci_clear_master()` precedes reset, and `pci_set_master()` follows successful reset. |
| N2 — Retained GEM mappings | **Resolved.** Ownership transfers to the device and successful removal recovery releases the mappings and references. |
| N3 — MMU page count | **Resolved.** The inserted page count is checked against the complete GEM object size, alongside the scatter-list exhaustion checks. |

## 2. New recovery paths

I found no locking, double-release or premature-release problem in `gna_request_release_stuck()`.

| Path | Assessment |
|---|---|
| Worker fails reset | Buffer pointer and count transfer together. The request relinquishes both before zombie cleanup. |
| Zombie cleanup after transfer | Zero iterations and `kvfree(NULL)`. Subsequent request destruction is harmless. |
| GEM deletion work after transfer | The request has zero buffers. Device-owned GEM references preserve object lifetime independently. |
| Further queued requests | The ordered worker observes `broken` and exits before acquiring PM or touching hardware. |
| Removal after worker failure | DRM unplug and workqueue flushing precede recovery and reclamation. |
| Successful removal reset | Each SGT is released under its reservation lock, followed by the GEM reference release outside that lock. |
| `broken` set exclusively by removal | The zero-initialized stuck pointer and count prevent both object cleanup and an unmatched PM put. Successful reset clears `broken`. |
| Removal reset fails | Coherent allocations and stuck mappings remain retained as intended. |

The existing GEM lookup references are sufficient for the ownership transfer. Additional `drm_gem_object_get()` calls would introduce a leak.

I found no new lock-order cycle involving the PCI device mutex, `reqlist_lock`, or GEM reservation locks.

## 3. Remaining software finding

### N7. Terminal removal failure leaves a runtime-PM reference across rebind

**Class — Nice to have.**

**Locations:** `gna_request.c:180–181,250–258`, `gna_pci.c:213–216`, `gna_device.c:121–127`.

**Sequence**

1. A scoring request acquires its runtime-PM reference.
2. Worker recovery fails and intentionally retains that reference.
3. Removal restores its own PM reference and forbids runtime PM.
4. The removal reset also fails.
5. `gna_request_release_stuck()` is skipped, including its conditional `pm_runtime_put_noidle()`.
6. The driver unbinds. A later probe of the same PCI device succeeds.

**Consequence**

The old request's extra usage reference survives on the PCI device. The newly bound driver has no record of that reference and cannot balance it. Runtime autosuspend can remain inhibited until the device is recreated or the machine reboots.

This is separate from the deliberate retention of DMA-accessible memory.

**Smallest fix**

Move the conditional release of the worker's PM reference into `gna_pci_remove()`, independently of whether the final reset succeeds. Perform it after the final reset attempt while removal still owns its PM reference and runtime PM remains forbidden.

Keep buffer reclamation and clearing `broken` conditional on successful reset.

The installed 7.3.8 implementation of `pm_runtime_put_noidle()` decrements the usage count without initiating suspension.

I would leave this as a nice-to-have for the specified supervised session, where terminal recovery failure already warrants stopping testing and rebooting before another bind.

## 4. Remaining hardware uncertainties

**Class — Only Intel documentation or hardware can answer.**

| Sequence | Possible consequence | Smallest resolution |
|---|---|---|
| Successful completion, abort acknowledgement and AF transaction-pending clearance, followed by unmapping | Device-specific DMA retirement might require an additional condition. | Confirm Intel's completion ordering guarantee or validate with supervised hardware testing. |
| Successful PCI function reset followed by another inference | Accelerator-specific state or interrupt delivery might require reinitialization. | Verify a known-good inference and MSI delivery after reset. |
| Runtime suspend followed by resume and inference | Device state might not be restored completely. | Exercise repeated idle/resume cycles with known outputs. |
| Both recovery resets fail, followed by unbind | Retaining allocations cannot independently guarantee preservation of IOMMU translations. | Establish platform-specific containment guarantees. Avoid rebinding during that failed session. |

## 5. Final assessment

All six requested corrections are present and internally consistent on their intended paths. The new stuck-buffer ownership model survives request destruction, file closure and successful removal recovery.

The remaining PM accounting issue requires two consecutive recovery failures and a subsequent rebind. It does not justify withholding the supervised first load.

I would proceed with the staged testing described in round four, beginning with load and clean removal before submitting any inference. A terminal recovery failure should end the session.

VERDICT: acceptable for a supervised first load with the owner present