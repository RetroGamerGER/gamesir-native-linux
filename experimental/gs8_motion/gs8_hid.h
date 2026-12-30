/* SPDX-License-Identifier: GPL-2.0-only */
/* IF1 keeps the regular USB HID transport, mouse, keyboard and hidraw.
 * This HID driver listens to vendor report 0x12. It never submits a second
 * USB read or claims a raw device file. Only a managed IF0 pair can enable
 * the two read-only vendor requests. Unpaired HID devices stay passive.
 */
#ifndef GS8_HID_H
#define GS8_HID_H

#include <linux/hid.h>

struct gs8_port {
	struct list_head node;
	struct hid_device *hid;
	struct hid_report *output;
	struct gs8_feed *feed;
	struct delayed_work heartbeat;
	unsigned int wakeup;
	bool suspended, phantom;
};

static DEFINE_MUTEX(gs8_links);
static LIST_HEAD(gs8_ports);

/* Keep the exact IF1 object pinned while the sibling IF0 is claimed.
 * Only a new HID child of this same interface may restore a lost link.
 */
struct gs8_pair {
	struct list_head node;
	struct usb_interface *if1;
	struct gs8_feed *feed;
	unsigned int pid;
};

static LIST_HEAD(gs8_pairs);

/* Enforce the exact vendor report format again in the kernel. */
static struct hid_report *gs8_vendor(struct hid_device *hid, unsigned int type, u8 id)
{
	struct hid_report *r = hid->report_enum[type].report_id_hash[id];
	struct hid_field *field;

	if (!r || r->size != 504 || r->maxfield != 1)
		return NULL;
	field = r->field[0];
	if (field->report_size != 8 || field->report_count != 63 ||
	    field->report_offset || !field->maxusage ||
	    (field->usage[0].hid >> 16) < 0xff00)
		return NULL;
	return r;
}

static void gs8_heartbeat(struct work_struct *work)
{
	struct gs8_port *p = container_of(to_delayed_work(work), struct gs8_port, heartbeat);
	struct hid_field *field = p->output->field[0];
	unsigned long flags;
	u8 opcode;

	spin_lock_irqsave(&gs8_stream_lock, flags);
	if (!p->feed || !p->feed->enabled) {
		spin_unlock_irqrestore(&gs8_stream_lock, flags);
		return;
	}
	opcode = gs8_command(p->phantom, p->feed->live, &p->wakeup);
	spin_unlock_irqrestore(&gs8_stream_lock, flags);

	/* The usbhid request queue formats the numbered 64-byte output.
	 * No feature writes, mode changes, rumble or profile updates.
	 */
	memset(field->value, 0, sizeof(*field->value) * 63);
	field->value[0] = opcode;
	hid_hw_request(p->hid, p->output, HID_REQ_SET_REPORT);

	spin_lock_irqsave(&gs8_stream_lock, flags);
	if (p->feed && p->feed->enabled)
		mod_delayed_work(system_percpu_wq, &p->heartbeat,
				 msecs_to_jiffies(opcode == 0x0b ? 30 : 480));
	spin_unlock_irqrestore(&gs8_stream_lock, flags);
}

static int gs8_raw(struct hid_device *hid, struct hid_report *report, u8 *data, int len)
{
	struct gs8_port *p = hid_get_drvdata(hid);
	unsigned long flags;

	if (!p || report->type != HID_INPUT_REPORT || report->id != 0x12)
		return 0;
	spin_lock_irqsave(&gs8_stream_lock, flags);
	gs8_accept(p->feed, data, len);
	spin_unlock_irqrestore(&gs8_stream_lock, flags);
	/* Always preserve the original report for the AppImage and hidraw. */
	return 0;
}

/* Start and stop are serialized by gs8_links. No worker takes this mutex. */
static void gs8_refresh(struct gs8_port *p)
{
	struct gs8_feed *s = p->feed;
	unsigned long flags;
	bool enable;

	if (!s)
		return;
	enable = !s->paused && !p->suspended;
	spin_lock_irqsave(&gs8_stream_lock, flags);
	if (s->enabled == enable) {
		spin_unlock_irqrestore(&gs8_stream_lock, flags);
		return;
	}
	s->enabled = enable;
	if (enable) {
		s->has_tick = false;
		p->wakeup = 0;
		mod_delayed_work(system_percpu_wq, &p->heartbeat, 0);
	} else {
		gs8_silence(s);
	}
	spin_unlock_irqrestore(&gs8_stream_lock, flags);
	if (!enable) {
		cancel_delayed_work_sync(&p->heartbeat);
		cancel_delayed_work_sync(&s->timeout);
	}
}

