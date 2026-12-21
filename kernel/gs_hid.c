// SPDX-License-Identifier: GPL-2.0-only
/* GameSir G7 Pro HID mode (3537:1022): hid-generic input plus battery.
 * Interface 1 carries the native 10/3c/e0 report as HID input report 0x10
 * (same bytes; byte 0 is the report ID). Passive: no output, no mode switch.
 * Bound only while gs_native is loaded; no autoload.
 */
#include <linux/hid.h>
#include <linux/ktime.h>
#include <linux/module.h>
#include <linux/power_supply.h>
#include <linux/slab.h>
#include <linux/spinlock.h>
#include <linux/workqueue.h>
#include "../src/gs_protocol.h"
#include "gs_hid.h"

#define GSH_REPORT 0x10
#define GSH_STALE_MS 2000
#define GSH_LEVEL_MS 5000

struct gsh_device {
	struct hid_device *hdev;
	struct power_supply *battery; /* lock: published after hid_hw_start() */
	struct power_supply_desc desc;
	struct delayed_work stale;
	spinlock_t lock; /* Serializes reports, stale work and property reads. */
	u64 last_ms, notify_ms; /* lock: last report and last uevent */
	u8 level, charging, notified;
	bool seen, announced; /* lock: last uevent described a live battery */
};

static u64 gsh_now_ms(void)
{
	return ktime_get_ns() / NSEC_PER_MSEC;
}

/* lock held. Reports arrive at about 60 Hz while the controller is on. */
static bool gsh_live(struct gsh_device *h, u64 now)
{
	return h->seen && now - h->last_ms < GSH_STALE_MS;
}

/* Interrupt context. Announce at once when the battery comes online or the
 * charger flag changes; a level-only change at most every five seconds.
 */
static int gsh_raw_event(struct hid_device *hdev, struct hid_report *report, u8 *data, int size)
{
	struct gsh_device *h = hid_get_drvdata(hdev);
	struct power_supply *battery;
	struct gs_frame f;
	unsigned long flags;
	u64 now;
	bool notify;

	if (report->id != GSH_REPORT || size < 0 || gs_decode(data, size, &f) != GS_IMU ||
	    f.battery > 100)
		return 0;
	spin_lock_irqsave(&h->lock, flags);
	now = gsh_now_ms();
	battery = h->battery;
	notify = battery && (!h->announced || !gsh_live(h, now) || f.charging != h->charging ||
			     (f.battery != h->notified && now - h->notify_ms >= GSH_LEVEL_MS));
	h->seen = true;
	h->last_ms = now;
	h->level = f.battery;
	h->charging = f.charging;
	if (notify) {
		h->announced = true;
		h->notified = f.battery;
		h->notify_ms = now;
	}
	spin_unlock_irqrestore(&h->lock, flags);
	if (notify) {
		power_supply_changed(battery);
		schedule_delayed_work(&h->stale, msecs_to_jiffies(GSH_STALE_MS));
	}
	return 0;
}

/* A silent controller goes offline; reports resuming announce it again. */
static void gsh_stale(struct work_struct *work)
{
	struct gsh_device *h = container_of(to_delayed_work(work), struct gsh_device, stale);
	unsigned long flags;
	u64 now, wait = 0;
	bool changed;

	spin_lock_irqsave(&h->lock, flags);
	now = gsh_now_ms();
	changed = h->announced && !gsh_live(h, now);
	if (changed)
		h->announced = false;
	else if (h->announced)
		wait = h->last_ms + GSH_STALE_MS - now;
	spin_unlock_irqrestore(&h->lock, flags);
	if (changed)
		power_supply_changed(h->battery);
	else if (wait)
		schedule_delayed_work(&h->stale, msecs_to_jiffies(wait) + 1);
}

static const enum power_supply_property gsh_battery_props[] = {
	POWER_SUPPLY_PROP_PRESENT, POWER_SUPPLY_PROP_ONLINE, POWER_SUPPLY_PROP_STATUS,
	POWER_SUPPLY_PROP_CAPACITY, POWER_SUPPLY_PROP_SCOPE, POWER_SUPPLY_PROP_MODEL_NAME,
};

/* Same contract as the native battery: capacity always readable (last report,
 * 0 before the first) so UPower accepts the supply; "online" hides it.
 */
static int gsh_battery_get(struct power_supply *psy, enum power_supply_property psp,
			   union power_supply_propval *val)
{
	struct gsh_device *h = power_supply_get_drvdata(psy);
	unsigned long flags;
	u8 level, charging;
	bool live;

