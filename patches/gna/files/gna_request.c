// SPDX-License-Identifier: GPL-2.0-only
// Copyright(c) 2017-2022 Intel Corporation

#include <drm/drm_file.h>
#include <drm/drm_gem.h>
#include <drm/drm_gem_shmem_helper.h>

#include <drm/drm_drv.h>
#include <linux/pci.h>
#include <linux/atomic.h>
#include <linux/device.h>
#include <linux/kernel.h>
#include <linux/list.h>
#include <linux/log2.h>
#include <linux/math.h>
#include <linux/mutex.h>
#include <linux/pm_runtime.h>
#include <linux/slab.h>
#include <linux/timekeeping.h>
#include <linux/uaccess.h>

#include "gna_device.h"
#include "gna_hw.h"
#include "gna_mem.h"
#include "gna_pci.h"
#include "gna_request.h"
#include "gna_score.h"

int gna_validate_score_config(struct gna_compute_cfg *compute_cfg,
			struct gna_device *gna_priv)
{
	size_t buffers_size;

	if (compute_cfg->gna_mode > GNA_MODE_XNN) {
		dev_dbg(gna_dev(gna_priv), "invalid mode: %d\n", compute_cfg->gna_mode);
		return -EINVAL;
	}

	if (compute_cfg->layer_count > gna_priv->info.max_layer_count) {
		dev_dbg(gna_dev(gna_priv), "max layer count exceeded: %u > %u\n",
			compute_cfg->layer_count, gna_priv->info.max_layer_count);
		return -EINVAL;
	}

	if (compute_cfg->buffer_count == 0) {
		dev_dbg(gna_dev(gna_priv), "no buffers\n");
		return -EINVAL;
	}

	buffers_size = sizeof(struct gna_buffer) * compute_cfg->buffer_count;
	if (!access_ok(u64_to_user_ptr(compute_cfg->buffers_ptr), buffers_size))
		return -EACCES;

	return 0;
}

static void gna_request_update_status(struct gna_request *score_request)
{
	struct gna_device *gna_priv = to_gna_device(score_request->drm_f->minor->dev);
	/* The gna_priv's hw_status should be updated first */
	u32 hw_status = gna_priv->hw_status;
	u32 stall_cycles;
	u32 total_cycles;

	/* Technically, the time stamp can be a bit later than
	 * when the hw actually completed scoring. Here we just
	 * do our best in a deferred work, unless we want to
	 * tax isr for a more accurate record.
	 */
	score_request->drv_perf.hw_completed = ktime_get_ns();

	score_request->hw_status = hw_status;

	score_request->status = gna_parse_hw_status(gna_priv, hw_status);

	if (gna_hw_perf_enabled(gna_priv)) {
		if (hw_status & GNA_STS_STATISTICS_VALID) {
			total_cycles = gna_reg_read(gna_priv, GNA_MMIO_PTC);
			stall_cycles = gna_reg_read(gna_priv, GNA_MMIO_PSC);
			score_request->hw_perf.total = total_cycles;
			score_request->hw_perf.stall = stall_cycles;
		} else
			dev_warn(gna_dev(gna_priv), "GNA statistics missing\n");
	}
	if (unlikely(hw_status & GNA_ERROR))
		gna_print_error_status(gna_priv, hw_status);
}

static void gna_request_make_zombie(struct gna_request *score_request)
{
	int i;

	for (i = 0; i < score_request->buffer_count; i++) {
		kvfree((void *)(uintptr_t)score_request->buffer_list[i].gna.patches_ptr);
		drm_gem_object_put(&score_request->buffer_list[i].gem->base.base);
	}
	kvfree(score_request->buffer_list);
	score_request->buffer_list = NULL;
	score_request->buffer_count = 0;
}

/* state is written last and read first: whoever sees DONE sees the results too */
static void gna_request_done(struct gna_request *req)
{
	smp_store_release(&req->state, DONE);
	wake_up_interruptible_all(&req->waitq);
}

