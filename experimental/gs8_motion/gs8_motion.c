// SPDX-License-Identifier: GPL-2.0-only
/*
 * GameSir G7 Pro 8K Phantom Blade Zero, local single-lifetime experiment.
 * Arm on a verified xpad instance. The owner performs the separate, explicit
 * IF0 handoff and rollback. Never unbind another driver or access IF1 here.
 */
#include <linux/input.h>
#include <linux/module.h>
#include <linux/random.h>
#include <linux/slab.h>
#include <linux/spinlock.h>
#include <linux/usb.h>
#include <linux/usb/input.h>
#include <linux/workqueue.h>
#include "gs8_motion.h"
#include "gs8_feed.h"

/* Same shared implementation as kernel/gs_protocol.c; only gs_decode is used. */
#include "../../src/gs_protocol.c"

#define GS8_NAME "gs8_motion"

static char port[64], pid[7];
static unsigned int devnum;
module_param_string(port, port, sizeof(port), 0400);
module_param_string(pid, pid, sizeof(pid), 0400);
module_param(devnum, uint, 0400);
MODULE_PARM_DESC(port, "Existing USB port, e.g. 8-6");
MODULE_PARM_DESC(pid, "Product in hex, 0927 or 0928");
MODULE_PARM_DESC(devnum, "Current USB device number (decimal)");

/* References persist until usb_deregister has finished all disconnects.
 * A recycled bus address cannot substitute another USB object or interface.
 */
static struct usb_device *target;
static struct usb_interface *if0, *if1;
static atomic_t armed = ATOMIC_INIT(0);
static u16 product;

struct gs8_ff {
	spinlock_t lock; /* protects the latest request and its queueing gate */
	struct work_struct work;
	struct usb_device *usb;
	u8 *buffer;
	u8 strong, weak;
	bool enabled, may_be_on;
};

struct gs8 {
	struct usb_interface *intf;
	struct gs8_feed feed;
	struct input_dev *pad, *sensor;
	struct gs8_ff *ff;
	struct urb *rx;
	u8 *rx_data, *tx_data;
	char uniq[112], pad_phys[96], sensor_phys[96];
	struct work_struct lost;
	spinlock_t rx_lock; /* protects RX publication, stopping and resubmit */
	struct gs_frame last;
	bool reading, seen, published;
	unsigned int invalid;
	bool paused; /* PM or lost worker, serialized by cancel_work_sync() */
	bool suspended; /* only USB PM/reset callbacks */
};

/* Registration is not proof of input. An idle USB endpoint can stay silent
 * until a stick or button changes. Report the first verified input separately.
 */
static ssize_t pad_state_show(struct device *dev, struct device_attribute *attr, char *buf)
{
	struct gs8 *g = usb_get_intfdata(to_usb_interface(dev));
	unsigned long flags;
	const char *state;

	if (!g)
		return -ENODEV;
	spin_lock_irqsave(&g->rx_lock, flags);
	state = !g->reading ? "stopped" : g->seen ? "confirmed" : "waiting";
	spin_unlock_irqrestore(&g->rx_lock, flags);
	return sysfs_emit(buf, "%s\n", state);
}
static DEVICE_ATTR_RO(pad_state);

static struct attribute *gs8_attrs[] = {
	&dev_attr_pad_state.attr,
	NULL,
};
ATTRIBUTE_GROUPS(gs8);

