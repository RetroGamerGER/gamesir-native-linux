#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Generate a native G7 Pro SDL evdev mapping; never open any device.

Use the target application's SDL evdev GUID or an explicitly identified offline
candidate. Native capabilities must be established separately: the GUID alone
does not prove the driver or button order. The physical L4/R4/L5/R5 labels for
105e and 0924 are unconfirmed. The 106b order matches the key events reported in
issue #2. The SDL and Steam behavior of these editions needs hardware tests.
"""
import argparse
import re
from pathlib import Path
import sys

# The DKMS package co-installs both modules in /usr/lib/gamesir-native.
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE if (HERE / 'g7_family.py').is_file() else HERE.parent / 'service'))
try:
    from g7_family import NATIVE_PRODUCTS as NATIVE_PIDS, EXPERIMENTAL_PIDS, EDITIONS
finally:
    sys.path.pop(0)

NORMAL = (304, 305, 307, 308, 310, 311, 314, 315, 316, 317, 318)
PROFILES = {'native15': NORMAL + (704, 705, 706, 707),
            'alpha17': NORMAL + (704, 705, 706, 707, 708, 167)}
BUTTONS = {'a': 304, 'b': 305, 'x': 307, 'y': 308,
           'leftshoulder': 310, 'rightshoulder': 311,
           'back': 314, 'start': 315, 'guide': 316,
           'leftstick': 317, 'rightstick': 318,
           'paddle1': 705, 'paddle2': 704, 'paddle3': 707, 'paddle4': 706}



def native_guid_pid(guid):
    """Validate the exact USB/evdev identity allowlist and return its product ID."""
    if not re.fullmatch(r'[0-9a-fA-F]{32}', guid):
        raise ValueError('Expected a 32-digit SDL GUID, not a USB address')
    value = bytes.fromhex(guid)
    # SDL Linux USB GUID vendor/product fields are little endian at offsets4/8.
    pid = int.from_bytes(value[8:10], 'little')
    if (int.from_bytes(value[0:2], 'little') != 3 or
            int.from_bytes(value[4:6], 'little') != 0x3537 or pid not in NATIVE_PIDS):
        raise ValueError('Expected a supported GameSir G7 Pro USB/evdev GUID')
    if value[14:16] != b'\0\0':
        raise ValueError('Expected the Linux evdev backend, not HIDAPI, virtual or XInput GUIDs')
    # 1004 also occurs on the T4 Kaleid. Never construct a wildcard SDL
    # mapping for a new receiver, even on the right USB product number.
    if f'{pid:04x}' in EXPERIMENTAL_PIDS and (
            value[2:4] != bytes.fromhex('4535') or value[6:8] != bytes(2) or value[10:12] != bytes(2)):
        raise ValueError('Expected exact native GameSir G7 Pro evdev name CRC and USB fields')
    return pid


def mapping(guid, profile='alpha17'):
    pid = native_guid_pid(guid)
    if profile not in PROFILES:
        raise ValueError('Unknown native capability profile')
    keys = PROFILES[profile]
    # SDL ConfigJoystick enumerates >= BTN_JOYSTICK first, then lower keycodes.
    order = sorted(k for k in keys if k >= 0x120) + sorted(k for k in keys if k < 0x120)
    fields = [guid.lower(), 'GameSir G7 Pro']
    fields += [f'{name}:b{order.index(code)}' for name, code in BUTTONS.items()]
    if profile == 'alpha17':
        fields += [f'misc1:b{order.index(167)}', f'misc2:b{order.index(708)}']
    fields += ['leftx:a0', 'lefty:a1', 'rightx:a3', 'righty:a4',
               'lefttrigger:a2', 'righttrigger:a5', 'dpup:h0.1', 'dpdown:h0.4',
               'dpleft:h0.8', 'dpright:h0.2', 'platform:Linux']
    if f'{pid:04x}' in EXPERIMENTAL_PIDS:
        fields.append('crc:3545')
    return ','.join(fields) + ','


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--guid', required=True, help='GUID read by the target app SDL evdev backend')
    parser.add_argument('--profile', choices=PROFILES, default='alpha17')
    args = parser.parse_args()
    try:
        print(mapping(args.guid, args.profile))
    except ValueError as error:
        parser.error(str(error))


if __name__ == '__main__':
    main()