void gna_request_cancel(struct gna_device *gna_priv, struct gna_request *req)
{
	lockdep_assert_held(&gna_priv->reqlist_lock);

	list_del_init(&req->node);
	if (cancel_work_sync(&req->work)) {
		/* It will never run: do what the work would have done at its end. */
		req->status = -ECANCELED;
		atomic_dec(&gna_priv->enqueued_requests);
		gna_request_done(req);
		kref_put(&req->refcount, gna_request_release);
	}
	kref_put(&req->refcount, gna_request_release);
}

static bool gna_hw_finished(struct gna_device *gna_priv)
{
	return !READ_ONCE(gna_priv->dev_busy) &&
		(gna_reg_read(gna_priv, GNA_MMIO_STS) & (GNA_STS_SCORE_COMPLETED | GNA_ERROR));
}

/*
 * True when the hardware is certain not to touch memory any more, so that the
 * buffers may be unmapped.
 *
 * Only a request that reported completion without any error is believed, was
 * then cleared the way Intel's driver does it, and has no transaction pending
 * by the PCI capability of the device. The abort bit proves nothing
 * after a timeout: it is acknowledged by SCORE_COMPLETED being 0, and after a
 * timeout that is 0 anyway. The original driver took this for a yes. It is the
 * hardware equivalent of asking an empty room whether everybody has left.
 *
 * In all other cases the rules of PCI are used, which do not depend on
 * undocumented registers: without bus mastering a function may not start memory
 * requests, and a function level reset ends everything it was doing. (GNA of
 * Tiger Lake offers FLR in its Advanced Features capability.)
 */
static bool gna_quiesce(struct gna_device *gna_priv, bool finished, int *status)
{
	struct pci_dev *pcidev = to_pci_dev(gna_dev(gna_priv));
	int ret;

	if (finished && (gna_priv->hw_status & GNA_STS_SCORE_COMPLETED) && !(gna_priv->hw_status & GNA_ERROR) &&
	    !gna_abort_hw(gna_priv) && gna_pci_idle(pcidev))
		return true;

	pci_clear_master(pcidev);

	/* try: remove() holds the device lock while it waits for us */
	ret = pci_try_reset_function(pcidev);
	if (ret) {
		dev_err(gna_dev(gna_priv), "hardware did not stop and the reset failed (%d): device disabled, its buffers stay mapped\n", ret);
		return false;
	}

	dev_warn(gna_dev(gna_priv), "hardware was reset\n");
	pci_set_master(pcidev);
	if (!*status)
		*status = -EIO;	/* whoever has to be thrown out has not finished properly */
	return true;
}

void gna_request_release_stuck(struct gna_device *gna_priv)
{
	u64 i;

	for (i = 0; i < gna_priv->stuck_count; i++) {
		gna_gem_object_put_pages_sgt(gna_priv->stuck_buffers[i].gem);
		kvfree((void *)(uintptr_t)gna_priv->stuck_buffers[i].gna.patches_ptr);
		drm_gem_object_put(&gna_priv->stuck_buffers[i].gem->base.base);
	}
	if (gna_priv->stuck_buffers)
		pm_runtime_put_noidle(gna_dev(gna_priv));	/* remove() has one of its own */
	kvfree(gna_priv->stuck_buffers);
	gna_priv->stuck_buffers = NULL;
	gna_priv->stuck_count = 0;
	gna_priv->broken = false;
}