static void gs8_unlink(struct gs8_feed *s)
{
	struct gs8_port *p = s->port;
	unsigned long flags;

	if (!p)
		return;
	s->paused = true;
	gs8_refresh(p);
	spin_lock_irqsave(&gs8_stream_lock, flags);
	p->feed = NULL;
	s->port = NULL;
	spin_unlock_irqrestore(&gs8_stream_lock, flags);
	hid_hw_close(p->hid);
}

static int gs8_link(struct gs8_pair *pair, struct gs8_port *p)
{
	struct gs8_feed *s = pair->feed;
	unsigned long flags;
	int ret;

	if (p->hid->dev.parent != &pair->if1->dev || p->hid->product != pair->pid ||
	    !p->output || p->feed || p->suspended || s->port)
		return -ENODEV;
	ret = hid_hw_open(p->hid);
	if (ret)
		return ret;
	spin_lock_irqsave(&gs8_stream_lock, flags);
	p->feed = s;
	s->port = p;
	s->phantom_radio = pair->pid == 0x0928;
	spin_unlock_irqrestore(&gs8_stream_lock, flags);
	gs8_refresh(p);
	return 0;
}

static int gs8_feed_start(struct gs8 *g)
{
	struct gs8_feed *s = &g->feed;
	struct usb_device *usb = interface_to_usbdev(g->intf);
	struct usb_interface *if1 = usb_ifnum_to_if(usb, 1);
	struct gs8_pair *pair;
	struct gs8_port *p;
	int ret = -ENODEV;

	if (!if1)
		return -ENODEV;
	pair = kzalloc_obj(*pair, GFP_KERNEL);
	if (!pair)
		return -ENOMEM;
	pair->if1 = usb_get_intf(if1);
	pair->pid = g->id.pid;
	pair->feed = s;
	s->sensor = g->sensor;
	s->pad = g->pad;
	s->rx_lock = &g->rx_lock;
	s->reading = &g->reading;
	s->published = &g->published;
	s->paused = true;
	INIT_DELAYED_WORK(&s->timeout, gs8_expire);

	mutex_lock(&gs8_links);
	list_for_each_entry(p, &gs8_ports, node) {
		if (p->hid->dev.parent != &if1->dev)
			continue;
		ret = gs8_link(pair, p);
		if (!ret)
			list_add(&pair->node, &gs8_pairs);
		break;
	}
	mutex_unlock(&gs8_links);
	if (ret) {
		usb_put_intf(pair->if1);
		kfree(pair);
	}
	return ret;
}

static void gs8_feed_pause(struct gs8_feed *s)
{
	mutex_lock(&gs8_links);
	s->paused = true;
	if (s->port)
		gs8_refresh(s->port);
	mutex_unlock(&gs8_links);
}

static int gs8_feed_resume(struct gs8_feed *s)
{
	mutex_lock(&gs8_links);
	s->paused = false;
	if (s->port)
		gs8_refresh(s->port);
	mutex_unlock(&gs8_links);
	return 0;
}

static void gs8_feed_stop(struct gs8_feed *s)
{
	struct gs8_pair *pair, *next;

	mutex_lock(&gs8_links);
	gs8_unlink(s);
	list_for_each_entry_safe(pair, next, &gs8_pairs, node) {
		if (pair->feed == s) {
			list_del(&pair->node);
			usb_put_intf(pair->if1);
			kfree(pair);
			break;
		}
	}
	mutex_unlock(&gs8_links);
}

