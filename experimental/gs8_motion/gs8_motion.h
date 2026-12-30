/* SPDX-License-Identifier: GPL-2.0-only */
#ifndef GS8_MOTION_H
#define GS8_MOTION_H

#include "../../src/gs_protocol.h"

#define GS8_VENDOR 0x3537
#define GS8_CABLE 0x0927
#define GS8_RADIO 0x0928
#define GS8_CABLE_VERSION 0x0229
#define GS8_RADIO_VERSION 0x0137
#define GS8_RX_SIZE 32
#define GS8_FF_SIZE 8
#define GS8_GYRO_LIMIT 2000000
#define GS8_GYRO_RES 1000
#define GS8_ACCEL_RES 8192

static inline bool gs8_version(unsigned int product, unsigned int bcd)
{
	return (product == GS8_RADIO && bcd == GS8_RADIO_VERSION) ||
	       (product == GS8_CABLE && bcd == GS8_CABLE_VERSION);
}

/* IF0 only. Reject vendor/GIP packets before invoking the shared decoder. */
static inline bool gs8_decode_pad(const gs_u8 *data, int length, struct gs_frame *frame)
{
	if (length != 20 || data[0] != 0 || data[1] != 0x14 ||
	    gs_decode(data, length, frame) != GS_PAD_XINPUT)
		return false;
	/* gs_decode normalizes to 10 bits for gs_native. Preserve xpad units. */
	frame->triggers[0] = data[4];
	frame->triggers[1] = data[5];
	return true;
}

/*
 * Xbox 360 wired format, including the receiver's identical IF0 layout.
 * Reference: Linux xpad_play_effect, XTYPE_XBOX360 (tools/offline/docs/source-map.json).
 * Avoid the first word of the GameSir mode-switch sequence entirely, even
 * if an application requests exactly those two high bytes as motor levels.
 */
static inline void gs8_encode_ff(gs_u8 *data, gs_u8 strong, gs_u8 weak)
{
	data[0] = 0;
	data[1] = GS8_FF_SIZE;
	data[2] = 0;
	data[3] = strong;
	data[4] = strong == 'g' && weak == 'a' ? weak - 1 : weak;
	data[5] = 0;
	data[6] = 0;
	data[7] = 0;
}

#endif