static void gna_request_process(struct work_struct *work)
{
	struct gna_buffer_with_object *buffer;
	struct gna_request *score_request;
	struct gna_device *gna_priv;
	bool finished;
	int ret, idx;
	u64 i;

	score_request = container_of(work, struct gna_request, work);
	gna_priv = to_gna_device(score_request->drm_f->minor->dev);

	WRITE_ONCE(score_request->state, ACTIVE);

	score_request->drv_perf.pre_processing = ktime_get_ns();

	/* No register access once the PCI device is gone: remove() waits for this section. */
	if (!drm_dev_enter(&gna_priv->drm, &idx)) {
		score_request->status = -ENODEV;
		goto tail;
	}

	if (gna_priv->broken) {
		score_request->status = -EIO;
		goto exit;
	}

	ret = pm_runtime_resume_and_get(gna_dev(gna_priv));
	if (ret < 0) {
		dev_warn(gna_dev(gna_priv), "device does not wake up: %d\n", ret);
		score_request->status = -ENODEV;
		goto exit;
	}

	ret = gna_score(score_request);
	if (ret) {
		/* The hardware was not started, but some buffers may be mapped already. */
		score_request->status = ret;
		goto unmap;
	}

	score_request->drv_perf.processing = ktime_get_ns();

	finished = wait_event_timeout(gna_priv->dev_busy_waitq,
			gna_hw_finished(gna_priv), gna_priv->recovery_timeout_jiffies);

	if (!finished)
		dev_warn(gna_dev(gna_priv), "hardware timeout occurred\n");

	gna_priv->hw_status = gna_reg_read(gna_priv, GNA_MMIO_STS);

	gna_request_update_status(score_request);
	if (!finished)
		score_request->status = -ETIMEDOUT;

	if (!gna_quiesce(gna_priv, finished, &score_request->status)) {
		/*
		 * Bus mastering is off and stays off. In case the hardware does not
		 * care, its page tables and these buffers stay as they are until
		 * remove() manages a reset, or for ever: a leak of some megabytes is a bargain compared with an accelerator
		 * that writes into memory which belongs to somebody else by now.
		 */
		gna_priv->broken = true;
		if (!score_request->status)
			score_request->status = -EIO;	/* it said it was done. It also said it would stop. */
		gna_priv->stuck_buffers = score_request->buffer_list;
		gna_priv->stuck_count = score_request->buffer_count;
		score_request->buffer_list = NULL;
		score_request->buffer_count = 0;
		/* It keeps its runtime PM reference: no change of power state in an unknown state. */
		goto exit;
	}

unmap:
	pm_runtime_put_autosuspend(gna_dev(gna_priv));
	gna_mmu_clear(gna_priv);

	for (i = 0, buffer = score_request->buffer_list; i < score_request->buffer_count; i++, buffer++)
		gna_gem_object_put_pages_sgt(buffer->gem);

exit:
	drm_dev_exit(idx);
tail:
	score_request->drv_perf.completion = ktime_get_ns();
	gna_request_make_zombie(score_request);

	atomic_dec(&gna_priv->enqueued_requests);
	gna_request_done(score_request);
	kref_put(&score_request->refcount, gna_request_release); /* the reference of the work */
}

static struct gna_request *gna_request_create(struct drm_file *file,
				       struct gna_compute_cfg *compute_cfg)
{

	struct gna_device *gna_priv = file->driver_priv;
	struct gna_request *score_request;

	if (IS_ERR(gna_priv))
		return NULL;

	score_request = kzalloc(sizeof(*score_request), GFP_KERNEL);
	if (!score_request)
		return NULL;
	kref_init(&score_request->refcount);

	dev_dbg(gna_dev(gna_priv), "labase: %d, lacount: %d\n",
		compute_cfg->layer_base, compute_cfg->layer_count);

	score_request->request_id = atomic64_inc_return(&gna_priv->request_count);
	score_request->compute_cfg = *compute_cfg;
	score_request->drm_f = file;
	score_request->state = NEW;
	init_waitqueue_head(&score_request->waitq);
	INIT_WORK(&score_request->work, gna_request_process);
	INIT_LIST_HEAD(&score_request->node);

	return score_request;
}

/* Upper bounds for user-controlled counts (they size kernel allocations). */
#define GNA_MAX_REQUEST_BUFFERS	4096
#define GNA_MAX_BUFFER_PATCHES	(1U << 20)

/*
 * returns true if [inner_offset, inner_size) is embraced by [0, outer_size). False otherwise.
 */
static bool gna_validate_ranges(u64 outer_size, u64 inner_offset, u64 inner_size)
{
	return inner_offset < outer_size &&
		inner_size <= (outer_size - inner_offset);
}

static int gna_validate_patches(struct gna_device *gna_priv, __u64 buffer_size,
				struct gna_memory_patch *patches, u64 count)
{
	u64 idx;

