// SPDX-License-Identifier: GPL-2.0-only
/*
 * GameSir G7 Pro 8K. Each managed handoff targets one
 * existing IF0. IF1 remains with usbhid. No global port or hotplug policy.
 */
#include <crypto/sha2.h>
#include <linux/capability.h>
#include <linux/completion.h>
#include <linux/kernfs.h>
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
#include "gs8_direct.h"

/* Same shared implementation as kernel/gs_protocol.c; only gs_decode is used. */
#include "../../src/gs_protocol.c"

#define GS8_NAME "gs8_motion"

/* Single allowlist for USB matching, claim parsing and instance checks.
 * Cable and receiver PIDs are explicit. In particular 10b8 is not XInput.
 */
#define GS8_DIRECT_PID 0x10b8
#define GS8_DEVICE(p, lo, hi) { \
	.match_flags = USB_DEVICE_ID_MATCH_DEVICE_AND_VERSION | \
		USB_DEVICE_ID_MATCH_INT_INFO | USB_DEVICE_ID_MATCH_INT_NUMBER, \
	.idVendor = GS8_VENDOR, .idProduct = p, .bcdDevice_lo = lo, .bcdDevice_hi = hi, \
	.bInterfaceClass = USB_CLASS_VENDOR_SPEC, .bInterfaceSubClass = 0x5d, \
	.bInterfaceProtocol = 1, .bInterfaceNumber = 0 }
#define GS8_ANY_REVISION(p) GS8_DEVICE(p, 0x0000, 0xffff)
/* Only these measured versions may receive the extended-report request.
 * Both HID interfaces of all other versions stay with generic HID.
 */
#define GS8_DIRECT_DEVICE(lo, hi) { \
	.match_flags = USB_DEVICE_ID_MATCH_DEVICE_AND_VERSION | \
		USB_DEVICE_ID_MATCH_INT_INFO | USB_DEVICE_ID_MATCH_INT_NUMBER, \
	.idVendor = GS8_VENDOR, .idProduct = GS8_DIRECT_PID, \
	.bcdDevice_lo = lo, .bcdDevice_hi = hi, \
	.bInterfaceClass = USB_CLASS_HID, .bInterfaceNumber = 0 }

static const struct usb_device_id gs8_ids[] = {
	GS8_ANY_REVISION(0x10c7), GS8_ANY_REVISION(0x10c8), /* Nioh 3 */
	GS8_ANY_REVISION(0x10c5), GS8_ANY_REVISION(0x10c6), /* Aimlabs */
	GS8_ANY_REVISION(0x1032), GS8_ANY_REVISION(0x1033), /* Royal2 */
	GS8_ANY_REVISION(0x10b7), GS8_ANY_REVISION(0x10b9), /* Championship */
	GS8_ANY_REVISION(0x1034), GS8_ANY_REVISION(0x1035), /* Black */
	GS8_ANY_REVISION(0x0913), GS8_ANY_REVISION(0x0914), /* White */
	GS8_DEVICE(0x0927, 0x0229, 0x0229), /* Phantom Blade Zero cable */
	GS8_DEVICE(0x0927, 0x0242, 0x0242),
	GS8_DEVICE(0x0928, 0x0137, 0x0137), /* Phantom Blade Zero receiver */
	GS8_DEVICE(0x0928, 0x0142, 0x0142),
	GS8_DIRECT_DEVICE(0x0137, 0x0137),
	GS8_DIRECT_DEVICE(0x0142, 0x0142),
	{}
};

static const struct usb_device_id *gs8_profile(u64 product)
{
	const struct usb_device_id *profile;

	for (profile = gs8_ids; profile->match_flags; profile++)
		if (profile->idProduct == product)
			return profile;
	return NULL;
}

static bool gs8_version(unsigned int product, unsigned int bcd)
{
	const struct usb_device_id *profile;

	/* A PID may have multiple distinct revisions. Never fill the gaps. */
	for (profile = gs8_ids; profile->match_flags; profile++)
		if (profile->idProduct == product && bcd >= profile->bcdDevice_lo &&
		    bcd <= profile->bcdDevice_hi)
			return true;
	return false;
}

