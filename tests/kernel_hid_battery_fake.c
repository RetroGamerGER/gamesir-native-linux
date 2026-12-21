// SPDX-License-Identifier: GPL-2.0-only
/* Actual HID-mode battery functions, synthetic HID/power-supply core. No kernel/device I/O. */
#include "../src/gs_protocol.h"
#include <assert.h>
#include <errno.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
typedef uint64_t u64;
typedef uint8_t u8;
typedef bool spinlock_t;
#define ARRAY_SIZE(a) (sizeof(a) / sizeof(*(a)))
#define container_of(p, type, member) ((type *)((char *)(p) - offsetof(type, member)))
static void interrupt_on_stale_lock(void);
#define spin_lock_irqsave(x, f) do { interrupt_on_stale_lock(); (f) = 0; assert(!*(x)); *(x) = true; } while (0)
#define spin_unlock_irqrestore(x, f) do { (void)(f); assert(*(x)); *(x) = false; } while (0)
enum power_supply_property {
	POWER_SUPPLY_PROP_STATUS, POWER_SUPPLY_PROP_PRESENT, POWER_SUPPLY_PROP_ONLINE,
	POWER_SUPPLY_PROP_CAPACITY,
	POWER_SUPPLY_PROP_SCOPE, POWER_SUPPLY_PROP_MODEL_NAME, POWER_SUPPLY_PROP_SERIAL_NUMBER,
};
enum { POWER_SUPPLY_STATUS_UNKNOWN, POWER_SUPPLY_STATUS_CHARGING,
       POWER_SUPPLY_STATUS_DISCHARGING };
enum { POWER_SUPPLY_SCOPE_DEVICE = 2 };
enum { HID_INPUT_REPORT };
union power_supply_propval { int intval; const char *strval; };
struct power_supply_desc { const char *name; };
struct power_supply { void *drv_data; unsigned int changes; };
struct work_struct { int unused; };
struct delayed_work { struct work_struct work; bool pending; unsigned long delay; };
struct hid_report { unsigned int id, size; };
struct hid_report_enum { struct hid_report *report_id_hash[256]; };
struct hid_device { struct hid_report_enum report_enum[1]; void *drvdata; };
static u64 clock_ms;
static struct power_supply supply;
static u64 gsh_now_ms(void) { return clock_ms; }
static unsigned long msecs_to_jiffies(u64 ms) { return ms; } /* HZ=1000 */
static void *hid_get_drvdata(struct hid_device *h) { return h->drvdata; }
static void *power_supply_get_drvdata(struct power_supply *p) { return p->drv_data; }
static struct delayed_work *to_delayed_work(struct work_struct *w)
{
	return container_of(w, struct delayed_work, work);
}
static unsigned int hid_report_len(struct hid_report *r)
{
	return ((r->size - 1) >> 3) + 1 + (r->id > 0);
}
static bool schedule_delayed_work(struct delayed_work *w, unsigned long delay)
{
	if (w->pending)
		return false;
	w->pending = true;
	w->delay = delay;
	return true;
}
static void power_supply_changed(struct power_supply *p);
#include "hid-battery-functions.h"

static void power_supply_changed(struct power_supply *p)
{
	assert(!((struct gsh_device *)p->drv_data)->lock); /* Never under the lock. */
	p->changes++;
}

/* Captured on 3537:1022 interface 1, controller idle off the charger. */
static const char capture[] =
	"1000d73ce0808080800f000000000000000200ffff0000baff4320a5ff00000000"
	"630000ffff00ffff00ffff00ffffdf4efea27e7e817f0f0000000000000000";
static struct hid_report battery_report = { .id = 0x10, .size = 63 * 8 };
static struct hid_device hdev;
static struct gsh_device h;

static void event(u8 *data, int size)
{
	assert(!gsh_raw_event(&hdev, hdev.report_enum[0].report_id_hash[data[0]] ?
			      hdev.report_enum[0].report_id_hash[data[0]] : &(struct hid_report){ .id = data[0] },
			      data, size));
}

static void report(u8 level, u8 charging)
{
	u8 data[64] = { 0x10, 0, 1, 0x3c, 0xe0 };

	data[32] = charging;
	data[33] = level;
	event(data, sizeof(data));
}

static bool inject_report;
static void interrupt_on_stale_lock(void)
{
	if (!inject_report)
		return;
	inject_report = false;
	clock_ms++;
	report(90, 0);
}

static void run_work(void)
{
	assert(h.stale.pending);
	clock_ms += h.stale.delay;
	h.stale.pending = false;
	gsh_stale(&h.stale.work);
}

static void bind(bool publish)
{
	h = (struct gsh_device){ .hdev = &hdev };
	supply = (struct power_supply){ .drv_data = &h };
	hdev = (struct hid_device){ .drvdata = &h };
	hdev.report_enum[0].report_id_hash[0x10] = &battery_report;
	if (publish)
		h.battery = &supply;
	clock_ms = 10000;
}

static void expect(int present, int status, int capacity)
{
	union power_supply_propval out;

	assert(!gsh_battery_get(&supply, POWER_SUPPLY_PROP_PRESENT, &out) && out.intval == present);
	assert(!gsh_battery_get(&supply, POWER_SUPPLY_PROP_ONLINE, &out) && out.intval == present);
	assert(!gsh_battery_get(&supply, POWER_SUPPLY_PROP_STATUS, &out) && out.intval == status);
	/* Never an error: offline keeps the last report, 0 before the first. */
	assert(!gsh_battery_get(&supply, POWER_SUPPLY_PROP_CAPACITY, &out) && out.intval == capacity);
}