	for (idx = 0; idx < count; ++idx) {
		if (patches[idx].size > 8 || !is_power_of_2(patches[idx].size)) {
			dev_dbg(gna_dev(gna_priv), "invalid patch size: %llu\n", patches[idx].size);
			return -EINVAL;
		}

		if (!gna_validate_ranges(buffer_size, patches[idx].offset, patches[idx].size)) {
			dev_dbg(gna_dev(gna_priv),
				"patch out of bounds. buffer size: %llu, patch offset/size:%llu/%llu\n",
				buffer_size, patches[idx].offset, patches[idx].size);
			return -EINVAL;
		}
	}

	return 0;
}

static int gna_buffer_fill_patches(struct gna_buffer *buffer, struct gna_device *gna_priv)
{
	__u64 patches_user = buffer->patches_ptr;
	struct gna_memory_patch *patches;
	/* At this point, the buffer points to a memory region in kernel space where the copied
	 * patches_ptr also lives, but the value of it is still an address from user space. This
	 * function will set patches_ptr to either an address in kernel space or null before it
	 * exits.
	 */
	u64 patch_count;
	int ret;

	buffer->patches_ptr = 0;
	patch_count = buffer->patch_count;
	if (!patch_count)
		return 0;
	if (patch_count > GNA_MAX_BUFFER_PATCHES)
		return -EINVAL;

	patches = kvmalloc_array(patch_count, sizeof(struct gna_memory_patch), GFP_KERNEL);
	if (!patches)
		return -ENOMEM;

	if (copy_from_user(patches, u64_to_user_ptr(patches_user),
				sizeof(struct gna_memory_patch) * patch_count)) {
		ret = -EFAULT;
		goto err_fill_patches;
	}

	ret = gna_validate_patches(gna_priv, buffer->size, patches, patch_count);
	if (ret) {
		dev_dbg(gna_dev(gna_priv), "buffer %p: patches' validation failed\n", buffer);
		goto err_fill_patches;
	}

	buffer->patches_ptr = (uintptr_t)patches;

	return 0;

err_fill_patches:
	kvfree(patches);
	return ret;
}

static int gna_request_fill_buffers(struct gna_request *score_request,
				    struct gna_compute_cfg *compute_cfg)
{
	struct gna_buffer_with_object *buffer_list;
	struct gna_buffer_with_object *buffer;
	struct gna_buffer *cfg_buffers;
	struct drm_gem_object *drmgemo;
	struct gna_device *gna_priv;
	u64 buffers_total_size = 0;
	size_t gem_obj_size;
	u64 buffer_count;
	u32 handle;
	u64 i, j;
	int ret;


	gna_priv = to_gna_device(score_request->drm_f->minor->dev);

	buffer_count = compute_cfg->buffer_count;
	if (buffer_count > GNA_MAX_REQUEST_BUFFERS)
		return -EINVAL;
	buffer_list = kvcalloc(buffer_count, sizeof(*buffer_list), GFP_KERNEL);
	if (!buffer_list)
		return -ENOMEM;

	cfg_buffers = u64_to_user_ptr(compute_cfg->buffers_ptr);
	for (i = 0; i < buffer_count; ++i) {
		if (copy_from_user(&buffer_list[i].gna, cfg_buffers+i,
					sizeof(struct gna_buffer))) {
			ret = -EFAULT;
			goto err_free_buffers;
		}
		buffer_list[i].gem = NULL;
	}

