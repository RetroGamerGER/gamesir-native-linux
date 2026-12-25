// SPDX-License-Identifier: GPL-2.0-only
/* Actual driver claim functions, with no device nodes or real USB operations. */
#include "../src/gs_startup.h"
#include "../src/gs_runtime.h"
#include <assert.h>
#include "g7_receiver_fixture.h"
#include <errno.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/types.h>
typedef uint64_t u64;
#define ARRAY_SIZE(a) (sizeof(a) / sizeof((a)[0]))
#define CAP_SYS_ADMIN 1
#define ERESTARTSYS 512
#define READ_ONCE(a) (a)
#define USB_STATE_CONFIGURED 1
#define USB_STATE_NOTATTACHED 0
#define USB_INTERFACE_UNBOUND 0
#define USB_INTERFACE_BOUND 1
#define USB_INTERFACE_BINDING 2
#define le16_to_cpu(a) (a)
struct task_struct { int id; } owner_task, foreign_task;
static struct task_struct *current = &owner_task;
struct mutex { bool held; };
typedef struct mutex spinlock_t;
static struct mutex claim_lock;
static spinlock_t claim_gate_lock;
static bool lock_interrupted, admin, persistent_mode, bootstrap_mode, enable_output;
static struct gsn_claim *pending_claim;
static int mutex_lock_interruptible(struct mutex *lock)
{
	if (lock_interrupted)
		return 1;
	assert(!lock->held);
	lock->held = true;
	return 0;
}
static void mutex_unlock(struct mutex *lock) { assert(lock->held); lock->held = false; }
static bool mutex_trylock(struct mutex *lock)
{
	if (lock->held)
		return false;
	lock->held = true;
	return true;
}
#define spin_lock(p) assert(mutex_trylock(p))
#define spin_unlock(p) mutex_unlock(p)
#define spin_lock_irqsave(lock, flags) do { (flags) = 0; assert(!(lock)->held); (lock)->held = true; } while (0)
#define spin_unlock_irqrestore(lock, flags) do { (void)(flags); assert((lock)->held); (lock)->held = false; } while (0)
struct kernfs_node { u64 id; } device_node, parent_node, interface_node;
struct module { unsigned int refs; bool unloading; } xpad_module;
struct device_driver { const char *name; struct module *owner; };
struct device;
struct bus_type { int (*match)(struct device *, const struct device_driver *); };
struct device {
	struct device_driver *driver;
	const struct bus_type *bus;
	struct { struct kernfs_node *sd; } kobj;
	bool registered;
	const char *name;
};
struct usb_driver { struct device_driver driver; } gsn_driver = { .driver = { .name = "gs_native" } };
struct device_driver xpad = { .name = "xpad", .owner = &xpad_module }, foreign_driver = { .name = "usbfs" };
struct usb_bus { unsigned busnum; } bus;
struct usb_endpoint_descriptor {
	unsigned bEndpointAddress, bmAttributes, wMaxPacketSize, bInterval;
};
struct usb_host_interface {
	struct { unsigned bInterfaceNumber, bAlternateSetting, bInterfaceClass,
		bInterfaceSubClass, bInterfaceProtocol, bNumEndpoints; } desc;
	struct { struct usb_endpoint_descriptor desc; } endpoint[2];
} alt, secondary_alt;
struct usb_host_config { struct { unsigned bConfigurationValue, bNumInterfaces; } desc; } config;
struct usb_interface;
struct usb_device {
	struct usb_device *parent;
	struct usb_bus *bus;
	unsigned devnum, state, portnum;
	struct { unsigned idVendor, idProduct; } descriptor;
	struct usb_host_config *actconfig;
	const char *product;
	struct device dev;
	bool locked;
} root_usb, target_usb;
struct usb_interface {
	struct usb_device *udev;
	struct usb_host_interface *cur_altsetting;
	struct device dev;
	unsigned refs, condition;
	bool authorized;
	struct gsn_device *data;
} target_intf, foreign_intf, secondary_intf;
#define usb_get_intfdata(i) ((i)->data)
struct kref { unsigned int refs; };
#define kref_read(p) ((p)->refs)
struct gsn_boot {
	struct kref ref;
	spinlock_t lock;
	struct gs_startup core;
	struct usb_device *origin, *root, *parent;
	unsigned int portnum;
} boot;
struct gsn_device {
	struct kref ref;
	struct usb_device *udev;
	struct usb_interface *intf;
	struct mutex io_lock;
	spinlock_t lock;
	struct gs_boot_device identity;
	struct gsn_boot *boot;
	struct gs_runtime rt;
	struct gs_tmr tmr;
	bool end_succeeded, upgrade_releasing, stopping, pm_quiesced, resume_ready, resuming;
	bool output_used, stop_sent;
	int stop_error;
} session;
static struct mutex interface_lock;
static bool device_trylock(struct device *device)
{
	assert(target_usb.locked && device == &target_intf.dev);
	return mutex_trylock(&interface_lock);
}
static void device_unlock(struct device *device)
{
	assert(target_usb.locked && device == &target_intf.dev);
	mutex_unlock(&interface_lock);
}
#define interface_to_usbdev(i) ((i)->udev)
#define usb_endpoint_type(e) ((e)->bmAttributes & 3)
#define usb_endpoint_maxp(e) ((e)->wMaxPacketSize)
#define usb_endpoint_is_int_in(e) (usb_endpoint_type(e) == 3 && ((e)->bEndpointAddress & 128))
#define usb_endpoint_is_int_out(e) (usb_endpoint_type(e) == 3 && !((e)->bEndpointAddress & 128))
#define device_is_registered(d) ((d)->registered)
#define dev_name(d) ((d)->name)
#define kernfs_ino(n) ((n)->id)
static bool capable(unsigned capability) { return admin; }
static int kstrtou64(const char *value, int base, u64 *number)
{
	char *end;
	errno = 0;
	*number = strtoull(value, &end, base);
	return errno || *end ? -EINVAL : 0;
}
static void usb_lock_device(struct usb_device *device) { assert(!device->locked); device->locked = true; }
static void usb_unlock_device(struct usb_device *device) { assert(device->locked); device->locked = false; }
static bool interface_replaced;
static struct usb_interface *usb_ifnum_to_if(struct usb_device *device, unsigned number)
{
	assert(device->locked && device == &target_usb && number <= 1);
	if (number == 1)
		return secondary_intf.dev.registered ? &secondary_intf : NULL;
	return interface_replaced ? &foreign_intf : &target_intf;
}
static struct usb_interface *usb_get_intf(struct usb_interface *intf) { intf->refs++; return intf; }
static void usb_put_intf(struct usb_interface *intf) { assert(intf->refs > 1); intf->refs--; }
static unsigned enumerations, attaches, releases, requested_pid;
static bool acquire;
static int mutation;
enum return_event { RETURN_NORMAL, RETURN_REMOVE, RETURN_XPAD_BOUND, RETURN_OTHER_BOUND,
	RETURN_PROBE_ERROR, RETURN_IF_CHANGED, RETURN_STILL_BINDING, RETURN_NEW_INODE };