struct gs8_id {
	unsigned int bus, devnum, pid;
	u64 device_ino, if0_ino, if1_ino;
};

struct gs8_claim {
	struct gs8_id id;
	struct usb_device *udev;
	struct usb_interface *intf;
	struct task_struct *task;
	bool release, consumed;
};

static struct usb_driver gs8_driver;
static DEFINE_MUTEX(gs8_claim_lock);
static DEFINE_SPINLOCK(gs8_gate_lock);
static struct gs8_claim *gs8_pending;

struct gs8_ff {
	spinlock_t lock; /* protects the latest request and its queueing gate */
	struct work_struct work;
	struct usb_device *usb;
	u8 *buffer;
	u8 strong, weak;
	bool enabled, may_be_on;
};

struct gs8 {
	struct gs8_id id;
	struct usb_interface *intf;
	struct gs8_feed feed;
	struct completion first;
	struct delayed_work watchdog;
	unsigned long deadline;
	bool direct;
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

#include "gs8_hid.h"

static ssize_t motion_state_show(struct device *dev, struct device_attribute *attr, char *buf)
{
	struct gs8 *g = usb_get_intfdata(to_usb_interface(dev));
	unsigned long flags;
	const char *state;

	if (!g)
		return -ENODEV;
	if (g->direct) {
		spin_lock_irqsave(&g->rx_lock, flags);
		state = !g->reading ? "stopped" : g->seen ? "live" : "waiting";
		spin_unlock_irqrestore(&g->rx_lock, flags);
		return sysfs_emit(buf, "%s\n", state);
	}
	spin_lock_irqsave(&gs8_stream_lock, flags);
	state = !g->feed.enabled ? "stopped" : g->feed.live ? "live" : "waiting";
	spin_unlock_irqrestore(&gs8_stream_lock, flags);
	return sysfs_emit(buf, "%s\n", state);
}
static DEVICE_ATTR_RO(motion_state);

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
	&dev_attr_motion_state.attr,
	NULL,
};
ATTRIBUTE_GROUPS(gs8);

static bool gs8_shape(struct usb_interface *intf, u8 index, bool direct)
{
	struct usb_host_interface *alt = intf->cur_altsetting;
	struct usb_interface_descriptor *d;
	u8 address = index ? 4 : 2;
	bool hid = index || direct;
	unsigned int ends = 0, i;

	if (!alt || !alt->endpoint)
		return false;
	d = &alt->desc;
	if (d->bInterfaceNumber != index || d->bAlternateSetting ||
	    d->bInterfaceClass != (hid ? USB_CLASS_HID : USB_CLASS_VENDOR_SPEC) ||
	    d->bInterfaceSubClass != (hid ? 0 : 0x5d) ||
	    d->bInterfaceProtocol != (hid ? 0 : 1) || d->bNumEndpoints != 2)
		return false;
	for (i = 0; i < 2; i++) {
		struct usb_endpoint_descriptor *ep = &alt->endpoint[i].desc;

		if (ep->bmAttributes != USB_ENDPOINT_XFER_INT || !ep->bInterval ||
		    le16_to_cpu(ep->wMaxPacketSize) != (hid ? 64 : GS8_RX_SIZE) ||
		    (direct && ep->bInterval != (!index && ep->bEndpointAddress == 2 ? 10 : 1)))
			return false;
		if (ep->bEndpointAddress == address)
			ends |= 1;
		else if (ep->bEndpointAddress == (address | USB_DIR_IN))
			ends |= 2;
	}
	return ends == 3;
}

