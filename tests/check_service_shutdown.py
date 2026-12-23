#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Exercise the shutdown client against extracted kernel handlers on fake USB."""
import subprocess

from project_paths import BUILD, PROJECT


SOURCE = r'''
#include <sys/ioctl.h>
#define main kernel_fixture_main
#include "kernel_startup_fake.c"
#undef main

static struct file *control;
static unsigned ends;
static bool unplug;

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
    else {
        assert(request == GSN_END_SESSION && !ends);
        ends++;
    }
    va_end(args);
    ret = gsn_ioctl(control, request, arg);
    if (ret < 0) {
        errno = -ret;
        return -1;
    }
    /* A retained FD can outlive disconnect between END and the final getter. */
    if (unplug && request == GSN_END_SESSION)
        disconnect_fake(control->private_data);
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

    assert(argc == 3);
    unsigned pid = strtoul(argv[1], NULL, 16);
    bool waiting = !strcmp(argv[2], "waiting");
    bool changed = !strcmp(argv[2], "wrong-instance");
    bool pm = !strcmp(argv[2], "suspend");
    bool stop_failed = !strcmp(argv[2], "stop-failed");
    unplug = !strcmp(argv[2], "disconnect");

    if (pid == 0x100a) {
        setup(4, 6, true);
        persistent_mode = true;
        receiver_wait = no_imu = waiting;
        assert(!run(GSN_BOOT_ALLOW_XPAD_HANDOVER));
        g = new_g;
        control = &native_fd;
    } else {
        setup_native(pid, true);
        receiver_wait = no_imu = waiting;
        assert(!run(0));
        g = old_g;
        gsn_release(NULL, &old_fd);
        control = &old_fd;
    }
    assert(g->rt.session_active == !waiting);
    if (pm)
        assert(!gsn_suspend(g->intf, PMSG_SUSPEND));
    if (stop_failed)
        fault_tx = tx_count + 1;
    control->private_data = &g->misc;
    assert(!gsn_open(NULL, control));
    unsigned before = tx_count;
    int ret = shutdown_end(123, g->identity.port, g->identity.instance + changed);
    if (pid == 0x105e || pm || changed) {
        assert(ret && !ends && tx_count == before && !g->end_succeeded);
    } else {
        assert(ends == 1 && g->stopping && !g->rt.session_active);
        assert(tx_count == before + !waiting);
        if (unplug) {
            assert(ret && g->rt.state == GS_DISCONNECTED);
        } else {
            assert(g->udev->descriptor.idProduct == 0x109c);
            if (stop_failed)
                assert(ret && !g->end_succeeded && g->rt.state == GS_FAULTED && g->stop_error);
            else
                assert(!ret && g->end_succeeded && g->rt.state == GS_QUIESCED);
            /* The later USB shutdown callback must not repeat a motor STOP. */
            gsn_shutdown(g->intf);
            assert(tx_count == before + !waiting);
        }
    }
    if (pid == 0x100a) {
        gsn_release(NULL, control);
        if (unplug)
            new_g = NULL;
    }
    cleanup();
    return 0;
}
'''


def main():
    # test-startup creates startup_fixture.h and kernel-startup-functions.h.
    binary = BUILD / "test-service-shutdown"
    subprocess.run(["clang", "-std=gnu11", "-Wall", "-Wextra", "-Werror",
                    "-Wno-unused-parameter", "-fsanitize=address,undefined",
                    "-fno-sanitize-recover=all", "-I", BUILD, "-I", PROJECT / "tests",
                    "-x", "c", "-", *[PROJECT / "src" / f"gs_{name}.c"
                                       for name in ("protocol", "runtime", "startup", "sensor")],
                    "-o", binary], input=SOURCE, text=True, check=True, timeout=45)
    modes = ("active", "waiting", "wrong-instance", "suspend", "stop-failed", "disconnect")
    for pid in ("100a", "109c", "105e"):
        for mode in modes if pid != "105e" else modes[:2]:
            run = subprocess.run([binary, pid, mode], capture_output=True, text=True, timeout=15)
            assert run.returncode == 0, (pid, mode, run.stderr, run.stdout)
    print("PASS: 14 shutdown paths through the real client and simulated kernel USB devices")


if __name__ == "__main__":
    main()