static enum return_event return_event;
static bool return_mode, upgrade_mode, xpad_present;
static int xpad_match_result;
static unsigned return_attaches;

static bool try_module_get(struct module *module)
{
	if (module && module->unloading)
		return false;
	if (module)
		module->refs++;
	return true;
}

static void module_put(struct module *module)
{
	if (module) {
		assert(module->refs);
		module->refs--;
	}
}

static int match_xpad(struct device *device, const struct device_driver *driver)
{
	assert(device == &target_intf.dev && driver == &xpad && target_usb.locked);
	assert(xpad_module.refs == 1 && target_intf.refs == 2);
	return xpad_match_result;
}

static const struct bus_type usb_bus_type = { .match = match_xpad };

static int bus_for_each_drv(const struct bus_type *b, struct device_driver *start,
			    void *context, int (*visit)(struct device_driver *, void *))
{
	struct device_driver *drivers[] = {&foreign_driver, &xpad, &gsn_driver.driver};

	assert(b == &usb_bus_type && !start && !target_usb.locked && return_mode);
	assert(target_intf.refs == 2 && claim_lock.held && !claim_gate_lock.held);
	if (return_event == RETURN_IF_CHANGED)
		interface_replaced = true;
	for (unsigned int i = 0; i < ARRAY_SIZE(drivers); i++) {
		if (drivers[i] == &xpad && !xpad_present)
			continue;
		int ret = visit(drivers[i], context);
		if (ret)
			return ret;
	}
	return 0;
}
static void device_release_driver(struct device *device)
{
	assert(target_usb.locked && claim_lock.held && !claim_gate_lock.held);
	assert(device == &target_intf.dev);
	if (upgrade_mode) {
		assert(!interface_lock.held && !session.io_lock.held && !session.lock.held);
		assert(!boot.lock.held && session.upgrade_releasing);
		assert(device->driver == &gsn_driver.driver && xpad_module.refs == (unsigned)return_mode);
		target_intf.condition = USB_INTERFACE_UNBOUND;
		target_intf.data = NULL;
	} else if (return_mode)
		assert(device->driver == &gsn_driver.driver && xpad_module.refs == 1);
	else
		assert(claim_lock.held && device->driver == &xpad);
	assert(target_intf.refs == 2); /* Pinned before optional detach. */
	releases++;
	device->driver = NULL;
	if (upgrade_mode && mutation == 1)
		target_usb.state = USB_STATE_NOTATTACHED;
	if (upgrade_mode && mutation == 2)
		device->driver = &foreign_driver;
	if (upgrade_mode && mutation == 3)
		target_intf.data = &session;
}
static int usb_for_each_dev(void *data, int (*callback)(struct usb_device *, void *))
{
	enumerations++;
	assert(!callback(&root_usb, data));
	return callback(&target_usb, data);
}
static bool boot_pending;
static bool gsn_boot_pending(struct usb_device *udev) { return boot_pending; }
static int device_driver_attach(const struct device_driver *, struct device *);
typedef ssize_t (*store_fn)(struct device_driver *, const char *, size_t);
struct attribute { const char *name; store_fn store; };
struct driver_attribute { struct attribute attr; };
struct usb_device_id { unsigned int vendor, product, interface_number; };
#define USB_DEVICE_INTERFACE_NUMBER(vid, pid, ifnum) vid, pid, ifnum
#define __ATTR_WO(name) { .attr = { #name, name##_store } }
#define DRIVER_ATTR_WO(name) struct driver_attribute driver_attr_##name = __ATTR_WO(name)
#include "kernel-claim-functions.h"

static store_fn find_attribute(const char *action, unsigned int pid)
{
	char name[64];
	snprintf(name, sizeof(name), "%s_%04x", action, pid);
	for (unsigned int i = 0; gsn_driver_attrs[i]; i++)
		if (!strcmp(gsn_driver_attrs[i]->name, name))
			return gsn_driver_attrs[i]->store;
	return NULL;
}

