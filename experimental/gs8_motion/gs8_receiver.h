/* SPDX-License-Identifier: GPL-2.0-only */
/* 3537:10b8 has two HID interfaces. IF0 provides *both* the gamepad
 * and IMU. The composite IF1 must stay untouched. No IF1 polling, FF,
 * profile traffic or PID change. The input pair outlives the app.
 */
#ifndef GS8_RECEIVER_H
#define GS8_RECEIVER_H

/* Check both HID children before detaching IF0. Compare with the
 * measured unmodified descriptors, including all report IDs.
 */
struct gs8_expected {
	unsigned int index, matches;
};

static int gs8_check_child(struct device *dev, void *arg)
{
	static const u8 hashes[2][SHA256_DIGEST_SIZE] = {
		{ 0x98, 0x66, 0x05, 0x23, 0xbf, 0xa8, 0x0c, 0x1f,
		  0x97, 0xc8, 0xda, 0xc1, 0x59, 0xb6, 0x9d, 0xbd,
		  0x58, 0xc3, 0xed, 0xec, 0x7b, 0x2c, 0x2e, 0xbc,
		  0x4d, 0x56, 0x74, 0x52, 0x74, 0x7c, 0xa0, 0xdf },
		{ 0x2d, 0xd0, 0x86, 0x5b, 0x1f, 0x3b, 0x93, 0xb5,
		  0x86, 0x1a, 0x59, 0xf2, 0x5f, 0x9b, 0x3c, 0x4e,
		  0xe3, 0x0a, 0xd0, 0x45, 0x51, 0xe7, 0x68, 0x82,
		  0x4a, 0x63, 0x3d, 0x27, 0x17, 0xf9, 0xb0, 0x9e }
	};
	struct gs8_expected *want = arg;
	struct hid_device *h;
	u8 hash[SHA256_DIGEST_SIZE];
	int ret = -ENODEV;

	if (dev->bus != &hid_bus_type)
		return 0;
	h = to_hid_device(dev);
	device_lock(dev);
	if (dev->driver && !strcmp(dev->driver->name, "hid-generic") &&
	    h->bus == BUS_USB && h->vendor == GS8_VENDOR && h->product == GS8_DIRECT_PID &&
	    h->dev_rdesc && h->rdesc && h->rsize && h->rsize <= 4096 &&
	    h->rsize == h->dev_rsize && !memcmp(h->rdesc, h->dev_rdesc, h->rsize)) {
		sha256(h->rdesc, h->rsize, hash);
		if (!memcmp(hash, hashes[want->index], sizeof(hash))) {
			want->matches++;
			ret = 0;
		}
	}
	device_unlock(dev);
	return ret;
}

static bool gs8_descriptors(struct usb_device *udev)
{
	unsigned int i;

	for (i = 0; i < 2; i++) {
		struct gs8_expected want = { .index = i };
		struct usb_interface *intf = usb_ifnum_to_if(udev, i);

		if (!intf || device_for_each_child(&intf->dev, &want, gs8_check_child) ||
		    want.matches != 1)
			return false;
	}
	return true;
}

/* This transport has no sample clock. A short silence releases *all*
 * controls, even if the USB receiver itself remains present. Only
 * gs8_complete_direct and its watchdog publish, both under rx_lock.
 */
static void gs8_clear_direct(struct gs8 *g)
{
	unsigned int i;

	if (!g->seen)
		return;
	g->seen = false;
	for (i = 0; i < ARRAY_SIZE(gs8_extra_keys); i++)
		input_report_key(g->pad, gs8_extra_keys[i], 0);
	gs8_neutral(g);
	for (i = 0; i < 6; i++)
		input_report_abs(g->sensor, ABS_X + i, 0);
	input_sync(g->sensor);
}

static void gs8_timeout_direct(struct work_struct *work)
{
	struct gs8 *g = container_of(to_delayed_work(work), struct gs8, watchdog);
	unsigned long flags;

	spin_lock_irqsave(&g->rx_lock, flags);
	if (g->seen && time_after_eq(jiffies, g->deadline))
		gs8_clear_direct(g);
	spin_unlock_irqrestore(&g->rx_lock, flags);
}

