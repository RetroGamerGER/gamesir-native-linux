/* SPDX-License-Identifier: GPL-2.0-only */
/* Native IF1 reports. No userspace producer, no synthetic stick motion. */
#ifndef GS8_FEED_H
#define GS8_FEED_H

#include <linux/unaligned.h>
#include <linux/workqueue.h>

struct gs8_sample {
	u16 tick;
	s32 gyro[3], accel[3];
	u8 keys;
};

/* Preserve the Linux extra-button order of gs_native. The ordinary guide
 * and all XInput controls continue to come exclusively from IF0.
 */
static const unsigned int gs8_extra_keys[] = {
	BTN_TRIGGER_HAPPY1, BTN_TRIGGER_HAPPY2, BTN_TRIGGER_HAPPY3,
	BTN_TRIGGER_HAPPY4, BTN_TRIGGER_HAPPY5, KEY_RECORD
};

static bool gs8_unpack(const u8 *d, int len, struct gs8_sample *sample)
{
	int i;

	if (len != 64 || d[0] != 0x12 || !memchr_inv(d + 1, 0, 4) ||
	    d[12] || d[25] || !memchr_inv(d + 19, 0, 6))
		return false;
	sample->tick = get_unaligned_le16(d + 10);
	for (i = 0; i < 3; i++) {
		s32 g = (s16)get_unaligned_le16(d + 13 + 2 * i);

		sample->gyro[i] = DIV_ROUND_CLOSEST(g * 15625, 256);
		sample->accel[i] = (s16)get_unaligned_le16(d + 19 + 2 * i);
	}
	sample->keys = ((d[60] >> 3) & 3) | ((d[63] & 3) << 2) |
		       ((d[60] & 32) >> 1) | ((d[60] & 2) << 4);
	return true;
}

static bool gs8_tick_ok(u16 delta, bool phantom_radio, unsigned long elapsed)
{
	if (delta >= 400 && delta <= 2400)
		return true;
	/* A single lost 8 ms radio report on 0928 can leave ~3456 ticks.
	 * Require agreement with host time. Publish only the new sample,
	 * never a synthetic release or a repeated reading for the gap.
	 */
	return phantom_radio && delta >= 3400 && delta <= 3600 &&
	       elapsed >= msecs_to_jiffies(12) && elapsed <= msecs_to_jiffies(20);
}

/* Phantom: prime once on start/resume. A silent receiver gets at most
 * one further read every five heartbeats. No profile writes.
 */
static u8 gs8_command(bool phantom, bool live, unsigned int *wakeup)
{
	if (live || !phantom) {
		*wakeup = 0;
		return 0xf2;
	}
	if (!*wakeup) {
		*wakeup = 5;
		return 0x0b;
	}
	--*wakeup;
	return 0xf2;
}

struct gs8_port;
struct gs8_feed {
	struct gs8_port *port;
	struct input_dev *sensor, *pad;
	spinlock_t *rx_lock; /* IF0 gamepad publication and button events */
	const bool *published, *reading;
	struct delayed_work timeout;
	unsigned long deadline, last_at;
	u16 last;
	u8 keys;
	bool live, paused, enabled, has_tick, phantom_radio;
};

/* Lock order: links mutex (sleepable), stream_lock, then IF0 rx_lock.
 * Neither input completion takes the mutex. No work is flushed under a
 * spinlock. Stop detaches the pointer before unregistering either input.
 */
static DEFINE_SPINLOCK(gs8_stream_lock);

static void gs8_buttons(struct gs8_feed *s, u8 keys)
{
	int i;

	if (s->keys == keys)
		return;
	s->keys = keys;
	for (i = 0; i < ARRAY_SIZE(gs8_extra_keys); i++)
		input_report_key(s->pad, gs8_extra_keys[i], !!(keys & BIT(i)));
	input_sync(s->pad);
}

static void gs8_silence(struct gs8_feed *s)
{
	int i;

	if (!s->live)
		return;
	spin_lock(s->rx_lock);
	gs8_buttons(s, 0);
	spin_unlock(s->rx_lock);
	for (i = 0; i < 6; i++)
		input_report_abs(s->sensor, ABS_X + i, 0);
	input_sync(s->sensor);
	s->live = false;
}

static void gs8_expire(struct work_struct *work)
{
	struct gs8_feed *s = container_of(to_delayed_work(work), struct gs8_feed, timeout);
	unsigned long flags;

	spin_lock_irqsave(&gs8_stream_lock, flags);
	if (s->live && time_after_eq(jiffies, s->deadline))
		gs8_silence(s);
	spin_unlock_irqrestore(&gs8_stream_lock, flags);
}

/* Caller holds gs8_stream_lock. Only a fresh valid sensor report can
 * extend the timeout. A duplicate clock cannot hold down a paddle.
 */
static void gs8_accept(struct gs8_feed *s, const u8 *data, int len)
{
	struct gs8_sample sample;
	unsigned long now = jiffies, wait = msecs_to_jiffies(200);
	int i;

	if (!s || !s->enabled)
		return;
	if (!gs8_unpack(data, len, &sample)) {
		gs8_silence(s);
		return;
	}
	if (s->live && time_after_eq(now, s->deadline))
		gs8_silence(s);
	if (s->has_tick && sample.tick == s->last)
		return;
	if (s->live && !gs8_tick_ok(sample.tick - s->last, s->phantom_radio,
				    now - s->last_at)) {
		gs8_silence(s);
		return;
	}
	spin_lock(s->rx_lock);
	if (!*s->reading || !*s->published) {
		spin_unlock(s->rx_lock);
		return;
	}
	gs8_buttons(s, sample.keys);
	spin_unlock(s->rx_lock);
	for (i = 0; i < 3; i++) {
		input_report_abs(s->sensor, ABS_RX + i, sample.gyro[i]);
		input_report_abs(s->sensor, ABS_X + i, sample.accel[i]);
	}
	input_sync(s->sensor);
	s->last = sample.tick;
	s->last_at = now;
	s->has_tick = true;
	s->deadline = now + wait;
	s->live = true;
	mod_delayed_work(system_percpu_wq, &s->timeout, wait);
}
#endif