static int device_driver_attach(const struct device_driver *driver, struct device *device)
{
	/* USB's driver core takes the parent before the interface for this API. */
	assert(!target_usb.locked);
	if (return_mode) {
		assert(driver == &xpad && device == &target_intf.dev);
		assert(xpad_module.refs == 1 && target_intf.refs == 2);
		assert(!device->driver);
		return_attaches++;
		usb_lock_device(&target_usb);
		int ret = 0;
		switch (return_event) {
		case RETURN_REMOVE:
			target_usb.state = 0;
			device->registered = false;
			ret = -ENODEV;
			break;
		case RETURN_OTHER_BOUND:
			device->driver = &foreign_driver;
			ret = -EBUSY;
			break;
		case RETURN_XPAD_BOUND:
			device->driver = &xpad;
			ret = -EBUSY;
			break;
		case RETURN_PROBE_ERROR:
			ret = -EIO;
			break;
		case RETURN_NEW_INODE:
			interface_node.id++;
			device->driver = &xpad;
			break;
		default:
			device->driver = &xpad;
		}
		if (device->driver == &xpad)
			target_intf.condition = return_event == RETURN_STILL_BINDING ?
				USB_INTERFACE_BINDING : USB_INTERFACE_BOUND;
		usb_unlock_device(&target_usb);
		return ret;
	}
	assert(driver == &gsn_driver.driver && device == &target_intf.dev && pending_claim);
	attaches++;
	/* A concurrent automatic probe cannot consume this synchronous authorization. */
	current = &foreign_task;
	assert(!gsn_claim_consume(&target_intf));
	current = &owner_task;
	assert(!gsn_claim_consume(&foreign_intf));
	assert(!pending_claim->consumed);
	if (mutation == 1) device_node.id++;
	if (mutation == 2) parent_node.id++;
	if (mutation == 3) target_usb.state = 0;
	if (mutation == 4) target_intf.dev.driver = &xpad;
	if (mutation == 5) return -ENOMEM;
	if (mutation == 6) return 0; /* A core return without our probe is not success. */
	if (mutation == 7) target_usb.descriptor.idProduct = requested_pid == 0x109c ? 0x100a : 0x109c;
	if (mutation == 8) target_usb.devnum++;
	if (mutation == 9) target_intf.dev.name = "4-3.2:1.0";
	if (mutation == 10) target_usb.product = "GameSir-T4 Kaleid";
	if (mutation == 11) secondary_alt.desc.bInterfaceClass = 3;
	if (device->driver)
		return -EBUSY;
	usb_lock_device(&target_usb);
	bool direct = false;
	bool accepted = !gsn_probe_authorize(&target_intf, requested_pid, &direct);
	if (accepted) assert(direct == (requested_pid == 0x109c || requested_pid == 0x106b));
	assert(!gsn_claim_consume(&target_intf)); /* One probe, including failure. */
	usb_unlock_device(&target_usb);
	if (!accepted)
		return -ENODEV;
	device->driver = &gsn_driver.driver;
	return 0;
}

static void reset(void)
{
	assert(!pending_claim && !claim_lock.held && !claim_gate_lock.held);
	admin = persistent_mode = bootstrap_mode = enable_output = true;
	lock_interrupted = false;
	mutation = 0;
	assert(!xpad_module.refs);
	xpad_module.unloading = false;
	return_mode = upgrade_mode = interface_replaced = false;
	interface_lock.held = false;
	return_event = RETURN_NORMAL;
	return_attaches = 0;
	xpad_present = true;
	xpad_match_result = 1;
	interface_node.id = 30003;
	boot_pending = false;
	enumerations = attaches = releases = 0;
	acquire = false;
	requested_pid = 0x100a;
	device_node.id = 10001;
	parent_node.id = 20002;
	bus.busnum = 4;
	root_usb = (struct usb_device){.bus = &bus, .state = 1,
		.dev = {.registered = true, .kobj.sd = &parent_node}};
	target_usb = (struct usb_device){.parent = &root_usb, .bus = &bus, .devnum = 42,
		.state = 1, .descriptor = {0x3537, 0x100a}, .actconfig = &config,
		.dev = {.registered = true, .kobj.sd = &device_node}};
	alt = (struct usb_host_interface){.desc = {0, 0, 0xff, 0x5d, 1, 2},
		.endpoint = {{{0x82, 3, 32, 1}}, {{2, 3, 32, 1}}}};
	config.desc.bConfigurationValue = 1;
	config.desc.bNumInterfaces = 2;
	target_usb.product = "GameSir-G7 Pro";
	secondary_alt = (struct usb_host_interface){.desc = {1, 0, 0xff, 0x47, 0xd0, 0}};
	secondary_intf = (struct usb_interface){.udev = &target_usb, .cur_altsetting = &secondary_alt,
		.dev = {.registered = true, .name = "4-3.1:1.1"}, .refs = 1, .authorized = true};
	target_intf = (struct usb_interface){.udev = &target_usb, .cur_altsetting = &alt,
		.dev = {.registered = true, .name = "4-3.1:1.0", .kobj.sd = &interface_node, .bus = &usb_bus_type}, .refs = 1, .authorized = true};
	foreign_intf = target_intf;
}

static const char valid[] = "1 4-3.1:1.0 4 42 10001 20002\n";
static ssize_t run(const char *request)
{
	store_fn store = find_attribute(acquire ? "acquire" : "claim", requested_pid);
	assert(store);
	ssize_t result = store(&gsn_driver.driver, request, strlen(request));
	assert(!pending_claim && !claim_lock.held && !claim_gate_lock.held);
	assert(target_intf.refs == 1 && !target_usb.locked);
	assert(!gsn_claim_consume(&target_intf)); /* No reusable right after return. */
	return result;
}

