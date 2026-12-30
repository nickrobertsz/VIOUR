// SPDX-License-Identifier: GPL-2.0-only
// Copyright(c) 2017-2022 Intel Corporation

#include <drm/drm_drv.h>

#include <linux/delay.h>
#include <linux/device.h>
#include <linux/module.h>
#include <linux/pci.h>
#include <linux/pm_runtime.h>
#include <linux/workqueue.h>

#include "gna_device.h"
#include "gna_hw.h"
#include "gna_pci.h"
#include "gna_request.h"

static const struct gna_dev_info cnl_dev_info = {
	.hwid = GNA_DEV_HWID_CNL,
	GNA_GEN1_FEATURES
};

static const struct gna_dev_info glk_dev_info = {
	.hwid = GNA_DEV_HWID_GLK,
	GNA_GEN1_FEATURES
};

static const struct gna_dev_info ehl_dev_info = {
	.hwid = GNA_DEV_HWID_EHL,
	GNA_GEN1_FEATURES
};

static const struct gna_dev_info icl_dev_info = {
	.hwid = GNA_DEV_HWID_ICL,
	GNA_GEN1_FEATURES
};

static const struct gna_dev_info jsl_dev_info = {
	.hwid = GNA_DEV_HWID_JSL,
	GNA_GEN2_FEATURES
};

static const struct gna_dev_info tgl_dev_info = {
	.hwid = GNA_DEV_HWID_TGL,
	GNA_GEN2_FEATURES
};

static const struct gna_dev_info rkl_dev_info = {
	.hwid = GNA_DEV_HWID_RKL,
	GNA_GEN2_FEATURES
};

static const struct gna_dev_info adl_dev_info = {
	.hwid = GNA_DEV_HWID_ADL,
	GNA_GEN2_FEATURES
};

static const struct gna_dev_info rpl_dev_info = {
	.hwid = GNA_DEV_HWID_RPL,
	GNA_GEN2_FEATURES
};

static const struct gna_dev_info mtl_dev_info = {
	.hwid = GNA_DEV_HWID_MTL,
	GNA_GEN2_FEATURES
};

static const struct gna_dev_info arl_dev_info = {
	.hwid = GNA_DEV_HWID_ARL,
	GNA_GEN2_FEATURES
};

#define INTEL_GNA_DEVICE(hwid, info)				\
	{ PCI_VDEVICE(INTEL, hwid), (kernel_ulong_t)(info) }

static const struct pci_device_id gna_pci_ids[] = {
	INTEL_GNA_DEVICE(GNA_DEV_HWID_CNL, &cnl_dev_info),
	INTEL_GNA_DEVICE(GNA_DEV_HWID_EHL, &ehl_dev_info),
	INTEL_GNA_DEVICE(GNA_DEV_HWID_GLK, &glk_dev_info),
	INTEL_GNA_DEVICE(GNA_DEV_HWID_ICL, &icl_dev_info),
	INTEL_GNA_DEVICE(GNA_DEV_HWID_JSL, &jsl_dev_info),
	INTEL_GNA_DEVICE(GNA_DEV_HWID_TGL, &tgl_dev_info),
	INTEL_GNA_DEVICE(GNA_DEV_HWID_RKL, &rkl_dev_info),
	INTEL_GNA_DEVICE(GNA_DEV_HWID_ADL, &adl_dev_info),
	INTEL_GNA_DEVICE(GNA_DEV_HWID_RPL, &rpl_dev_info),
	INTEL_GNA_DEVICE(GNA_DEV_HWID_MTL, &mtl_dev_info),
	INTEL_GNA_DEVICE(GNA_DEV_HWID_ARL, &arl_dev_info),
	{ }
};

/* The managed PCI device frees the vectors itself. The original did it a second time, to be on the unsafe side. */
static int gna_irq_vectors_init(struct pci_dev *pcidev)
{
	/* not shared: an interrupt of somebody else would wake us for their work */
	int ret = pci_alloc_irq_vectors(pcidev, 1, 1, PCI_IRQ_MSI | PCI_IRQ_MSIX);

	return ret < 0 ? ret : 0;
}

