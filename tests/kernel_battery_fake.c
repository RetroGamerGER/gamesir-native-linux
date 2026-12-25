// SPDX-License-Identifier: GPL-2.0-only
/* Actual battery adapter functions, synthetic power-supply core. No kernel/device I/O. */
#include "../src/gs_runtime.h"
#include "g7_receiver_fixture.h"
#include <assert.h>
#include <errno.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
typedef uint64_t u64;
typedef uint8_t u8;
#define GFP_KERNEL 0
#define ARRAY_SIZE(a) (sizeof(a) / sizeof(*(a)))
#define spin_lock_irqsave(x, f) do { (f) = 0; assert(!*(x)); *(x) = true; } while (0)
#define spin_unlock_irqrestore(x, f) do { (void)(f); assert(*(x)); *(x) = false; } while (0)
#define kzalloc_obj(v, flags) (fail_alloc ? NULL : calloc(1, sizeof(v)))
#define IS_ERR(p) ((uintptr_t)(p) >= (uintptr_t)-4095)
#define PTR_ERR(p) ((int)(intptr_t)(p))
enum power_supply_property {
	POWER_SUPPLY_PROP_STATUS, POWER_SUPPLY_PROP_PRESENT, POWER_SUPPLY_PROP_ONLINE,
	POWER_SUPPLY_PROP_CAPACITY,
	POWER_SUPPLY_PROP_SCOPE, POWER_SUPPLY_PROP_MODEL_NAME, POWER_SUPPLY_PROP_SERIAL_NUMBER,
};
enum { POWER_SUPPLY_STATUS_UNKNOWN, POWER_SUPPLY_STATUS_CHARGING,
       POWER_SUPPLY_STATUS_DISCHARGING, POWER_SUPPLY_STATUS_FULL = 4 };
enum { POWER_SUPPLY_SCOPE_DEVICE = 2 };
enum { POWER_SUPPLY_TYPE_BATTERY = 1 };
union power_supply_propval { int intval; const char *strval; };
struct power_supply;
struct power_supply_desc {
	const char *name;
	int type;
	const enum power_supply_property *properties;
	size_t num_properties;
	int (*get_property)(struct power_supply *, enum power_supply_property,
			    union power_supply_propval *);
};
struct power_supply_config { void *drv_data; };
struct device { const char *name; };
struct usb_interface { struct device dev; };
struct power_supply {
	const struct power_supply_desc *desc;
	struct device *parent;
	void *drv_data;
	unsigned int changes;
};
struct gsn_device {
	struct usb_interface *intf;
	struct gs_runtime rt;
	struct power_supply *battery;
	struct power_supply_desc *battery_desc;
	char *battery_name;
	u64 battery_ms, battery_notify_ms;
	u8 battery_level, battery_charging, battery_notified;
	bool battery_seen, battery_announced, stopping, lock, report_lock;
	bool output_used, stop_sent;
	int stop_error;
};
static bool fail_alloc, fail_name;
static int register_error;
static u64 clock_ms;
static struct power_supply supply;
static u64 gsn_now_ms(void) { return clock_ms; }
static const char *dev_name(struct device *d) { return d->name; }
static char *kasprintf(int flags, const char *format, const char *name)
{
	char *out = fail_name ? NULL : malloc(96);

	(void)flags;
	if (out)
		snprintf(out, 96, format, name);
	return out;
}
static void *power_supply_get_drvdata(struct power_supply *p) { return p->drv_data; }
static void power_supply_changed(struct power_supply *p)
{
	assert(!((struct gsn_device *)p->drv_data)->lock); /* Never under the runtime lock. */
	p->changes++;
}
static struct power_supply *power_supply_register(struct device *parent,
						  const struct power_supply_desc *desc,
						  const struct power_supply_config *config)
{
	union power_supply_propval value;

	if (register_error)
		return (struct power_supply *)(intptr_t)register_error;
	supply = (struct power_supply){ .desc = desc, .parent = parent,
					.drv_data = config->drv_data };
	/* The real core reads every property for its first uevent. UPower ignores
	 * a device-scope supply for good if capacity is unreadable at that point.
	 */
	for (size_t i = 0; i < desc->num_properties; i++)
		assert(!desc->get_property(&supply, desc->properties[i], &value));
	return &supply;
}
#define spin_lock(x) do { assert(!*(x)); *(x) = true; } while (0)
#define spin_unlock(x) do { assert(*(x)); *(x) = false; } while (0)
static void gsn_neutral_locked(struct gsn_device *g) { assert(g->report_lock && !g->lock); }
/* The battery fixture never enables motor output. */
#define dev_warn(...) ((void)0)
static u8 gsn_sequence(struct gsn_device *g) { abort(); }
static int gsn_send(struct gsn_device *g, const u8 *buf, int length, bool stop) { abort(); }
static void gsn_fault(struct gsn_device *g, int error) { abort(); }
#include "battery-functions.h"

