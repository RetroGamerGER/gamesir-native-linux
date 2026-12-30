#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Regular G7 Pro profile exchange through the extracted C ioctl, no devices."""
import subprocess
import sys

from project_paths import BUILD, PROJECT
from test_g7_fields import sample_blobs

sys.path.insert(0, str(PROJECT / "tools/service"))
import g7_fields
from g7_protocol import exchange
from profile_native import IOCTL, PACKET, PIDS, NativeProfile


SOURCE = r'''
#define main kernel_fixture_main
#include "kernel_startup_fake.c"
#undef main

int main(int argc, char **argv)
{
    struct gsn_profile profile;
    static u8 banks[33][511];

    assert(argc == 3);
    unsigned int pid = strtoul(argv[1], NULL, 16);
    unsigned int bank = strtoul(argv[2], NULL, 10);
    assert(bank >= 1 && bank <= 4);
    setup_native(pid, true);
    assert(!run(0));
    profile_test = OK;
    profile_banks = banks;
    profile_e0();
    printf("%llu %llu\n", (unsigned long long)old_g->identity.port,
           (unsigned long long)old_g->identity.instance);
    fflush(stdout);
    assert(fread(banks[bank], 1, 480, stdin) == 480);
    assert(fread(banks[32], 1, 511, stdin) == 511);
    while (fread(&profile, 1, sizeof(profile), stdin) == sizeof(profile)) {
        if (profile.operation == GSN_PROFILE_EPOCH) {
            gsn_release(NULL, &old_fd);
            assert(!old_g->profile_owner && old_g->rt.session_active);
            old_fd.private_data = &old_g->misc;
            assert(!gsn_open(NULL, &old_fd));
        }
        profile_e0();
        int ret = gsn_ioctl(&old_fd, GSN_PROFILE, (unsigned long)&profile);
        if (ret)
            fprintf(stderr, "op=%u address=0x%x n=%u bank=%u ret=%d\n",
                    profile.operation, profile.address, profile.length, profile.bank, ret);
        assert(!ret && !old_g->profile_wait && old_g->rt.session_active);
        assert(fwrite(&profile, sizeof(profile), 1, stdout) == 1);
        fflush(stdout);
    }
    assert(old_g->rt.session_active && !old_g->rt.error);
    profile_test = OFF;
    cleanup();
    return 0;
}
'''


def all_fields():
    profile, dock = sample_blobs()
    # Initialize additional fields that the default sample deliberately
    # leaves in an unknown, protected state.
    for offset in (43, 44, 45, 136, 137, 317, 349, 435, 436, 468):
        profile[offset] = 0
    return profile, dock


def exercise(binary, pid, bank, edits, counts):
    with subprocess.Popen([binary, pid, str(bank)], stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
        tokens = tuple(map(int, proc.stdout.readline().split()))
        assert len(tokens) == 2 and all(tokens)
        proc.stdin.write(b"".join(all_fields()))

        def ioctl(fd, number, packet, mutable):
            assert fd == 55 and number == IOCTL and mutable
            counts[PACKET.unpack(packet)[1]] += 1
            proc.stdin.write(packet)
            proc.stdin.flush()
            received = proc.stdout.read(len(packet))
            assert len(received) == len(packet)
            packet[:] = received

        epoch = None
        original = {}
        # Include every RT page split, the exact axis-specific linear
        # restoration and the previous driver's alternate S preset.
        curves = [dict.fromkeys(("left_curve", "right_curve", "lt_curve", "rt_curve"), preset)
                  for preset in (2, 3, 4, 0)]
        for changes in (None, edits, {"rate": 500}, {"x_as_a": 0, "dpad_swap": 0}, *curves):
            backend = NativeProfile(55, tokens, lambda writing: None, ioctl)
            backend.start()
            assert epoch is None or epoch == backend.epoch
            epoch = backend.epoch
            result = exchange(backend, dict(bank=bank, changes=changes, firmware=True, **original))
            original = {k: result[k] for k in ("original", "current")}
            if changes:
                assert "firmware" not in result
                values = g7_fields.decode(*[bytes.fromhex(v) for v in result["original"]])
                assert all(values[key] == v for key, v in changes.items())
            else:
                assert result["firmware"] == {"controller": "6.3.9", "receiver": "6.1.5"}
        proc.stdin.close()
        assert not proc.wait(timeout=5)


def main():
    # Earlier test-startup steps extract the real driver handlers and bootstrap fixtures.
    binary = BUILD / "test-profile-chain"
    subprocess.run(["clang", "-std=gnu11", "-Wall", "-Wextra", "-Werror",
                    "-Wno-unused-parameter", "-fsanitize=address,undefined",
                    "-fno-sanitize-recover=all", "-I", BUILD, "-I", PROJECT / "tests",
                    "-x", "c", "-", *[PROJECT / "src" / f"gs_{name}.c"
                                       for name in ("protocol", "runtime", "startup", "sensor")],
                    "-o", binary], input=SOURCE, text=True, check=True, timeout=45)
    edits = dict(vib_left=71, vib_right=72, vib_lt=73, vib_rt=74, stick_bits=9, vib_lt_mode=1, vib_rt_mode=2,
                 left_raw=1, right_raw=1, dpad_lock=1, dpad_swap=1, x_as_a=1,
                 aim_invert_y=1, aim_invert_yaw=1, tilt_invert_x=1,
                 left_sensitivity=11, right_sensitivity=12, left_invert_x=0, left_invert_y=1,
                 right_invert_x=1, right_invert_y=0, lt_hair=2, rt_hair=1, l4=0, l5=17,
                 r4=32, r5=31, gyro=2, dock_auto=0, sleep=21, dock_brightness=15)
    for side in ("left", "right", "lt", "rt"):
        for key, n in (("min", 9), ("max", 89), ("anti_min", 3), ("anti_max", 97), ("curve", 1)):
            edits[f"{side}_{key}"] = n
    assert set(edits) | {"rate"} == set(g7_fields.decode(*all_fields()))
    assert PIDS == {"109c", "106b", "105e", "10bb", "10a8", "1004"}
    counts = [0] * 5
    for pid in sorted(PIDS):
        for bank in range(1, 5):
            exercise(binary, pid, bank, edits, counts)
    assert counts[4] == 4 * len(PIDS)
    print(f"PASS: {len(PIDS)} profile PIDs x 4 banks x {len(edits) + 1} settings, Python adapter to "
          f"kernel C via {sum(counts)} ioctls, {counts[3]} synthetic writes and full readback")


if __name__ == "__main__":
    main()