static ssize_t run_return(unsigned int pid, const char *request)
{
	ssize_t ret;

	return_mode = true;
	store_fn store = find_attribute("return_xpad", pid);
	assert(store);
	ret = store(&gsn_driver.driver, request, strlen(request));
	assert(!target_usb.locked && !claim_lock.held && !claim_gate_lock.held);
	assert(!pending_claim && target_intf.refs == 1 && !xpad_module.refs);
	return ret;
}

static void native_descriptor(unsigned int pid)
{
	target_usb.descriptor.idProduct = pid;
	alt.desc.bInterfaceSubClass = 0x47;
	alt.desc.bInterfaceProtocol = 0xd0;
	alt.endpoint[0].desc.wMaxPacketSize = 64;
	alt.endpoint[1].desc.wMaxPacketSize = 64;
}

static const char release_request[] =
	"1 4-3.1:1.0 4 42 10001 20002 30003 4000000000000000004 4000000000000000004\n";

static void setup_upgrade(unsigned int pid)
{
	reset();
	upgrade_mode = true;
	requested_pid = pid;
	native_descriptor(pid);
	target_usb.portnum = 1;
	target_intf.dev.driver = &gsn_driver.driver;
	target_intf.condition = USB_INTERFACE_BOUND;
	target_intf.data = &session;
	session = (struct gsn_device){.ref.refs = 1, .udev = &target_usb, .intf = &target_intf, .boot = &boot,
		.rt = {.state = GS_QUIESCED, .pid = pid}, .end_succeeded = true, .stopping = true,
		.output_used = true, .stop_sent = true};
	session.identity.port = session.identity.instance = 4000000000000000004ULL;
	assert(!gsn_describe(&target_intf, &session.identity));
	boot = (struct gsn_boot){.origin = &target_usb, .root = &root_usb, .parent = &root_usb,
		.ref.refs = 1, .portnum = 1, .core.device = session.identity};
}

static ssize_t run_upgrade(const char *request)
{
	ssize_t ret = requested_pid == 0x109c ?
		release_upgrade_109c_store(&gsn_driver.driver, request, strlen(request)) :
		release_upgrade_106b_store(&gsn_driver.driver, request, strlen(request));

	assert(!pending_claim && target_intf.refs == 1 && !xpad_module.refs);
	assert(!target_usb.locked && !claim_lock.held && !claim_gate_lock.held);
	assert(!attaches && !return_attaches && !session.lock.held && !boot.lock.held);
	return ret;
}

static ssize_t run_handoff(bool to_xpad, const char *request)
{
	return to_xpad ? run_return(requested_pid, request) : run_upgrade(request);
}

/* Both actions require the same END, close, ownership and instance proof. */
static unsigned int quiesced_cases(unsigned int pid, bool to_xpad)
{
	unsigned int other = pid == 0x109c ? 0x106b : 0x109c;
	const char *invalid[] = {valid, "1 4-3.1:1.0 4 42 10001 20002 30003 2",
		"1 4-3.1:1.0 4 42 10001 20002 30003 0 2", "1 4-3.1:1.0 4 42 10001 20002 30003 1 0",
		"1 4-3.1:1.0 4 42 10001 20002 30003 2 3 4"};
	unsigned int checks = 0;

	for (unsigned int n = 0; n < ARRAY_SIZE(invalid); n++) {
		setup_upgrade(pid);
		assert(run_handoff(to_xpad, invalid[n]) == -EINVAL && !enumerations && !releases);
		checks++;
	}
	for (unsigned int n = 0; n < 47; n++) {
		setup_upgrade(pid);
		switch (n) {
		case 0: admin = false; break;
		case 1: persistent_mode = false; break;
		case 2: bootstrap_mode = false; break;
		case 3: enable_output = false; break;
		case 4: lock_interrupted = true; break;
		case 5: parent_node.id++; break;
		case 6: device_node.id++; break;
		case 7: interface_node.id++; break;
		case 8: target_intf.dev.driver = &xpad; break;
		case 9: target_intf.dev.driver = NULL; break;
		case 10: target_intf.authorized = false; break;
		case 11: target_intf.condition = USB_INTERFACE_BINDING; break;
		case 12: target_usb.descriptor.idProduct = 0x105e; break;
		case 13: target_usb.devnum++; break;
		case 14: target_intf.data = NULL; break;
		case 15: session.identity.instance++; break;
		case 16: session.identity.port++; break;
		case 17: boot.core.device.port++; break;
		case 18: boot.core.device.instance++; break;
		case 19: session.boot = NULL; break;
		case 20: boot.portnum++; break;
		case 21: session.end_succeeded = false; break;
		case 22: session.rt.owner = 1; break;
		case 23: session.tmr.handle = 1; break;
		case 24: session.tmr.held = 1; break;
		case 25: session.pm_quiesced = true; break;
		case 26: session.stop_error = -EPIPE; break;
		case 27: session.output_used = true; session.stop_sent = false; break;
		case 28: session.rt.session_active = 1; break;
		case 29: session.rt.state = GS_RUNNING; break;
		case 30: session.rt.error = -EIO; break;
		case 31: session.stopping = false; break;
		case 32: session.io_lock.held = true; break;
		case 33: interface_lock.held = true; break;
		case 34: target_intf.dev.name = "4-3.1:1.1"; break;
		case 35: alt.endpoint[1].desc.wMaxPacketSize = 32; break;
		case 36: session.ref.refs++; break;
		case 37: boot.ref.refs++; break;
		case 38: session.identity.pid = other; break;
		case 39: session.rt.pid = other; break;
		case 40: boot.core.device.pid = other; break;
		case 41: requested_pid = other; break;
		case 42: target_usb.descriptor.idProduct = other; break;
		case 43: target_intf.dev.driver = &foreign_driver; break;
		case 44: session.resume_ready = true; break;
		case 45: session.resuming = true; break;
		case 46: target_usb.descriptor.idProduct = 0x1022; break;
		}
		assert(run_handoff(to_xpad, release_request) < 0 && !releases && !session.upgrade_releasing);
		assert(!return_attaches && !session.lock.held && !boot.lock.held);
		assert(session.io_lock.held == (n == 32) && interface_lock.held == (n == 33));
		checks++;
	}
	for (int n = 1; n <= 3; n++) {
		setup_upgrade(pid);
		mutation = n;
		assert(run_handoff(to_xpad, release_request) < 0 && releases == 1 && !return_attaches);
		assert(target_intf.dev.driver == (n == 2 ? &foreign_driver : NULL));
		checks++;
	}
	for (unsigned int waiting = 0; waiting < 2; waiting++) {
		setup_upgrade(pid);
		session.output_used = session.stop_sent = !waiting;
		assert(run_handoff(to_xpad, release_request) == (ssize_t)strlen(release_request));
		assert(releases == 1 && target_intf.dev.driver == (to_xpad ? &xpad : NULL));
		assert(run_handoff(to_xpad, release_request) < 0 && releases == 1);
		assert(return_attaches == (unsigned)to_xpad);
		/* A fresh probe still needs a new, explicit direct acquisition. */
		upgrade_mode = return_mode = false;
		acquire = true;
		requested_pid = other;
		assert(run(valid) == -ENODEV && !attaches && releases == 1);
		requested_pid = pid;
		assert(run(valid) == (ssize_t)strlen(valid) && attaches == 1 && releases == 1u + to_xpad);
		assert(target_intf.dev.driver == &gsn_driver.driver);
		checks++;
	}
	return checks;
}