static bool gs8_shape(struct usb_interface *intf, u8 index)
{
	struct usb_host_interface *alt = intf->cur_altsetting;
	struct usb_interface_descriptor *d;
	u8 address = index ? 4 : 2;
	unsigned int ends = 0, i;

	if (!alt || !alt->endpoint)
		return false;
	d = &alt->desc;
	if (d->bInterfaceNumber != index || d->bAlternateSetting ||
	    d->bInterfaceClass != (index ? USB_CLASS_HID : USB_CLASS_VENDOR_SPEC) ||
	    d->bInterfaceSubClass != (index ? 0 : 0x5d) ||
	    d->bInterfaceProtocol != (index ? 0 : 1) || d->bNumEndpoints != 2)
		return false;
	for (i = 0; i < 2; i++) {
		struct usb_endpoint_descriptor *ep = &alt->endpoint[i].desc;

		if (ep->bmAttributes != USB_ENDPOINT_XFER_INT || !ep->bInterval ||
		    le16_to_cpu(ep->wMaxPacketSize) != (index ? 64 : GS8_RX_SIZE))
			return false;
		if (ep->bEndpointAddress == address)
			ends |= 1;
		else if (ep->bEndpointAddress == (address | USB_DIR_IN))
			ends |= 2;
	}
	return ends == 3;
}

static bool gs8_matches(struct usb_device *udev)
{
	return !strcmp(dev_name(&udev->dev), port) && udev->devnum == devnum &&
	       le16_to_cpu(udev->descriptor.idVendor) == GS8_VENDOR &&
	       le16_to_cpu(udev->descriptor.idProduct) == product &&
	       gs8_version(product, le16_to_cpu(udev->descriptor.bcdDevice));
}

/* Called with the parent USB device locked. */
static bool gs8_layout(struct usb_device *udev)
{
	struct usb_host_config *conf = udev->actconfig;

	return udev == target && if0 && if1 && gs8_matches(udev) && conf &&
	       conf->desc.bConfigurationValue == 1 && conf->desc.bNumInterfaces == 2 &&
	       usb_ifnum_to_if(udev, 0) == if0 && usb_ifnum_to_if(udev, 1) == if1 &&
	       gs8_shape(if0, 0) && gs8_shape(if1, 1) &&
	       if1->dev.driver && !strcmp(if1->dev.driver->name, "usbhid");
}

static int gs8_find(struct usb_device *udev, void *unused)
{
	if (strcmp(dev_name(&udev->dev), port))
		return 0;
	usb_lock_device(udev);
	if (gs8_matches(udev) && udev->actconfig && udev->state == USB_STATE_CONFIGURED) {
		struct usb_interface *a = usb_ifnum_to_if(udev, 0);
		struct usb_interface *b = usb_ifnum_to_if(udev, 1);

		if (a && b && a->dev.driver && !strcmp(a->dev.driver->name, "xpad")) {
			target = usb_get_dev(udev);
			if0 = usb_get_intf(a);
			if1 = usb_get_intf(b);
		}
	}
	usb_unlock_device(udev);
	return 1;
}

/* Memless callbacks run in atomic context. USB output is serialized on a
 * single worker and bounded, including the final stop after real rumble.
 */
static void gs8_send_ff(struct gs8_ff *ff, u8 strong, u8 weak)
{
	int ret, done = 0;

	if (!strong && !weak && !ff->may_be_on)
		return;
	gs8_encode_ff(ff->buffer, strong, weak);
	ff->may_be_on = true;
	ret = usb_interrupt_msg(ff->usb, usb_sndintpipe(ff->usb, 2),
				ff->buffer, GS8_FF_SIZE, &done, 125);
	if (!ret && done == GS8_FF_SIZE)
		ff->may_be_on = strong || weak;
	else
		dev_warn_ratelimited(&ff->usb->dev, "8K FF transfer incomplete (%d, %d)\n",
				     ret, done);
}

static void gs8_ff_work(struct work_struct *work)
{
	struct gs8_ff *ff = container_of(work, struct gs8_ff, work);
	unsigned long flags;
	u8 strong, weak;

	spin_lock_irqsave(&ff->lock, flags);
	strong = ff->enabled ? ff->strong : 0;
	weak = ff->enabled ? ff->weak : 0;
	spin_unlock_irqrestore(&ff->lock, flags);
	gs8_send_ff(ff, strong, weak);
}