/* Exact decimal fields, one space between fields and one terminal newline. */
static int gs8_parse(struct gs8_id *id, const char *buf, size_t count)
{
	char line[128], *tail = line, *word;
	u64 v[6];
	unsigned int i;

	if (!count || count > sizeof(line) || buf[count - 1] != '\n' || memchr(buf, 0, count))
		return -EINVAL;
	memcpy(line, buf, count - 1);
	line[count - 1] = 0;
	for (i = 0; i < ARRAY_SIZE(v); i++) {
		word = strsep(&tail, " ");
		if (!word || !*word || word[strspn(word, "0123456789")] ||
		    kstrtou64(word, 10, &v[i]) || !v[i])
			return -EINVAL;
	}
	if (tail || v[0] > 255 || v[1] > 127 || !gs8_profile(v[2]) ||
	    v[3] == v[4] || v[3] == v[5] || v[4] == v[5])
		return -EINVAL;
	*id = (struct gs8_id) {
		.bus = v[0], .devnum = v[1], .pid = v[2],
		.device_ino = v[3], .if0_ino = v[4], .if1_ino = v[5],
	};
	return 0;
}

static bool gs8_registered(struct device *dev, u64 inode)
{
	return device_is_registered(dev) && dev->kobj.sd && kernfs_ino(dev->kobj.sd) == inode;
}

/* Parent USB device lock held, including during probe and PM callbacks. */
static struct usb_interface *gs8_layout(struct usb_device *udev, const struct gs8_id *id)
{
	struct usb_host_config *conf = udev->actconfig;
	struct usb_interface *if0, *if1;
	bool direct = id->pid == GS8_DIRECT_PID;

	if (!udev->parent || !udev->bus || udev->bus->busnum != id->bus ||
	    udev->devnum != id->devnum || udev->state != USB_STATE_CONFIGURED ||
	    !udev->authorized || !gs8_registered(&udev->dev, id->device_ino) ||
	    le16_to_cpu(udev->descriptor.idVendor) != GS8_VENDOR ||
	    le16_to_cpu(udev->descriptor.idProduct) != id->pid ||
	    !gs8_version(id->pid, le16_to_cpu(udev->descriptor.bcdDevice)) ||
	    !conf || conf->desc.bConfigurationValue != 1 || conf->desc.bNumInterfaces != 2)
		return NULL;
	if0 = usb_ifnum_to_if(udev, 0);
	if1 = usb_ifnum_to_if(udev, 1);
	if (!if0 || !if1 || !if0->authorized || !if1->authorized ||
	    !gs8_registered(&if0->dev, id->if0_ino) || !gs8_registered(&if1->dev, id->if1_ino) ||
	    !gs8_shape(if0, 0, direct) || !gs8_shape(if1, 1, direct) ||
	    (direct && (udev->speed != USB_SPEED_FULL || !udev->product ||
			strcmp(udev->product, "GameSir-G7 Pro 8K"))) ||
	    if1->condition != USB_INTERFACE_BOUND ||
	    !if1->dev.driver || strcmp(if1->dev.driver->name, "usbhid"))
		return NULL;
	return if0;
}

static int gs8_find(struct usb_device *udev, void *data)
{
	struct gs8_claim *claim = data;
	struct usb_interface *intf;

	if (!udev->bus || udev->bus->busnum != claim->id.bus ||
	    READ_ONCE(udev->devnum) != claim->id.devnum)
		return 0;
	usb_lock_device(udev);
	intf = gs8_layout(udev, &claim->id);
	if (intf) {
		claim->udev = usb_get_dev(udev);
		claim->intf = usb_get_intf(intf);
	}
	usb_unlock_device(udev);
	return intf ? 1 : 0;
}

/* Only the synchronous attach call may consume this one-shot probe gate.
 * Never take gs8_claim_lock from probe, disconnect or a PM callback.
 */
static bool gs8_consume(struct usb_interface *intf, struct gs8_id *id)
{
	struct gs8_claim *claim;
	unsigned long flags;
	bool allowed = false;

	spin_lock_irqsave(&gs8_gate_lock, flags);
	claim = gs8_pending;
	if (claim && claim->task == current && claim->intf == intf && !claim->consumed) {
		claim->consumed = true;
		*id = claim->id;
		allowed = true;
	}
	spin_unlock_irqrestore(&gs8_gate_lock, flags);
	return allowed;
}