static struct usb_interface intf = { .dev = { .name = "1-7:1.0" } };
static struct gsn_device g;

static void release(void)
{
	free(g.battery_desc);
	free(g.battery_name);
}

static void start_session(void)
{
	g.rt.owner = 1; /* Bootstrap owns the instance when it starts the runtime. */
	assert(!gs_runtime_start_persistent(&g.rt, clock_ms));
}

static void bind(unsigned int pid)
{
	release();
	g = (struct gsn_device){ .intf = &intf };
	assert(!gs_runtime_init(&g.rt, pid, 1));
	clock_ms = 10000;
	assert(!gsn_battery_register(&g) && g.battery == &supply && supply.parent == &intf.dev);
	assert(supply.drv_data == &g && !strcmp(supply.desc->name, "gsnative-battery-1-7:1.0"));
	assert(supply.desc->type == POWER_SUPPLY_TYPE_BATTERY);
	/* UPower needs a readable capacity to accept, and online to hide/show. */
	for (unsigned int want = POWER_SUPPLY_PROP_STATUS; want <= POWER_SUPPLY_PROP_MODEL_NAME; want++) {
		bool listed = false;

		for (size_t i = 0; i < supply.desc->num_properties; i++)
			listed |= supply.desc->properties[i] == want;
		assert(listed);
	}
}

static void setup(void)
{
	bind(0x105e);
	start_session();
}

static int get(enum power_supply_property property, int *value)
{
	union power_supply_propval out = { .intval = -1 };
	int ret = gsn_battery_get(g.battery, property, &out);

	*value = out.intval;
	return ret;
}

static void report(u8 level, u8 charging)
{
	struct gs_frame frame = { .kind = GS_IMU, .battery = level, .charging = charging };

	gs_runtime_note_input(&g.rt, GS_IMU, clock_ms);
	gsn_battery(&g, &frame);
}

static void expect(int present, int status, int capacity)
{
	int value;

	assert(!get(POWER_SUPPLY_PROP_PRESENT, &value) && value == present);
	assert(!get(POWER_SUPPLY_PROP_ONLINE, &value) && value == present);
	assert(!get(POWER_SUPPLY_PROP_STATUS, &value) && value == status);
	/* Never an error: offline keeps the last report, 0 before the first. */
	assert(!get(POWER_SUPPLY_PROP_CAPACITY, &value) && value == capacity);
}