static unsigned int direct_xpad_cases(unsigned int pid)
{
	for (unsigned int n = 0; n < 5; n++) {
		setup_upgrade(pid);
		if (n == 0) xpad_present = false;
		if (n == 1) xpad_match_result = 0;
		if (n == 2) xpad_match_result = -EAGAIN;
		if (n == 3) xpad_module.unloading = true;
		if (n == 4) return_event = RETURN_IF_CHANGED;
		assert(run_return(pid, release_request) < 0 && !releases && !return_attaches);
		assert(!session.upgrade_releasing && target_intf.dev.driver == &gsn_driver.driver);
	}
	const enum return_event events[] = { RETURN_REMOVE, RETURN_OTHER_BOUND, RETURN_PROBE_ERROR,
		RETURN_STILL_BINDING, RETURN_NEW_INODE, RETURN_XPAD_BOUND };
	for (unsigned int n = 0; n < ARRAY_SIZE(events); n++) {
		setup_upgrade(pid);
		return_event = events[n];
		ssize_t ret = run_return(pid, release_request);
		assert(return_event == RETURN_XPAD_BOUND ? ret == (ssize_t)strlen(release_request) : ret < 0);
		assert(releases == 1 && return_attaches == 1);
		if (return_event == RETURN_OTHER_BOUND)
			assert(target_intf.dev.driver == &foreign_driver);
	}
	return 5 + ARRAY_SIZE(events);
}