	spin_lock_irqsave(&h->lock, flags);
	live = gsh_live(h, gsh_now_ms());
	level = h->level;
	charging = h->charging;
	spin_unlock_irqrestore(&h->lock, flags);
	switch (psp) {
	case POWER_SUPPLY_PROP_PRESENT:
	case POWER_SUPPLY_PROP_ONLINE:
		val->intval = live;
		return 0;
	case POWER_SUPPLY_PROP_STATUS:
		val->intval = !live || charging > 1 ? POWER_SUPPLY_STATUS_UNKNOWN :
			charging ? POWER_SUPPLY_STATUS_CHARGING : POWER_SUPPLY_STATUS_DISCHARGING;
		return 0;
	case POWER_SUPPLY_PROP_CAPACITY:
		val->intval = level;
		return 0;
	case POWER_SUPPLY_PROP_SCOPE:
		val->intval = POWER_SUPPLY_SCOPE_DEVICE;
		return 0;
	case POWER_SUPPLY_PROP_MODEL_NAME:
		val->strval = "GameSir G7 Pro";
		return 0;
	default:
		return -EINVAL;
	}
}

/* Only the interface whose descriptor declares the 64-byte report 0x10. */
static bool gsh_has_battery(struct hid_device *hdev)
{
	struct hid_report *report = hdev->report_enum[HID_INPUT_REPORT].report_id_hash[GSH_REPORT];

	return report && hid_report_len(report) == 64;
}

static int gsh_probe(struct hid_device *hdev, const struct hid_device_id *id)
{
	struct power_supply_config config = {};
	struct power_supply *battery;
	struct gsh_device *h;
	unsigned long flags;
	int ret;

	h = devm_kzalloc(&hdev->dev, sizeof(*h), GFP_KERNEL);
	if (!h)
		return -ENOMEM;
	h->hdev = hdev;
	spin_lock_init(&h->lock);
	INIT_DELAYED_WORK(&h->stale, gsh_stale);
	hid_set_drvdata(hdev, h);
	/* As hid-generic: separate keyboard/mouse/gamepad input devices. */
	hdev->quirks |= HID_QUIRK_INPUT_PER_APP;
	ret = hid_parse(hdev);
	if (ret)
		return ret;
	ret = hid_hw_start(hdev, HID_CONNECT_DEFAULT);
	if (ret)
		return ret;
	if (!gsh_has_battery(hdev))
		return 0;
	/* The battery is optional: hid-generic input works without it. Keep
	 * reports flowing even while no input node is open; h->battery is set
	 * only while this open is held, which gsh_remove() relies on.
	 */
	ret = hid_hw_open(hdev);
	if (ret)
		goto fail;
	/* After hid_hw_start(): UPower classifies by the sibling input devices. */
	h->desc.name = devm_kasprintf(&hdev->dev, GFP_KERNEL, "gsnative-hid-battery-%s",
				      dev_name(&hdev->dev));
	if (!h->desc.name) {
		ret = -ENOMEM;
		goto close;
	}
	h->desc.type = POWER_SUPPLY_TYPE_BATTERY;
	h->desc.properties = gsh_battery_props;
	h->desc.num_properties = ARRAY_SIZE(gsh_battery_props);
	h->desc.get_property = gsh_battery_get;
	config.drv_data = h;
	battery = devm_power_supply_register(&hdev->dev, &h->desc, &config);
	if (IS_ERR(battery)) {
		ret = PTR_ERR(battery);
		goto close;
	}
	spin_lock_irqsave(&h->lock, flags);
	h->battery = battery;
	spin_unlock_irqrestore(&h->lock, flags);
	return 0;
close:
	hid_hw_close(hdev);
fail:
	hid_warn(hdev, "battery setup failed: %d; continuing without\n", ret);
	return 0;
}

static void gsh_remove(struct hid_device *hdev)
{
	struct gsh_device *h = hid_get_drvdata(hdev);

	if (h->battery)
		hid_hw_close(hdev);
	hid_hw_stop(hdev); /* No further raw events. */
	cancel_delayed_work_sync(&h->stale);
	/* devm unregisters the supply after this returns. */
}

static const struct hid_device_id gsh_ids[] = {
	{ HID_USB_DEVICE(0x3537, 0x1022) },
	{ }
};

/* Deliberately no MODULE_DEVICE_TABLE, as for the USB driver. */
static struct hid_driver gsh_driver = {
	.name = "gs_native_hid",
	.id_table = gsh_ids,
	.probe = gsh_probe,
	.remove = gsh_remove,
	.raw_event = gsh_raw_event,
};

int gs_hid_register(void)
{
	return hid_register_driver(&gsh_driver);
}

void gs_hid_unregister(void)
{
	hid_unregister_driver(&gsh_driver);
}