	for (i = 0; i < buffer_count; i++) {
		buffer = &buffer_list[i];
		handle = buffer->gna.handle;

		if (buffer->gna.offset != 0) {
			dev_dbg(gna_dev(gna_priv), "buffer->offset = %llu for handle %u in score config\n",
				buffer->gna.offset, buffer->gna.handle);
			ret = -EINVAL;
			goto err_zero_patch_user_ptr;
		}

		for (j = 0; j < i; j++) {
			if (buffer_list[j].gna.handle == handle) {
				dev_dbg(gna_dev(gna_priv),
					"doubled memory id in score config; id:%u\n", handle);
				ret = -EINVAL;
				goto err_zero_patch_user_ptr;
			}
		}

		drmgemo = drm_gem_object_lookup(score_request->drm_f, handle);

		if (!drmgemo) {
			dev_dbg(gna_dev(gna_priv), "memory object %u not found\n", handle);
			ret = -EINVAL;
			goto err_zero_patch_user_ptr;
		}

		// we are still in sys call context, but prior request is enqueued.
		// request may slip into queue while some gna_gem_object being deleted
		// border case + not too much harm.
		buffer->gem = to_gna_gem_obj(to_drm_gem_shmem_obj(drmgemo));

		gem_obj_size = drmgemo->size;

		/* The whole object is mapped, whatever size the caller claims to use. */
		buffers_total_size += gem_obj_size;
		if (gem_obj_size > gna_priv->info.max_hw_mem ||
		    buffers_total_size > gna_priv->info.max_hw_mem) {
			dev_dbg(gna_dev(gna_priv), "total size of the buffers is too big\n");
			ret = -EINVAL;
			goto err_zero_patch_user_ptr;
		}

		if (!gna_validate_ranges(gem_obj_size, 0, buffer->gna.size)) {
			dev_dbg(gna_dev(gna_priv),
				"buffer out of bounds. mo size: %zu, buffer size:%llu\n",
				gem_obj_size, buffer->gna.size);
			ret = -EINVAL;
			goto err_zero_patch_user_ptr;
		}

		ret = gna_buffer_fill_patches(&buffer->gna, gna_priv);
		if (ret)
			goto err_free_patches;
	}

	score_request->buffer_list = buffer_list;
	score_request->buffer_count = buffer_count;

	return 0;

err_zero_patch_user_ptr:
	/* patches_ptr may still hold an address in userspace.
	 * Don't pass it to kvfree().
	 */
	buffer->gna.patches_ptr = 0;

err_free_patches:
	/* patches_ptr of each processed buffer should be either
	 * null or pointing to an allocated memory block in the
	 * kernel at this point.
	 */
	for (j = 0; j <= i; j++) {
		kvfree((void *)(uintptr_t)buffer_list[j].gna.patches_ptr);
		/* the buffer that failed the lookup (or an earlier check) has no object yet */
		if (buffer_list[j].gem)
			drm_gem_object_put(&buffer_list[j].gem->base.base);
	}

err_free_buffers:
	kvfree(buffer_list);
	return ret;
}

int gna_enqueue_request(struct gna_compute_cfg *compute_cfg,
			struct drm_file *file, u64 *request_id)
{
	bool is_qos = !!(compute_cfg->flags & GNA_FLAG_SCORE_QOS);
	struct gna_device *gna_priv = file->driver_priv;
	struct gna_request *score_request;
	u64 pos_in_queue;
	int ret;

	pos_in_queue = atomic_inc_return(&gna_priv->enqueued_requests);
	if (is_qos && pos_in_queue != 1) {
		ret = -EBUSY;
		goto ERR_UNQUEUE_REQUEST;
	}

	score_request = gna_request_create(file, compute_cfg);
	if (!score_request) {
		ret = -ENOMEM;
		goto ERR_UNQUEUE_REQUEST;
	}

	ret = gna_request_fill_buffers(score_request, compute_cfg);
	if (ret) {
		kref_put(&score_request->refcount, gna_request_release);
		goto ERR_UNQUEUE_REQUEST;
	}

	*request_id = score_request->request_id;

	/*
	 * One reference for the list, and the one from kref_init() goes to the
	 * work. Both steps under the lock: between them another thread could free
	 * a buffer, find this request, cancel a work that was not queued yet and
	 * leave us to queue a corpse.
	 */
	kref_get(&score_request->refcount);
	mutex_lock(&gna_priv->reqlist_lock);
	list_add_tail(&score_request->node, &gna_priv->request_list);
	queue_work(gna_priv->request_wq, &score_request->work);
	mutex_unlock(&gna_priv->reqlist_lock);

	return 0;

ERR_UNQUEUE_REQUEST:
	atomic_dec(&gna_priv->enqueued_requests);
	return ret;
}

void gna_request_release(struct kref *ref)
{
	struct gna_request *score_request =
		container_of(ref, struct gna_request, refcount);
	/* the last reference: nobody can be waiting */
	gna_request_make_zombie(score_request);
	kfree(score_request);
}