static unsigned int return_cases(void)
{
	const char free_request[] = "1 4-3.1:1.0 4 42 10001 20002 30003 1\n";
	const char owned_request[] = "1 4-3.1:1.0 4 42 10001 20002 30003 2\n";
	unsigned int checks = 0;

	const unsigned int pids[] = {0x100a, TEST_SAME_PIDS};
	for (unsigned int p = 0; p < ARRAY_SIZE(pids); p++) {
		unsigned int pid = pids[p];

		for (unsigned int owned = 0; owned <= 1; owned++) {
			const char *request = owned ? owned_request : free_request;
			reset();
			if (p)
				native_descriptor(pid);
			target_intf.dev.driver = owned ? &gsn_driver.driver : NULL;
			assert(run_return(pid, request) == (ssize_t)strlen(request));
			assert(target_intf.dev.driver == &xpad && return_attaches == 1);
			assert(releases == owned);
			checks++;
		}
	}

	/* A re-enumerated ZZZ or a changed interface cannot satisfy a Sunset return. */
	for (int n = 0; n < 3; n++) {
		reset();
		native_descriptor(n == 0 ? 0x105e : 0x0924);
		target_intf.dev.driver = &gsn_driver.driver;
		if (n == 1) interface_node.id++;
		if (n == 2) return_event = RETURN_IF_CHANGED;
		assert(run_return(0x0924, owned_request) < 0 && !releases && !return_attaches);
		checks++;
	}

	for (unsigned int n = 0; n < 12; n++) {
		reset();
		target_intf.dev.driver = &gsn_driver.driver;
		if (n == 0) interface_node.id++;
		if (n == 1) parent_node.id++;
		if (n == 2) device_node.id++;
		if (n == 3) target_intf.dev.registered = false;
		if (n == 4) target_intf.dev.driver = &foreign_driver;
		if (n == 5) target_intf.dev.driver = NULL;
		if (n == 6) xpad_present = false;
		if (n == 7) xpad_match_result = 0;
		if (n == 8) xpad_match_result = -EAGAIN;
		if (n == 9) xpad_module.unloading = true;
		if (n == 10) admin = false;
		if (n == 11) target_intf.authorized = false;
		assert(run_return(0x100a, owned_request) < 0);
		assert(!releases && !return_attaches);
		checks++;
	}
	reset(); /* A free-interface request cannot release a bound interface. */
	target_intf.dev.driver = &gsn_driver.driver;
	assert(run_return(0x100a, free_request) < 0 && !releases && !return_attaches);
	checks++;
	reset(); /* Disconnect while the core takes its locks. */
	target_intf.dev.driver = &gsn_driver.driver;
	return_event = RETURN_REMOVE;
	assert(run_return(0x100a, owned_request) < 0 && releases == 1 && return_attaches == 1);
	assert(!target_intf.dev.driver);
	checks++;
	reset(); /* A reset can replace IF0 before the driver callback starts. */
	target_intf.dev.driver = &gsn_driver.driver;
	return_event = RETURN_IF_CHANGED;
	assert(run_return(0x100a, owned_request) < 0 && !releases && !return_attaches);
	assert(foreign_intf.refs == 1 && !foreign_intf.dev.driver);
	checks++;
	reset(); /* A competing bind of the same driver satisfies the postcondition. */
	return_event = RETURN_XPAD_BOUND;
	assert(run_return(0x100a, free_request) == (ssize_t)strlen(free_request));
	assert(target_intf.dev.driver == &xpad && !releases && return_attaches == 1);
	checks++;
	reset(); /* Respect another driver which won the binding. */
	return_event = RETURN_OTHER_BOUND;
	assert(run_return(0x100a, free_request) == -EBUSY);
	assert(target_intf.dev.driver == &foreign_driver && !releases && return_attaches == 1);
	checks++;
	reset();
	return_event = RETURN_PROBE_ERROR;
	assert(run_return(0x100a, free_request) == -EIO && !target_intf.dev.driver);
	checks++;
	reset();
	assert(run_return(0x100a, valid) == -EINVAL && !enumerations);
	assert(run_return(0x100a, "1 4-3.1:1.0 4 42 10001 20002 0 2") == -EINVAL);
	assert(run_return(0x100a, "1 4-3.1:1.0 4 42 10001 20002 30003 3") == -EINVAL);
	assert(!enumerations);
	return checks + 3;
}

static unsigned int family_guards(void)
{
	const unsigned int all[] = {0x100a, TEST_NATIVE_PIDS};
	const unsigned int extra[] = {TEST_NEW_PIDS};
	unsigned int checks = 0;
	bool direct;

	/* All and only the permitted IDs, IF0 only. No duplicate or extra sysfs
	 * actions, especially no upgrade release for a same-instance device.
	 */
	assert(ARRAY_SIZE(gsn_ids) == ARRAY_SIZE(all) + 1);
	assert(ARRAY_SIZE(gsn_driver_attrs) == 3 * ARRAY_SIZE(all) + 1);
	for (unsigned int i = 0; i < ARRAY_SIZE(all); i++) {
		unsigned int pid = all[i], matches = 0;
		bool transition = pid == 0x109c || pid == 0x106b;
		for (unsigned int j = 0; j < ARRAY_SIZE(gsn_ids); j++)
			if (gsn_ids[j].vendor == 0x3537 && gsn_ids[j].product == pid &&
			    gsn_ids[j].interface_number == 0)
				matches++;
		assert(matches == 1);
		assert(find_attribute("acquire", pid) && find_attribute("return_xpad", pid));
		assert(!!find_attribute("claim", pid) == !transition);
		assert(!!find_attribute("release_upgrade", pid) == transition);
		checks++;
	}
	for (unsigned int i = 0; i < ARRAY_SIZE(extra); i++) {
		unsigned int pid = extra[i];
		for (unsigned int n = 0; n < 21; n++) {
			reset(); acquire = true;
			native_descriptor(requested_pid = pid);
			target_intf.dev.driver = &xpad;
			if (n == 0) alt.desc.bInterfaceClass = 3;
			if (n == 1) alt.desc.bInterfaceSubClass = 0x5d;
			if (n == 2) alt.desc.bInterfaceProtocol = 1;
			if (n == 3) alt.desc.bAlternateSetting = 1;
			if (n == 4) alt.desc.bNumEndpoints = 1;
			if (n == 5) alt.endpoint[1].desc.wMaxPacketSize = 32;
			if (n == 6) alt.endpoint[0].desc.bEndpointAddress = 0x81;
			if (n == 7) alt.endpoint[1].desc.bEndpointAddress = 0x04;
			if (n == 8) alt.endpoint[0].desc.bmAttributes = 2;
			if (n == 9) config.desc.bNumInterfaces = 3;
			if (n == 10) secondary_intf.dev.registered = false;
			if (n == 11) secondary_intf.dev.driver = &foreign_driver;
			if (n == 12) secondary_alt.desc.bInterfaceNumber = 0;
			if (n == 13) secondary_alt.desc.bAlternateSetting = 1;
			if (n == 14) secondary_alt.desc.bInterfaceClass = 3;
			if (n == 15) secondary_alt.desc.bInterfaceSubClass = 0x5d;
			if (n == 16) secondary_alt.desc.bInterfaceProtocol = 1;
			if (n == 17) secondary_alt.desc.bNumEndpoints = 2;
			if (n == 18) secondary_intf.authorized = false;
			if (n == 19) secondary_intf.cur_altsetting = NULL;
			if (n == 20) target_usb.descriptor.idProduct = extra[(i + 1) % ARRAY_SIZE(extra)];
			assert(run(valid) == -ENODEV && !attaches && !releases);
			assert(target_intf.dev.driver == &xpad);
			checks++;
		}
		reset();
		native_descriptor(requested_pid = pid);
		boot_pending = true;
		assert(gsn_probe_authorize(&target_intf, pid, &direct) == -ENODEV && !direct);
		persistent_mode = false;
		assert(gsn_probe_authorize(&target_intf, pid, &direct) == -ENODEV && !direct);
		checks++;
	}
	/* A plausible product prefix or matching numeric PID is not enough. */
	const char *invalid[] = {NULL, "", "GameSir-T4 Kaleid", "GameSir G7 Pro 8K",
		                 "GameSir-G7 Pro ", "GameSir-G7 Pro Championship"};
	for (unsigned int i = 0; i < ARRAY_SIZE(invalid); i++) {
		reset(); acquire = true;
		native_descriptor(requested_pid = 0x1004);
		target_usb.product = invalid[i];
		target_intf.dev.driver = &xpad;
		assert(run(valid) == -ENODEV && !attaches && !releases);
		assert(target_intf.dev.driver == &xpad);
		target_intf.dev.driver = NULL;
		acquire = false;
		assert(run(valid) == -ENODEV && !attaches);
		assert(run_return(0x1004, "1 4-3.1:1.0 4 42 10001 20002 30003 1") == -ENODEV);
		assert(!return_attaches);
		persistent_mode = bootstrap_mode = false;
		assert(gsn_probe_authorize(&target_intf, 0x1004, &direct) == -ENODEV);
		checks++;
	}
	reset(); acquire = true;
	native_descriptor(requested_pid = 0x1004);
	target_usb.product = "GameSir G7 Pro";
	assert(run(valid) == (ssize_t)strlen(valid));
	checks++;
	for (int n = 10; n <= 11; n++) {
		reset(); acquire = true;
		native_descriptor(requested_pid = 0x1004);
		mutation = n;
		assert(run(valid) == -ENODEV && !releases && attaches == 1);
		assert(!target_intf.dev.driver);
		checks++;
	}
	return checks;
}

