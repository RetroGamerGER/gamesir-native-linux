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

    assert(argc == 4);
    unsigned pid = strtoul(argv[1], NULL, 16);
    unsigned native = strtoul(argv[3], NULL, 16);
    bool waiting = !strcmp(argv[2], "waiting");
    bool changed = !strcmp(argv[2], "wrong-instance");
    bool wrong_pid = !strcmp(argv[2], "wrong-pid");
    bool pm = !strcmp(argv[2], "suspend");
    bool short_stop = !strcmp(argv[2], "short-stop");
    bool stop_failed = short_stop || !strcmp(argv[2], "stop-failed");
    bool pulse_failed = !strcmp(argv[2], "pulse-failed");
    bool stopped = !strcmp(argv[2], "already-stopped");
    bool motors = !strcmp(argv[2], "motors") || stop_failed || pulse_failed || stopped;
    unplug = !strcmp(argv[2], "disconnect");

    if (pid == 0x100a) {
        setup(4, 6, true);
        new_usb.descriptor.idProduct = native;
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
    control->private_data = &g->misc;
    assert(!gsn_open(NULL, control));
    if (motors) {
        struct gsn_pulse pulse = {.abi_version = 1, .duration_ms = 250, .percent = 40};
        struct ff_effect effect = {.type = FF_RUMBLE,
            .u.rumble = {.strong_magnitude = 65535, .weak_magnitude = 32768}};
        for (pulse.motor = 0; pulse.motor < 4; pulse.motor++)
            assert(!gsn_ioctl(control, GSN_PULSE, (unsigned long)&pulse));
        assert(!gsn_play_effect(g->input, NULL, &effect));
        gsn_service(&g->service.work);
        assert(g->tx_buf[0] == 9 && !memcmp(g->tx_buf + 6, (u8[]){40,40,100,50}, 4));
        if (pulse_failed) {
            unsigned sent = tx_count;
            pulse.motor = 0;
            fault_tx = sent + 1;
            assert(gsn_ioctl(control, GSN_PULSE, (unsigned long)&pulse) == -EPIPE);
            assert(tx_count == sent + 2 && g->rt.state == GS_FAULTED && g->stop_sent);
        }
        if (stopped)
            assert(!gsn_ioctl(control, GSN_STOP, 0) && g->stop_sent);
        gsn_release(NULL, control);
        control->private_data = &g->misc;
        assert(!gsn_open(NULL, control));
    }
    if (stop_failed) {
        fault_tx = tx_count + 1;
        short_tx = short_stop;
    }
    unsigned before = tx_count;
    unsigned expected = wrong_pid ? (native == 0x106b ? 0x109c : 0x106b) : native;
    int ret = shutdown_end(123, g->identity.port, g->identity.instance + changed, expected);
    if (pid == 0x105e || pid == 0x0924 || pm || changed || wrong_pid || pulse_failed) {
        assert(ret && !ends && tx_count == before && !g->end_succeeded);
        if (pulse_failed) {
            gsn_shutdown(g->intf);
            assert(tx_count == before); /* No duplicate stop after fault cleanup. */
        }
    } else {
        assert(ends == 1 && g->stopping && !g->rt.session_active);
        assert(tx_count == before + (!waiting && !stopped));
        if (!waiting) {
            assert(g->stop_sent && g->tx_buf[0] == 9 && g->tx_buf[5] == 15);
            assert(!memcmp(g->tx_buf + 6, (u8[7]){0}, 7));
            assert(!memcmp(g->rt.motors.value, (u8[4]){0}, 4));
        }
        if (unplug) {
            assert(ret && g->rt.state == GS_DISCONNECTED);
        } else {
            assert(g->udev->descriptor.idProduct == native);
            if (stop_failed) {
                assert(ret && !g->end_succeeded && g->rt.state == GS_FAULTED);
                assert(g->stop_error == (short_stop ? -EREMOTEIO : -EPIPE));
            } else {
                assert(!ret && g->end_succeeded && g->rt.state == GS_QUIESCED && !g->stop_error);
            }
            /* The later USB shutdown callback must not repeat a motor STOP. */
            gsn_shutdown(g->intf);
            assert(tx_count == before + (!waiting && !stopped));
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
    modes = ("active", "waiting", "wrong-instance", "wrong-pid", "suspend", "disconnect",
             "motors", "stop-failed", "short-stop", "pulse-failed", "already-stopped")
    cases = 0
    for pid, native in (("100a", "109c"), ("100a", "106b"), ("109c", "109c"),
                        ("106b", "106b"), ("105e", "105e"), ("0924", "0924")):
        for mode in modes[:2] if pid in ("105e", "0924") else modes:
            run = subprocess.run([binary, pid, mode, native], capture_output=True, text=True, timeout=15)
            assert run.returncode == 0, (pid, native, mode, run.stderr, run.stdout)
            cases += 1
    print(f"PASS: {cases} shutdown paths through the real client and simulated kernel USB devices, "
          "including 109c/106b motor and FF traffic, zero stop, short/failing stop, failed pulse and no retry")


if __name__ == "__main__":
    main()