static int gs8_play(struct input_dev *pad, void *data, struct ff_effect *effect)
{
	struct gs8_ff *ff = data;
	unsigned long flags;
	int ret = -ENODEV;

	if (effect->type != FF_RUMBLE)
		return -EINVAL;
	spin_lock_irqsave(&ff->lock, flags);
	if (ff->enabled) {
		ff->strong = effect->u.rumble.strong_magnitude >> 8;
		ff->weak = effect->u.rumble.weak_magnitude >> 8;
		schedule_work(&ff->work);
		ret = 0;
	}
	spin_unlock_irqrestore(&ff->lock, flags);
	return ret;
}

/* Lock order: rx_lock -> ff->lock. Never wait for work under either. */
static void gs8_ff_gate(struct gs8_ff *ff, bool enable)
{
	unsigned long flags;

	spin_lock_irqsave(&ff->lock, flags);
	ff->enabled = enable;
	ff->weak = 0;
	ff->strong = 0;
	spin_unlock_irqrestore(&ff->lock, flags);
}

static const unsigned int gs8_keys[] = {
	BTN_START, BTN_SELECT, BTN_SOUTH, BTN_EAST, BTN_NORTH, BTN_WEST,
	0, 0, 0, 0, BTN_TL, BTN_TR, BTN_THUMBL, BTN_THUMBR
};

/* Match xpad's bitwise Y inversion, including both signed endpoints. */
static void gs8_report(struct input_dev *pad, const struct gs_frame *f)
{
	unsigned int i;

	for (i = 0; i < ARRAY_SIZE(gs8_keys); i++)
		if (gs8_keys[i])
			input_report_key(pad, gs8_keys[i], !!(f->buttons & BIT(i + 2)));
	input_report_key(pad, BTN_MODE, f->guide);
	input_report_abs(pad, ABS_HAT0X, !!(f->buttons & BIT(11)) - !!(f->buttons & BIT(10)));
	input_report_abs(pad, ABS_HAT0Y, !!(f->buttons & BIT(9)) - !!(f->buttons & BIT(8)));
	input_report_abs(pad, ABS_X, f->sticks[0]);
	input_report_abs(pad, ABS_Y, ~f->sticks[1]);
	input_report_abs(pad, ABS_RX, f->sticks[2]);
	input_report_abs(pad, ABS_RY, ~f->sticks[3]);
	input_report_abs(pad, ABS_Z, f->triggers[0]);
	input_report_abs(pad, ABS_RZ, f->triggers[1]);
	input_sync(pad);
}

static void gs8_neutral(struct gs8 *g)
{
	struct gs_frame zero = { .sticks = { 0, -1, 0, -1 } };

	if (g->published)
		gs8_report(g->pad, &zero);
}

static void gs8_pause_outputs(struct gs8 *g)
{
	if (g->paused)
		return;
	gs8_ff_gate(g->ff, false);
	cancel_work_sync(&g->ff->work);
	gs8_send_ff(g->ff, 0, 0);
	gs8_feed_pause(&g->feed);
	g->paused = true;
}

static void gs8_signal_lost(struct work_struct *work)
{
	struct gs8 *g = container_of(work, struct gs8, lost);

	gs8_pause_outputs(g);
}

static void gs8_complete(struct urb *urb)
{
	struct gs8 *g = urb->context;
	struct gs_frame frame;
	unsigned long flags;
	int ret = urb->status;

	spin_lock_irqsave(&g->rx_lock, flags);
	if (!g->reading)
		goto out;
	if (!ret && gs8_decode_pad(g->rx_data, urb->actual_length, &frame)) {
		g->last = frame;
		g->invalid = 0;
		if (g->published)
			gs8_report(g->pad, &frame);
		if (!g->seen) {
			if (g->published)
				gs8_ff_gate(g->ff, true);
			g->seen = true;
		}
	} else if ((ret && ret != -EPROTO && ret != -EILSEQ && ret != -ETIME) ||
		   ++g->invalid >= 8) {
		goto fail;
	}
	ret = usb_submit_urb(urb, GFP_ATOMIC);
	if (!ret)
		goto out;
fail:
	g->reading = false;
	gs8_ff_gate(g->ff, false);
	gs8_neutral(g);
	schedule_work(&g->lost);
	dev_warn_ratelimited(&g->intf->dev, "8K input stopped (%d, %u bytes)\n",
			     ret, urb->actual_length);
out:
	spin_unlock_irqrestore(&g->rx_lock, flags);
}

