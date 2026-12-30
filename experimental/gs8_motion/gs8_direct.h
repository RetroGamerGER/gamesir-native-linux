/* SPDX-License-Identifier: GPL-2.0-only */
#ifndef GS8_DIRECT_H
#define GS8_DIRECT_H

/*
 * IF0 of the 3537:10b8 receiver carries one complete gamepad + IMU sample.
 * Protocol reference: libsdl-org/SDL a7d62f06fb3f1266f2ff9d455aff9b7f833c3521
 * src/joystick/hidapi/SDL_hidapi_gamesir.c (SendGameSirModeSwitch and
 * HIDAPI_DriverGameSir_HandleStatePacket). On the 1.37 receiver we observed
 * 37 bytes including the HID report ID. Reject every other framing.
 */
#define GS8_DIRECT_SIZE 37
#define GS8_DIRECT_START_SIZE 64
#define GS8_DIRECT_GYRO_LIMIT 2048000

static inline void gs8_direct_start(u8 *out)
{
	memset(out, 0, GS8_DIRECT_START_SIZE);
	out[0] = 0xa2;
	out[1] = 1;
}

/* Preserve signed, unaligned wire values in both kernel and offline builds. */
static inline gs_s16 gs8_direct_word(const u8 *p)
{
	return (gs_s16)((p[0] << 8) | p[1]);
}

static inline bool gs8_decode_direct(const u8 *data, size_t size,
				     struct gs_frame *pad, struct gs8_sample *sample)
{
	enum { up = 1, down = 2, left = 4, right = 8 };
	/* Clockwise hat. Unassigned positions are neutral. */
	static const u8 hat[16] = {
		0, up, up | right, right, down | right,
		down, down | left, left, up | left
	};
	const u8 *p;
	int i;

	if (!data || !pad || !sample || size != GS8_DIRECT_SIZE ||
	    data[0] != 0x43 || data[1] != 0xa1 || data[2] != 0xc8)
		return false;
	p = data + 3;
	*pad = (struct gs_frame){ 0 };
	*sample = (struct gs8_sample){ 0 };

	/* Normalize to gs8_report's existing bit order. Ignore digital copies
	 * of the analog triggers and leave the Y inversion to gs8_report.
	 */
	pad->buttons = ((p[1] & 8) >> 1) | ((p[1] & 4) << 1) | /* Start, Back */
		       ((p[0] & 3) << 4) | ((p[0] & 0x18) << 3) | /* A B X Y */
		       (hat[p[2] & 15] << 8) |
		       ((p[0] & 0xc0) << 6) | ((p[1] & 0x60) << 9); /* LB RB L3 R3 */
	pad->guide = !!(p[1] & 0x10);
	for (i = 0; i < 4; i++)
		pad->sticks[i] = gs8_direct_word(p + 4 + 2 * i);
	pad->triggers[0] = p[12];
	pad->triggers[1] = p[13];

	/* L4, R4, L5, R5, M, Share in gs8_extra_keys order. */
	sample->keys = (p[2] >> 6) | ((p[3] & 3) << 2) |
		       (p[2] & 0x10) | ((p[1] & 0x80) >> 2);

	/* No device clock in this report. Use host arrival time, never the
	 * IF1 tick filter. SDL assumes 8192 units/g and 16 units/(degree/s).
	 * Preserve XYZ order and report angular rates in millidegrees/s.
	 */
	for (i = 0; i < 3; i++) {
		int rate = gs8_direct_word(p + 20 + 2 * i);

		sample->accel[i] = gs8_direct_word(p + 14 + 2 * i);
		sample->gyro[i] = DIV_ROUND_CLOSEST(rate * GS8_GYRO_RES, 16);
	}
	return true;
}

#endif