static int gs8_acquire(struct gs8_claim *claim)
{
	unsigned long flags;
	int ret;

	spin_lock_irqsave(&gs8_gate_lock, flags);
	gs8_pending = claim;
	spin_unlock_irqrestore(&gs8_gate_lock, flags);
	ret = device_driver_attach(&gs8_driver.driver, &claim->intf->dev);
	spin_lock_irqsave(&gs8_gate_lock, flags);
	gs8_pending = NULL;
	spin_unlock_irqrestore(&gs8_gate_lock, flags);
	return !ret && !claim->consumed ? -ENODEV : ret;
}

static bool gs8_descriptors(struct usb_device *udev);

/* The bus iterator pins the driver registration. Keep the original module for the
 * entire exchange, including a possible rollback after a failed native probe.
 */
static int gs8_handoff(struct device_driver *stock, void *data)
{
	struct gs8_claim *claim = data;
	struct usb_device *udev = claim->udev;
	struct usb_interface *intf = claim->intf;
	struct device_driver *native = &gs8_driver.driver;
	struct device_driver *from = claim->release ? native : stock;
	struct device_driver *to = claim->release ? stock : native;
	struct device *dev = &intf->dev;
	int ret = -ENODEV;
	bool direct = claim->id.pid == GS8_DIRECT_PID;

	if (strcmp(stock->name, direct ? "usbhid" : "xpad"))
		return 0;
	/* Generic HID cannot decode the extended report after closing.
	 * Require controller power-off before removal, never claim a return.
	 */
	if (claim->release && direct)
		return -EOPNOTSUPP;
	if (!try_module_get(stock->owner))
		return -ENODEV;
	usb_lock_device(udev);
	if (gs8_layout(udev, &claim->id) != intf)
		goto out;
	if (dev->driver != from || intf->condition != USB_INTERFACE_BOUND) {
		ret = -EBUSY;
		goto out;
	}
	if ((direct && !gs8_descriptors(udev)) ||
	    dev->bus->match(dev, stock) <= 0 ||
	    (!claim->release && dev->bus->match(dev, native) <= 0))
		goto out;
	device_release_driver(dev);
	usb_unlock_device(udev);

	/* attach takes the parent lock internally. Never detach a new winner.
	 * The pinned interface cannot be replaced by a replug at the same port.
	 */
	ret = claim->release ? device_driver_attach(stock, dev) : gs8_acquire(claim);
	usb_lock_device(udev);
	if (gs8_layout(udev, &claim->id) != intf) {
		ret = -ENODEV;
		goto out;
	}
	if (dev->driver == to && intf->condition == USB_INTERFACE_BOUND &&
	    (claim->release || claim->consumed)) {
		ret = 1;
		goto out;
	}
	if (ret >= 0)
		ret = -EBUSY;
	if (!claim->release && !dev->driver && intf->condition == USB_INTERFACE_UNBOUND) {
		int rollback;

		usb_unlock_device(udev);
		rollback = device_driver_attach(stock, dev);
		usb_lock_device(udev);
		if (rollback || gs8_layout(udev, &claim->id) != intf ||
		    dev->driver != stock || intf->condition != USB_INTERFACE_BOUND)
			ret = -EREMOTEIO;
	}
out:
	usb_unlock_device(udev);
	module_put(stock->owner);
	return ret;
}

static ssize_t gs8_store(const char *buf, size_t count, bool release)
{
	struct gs8_claim claim = { .task = current, .release = release };
	int ret;

	if (!capable(CAP_SYS_ADMIN))
		return -EPERM;
	ret = gs8_parse(&claim.id, buf, count);
	if (ret)
		return ret;
	if (mutex_lock_interruptible(&gs8_claim_lock))
		return -ERESTARTSYS;
	usb_for_each_dev(&claim, gs8_find);
	if (claim.intf) {
		ret = bus_for_each_drv(claim.intf->dev.bus, NULL, &claim, gs8_handoff);
		usb_put_intf(claim.intf);
		usb_put_dev(claim.udev);
	}
	mutex_unlock(&gs8_claim_lock);
	if (ret == 1)
		return count;
	return ret ? ret : -ENODEV;
}

static ssize_t acquire_store(struct device_driver *driver, const char *buf, size_t count)
{
	return gs8_store(buf, count, false);
}
static DRIVER_ATTR_WO(acquire);