static void gs8_pause(struct gs8 *g)
{
	unsigned long flags;

	spin_lock_irqsave(&g->rx_lock, flags);
	g->reading = false;
	gs8_ff_gate(g->ff, false);
	spin_unlock_irqrestore(&g->rx_lock, flags);
	usb_kill_urb(g->rx);
	cancel_work_sync(&g->lost);
	gs8_pause_outputs(g);
	gs8_neutral(g);
}

static int gs8_rx_start(struct gs8 *g)
{
	unsigned long flags;
	int ret;

	spin_lock_irqsave(&g->rx_lock, flags);
	g->reading = true;
	g->seen = false;
	g->invalid = 0;
	ret = usb_submit_urb(g->rx, GFP_ATOMIC);
	if (ret)
		g->reading = false;
	spin_unlock_irqrestore(&g->rx_lock, flags);
	return ret;
}

static int gs8_make_inputs(struct gs8 *g)
{
	static const unsigned int axes[] = {ABS_X, ABS_Y, ABS_RX, ABS_RY};
	struct input_dev *pad = g->pad, *sensor = g->sensor;
	struct gs8_ff *ff;
	unsigned int i;
	int ret;

	usb_make_path(target, g->pad_phys, sizeof(g->pad_phys));
	strlcat(g->pad_phys, "/input0", sizeof(g->pad_phys));
	usb_make_path(target, g->sensor_phys, sizeof(g->sensor_phys));
	strlcat(g->sensor_phys, "/input1", sizeof(g->sensor_phys));
	snprintf(g->uniq, sizeof(g->uniq), "gsn-%s-%016llx",
		 dev_name(&g->intf->dev), (unsigned long long)get_random_u64());
	pad->name = "GameSir G7 Pro 8K";
	pad->phys = g->pad_phys;
	pad->uniq = g->uniq;
	pad->dev.parent = &g->intf->dev;
	usb_to_input_id(target, &pad->id);
	for (i = 0; i < ARRAY_SIZE(gs8_keys); i++)
		if (gs8_keys[i])
			input_set_capability(pad, EV_KEY, gs8_keys[i]);
	input_set_capability(pad, EV_KEY, BTN_MODE);
	for (i = 0; i < ARRAY_SIZE(axes); i++)
		input_set_abs_params(pad, axes[i], -32768, 32767, 0, 0);
	input_set_abs_params(pad, ABS_Z, 0, 255, 0, 0);
	input_set_abs_params(pad, ABS_RZ, 0, 255, 0, 0);
	input_set_abs_params(pad, ABS_HAT0X, -1, 1, 0, 0);
	input_set_abs_params(pad, ABS_HAT0Y, -1, 1, 0, 0);
	input_set_capability(pad, EV_FF, FF_RUMBLE);

	sensor->name = "GameSir G7 Pro Motion Sensors";
	sensor->phys = g->sensor_phys;
	sensor->uniq = g->uniq;
	sensor->id = pad->id;
	sensor->dev.parent = &g->intf->dev;
	__set_bit(INPUT_PROP_ACCELEROMETER, sensor->propbit);
	for (i = 0; i < 3; i++) {
		input_set_abs_params(sensor, ABS_RX + i, -GS8_GYRO_LIMIT, GS8_GYRO_LIMIT, 0, 0);
		input_abs_set_res(sensor, ABS_RX + i, GS8_GYRO_RES);
		input_set_abs_params(sensor, ABS_X + i, -32768, 32767, 0, 0);
		input_abs_set_res(sensor, ABS_X + i, GS8_ACCEL_RES);
	}
	ff = kzalloc_obj(*ff, GFP_KERNEL);
	if (!ff)
		return -ENOMEM;
	INIT_WORK(&ff->work, gs8_ff_work);
	spin_lock_init(&ff->lock);
	ff->usb = target;
	ff->buffer = g->tx_data;
	ret = input_ff_create_memless(pad, ff, gs8_play);
	if (ret) {
		kfree(ff);
		return ret;
	}
	g->ff = ff; /* data now owned by ff-memless */
	return 0;
}

