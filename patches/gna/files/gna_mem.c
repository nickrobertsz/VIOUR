// SPDX-License-Identifier: GPL-2.0-only
// Copyright(c) 2017-2022 Intel Corporation

#include <linux/dma-resv.h>
#include <drm/drm_gem.h>
#include <drm/drm_gem_shmem_helper.h>
#include <drm/drm_managed.h>

#include <linux/atomic.h>
#include <linux/device.h>
#include <linux/dma-mapping.h>
#include <linux/kref.h>
#include <linux/list.h>
#include <linux/math.h>
#include <linux/mm.h>
#include <linux/mutex.h>
#include <linux/scatterlist.h>
#include <linux/slab.h>
#include <linux/string.h>
#include <linux/wait.h>
#include <linux/workqueue.h>

#include "gna_device.h"
#include "gna_gem.h"
#include "gna_mem.h"
#include "gna_request.h"

static void gna_mmu_set(struct gna_device *gna_priv)
{
	struct gna_mmu_object *mmu;
	dma_addr_t pagetable_dma;
	u32 *pgdirn;
	int i;

	mmu = &gna_priv->mmu;

	pgdirn = mmu->hwdesc->mmu.pagedir_n;

	for (i = 0; i < mmu->num_pagetables; i++) {
		pagetable_dma = mmu->pagetables_dma[i];
		pgdirn[i] = pagetable_dma >> PAGE_SHIFT;
	}

	for (; i < GNA_PGDIRN_LEN; i++)
		pgdirn[i] = GNA_PGDIR_INVALID;
}

/*
 * Not dmam_alloc_coherent(): managed memory is freed at unbind, whether the
 * hardware has finished with it or not. This one asks first.
 */
static void gna_mmu_fini(void *data)
{
	struct gna_device *gna_priv = data;
	struct gna_mmu_object *mmu = &gna_priv->mmu;
	int i;

	if (gna_priv->broken) {
		dev_err(gna_dev(gna_priv), "hardware never confirmed that it stopped: its page tables are left to it\n");
		return;
	}

	for (i = 0; mmu->pagetables && i < mmu->num_pagetables; i++)
		if (mmu->pagetables[i])
			dma_free_coherent(gna_dev(gna_priv), PAGE_SIZE, mmu->pagetables[i], mmu->pagetables_dma[i]);
	if (mmu->hwdesc)
		dma_free_coherent(gna_dev(gna_priv), round_up(gna_priv->info.desc_info.desc_size, PAGE_SIZE),
				  mmu->hwdesc, mmu->hwdesc_dma);
}

/* descriptor and page tables allocation */
int gna_mmu_init(struct gna_device *gna_priv)
{
	struct device *parent = gna_dev(gna_priv);
	struct gna_mmu_object *mmu;
	int desc_size;
	int ret;
	int i;

	if (gna_priv->info.num_pagetables > GNA_PGDIRN_LEN) {
		dev_dbg(gna_dev(gna_priv), "number of pagetables requested too large: %u\n", gna_priv->info.num_pagetables);
		return -EINVAL;
	}

	mmu = &gna_priv->mmu;

	desc_size = round_up(gna_priv->info.desc_info.desc_size, PAGE_SIZE);

	ret = devm_add_action(parent, gna_mmu_fini, gna_priv);
	if (ret)
		return ret;

	mmu->hwdesc = dma_alloc_coherent(parent, desc_size, &mmu->hwdesc_dma,
					GFP_KERNEL);
	if (!mmu->hwdesc)
		return -ENOMEM;

	mmu->num_pagetables = gna_priv->info.num_pagetables;

	mmu->pagetables_dma = drmm_kmalloc_array(&gna_priv->drm, mmu->num_pagetables, sizeof(*mmu->pagetables_dma),
						GFP_KERNEL);
	if (!mmu->pagetables_dma)
		return -ENOMEM;

	mmu->pagetables = drmm_kcalloc(&gna_priv->drm, mmu->num_pagetables, sizeof(*mmu->pagetables), GFP_KERNEL);

	if (!mmu->pagetables)
		return -ENOMEM;

	for (i = 0; i < mmu->num_pagetables; i++) {
		mmu->pagetables[i] = dma_alloc_coherent(parent, PAGE_SIZE,
							&mmu->pagetables_dma[i], GFP_KERNEL);
		if (!mmu->pagetables[i])
			return -ENOMEM;
	}

	gna_mmu_set(gna_priv);

	return 0;
}