int main(void)
{
	union power_supply_propval text;
	struct gs_frame frame = { .kind = GS_IMU, .battery = 50 };
	int value;

	/* Registration failures leave no supply; the caller's teardown frees memory. */
	g = (struct gsn_device){ .intf = &intf };
	fail_alloc = true;
	assert(gsn_battery_register(&g) == -ENOMEM && !g.battery);
	fail_alloc = false;
	release();
	g = (struct gsn_device){ .intf = &intf };
	fail_name = true;
	assert(gsn_battery_register(&g) == -ENOMEM && !g.battery);
	fail_name = false;
	release();
	g = (struct gsn_device){ .intf = &intf };
	register_error = -EEXIST;
	assert(gsn_battery_register(&g) == -EEXIST && !g.battery);
	register_error = 0;
	/* No supply (e.g. 100a): reports are ignored without touching state. */
	gsn_battery(&g, &frame);
	assert(!g.battery_seen);

	/* Before the first report: offline, unknown, readable zero; fixed metadata. */
	setup();
	expect(0, POWER_SUPPLY_STATUS_UNKNOWN, 0);
	assert(!get(POWER_SUPPLY_PROP_SCOPE, &value) && value == POWER_SUPPLY_SCOPE_DEVICE);
	assert(!gsn_battery_get(g.battery, POWER_SUPPLY_PROP_MODEL_NAME, &text) &&
	       !strcmp(text.strval, "GameSir G7 Pro"));
	assert(get(POWER_SUPPLY_PROP_SERIAL_NUMBER, &value) == -EINVAL);

	/* Observed hardware values: 100 off the charger, then flag 1 in the cradle. */
	report(100, 0);
	assert(supply.changes == 1);
	expect(1, POWER_SUPPLY_STATUS_DISCHARGING, 100);
	clock_ms += 16;
	report(100, 0);
	assert(supply.changes == 1);
	clock_ms += 16;
	report(100, 1);
	assert(supply.changes == 2);
	expect(1, POWER_SUPPLY_STATUS_CHARGING, 100); /* No invented "full" state. */
	clock_ms += 16;
	report(100, 0);
	assert(supply.changes == 3);

	/* Level jitter: value is current at once, uevents at most every 5 s. */
	clock_ms += 6000;
	report(99, 0);
	assert(supply.changes == 4);
	for (unsigned int n = 0; n < 200; n++) {
		clock_ms += 16;
		report(n & 1 ? 99 : 98, 0);
	}
	assert(supply.changes == 4);
	expect(1, POWER_SUPPLY_STATUS_DISCHARGING, 99);
	report(98, 0);
	expect(1, POWER_SUPPLY_STATUS_DISCHARGING, 98);
	clock_ms += 2000;
	report(98, 0); /* Suppressed change is announced once the interval ends. */
	assert(supply.changes == 5 && g.battery_notified == 98);
	clock_ms += 16;
	report(98, 0);
	assert(supply.changes == 5);

	/* Not a percentage / unknown charger value. */
	clock_ms += 16;
	report(101, 1);
	report(255, 0);
	assert(supply.changes == 5);
	expect(1, POWER_SUPPLY_STATUS_DISCHARGING, 98);
	clock_ms += 16;
	report(98, 2);
	assert(supply.changes == 6);
	expect(1, POWER_SUPPLY_STATUS_UNKNOWN, 98);
	clock_ms += 16;
	report(0, 0);
	expect(1, POWER_SUPPLY_STATUS_DISCHARGING, 0);

	/* Hardware regression: receiver-wait reports precede the active session.
	 * An offline uevent there left UPower without any later online event.
	 */
	bind(0x105e);
	report(100, 0);
	clock_ms += 16;
	report(100, 0);
	assert(supply.changes == 0 && !g.battery_announced);
	expect(0, POWER_SUPPLY_STATUS_UNKNOWN, 100);
	start_session();
	clock_ms += 16;
	report(100, 0);
	assert(supply.changes == 1 && g.battery_announced);
	expect(1, POWER_SUPPLY_STATUS_DISCHARGING, 100);
	clock_ms += 16;
	report(100, 0);
	assert(supply.changes == 1);

	/* Silent controller: the runtime's own stale rule takes it offline. */
	setup();
	report(80, 0);
	assert(supply.changes == 1);
	clock_ms += 2001;
	assert(gs_runtime_check_idle(&g.rt, clock_ms) == 1);
	expect(0, POWER_SUPPLY_STATUS_UNKNOWN, 80);
	clock_ms += 60000;
	report(80, 0); /* Same values, but the stream resumed. */
	assert(supply.changes == 2);
	expect(1, POWER_SUPPLY_STATUS_DISCHARGING, 80);

	/* The GIP stream can resume or remain live without a valid battery. */
	for (int silent = 0; silent <= 1; silent++) {
		setup();
		report(72, 1);
		if (silent) {
			clock_ms += 2001;
			assert(!gsn_check_idle(&g) && g.rt.data_stale);
			expect(0, POWER_SUPPLY_STATUS_UNKNOWN, 72);
			assert(supply.changes == 2);
		}
		for (unsigned int n = 0; n < 600; n++) {
			clock_ms += 1000;
			gs_runtime_note_input(&g.rt, GS_PAD_GIP, clock_ms);
			assert(!gsn_check_idle(&g) && !g.rt.data_stale);
			if (silent || n >= 2)
				expect(0, POWER_SUPPLY_STATUS_UNKNOWN, 72);
		}
		assert(supply.changes == 2 && !g.battery_announced);
		report(255, 0);
		expect(0, POWER_SUPPLY_STATUS_UNKNOWN, 72);
		assert(!gsn_check_idle(&g) && supply.changes == 2);
		report(72, 1);
		expect(1, POWER_SUPPLY_STATUS_CHARGING, 72);
		assert(supply.changes == 3 && g.battery_announced);
	}

	/* Halted, stopping or ended runtimes never expose the last level. */
	setup();
	report(70, 1);
	gs_runtime_halt(&g.rt, GS_FAULTED, -EPROTO);
	expect(0, POWER_SUPPLY_STATUS_UNKNOWN, 70);
	setup();
	report(70, 1);
	g.stopping = true;
	expect(0, POWER_SUPPLY_STATUS_UNKNOWN, 70);
	setup();
	report(70, 1);
	assert(!gsn_stop(&g, true));
	expect(0, POWER_SUPPLY_STATUS_UNKNOWN, 70);
	assert(supply.changes == 2 && !g.battery_announced && !g.battery_seen);
	clock_ms += 16;
	report(71, 0); /* A late report cannot reopen a stopped session. */
	assert(!gsn_stop(&g, true));
	expect(0, POWER_SUPPLY_STATUS_UNKNOWN, 70);
	assert(supply.changes == 2 && !g.battery_announced && !g.battery_seen);

	/* Each family member uses the same parser. An invalid or stale level
	 * must not report a live charge even if gamepad data is still arriving. */
	const unsigned int pids[] = {TEST_NATIVE_PIDS};
	for (unsigned int i = 0; i < ARRAY_SIZE(pids); i++) {
		bind(pids[i]);
		start_session();
		report(255, 0);
		expect(0, POWER_SUPPLY_STATUS_UNKNOWN, 0);
		report(61, 0);
		expect(1, POWER_SUPPLY_STATUS_DISCHARGING, 61);
		clock_ms += 3000;
		gs_runtime_note_input(&g.rt, GS_PAD_GIP, clock_ms);
		assert(!gsn_check_idle(&g) && !g.rt.data_stale);
		expect(0, POWER_SUPPLY_STATUS_UNKNOWN, 61);
		report(62, 1);
		expect(1, POWER_SUPPLY_STATUS_CHARGING, 62);
	}

	/* A physical disconnect unregisters the supply instead. */
	setup();
	report(70, 1);
	gs_runtime_halt(&g.rt, GS_DISCONNECTED, -ENODEV);
	assert(!gsn_stop(&g, true));
	assert(supply.changes == 1 && !g.battery_announced && !g.battery_seen);
	release();
	printf("PASS: actual battery adapter for all 20 simulated receivers; registration failures, every property readable at "
	       "registration, offline before data, reports before the active session, observed "
	       "level/charger values, rate-limited level uevents, invalid values, stale/halted/"
	       "stopping runtimes and resumed stream\n");
	return 0;
}