static int gs8_hid_probe(struct hid_device *hid, const struct hid_device_id *id)
{
	struct gs8_port *p;
	struct gs8_pair *pair;
	int ret;

	p = devm_kzalloc(&hid->dev, sizeof(*p), GFP_KERNEL);
	if (!p)
		return -ENOMEM;
	p->hid = hid;
	p->phantom = hid->product == 0x0927 || hid->product == 0x0928;
	INIT_DELAYED_WORK(&p->heartbeat, gs8_heartbeat);
	hid_set_drvdata(hid, p);
	hid->quirks |= HID_QUIRK_INPUT_PER_APP;
	ret = hid_parse(hid);
	if (ret)
		return ret;
	ret = hid_hw_start(hid, HID_CONNECT_DEFAULT);
	if (ret)
		return ret;
	if (hid_is_usb(hid) && hid->vendor == GS8_VENDOR &&
	    gs8_vendor(hid, HID_INPUT_REPORT, 0x10) &&
	    gs8_vendor(hid, HID_INPUT_REPORT, 0x12))
		p->output = gs8_vendor(hid, HID_OUTPUT_REPORT, 0x0f);
	mutex_lock(&gs8_links);
	list_add(&p->node, &gs8_ports);
	list_for_each_entry(pair, &gs8_pairs, node) {
		if (hid->dev.parent == &pair->if1->dev && !pair->feed->port &&
		    gs8_link(pair, p))
			hid_warn(hid, "8K motion link remains unavailable\n");
	}
	mutex_unlock(&gs8_links);
	return 0;
}

static void gs8_hid_remove(struct hid_device *hid)
{
	struct gs8_port *p = hid_get_drvdata(hid);

	mutex_lock(&gs8_links);
	list_del(&p->node);
	if (p->feed) {
		struct gs8_feed *s = p->feed;
		bool paused = s->paused;

		gs8_unlink(s);
		s->paused = paused;
	}
	mutex_unlock(&gs8_links);
	hid_hw_stop(hid);
	hid_set_drvdata(hid, NULL);
}

static int gs8_hid_pm(struct hid_device *hid, bool suspend)
{
	struct gs8_port *p = hid_get_drvdata(hid);

	mutex_lock(&gs8_links);
	p->suspended = suspend;
	gs8_refresh(p);
	mutex_unlock(&gs8_links);
	return 0;
}

static int gs8_hid_suspend(struct hid_device *hid, pm_message_t msg)
{
	return gs8_hid_pm(hid, true);
}

static int gs8_hid_resume(struct hid_device *hid)
{
	return gs8_hid_pm(hid, false);
}

static int gs8_hid_reset_resume(struct hid_device *hid)
{
#ifdef GS8_HAS_HID_INPUT_RESET
	if (hid->claimed & HID_CLAIMED_INPUT)
		hidinput_reset_resume(hid);
#endif
	return gs8_hid_resume(hid);
}

/* No MODULE_DEVICE_TABLE. The checked service loads both halves together. */
static const struct hid_device_id gs8_hid_ids[] = {
	{ HID_USB_DEVICE(GS8_VENDOR, 0x0927) },
	{ HID_USB_DEVICE(GS8_VENDOR, 0x0928) },
	{ HID_USB_DEVICE(GS8_VENDOR, 0x0913) },
	{ HID_USB_DEVICE(GS8_VENDOR, 0x0914) },
	{ HID_USB_DEVICE(GS8_VENDOR, 0x1032) },
	{ HID_USB_DEVICE(GS8_VENDOR, 0x1033) },
	{ HID_USB_DEVICE(GS8_VENDOR, 0x1034) },
	{ HID_USB_DEVICE(GS8_VENDOR, 0x1035) },
	{ HID_USB_DEVICE(GS8_VENDOR, 0x10b7) },
	{ HID_USB_DEVICE(GS8_VENDOR, 0x10b9) },
	{ HID_USB_DEVICE(GS8_VENDOR, 0x10c5) },
	{ HID_USB_DEVICE(GS8_VENDOR, 0x10c6) },
	{ HID_USB_DEVICE(GS8_VENDOR, 0x10c7) },
	{ HID_USB_DEVICE(GS8_VENDOR, 0x10c8) },
	{}
};

static struct hid_driver gs8_hid_driver = {
	.name = "gs8_sensors",
	.id_table = gs8_hid_ids,
	.probe = gs8_hid_probe,
	.remove = gs8_hid_remove,
	.raw_event = gs8_raw,
	.suspend = gs8_hid_suspend,
	.resume = gs8_hid_resume,
	.reset_resume = gs8_hid_reset_resume,
};
#endif