int main(void)
{
	unsigned cases = 0;
	reset();
	assert(!gsn_claim_consume(&target_intf)); /* Registration, hotplug, generic bind. */
	assert(run(valid) == (ssize_t)strlen(valid) && attaches == 1);
	assert(target_intf.dev.driver == &gsn_driver.driver);
	assert(run(valid) == -ENODEV && attaches == 1); /* Already bound, no takeover. */
	cases++;
	for (int n = 1; n <= 9; n++) {
		reset(); mutation = n;
		assert(run(valid) < 0 && attaches == 1);
		cases++;
	}
	const char *invalid[] = {"", "2 4-3.1:1.0 4 42 10001 20002", "1 x 0 42 1 1",
		"1 x 65536 42 1 1", "1 x 4 128 1 1", "1 x 4 0 1 1", "1 x 4 42 0 1",
		"1 x 4 42 1 0", "1 x 4 42 -1 1", "1 x 4 42 +1 1", "1 x 4 42 0x1 1",
		"1 x 4 42 18446744073709551616 1", "1 x 4 42 1", "1 x 4 42 1 1 extra",
		"1  x 4 42 1 1", "1 x 4 42 1 1 ", "1 x 4 42 1 1\n\n"};
	for (unsigned n = 0; n < ARRAY_SIZE(invalid); n++) {
		reset(); assert(run(invalid[n]) == -EINVAL && !enumerations && !attaches); cases++;
	}
	for (int n = 0; n < 14; n++) {
		reset();
		if (n == 0) admin = false;
		if (n == 1) persistent_mode = false;
		if (n == 2) bootstrap_mode = false;
		if (n == 3) enable_output = false;
		if (n == 4) lock_interrupted = true;
		if (n == 5) target_usb.devnum++;
		if (n == 6) bus.busnum++;
		if (n == 7) device_node.id++;
		if (n == 8) parent_node.id++;
		if (n == 9) target_intf.dev.driver = &xpad;
		if (n == 10) target_intf.authorized = false;
		if (n == 11) alt.endpoint[0].desc.wMaxPacketSize = 64;
		if (n == 12) target_usb.dev.registered = false;
		if (n == 13) target_intf.dev.name = "4-3.1:1.1";
		assert(run(valid) < 0 && !attaches);
		cases++;
	}
	reset();
	assert(claim_100a_store(&gsn_driver.driver, valid, sizeof(valid)) == -EINVAL);
	assert(!enumerations); cases++;
	/* Same shared gate, PID pinned by its attribute; no cross-edition takeover. */
	const unsigned int direct_pids[] = {TEST_SAME_PIDS};
	for (unsigned int model = 0; model < ARRAY_SIZE(direct_pids); model++)
	for (unsigned int wrong = 0; wrong < 12; wrong++) {
		reset();
		native_descriptor(direct_pids[model]);
		alt.endpoint[0].desc.bInterval = 2; alt.endpoint[1].desc.bInterval = 4;
		requested_pid = direct_pids[model];
		if (wrong == 1) requested_pid = 0x100a;
		if (wrong == 2) target_usb.descriptor.idProduct = 0x109c;
		if (wrong >= 3) mutation = wrong - 2;
		assert(wrong ? run(valid) < 0 : run(valid) == (ssize_t)strlen(valid));
		assert(attaches == (wrong == 1 || wrong == 2 ? 0u : 1u));
		cases++;
	}
	/* New acquisition requires no xpad at all, and only releases exact IF0
	 * when xpad happens to have won initial USB probing. No other owner. */
	const unsigned pids[] = {0x100a, TEST_NATIVE_PIDS};
	for (unsigned pid = 0; pid < ARRAY_SIZE(pids); pid++) {
		for (unsigned owner = 0; owner < 4; owner++) {
			reset(); acquire = true;
			if (pid)
				native_descriptor(requested_pid = pids[pid]);
			target_intf.dev.driver = owner == 0 ? NULL : owner == 1 ? &xpad :
				owner == 2 ? &foreign_driver : &gsn_driver.driver;
			assert(owner < 2 ? run(valid) == (ssize_t)strlen(valid) : run(valid) == -ENODEV);
			assert(releases == (owner == 1 ? 1u : 0u));
			assert(attaches == (owner < 2 ? 1u : 0u)); cases++;
		}
	}
	/* IF0 of the Sunset receiver was observed as ff/47/d0, 64-byte
	 * interrupt endpoints 0x82/0x02 with intervals 2/4. No release of
	 * xpad for a sibling PID, HID, malformed endpoint or replacement. */
	for (int n = 0; n < 8; n++) {
		reset(); acquire = true;
		native_descriptor(requested_pid = 0x0924);
		alt.endpoint[0].desc.bInterval = 2; alt.endpoint[1].desc.bInterval = 4;
		target_intf.dev.driver = &xpad;
		if (n == 0) requested_pid = 0x105e;
		if (n == 1) target_usb.descriptor.idProduct = 0x105e;
		if (n == 2) target_usb.descriptor.idProduct = 0x1022;
		if (n == 3) alt.desc.bInterfaceNumber = 1;
		if (n == 4) alt.endpoint[0].desc.wMaxPacketSize = 32;
		if (n == 5) alt.endpoint[1].desc.bInterval = 0;
		if (n == 6) device_node.id++;
		if (n == 7) parent_node.id++;
		assert(run(valid) < 0 && !attaches && !releases);
		assert(target_intf.dev.driver == &xpad);
		cases++;
	}
	for (int n = 1; n <= 9; n++) {
		reset(); acquire = true; target_intf.dev.driver = &xpad; mutation = n;
		assert(run(valid) < 0 && releases == 1 && attaches == 1);
		cases++;
	}
	for (int n = 0; n < 10; n++) {
		reset(); acquire = true; target_intf.dev.driver = &xpad;
		if (n == 0) device_node.id++;
		if (n == 1) parent_node.id++;
		if (n == 2) target_usb.descriptor.idProduct = 0x109c;
		if (n == 3) target_usb.descriptor.idVendor = 0x045e;
		if (n == 4) target_intf.dev.name = "4-3.1:1.1";
		if (n == 5) alt.endpoint[0].desc.wMaxPacketSize = 64;
		if (n == 6) admin = false;
		if (n == 7) target_intf.authorized = false;
		if (n == 8) target_usb.state = 0;
		if (n == 9) bootstrap_mode = false;
		assert(run(valid) < 0 && !releases && !attaches); cases++;
	}
	reset();
	bool direct = true;
	assert(gsn_probe_authorize(&target_intf, 0x109c, &direct) == -ENODEV && !direct);
	assert(gsn_probe_authorize(&target_intf, 0x106b, &direct) == -ENODEV && !direct);
	boot_pending = true;
	assert(!gsn_probe_authorize(&target_intf, 0x109c, &direct) && !direct);
	assert(!gsn_probe_authorize(&target_intf, 0x106b, &direct) && !direct);
	assert(gsn_probe_authorize(&target_intf, 0x0924, &direct) == -ENODEV && !direct);
	boot_pending = false;
	assert(gsn_probe_authorize(&target_intf, 0x100a, &direct) == -ENODEV);
	assert(gsn_probe_authorize(&target_intf, 0x105e, &direct) == -ENODEV);
	assert(gsn_probe_authorize(&target_intf, 0x0924, &direct) == -ENODEV && !direct);
	cases += 8;
	/* Repeat all replacement/attach faults on explicit native-mode acquisition. */
	for (unsigned pid = 1; pid < ARRAY_SIZE(pids); pid++) {
		for (int n = 1; n <= 9; n++) {
			reset(); acquire = true; requested_pid = pids[pid];
			native_descriptor(requested_pid);
			target_intf.dev.driver = &xpad; mutation = n;
			assert(run(valid) < 0 && releases == 1 && attaches == 1); cases++;
		}
		if (pids[pid] == 0x109c || pids[pid] == 0x106b) {
			cases += quiesced_cases(pids[pid], false);
			cases += quiesced_cases(pids[pid], true);
			cases += direct_xpad_cases(pids[pid]);
		}
	}
	cases += return_cases();
	cases += family_guards();
	printf("PASS: %u actual-kernel claim/acquire/return scenarios; 20-PID gate, GIP IF0/IF1, T4 Kaleid rejection, 109c/106b direct xpad, upgrade detach and direct re-acquire, optional xpad, exact instance/inodes, auto/manual gate, "
		"concurrent task, single consume, malformed input, disconnect/replacement/attach failure, "
		"balanced refs and no surviving permission\n", cases);
	return 0;
}