static ssize_t release_xpad_store(struct device_driver *driver, const char *buf, size_t count)
{
	return gs8_store(buf, count, true);
}
static DRIVER_ATTR_WO(release_xpad);

static struct attribute *gs8_driver_attrs[] = {
	&driver_attr_acquire.attr,
	&driver_attr_release_xpad.attr,
	NULL,
};
ATTRIBUTE_GROUPS(gs8_driver);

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

#include "gs8_receiver.h"

static int gs8_make_inputs(struct gs8 *g)
{
	struct usb_device *udev = interface_to_usbdev(g->intf);
	static const unsigned int axes[] = {ABS_X, ABS_Y, ABS_RX, ABS_RY};
	struct input_dev *pad = g->pad, *sensor = g->sensor;
	int limit = g->direct ? GS8_DIRECT_GYRO_LIMIT : GS8_GYRO_LIMIT;
	struct gs8_ff *ff;
	unsigned int i;
	int ret;

	usb_make_path(udev, g->pad_phys, sizeof(g->pad_phys));
	strlcat(g->pad_phys, "/input0", sizeof(g->pad_phys));
	usb_make_path(udev, g->sensor_phys, sizeof(g->sensor_phys));
	strlcat(g->sensor_phys, "/input1", sizeof(g->sensor_phys));
	snprintf(g->uniq, sizeof(g->uniq), "gsn-%s-%016llx",
		 dev_name(&g->intf->dev), (unsigned long long)get_random_u64());
	pad->name = "GameSir G7 Pro 8K";
	pad->phys = g->pad_phys;
	pad->uniq = g->uniq;
	pad->dev.parent = &g->intf->dev;
	usb_to_input_id(udev, &pad->id);
	for (i = 0; i < ARRAY_SIZE(gs8_keys); i++)
		if (gs8_keys[i])
			input_set_capability(pad, EV_KEY, gs8_keys[i]);
	input_set_capability(pad, EV_KEY, BTN_MODE);
	for (i = 0; i < ARRAY_SIZE(gs8_extra_keys); i++)
		input_set_capability(pad, EV_KEY, gs8_extra_keys[i]);
	for (i = 0; i < ARRAY_SIZE(axes); i++)
		input_set_abs_params(pad, axes[i], -32768, 32767, 0, 0);
	input_set_abs_params(pad, ABS_Z, 0, 255, 0, 0);
	input_set_abs_params(pad, ABS_RZ, 0, 255, 0, 0);
	input_set_abs_params(pad, ABS_HAT0X, -1, 1, 0, 0);
	input_set_abs_params(pad, ABS_HAT0Y, -1, 1, 0, 0);
	if (!g->direct)
		input_set_capability(pad, EV_FF, FF_RUMBLE);

	sensor->name = "GameSir G7 Pro Motion Sensors";
	sensor->phys = g->sensor_phys;
	sensor->uniq = g->uniq;
	sensor->id = pad->id;
	sensor->dev.parent = &g->intf->dev;
	__set_bit(INPUT_PROP_ACCELEROMETER, sensor->propbit);
	for (i = 0; i < 3; i++) {
		input_set_abs_params(sensor, ABS_RX + i, -limit, limit, 0, 0);
		input_abs_set_res(sensor, ABS_RX + i, GS8_GYRO_RES);
		input_set_abs_params(sensor, ABS_X + i, -32768, 32767, 0, 0);
		input_abs_set_res(sensor, ABS_X + i, GS8_ACCEL_RES);
	}
	if (g->direct)
		return 0;
	ff = kzalloc_obj(*ff, GFP_KERNEL);
	if (!ff)
		return -ENOMEM;
	INIT_WORK(&ff->work, gs8_ff_work);
	spin_lock_init(&ff->lock);
	ff->usb = udev;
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
	struct gs8_id instance;
	unsigned long flags;
	struct gs8 *g;
	int ret;

	if (!gs8_consume(intf, &instance) || gs8_layout(udev, &instance) != intf)
		return -ENODEV;
	ret = usb_find_int_in_endpoint(intf->cur_altsetting, &in);
	if (ret)
		return ret;
	g = kzalloc_obj(*g, GFP_KERNEL);
	if (!g)
		return -ENOMEM;
	g->id = instance;
	g->direct = instance.pid == GS8_DIRECT_PID;
	g->intf = intf;
	spin_lock_init(&g->rx_lock);
	INIT_WORK(&g->lost, gs8_signal_lost);
	g->rx = usb_alloc_urb(0, GFP_KERNEL);
	g->rx_data = kmalloc(g->direct ? 64 : GS8_RX_SIZE, GFP_KERNEL);
	g->tx_data = kmalloc(g->direct ? GS8_DIRECT_START_SIZE : GS8_FF_SIZE, GFP_KERNEL);
	g->pad = input_allocate_device();
	g->sensor = input_allocate_device();
	ret = -ENOMEM;
	if (!g->rx || !g->rx_data || !g->tx_data || !g->pad || !g->sensor)
		goto free_inputs;
	usb_fill_int_urb(g->rx, udev, usb_rcvintpipe(udev, 2), g->rx_data,
			 g->direct ? 64 : GS8_RX_SIZE,
			 g->direct ? gs8_complete_direct : gs8_complete, g, in->bInterval);
	ret = gs8_make_inputs(g);
	if (ret)
		goto free_inputs;
	ret = input_register_device(g->sensor);
	if (ret)
		goto free_inputs;
	if (g->direct) {
		init_completion(&g->first);
		INIT_DELAYED_WORK(&g->watchdog, gs8_timeout_direct);
		ret = input_register_device(g->pad);
		if (ret)
			goto unregister_sensor;
		g->published = true;
		ret = gs8_start_direct(g);
		if (ret)
			goto unregister_sensor;
		usb_set_intfdata(intf, g);
		return 0;
	}
	ret = gs8_feed_start(g);
	if (ret)
		goto unregister_sensor;
	ret = gs8_feed_resume(&g->feed);
	if (ret)
		goto stop;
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
	if (g->direct) {
		gs8_stop_direct(g);
	} else {
		gs8_pause(g);
		gs8_feed_stop(&g->feed);
	}
	input_unregister_device(g->pad);
	input_unregister_device(g->sensor);
	gs8_free(g);
}

