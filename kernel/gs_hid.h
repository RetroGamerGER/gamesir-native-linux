/* SPDX-License-Identifier: GPL-2.0-only */
#ifndef GS_HID_H
#define GS_HID_H
/* HID-mode (3537:1022) battery driver, registered with the USB driver. */
int gs_hid_register(void);
void gs_hid_unregister(void);
#endif