static void gs8_free(struct gs8 *g)
{
	usb_free_urb(g->rx);
	kfree(g->rx_data);
	kfree(g->tx_data);
	kfree(g);
}

static int gs8_probe(struct usb_interface *intf, const struct usb_device_id *id)
{
	struct usb_device *udev = interface_to_usbdev(intf);
	struct usb_endpoint_descriptor *in;
	unsigned long flags;
	struct gs8 *g;
	int ret;

	if (intf != if0 || udev != target || atomic_cmpxchg(&armed, 1, 0) != 1 ||
	    !gs8_layout(udev) || udev->state != USB_STATE_CONFIGURED)
		return -ENODEV;
	ret = usb_find_int_in_endpoint(intf->cur_altsetting, &in);
	if (ret)
		return ret;
	g = kzalloc_obj(*g, GFP_KERNEL);
	if (!g)
		return -ENOMEM;
	g->intf = intf;
	spin_lock_init(&g->rx_lock);
	INIT_WORK(&g->lost, gs8_signal_lost);
	g->rx = usb_alloc_urb(0, GFP_KERNEL);
	g->rx_data = kmalloc(GS8_RX_SIZE, GFP_KERNEL);
	g->tx_data = kmalloc(GS8_FF_SIZE, GFP_KERNEL);
	g->pad = input_allocate_device();
	g->sensor = input_allocate_device();
	ret = -ENOMEM;
	if (!g->rx || !g->rx_data || !g->tx_data || !g->pad || !g->sensor)
		goto free_inputs;
	usb_fill_int_urb(g->rx, udev, usb_rcvintpipe(udev, 2), g->rx_data,
			 GS8_RX_SIZE, gs8_complete, g, in->bInterval);
	ret = gs8_make_inputs(g);
	if (ret)
		goto free_inputs;
	ret = input_register_device(g->sensor);
	if (ret)
		goto free_inputs;
	ret = gs8_feed_start(&g->feed, intf, g->sensor);
	if (ret)
		goto unregister_sensor;
	ret = gs8_rx_start(g);
	if (ret)
		goto stop;
	ret = input_register_device(g->pad);
	if (ret)
		goto stop;
	spin_lock_irqsave(&g->rx_lock, flags);
	g->published = true;
	if (!g->reading) {
		ret = -EIO;
	} else if (g->seen) {
		gs8_ff_gate(g->ff, true);
		gs8_report(g->pad, &g->last);
	}
	spin_unlock_irqrestore(&g->rx_lock, flags);
	if (ret)
		goto stop;
	usb_set_intfdata(intf, g);
	return 0;
stop:
	gs8_pause(g);
	gs8_feed_stop(&g->feed);
unregister_sensor:
	input_unregister_device(g->sensor);
	g->sensor = NULL;
free_inputs:
	if (g->published)
		input_unregister_device(g->pad);
	else if (g->pad)
		input_free_device(g->pad);
	if (g->sensor)
		input_free_device(g->sensor);
	gs8_free(g);
	return ret;
}

static void gs8_disconnect(struct usb_interface *intf)
{
	struct gs8 *g = usb_get_intfdata(intf);

	usb_set_intfdata(intf, NULL);
	gs8_pause(g);
	gs8_feed_stop(&g->feed);
	input_unregister_device(g->pad);
	input_unregister_device(g->sensor);
	gs8_free(g);
}

