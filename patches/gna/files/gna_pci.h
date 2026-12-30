/* SPDX-License-Identifier: GPL-2.0-only */
/* Copyright(c) 2017-2022 Intel Corporation */

#ifndef __GNA_PCI_H__
#define __GNA_PCI_H__

struct pci_device_id;
struct pci_dev;

#include <linux/types.h>

int gna_pci_probe(struct pci_dev *dev, const struct pci_device_id *id);

/* no transaction of the device is pending */
bool gna_pci_idle(struct pci_dev *dev);

#endif /* __GNA_PCI_H__ */