static int gs8_suspend(struct usb_interface *intf, pm_message_t message)
{
	struct gs8 *g = usb_get_intfdata(intf);

	g->suspended = true;
	if (g->direct)
		gs8_stop_direct(g);
	else
		gs8_pause(g);
	return 0;
}

static int gs8_resume(struct usb_interface *intf)
{
	struct gs8 *g = usb_get_intfdata(intf);
	int ret;

	g->suspended = false;
	if (gs8_layout(interface_to_usbdev(intf), &g->id) != intf)
		return -ENODEV;
	if (g->direct)
		return gs8_start_direct(g);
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
	struct gs8 *g = usb_get_intfdata(intf);

	if (g->direct)
		gs8_stop_direct(g);
	else
		gs8_pause(g);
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
		gs8_pre_reset(intf);
}

/* Deliberately no hotplug alias, dynamic id or automatic driver handoff. */
static struct usb_driver gs8_driver = {
	.name = GS8_NAME,
	.id_table = gs8_ids,
	.no_dynamic_id = 1,
	.dev_groups = gs8_groups,
	.driver = { .groups = gs8_driver_groups },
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

static int __init gs8_init(void)
{
	int ret = hid_register_driver(&gs8_hid_driver);

	if (ret)
		return ret;
	ret = usb_register(&gs8_driver);
	if (ret)
		hid_unregister_driver(&gs8_hid_driver);
	return ret;
}

static void __exit gs8_exit(void)
{
	usb_deregister(&gs8_driver);
	hid_unregister_driver(&gs8_hid_driver);
}

module_init(gs8_init);
module_exit(gs8_exit);
MODULE_LICENSE("GPL");
MODULE_DESCRIPTION("Managed GameSir G7 Pro 8K HID or XInput gamepad and motion pair");