int gna_mmu_add(struct gna_device *gna_priv, struct drm_gem_shmem_object *drmshmemo)
{
	struct gna_mmu_object *mmu;
	struct sg_table *sgt;
	struct scatterlist *sgl;
	dma_addr_t sg_page;
	u32 *pagetable;
	int sg_pages;
	size_t pages = 0;
	int ret = 0;
	int seg;
	int i;
	int j;

	mmu = &gna_priv->mmu;
	mutex_lock(&gna_priv->mmu_lock);

	/*
	 * dma_map_sgtable() may concatenate adjacent pages into a single DMA
	 * segment.  Only the first sgt->nents entries of the scatter list are
	 * valid then; the entries following them stay in the sg_next() chain
	 * with DMA_MAPPING_ERROR and zero length and must not be used.
	 */
	sgt = drmshmemo->sgt;
	if (!sgt || !sgt->sgl || !sgt->nents) {
		dev_warn(gna_dev(gna_priv), "empty scatter list in memory object\n");
		ret = -EIO;
		goto out;
	}

	seg = 0;
	sgl = sgt->sgl;
	sg_page = sg_dma_address(sgl);
	sg_pages = round_up(sg_dma_len(sgl), PAGE_SIZE) >> PAGE_SHIFT;

	for (i = mmu->filled_pts; i < mmu->num_pagetables; i++) {
		pagetable = mmu->pagetables[i];

		for (j = mmu->filled_pages; j < GNA_PT_LENGTH; j++) {
			while (sg_pages == 0) {
				if (++seg >= sgt->nents)
					goto filled;

				sgl = sg_next(sgl);
				sg_page = sg_dma_address(sgl);
				sg_pages = round_up(sg_dma_len(sgl), PAGE_SIZE)
					>> PAGE_SHIFT;
			}

			pagetable[j] = sg_page >> PAGE_SHIFT;
			sg_page += PAGE_SIZE;
			sg_pages--;
			pages++;
			mmu->filled_pages++;
		}

		mmu->filled_pages = 0;
		mmu->filled_pts++;
	}

filled:
	if (sg_pages > 0 || seg + 1 < sgt->nents || pages != drmshmemo->base.size >> PAGE_SHIFT) {
		dev_warn(gna_dev(gna_priv), "not all pages mapped\n");
		ret = -ENOSPC;
	}

	mmu->hwdesc->mmu.vamaxaddr =
		(mmu->filled_pts * PAGE_SIZE * GNA_PGDIR_ENTRIES) +
		(mmu->filled_pages * PAGE_SIZE) - 1;
	dev_dbg(gna_dev(gna_priv), "vamaxaddr: %u\n", mmu->hwdesc->mmu.vamaxaddr);

out:
	mutex_unlock(&gna_priv->mmu_lock);
	return ret;
}

void gna_mmu_clear(struct gna_device *gna_priv)
{
	struct gna_mmu_object *mmu;
	int i;

	mmu = &gna_priv->mmu;
	mutex_lock(&gna_priv->mmu_lock);

	for (i = 0; i < mmu->filled_pts; i++)
		memset(mmu->pagetables[i], 0, PAGE_SIZE);

	if (mmu->filled_pages > 0)
		memset(mmu->pagetables[mmu->filled_pts], 0, mmu->filled_pages * GNA_PT_ENTRY_SIZE);

	mmu->filled_pts = 0;
	mmu->filled_pages = 0;
	mmu->hwdesc->mmu.vamaxaddr = 0;

	mutex_unlock(&gna_priv->mmu_lock);
}

bool gna_gem_object_put_pages_sgt(struct gna_gem_object *gnagemo)
{
	struct drm_gem_shmem_object *shmem = &gnagemo->base;
	struct drm_gem_object *drmgemo = &shmem->base;

	/* Worker context: wait for the lock, a skipped unmap would stay mapped for the device. */
	dma_resv_lock(drmgemo->resv, NULL);

	if (shmem->sgt) {
		dma_unmap_sgtable(drmgemo->dev->dev, shmem->sgt,
				  DMA_BIDIRECTIONAL, 0);
		sg_free_table(shmem->sgt);
		kfree(shmem->sgt);
		shmem->sgt = NULL;
		/* balance the reference taken by drm_gem_shmem_get_pages_sgt() */
		drm_gem_shmem_put_pages_locked(shmem);
	}

	dma_resv_unlock(drmgemo->resv);

	return true;
}

/* Runs on the ordered workqueue, so no request is being processed and buffer_list stands still. */
static void gna_delete_score_requests(struct gna_gem_object *gnagemo, struct gna_device *gna_priv)
{
	struct gna_request *req, *temp_req;
	u64 i;

	mutex_lock(&gna_priv->reqlist_lock);

	list_for_each_entry_safe(req, temp_req, &gna_priv->request_list, node) {
		for (i = 0; i < req->buffer_count; ++i) {
			/* the object, not its handle: handles of different files are equal numbers */
			if (req->buffer_list[i].gem == gnagemo) {
				gna_request_cancel(gna_priv, req);
				break;
			}
		}
	}

	mutex_unlock(&gna_priv->reqlist_lock);
}

void gna_gem_obj_release_work(struct work_struct *work)
{
	struct gna_gem_object *gnagemo;

	gnagemo = container_of(work, struct gna_gem_object, work);

	gna_delete_score_requests(gnagemo, to_gna_device(gnagemo->base.base.dev));

	/* Taken by gna_gem_free_ioctl(). May free the object and this work with it, which a work may do. */
	drm_gem_object_put(&gnagemo->base.base);
}
