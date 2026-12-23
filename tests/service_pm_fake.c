// SPDX-License-Identifier: GPL-2.0-only
/* Bridge the real client and kernel ioctl handlers with an in-memory FD. */
#include <sys/ioctl.h>
#define main kernel_fixture_main
#include "kernel_startup_fake.c"
#undef main

static struct file *control;

static int simulated_ioctl(int fd, unsigned long request, ...)
{
	unsigned long arg = 0;
	va_list args;
	int ret;

	assert(fd == 123);
	va_start(args, request);
	if (request == GSN_GET_BOOT_STATUS)
		arg = (unsigned long)va_arg(args, struct gsn_boot_status *);
	else if (request == GSN_GET_INFO)
		arg = (unsigned long)va_arg(args, struct gsn_info *);
	else
		assert(request == GSN_RESUME);
	va_end(args);
	ret = gsn_ioctl(control, request, arg);
	if (ret < 0) {
		errno = -ret;
		return -1;
	}
	return ret;
}

#undef _POSIX_C_SOURCE
#define interrupted client_interrupted
#define ioctl simulated_ioctl
#define main client_main
#include "../tools/native/gsnative-ctl.c"
#undef main
#undef ioctl
#undef interrupted

int main(int argc, char **argv)
{
	struct file native_fd;
	struct gsn_device *g;
	unsigned int pid;
	int ret;

	assert(argc == 3 || (argc == 4 && !strcmp(argv[3], "disconnect")));
	pid = strtoul(argv[1], NULL, 16);
	if (pid == 0x100a) {
		setup(9, 2, true);
		persistent_mode = true;
		receiver_wait = atoi(argv[2]);
		assert(!run(GSN_BOOT_ALLOW_XPAD_HANDOVER));
		g = new_g;
		control = &native_fd;
	} else {
		setup_native(pid, true);
		receiver_wait = atoi(argv[2]);
		assert(!run(0));
		g = old_g;
		gsn_release(NULL, &old_fd);
		control = &old_fd;
	}
	assert(g->rt.session_active && g->boot_handoff);
	/* A second sleep may occur before the supervisor polls the first wake. */
	for (int cycle = 0; argc == 3 && cycle < 2; cycle++) {
		assert(!gsn_suspend(g->intf, PMSG_SUSPEND));
		assert(!gsn_resume(g->intf));
	}
	control->private_data = &g->misc;
	assert(!gsn_open(NULL, control));
	assert(!check_boot_owner(123, g->identity.port, g->identity.instance, "INFO"));
	if (argc == 4) {
		disconnect_fake(g);
		ret = info(123, false);
		if (pid == 0x100a) {
			gsn_release(NULL, control);
			new_g = NULL;
		}
		cleanup();
		return ret;
	}
	ret = info(123, false);
	gsn_release(NULL, control);
	puts("--- resume ---");
	control->private_data = &g->misc;
	assert(!gsn_open(NULL, control));
	assert(!service_command(123, true, g->identity.port, g->identity.instance));
	assert(g->rt.session_active);
	puts("--- active ---");
	assert(!info(123, false));
	if (pid == 0x100a)
		gsn_release(NULL, control);
	cleanup();
	return ret;
}