static void gs8_complete_direct(struct urb *urb)
{
	struct gs8 *g = urb->context;
	struct gs_frame pad;
	struct gs8_sample sample;
	unsigned long flags, delay = msecs_to_jiffies(200);
	unsigned int i;
	int ret = urb->status;

	spin_lock_irqsave(&g->rx_lock, flags);
	if (!g->reading)
		goto out;
	if (!ret && gs8_decode_direct(g->rx_data, urb->actual_length, &pad, &sample)) {
		for (i = 0; i < ARRAY_SIZE(gs8_extra_keys); i++)
			input_report_key(g->pad, gs8_extra_keys[i], !!(sample.keys & BIT(i)));
		gs8_report(g->pad, &pad);
		for (i = 0; i < 3; i++) {
			input_report_abs(g->sensor, ABS_RX + i, sample.gyro[i]);
			input_report_abs(g->sensor, ABS_X + i, sample.accel[i]);
		}
		input_sync(g->sensor);
		g->deadline = jiffies + delay;
		mod_delayed_work(system_percpu_wq, &g->watchdog, delay);
		g->invalid = 0;
		if (!g->seen) {
			g->seen = true;
			complete(&g->first);
		}
	} else if (ret && ((ret != -EPROTO && ret != -EILSEQ && ret != -ETIME) ||
			    ++g->invalid >= 8)) {
		goto fail;
	}
	/* A short acknowledgment or a different report never refreshes
	 * the watchdog and is never interpreted as an input sample.
	 */
	ret = usb_submit_urb(urb, GFP_ATOMIC);
	if (!ret)
		goto out;
fail:
	g->reading = false;
	gs8_clear_direct(g);
	complete(&g->first);
out:
	spin_unlock_irqrestore(&g->rx_lock, flags);
}

static void gs8_stop_direct(struct gs8 *g)
{
	unsigned long flags;

	spin_lock_irqsave(&g->rx_lock, flags);
	g->reading = false;
	gs8_clear_direct(g);
	spin_unlock_irqrestore(&g->rx_lock, flags);
	usb_kill_urb(g->rx);
	cancel_delayed_work_sync(&g->watchdog);
}

/* Both nodes must be registered before requesting extended reports.
 * A resumed receiver may still be streaming. Do not send a second
 * request if it is. Never repeat the command on an open/close of input.
 */
static int gs8_start_direct(struct gs8 *g)
{
	struct usb_device *usb = interface_to_usbdev(g->intf);
	unsigned long flags;
	int ret, done = 0;

	reinit_completion(&g->first);
	ret = gs8_rx_start(g);
	if (ret)
		return ret;
	if (!wait_for_completion_timeout(&g->first, msecs_to_jiffies(40))) {
		/* A first completion may race the expiration of the wait. */
		spin_lock_irqsave(&g->rx_lock, flags);
		if (!g->reading || g->seen)
			goto checked;
		spin_unlock_irqrestore(&g->rx_lock, flags);
		gs8_direct_start(g->tx_data);
		ret = usb_interrupt_msg(usb, usb_sndintpipe(usb, 2), g->tx_data,
					GS8_DIRECT_START_SIZE, &done, 250);
		/* If a transfer times out after the firmware accepted it,
		 * trust verified reports over the completion status.
		 */
		if (!wait_for_completion_timeout(&g->first, msecs_to_jiffies(950)))
			ret = ret ?: -ETIMEDOUT;
	}
	spin_lock_irqsave(&g->rx_lock, flags);
checked:
	ret = g->reading && g->seen ? 0 : (ret ?: -EIO);
	spin_unlock_irqrestore(&g->rx_lock, flags);
	if (ret) {
		gs8_stop_direct(g);
		dev_warn(&g->intf->dev,
			 "10b8 input unavailable (%d), power-cycle the controller\n", ret);
	}
	return ret;
}
#endif