static int gs8_suspend(struct usb_interface *intf, pm_message_t message)
{
	struct gs8 *g = usb_get_intfdata(intf);

	g->suspended = true;
	gs8_pause(g);
	return 0;
}

static int gs8_resume(struct usb_interface *intf)
{
	struct gs8 *g = usb_get_intfdata(intf);
	int ret;

	g->suspended = false;
	if (!gs8_layout(interface_to_usbdev(intf)))
		return -ENODEV;
	ret = gs8_feed_resume(&g->feed);
	if (ret)
		return ret;
	g->paused = false;
	ret = gs8_rx_start(g);
	if (ret)
		gs8_pause(g);
	return ret;
}

static int gs8_pre_reset(struct usb_interface *intf)
{
	gs8_pause(usb_get_intfdata(intf));
	return 0;
}

static int gs8_post_reset(struct usb_interface *intf)
{
	struct gs8 *g = usb_get_intfdata(intf);

	return g->suspended ? 0 : gs8_resume(intf);
}

static void gs8_shutdown(struct usb_interface *intf)
{
	struct gs8 *g = usb_get_intfdata(intf);

	if (g)
		gs8_pause(g);
}

#define GS8_DEVICE(p, v) { \
	.match_flags = USB_DEVICE_ID_MATCH_DEVICE_AND_VERSION | \
		USB_DEVICE_ID_MATCH_INT_INFO | USB_DEVICE_ID_MATCH_INT_NUMBER, \
	.idVendor = GS8_VENDOR, .idProduct = p, .bcdDevice_lo = v, .bcdDevice_hi = v, \
	.bInterfaceClass = USB_CLASS_VENDOR_SPEC, .bInterfaceSubClass = 0x5d, \
	.bInterfaceProtocol = 1, .bInterfaceNumber = 0 }

static const struct usb_device_id gs8_ids[] = {
	GS8_DEVICE(GS8_CABLE, GS8_CABLE_VERSION),
	GS8_DEVICE(GS8_RADIO, GS8_RADIO_VERSION),
	{}
};

/* Deliberately no hotplug alias, dynamic id or automatic driver handoff. */
static struct usb_driver gs8_driver = {
	.name = GS8_NAME,
	.id_table = gs8_ids,
	.no_dynamic_id = 1,
	.dev_groups = gs8_groups,
	.soft_unbind = 1,
	.probe = gs8_probe,
	.disconnect = gs8_disconnect,
	.suspend = gs8_suspend,
	.resume = gs8_resume,
	.reset_resume = gs8_resume,
	.pre_reset = gs8_pre_reset,
	.post_reset = gs8_post_reset,
	.shutdown = gs8_shutdown,
};

static void gs8_release_target(void)
{
	usb_put_intf(if1);
	usb_put_intf(if0);
	usb_put_dev(target);
}

static int __init gs8_init(void)
{
	int ret;

	if (!*port || !devnum || devnum > 127 ||
	    (strlen(pid) != 4 && (strlen(pid) != 6 || strncmp(pid, "0x", 2))) ||
	    kstrtou16(pid, 16, &product) || (product != GS8_CABLE && product != GS8_RADIO))
		return -EINVAL;
	usb_for_each_dev(NULL, gs8_find);
	if (!target)
		return -ENODEV;
	usb_lock_device(target);
	ret = gs8_layout(target) ? 0 : -ENODEV;
	usb_unlock_device(target);
	if (ret)
		goto put;
	ret = usb_register(&gs8_driver);
	if (ret)
		goto put;
	atomic_set(&armed, 1);
	return 0;
put:
	gs8_release_target();
	return ret;
}

static void __exit gs8_exit(void)
{
	atomic_set(&armed, 0);
	usb_deregister(&gs8_driver);
	gs8_release_target();
}

module_init(gs8_init);
module_exit(gs8_exit);
MODULE_LICENSE("GPL");
MODULE_DESCRIPTION("Single-use GameSir G7 Pro 8K XInput and motion test pair");