/*
 * GNA is no PCI Express function: pci_wait_for_pending_transaction() says "all
 * fine" without having looked. Its Advanced Features capability has the bit.
 */
bool gna_pci_idle(struct pci_dev *pcidev)
{
	int pos = pci_find_capability(pcidev, PCI_CAP_ID_AF);
	int i;
	u8 val;

	if (!pos)
		return pci_is_pcie(pcidev) && pci_wait_for_pending_transaction(pcidev);

	for (i = 0; i < 100; i++) {
		if (pci_read_config_byte(pcidev, pos + PCI_AF_STATUS, &val) || val == 0xff)
			return false;
		if (!(val & PCI_AF_STATUS_TP))
			return true;
		usleep_range(1000, 2000);
	}

	return false;
}

/* For probe() and remove(), which hold the device lock already. */
static int gna_pci_reset(struct pci_dev *pcidev)
{
	int ret;

	pci_cfg_access_lock(pcidev);
	ret = pci_reset_function_locked(pcidev);
	pci_cfg_access_unlock(pcidev);
	if (ret)
		dev_err(&pcidev->dev, "function reset failed: %d\n", ret);

	return ret;
}

int gna_pci_probe(struct pci_dev *pcidev, const struct pci_device_id *pci_id)
{
	struct gna_dev_info *dev_info;
	void __iomem *iobase;
	int irq;
	int err;

	err = pcim_enable_device(pcidev);
	if (err)
		return err;

	err = pcim_iomap_regions(pcidev, BIT(0), pci_name(pcidev));
	if (err)
		return err;

	iobase = pcim_iomap_table(pcidev)[0];

	/*
	 * Whoever was here before, us included, may have left it in any state.
	 * It gets access to memory after a reset and not before. A device that
	 * cannot be reset cannot be stopped either, and is not wanted.
	 */
	pci_clear_master(pcidev);	/* the reset puts back what it finds */
	err = gna_pci_reset(pcidev);
	if (err)
		return err;

	pci_set_master(pcidev);

	err = gna_irq_vectors_init(pcidev);
	if (err < 0)
		return err;

	irq = pci_irq_vector(pcidev, 0);
	if (irq < 0)
		return irq;

	dev_info = (struct gna_dev_info *)pci_id->driver_data;

	err = gna_probe(&pcidev->dev, dev_info, iobase, irq);
	if (err)
		return err;

	return 0;
}

static void gna_pci_remove(struct pci_dev *pcidev)
{
	struct drm_device *drm_dev = dev_get_drvdata(&pcidev->dev);
	struct gna_device *gna_priv;
	int asleep;

	if (!drm_dev)
		return;
	gna_priv = to_gna_device(drm_dev);

	/* Awake until the end. When it does not wake up, we do not know what it is doing. */
	asleep = gna_pm_fini(&pcidev->dev);

	/*
	 * Waits for a running request; that one stops the hardware itself, see
	 * gna_quiesce(). Later ones find the device gone and touch nothing.
	 * After this the hardware has no work. Without bus mastering it could
	 * not reach memory even if it disagreed.
	 */
	drm_dev_unplug(drm_dev);
	flush_workqueue(gna_priv->request_wq);
	pci_clear_master(pcidev);

	/*
	 * If anything is in doubt, reset it. It may not have been possible
	 * earlier because we hold the device lock. When even this fails, "broken"
	 * stays set, gna_mmu_fini() keeps the memory, and probe() refuses the
	 * device until a reset works.
	 */
	if (asleep || !gna_pci_idle(pcidev))
		gna_priv->broken = true;
	if (gna_priv->broken && !gna_pci_reset(pcidev))
		gna_request_release_stuck(gna_priv);
}

static struct pci_driver gna_pci_driver = {
	.name = DRIVER_NAME,
	.id_table = gna_pci_ids,
	.probe = gna_pci_probe,
	.remove = gna_pci_remove,
	.driver = {
		.pm = &gna_pm,
	},
};

module_pci_driver(gna_pci_driver);

MODULE_DEVICE_TABLE(pci, gna_pci_ids);