int main(void)
{
	struct hid_report vendor = { .id = 0x43, .size = 36 * 8 };
	union power_supply_propval text;
	u8 data[64];

	/* Only the interface that declares the 64-byte report 0x10 gets a battery. */
	hdev = (struct hid_device){ 0 };
	assert(!gsh_has_battery(&hdev));
	hdev.report_enum[0].report_id_hash[0x43] = &vendor; /* Interface 0 */
	assert(!gsh_has_battery(&hdev));
	hdev.report_enum[0].report_id_hash[0x10] = &(struct hid_report){ .id = 0x10, .size = 36 * 8 };
	assert(!gsh_has_battery(&hdev));
	hdev.report_enum[0].report_id_hash[0x10] = &battery_report;
	assert(gsh_has_battery(&hdev));

	/* Before the first report: offline, unknown, readable zero; fixed metadata. */
	bind(true);
	expect(0, POWER_SUPPLY_STATUS_UNKNOWN, 0);
	assert(!gsh_battery_get(&supply, POWER_SUPPLY_PROP_SCOPE, &text) &&
	       text.intval == POWER_SUPPLY_SCOPE_DEVICE);
	assert(!gsh_battery_get(&supply, POWER_SUPPLY_PROP_MODEL_NAME, &text) &&
	       !strcmp(text.strval, "GameSir G7 Pro"));
	assert(gsh_battery_get(&supply, POWER_SUPPLY_PROP_SERIAL_NUMBER, &text) == -EINVAL);
	for (size_t i = 0; i < ARRAY_SIZE(gsh_battery_props); i++)
		assert(!gsh_battery_get(&supply, gsh_battery_props[i], &text));

	/* Other reports, short/non-E0 reports and non-percentages are ignored. */
	memset(data, 0, sizeof(data));
	data[0] = 0x43;
	event(data, 37);
	for (size_t i = 0; i < 64; i++)
		sscanf(capture + 2 * i, "%2hhx", &data[i]);
	event(data, 63);
	data[4] = 0xe1;
	event(data, 64);
	data[4] = 0xe0;
	data[33] = 101;
	event(data, 64);
	assert(!h.seen && !supply.changes && !h.stale.pending);

	/* The captured report: 99 %, discharging, announced once. */
	data[33] = 0x63;
	event(data, 64);
	assert(supply.changes == 1 && h.stale.pending);
	expect(1, POWER_SUPPLY_STATUS_DISCHARGING, 99);
	clock_ms += 16;
	event(data, 64);
	assert(supply.changes == 1);

	/* Charger flag 1 in the cradle is announced at once; no invented "full". */
	clock_ms += 16;
	report(100, 1);
	assert(supply.changes == 2);
	expect(1, POWER_SUPPLY_STATUS_CHARGING, 100);
	clock_ms += 16;
	report(100, 0);
	assert(supply.changes == 3);

	/* Level jitter: value is current at once, uevents at most every 5 s. */
	for (unsigned int n = 0; n < 200; n++) {
		clock_ms += 16;
		report(n & 1 ? 99 : 98, 0);
	}
	assert(supply.changes == 3);
	expect(1, POWER_SUPPLY_STATUS_DISCHARGING, 99);
	clock_ms += 2000;
	report(98, 0); /* Suppressed change is announced once the interval ends. */
	assert(supply.changes == 4 && h.notified == 98);

	/* Unknown charger value. */
	clock_ms += 16;
	report(98, 2);
	assert(supply.changes == 5);
	expect(1, POWER_SUPPLY_STATUS_UNKNOWN, 98);
	clock_ms += 16;
	report(98, 0); /* Back to a known charger value. */
	assert(supply.changes == 6);

	/* The stale check re-arms while reports continue, then takes a silent
	 * controller offline once and keeps the last level readable.
	 */
	assert(h.stale.pending);
	h.stale.delay = 1000; /* Work runs while the last report is 1 s old. */
	run_work();
	assert(supply.changes == 6 && h.announced && h.stale.pending && h.stale.delay == 1001);
	report(98, 0);
	run_work();
	assert(supply.changes == 6 && h.announced && h.stale.pending); /* Deadline moved. */
	run_work();
	assert(supply.changes == 7 && !h.announced && !h.stale.pending);
	expect(0, POWER_SUPPLY_STATUS_UNKNOWN, 98);

	/* Reports resuming with the same values announce the battery again. */
	clock_ms += 60000;
	report(98, 0);
	assert(supply.changes == 8 && h.announced && h.stale.pending);
	expect(1, POWER_SUPPLY_STATUS_DISCHARGING, 98);

	/* Reports before the supply is published update state but never notify;
	 * the first report after publication announces it.
	 */
	bind(false);
	report(90, 0);
	assert(h.seen && !h.announced && !h.stale.pending);
	h.battery = &supply;
	clock_ms += 16;
	report(90, 0);
	assert(supply.changes == 1 && h.announced && h.stale.pending);
	expect(1, POWER_SUPPLY_STATUS_DISCHARGING, 90);

	/* An IRQ immediately before the watchdog takes the lock advances last_ms.
	 * The watchdog must re-arm, not underflow and announce a false timeout.
	 */
	bind(true);
	report(90, 0);
	clock_ms += 1990;
	report(90, 0);
	h.stale.delay = 10;
	inject_report = true;
	run_work();
	expect(1, POWER_SUPPLY_STATUS_DISCHARGING, 90);
	assert(!inject_report && h.announced && h.stale.pending && supply.changes == 1);
	run_work();
	expect(0, POWER_SUPPLY_STATUS_UNKNOWN, 90);
	assert(!h.announced && !h.stale.pending && supply.changes == 2);

	printf("PASS: actual HID battery functions; report 0x10 interface selection, captured "
	       "1022 report, ignored reports/values, charger/level uevents with 5 s limit, "
	       "stale timeout and re-arm, resumed stream, reports before publication\n");
	return 0;
}
