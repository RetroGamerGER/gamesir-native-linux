# SPDX-License-Identifier: GPL-2.0-only
"""Bounded, per-enumeration handoff for known G7 Pro 8K devices."""
from pathlib import Path
import fcntl
import hashlib
import os
import re
import sys
import time

USB = Path('/sys/bus/usb/devices')
DRIVER = Path('/sys/bus/usb/drivers/gs8_motion')
BASE = Path('/sys/module/gs_native')
DEV = Path('/dev')
LOCK = Path('/run/gamesir-8k-motion.lock')
DISABLED = Path('/etc/gamesir-8k-motion.disabled')
DIRECT = '10b8'
DIRECT_HASHES = ('98660523bfa80c1f97c8dac159b69dbd58c3edec7b2c2ebc4d567452747ca0df',
                 '2dd0865b1f3b93b5861a59f25f9b3c4ee30ad04551e768824a633d2717f9b09e')
# The direct stream can outlive the reader. Never probe an unknown receiver
# with a start request even if both report descriptors look familiar.
REVISIONS = {'0927': ('0229', '0242'), '0928': ('0137', '0142'), DIRECT: ('0137', '0142')}
EXPERIMENTAL = frozenset('0913 0914 1032 1033 1034 1035 10b7 10b9 10c5 10c6 10c7 10c8'.split())
PORT = re.compile(r'[1-9][0-9]{0,2}-[1-9][0-9]{0,2}(?:\.[1-9][0-9]{0,2}){0,6}')


def field(p):
    return p.read_text(encoding='ascii').strip()


def owner(p):
    try:
        return (p / 'driver').readlink().name
    except FileNotFoundError:
        return ''


def target(device, expected):
    if not PORT.fullmatch(device.name) or field(device/'idVendor') != '3537':
        return None
    pid = field(device/'idProduct')
    if pid not in REVISIONS and pid not in EXPERIMENTAL:
        return None
    bcd = field(device/'bcdDevice')
    if not re.fullmatch('[0-9a-f]{4}', bcd) or (pid in REVISIONS and bcd not in REVISIONS[pid]):
        return None
    if pid == DIRECT and (field(device/'product') != 'GameSir-G7 Pro 8K' or field(device/'speed') != '12'):
        return None
    bus = int(field(device/'busnum'))
    num = int(field(device/'devnum'))
    if (not 1 <= bus <= 255 or not 1 <= num <= 127 or
            not device.name.startswith(f'{bus}-') or (expected and num != expected)):
        return None
    return bus, num, int(pid, 16), device.stat().st_ino


def snapshot(device, identity):
    # Recheck USB as well as both interface identities in the kernel.
    a, b = [device / f'{device.name}:1.{i}' for i in (0, 1)]
    if (field(device/'bConfigurationValue') != '1' or field(device/'authorized') != '1'
            or any(field(i/'authorized') != '1' for i in (a, b))):
        raise RuntimeError('Unauthorized interface or unexpected configuration')
    token = (*identity, a.stat().st_ino, b.stat().st_ino)
    state = owner(a), owner(b)
    if target(device, identity[1]) != identity:
        raise RuntimeError('Device changed')
    return token, state


# A standalone system helper must not import user app code as root.
# Keep this small HID parser identical to the app (checked in test_manage).
def _vendor_descriptor(desc):
    expected = {(15, 0x90): 504, (16, 0x80): 504, (18, 0x80): 504}
    sizes = {}
    page = report = bits = count = i = 0
    stack = []
    while i < len(desc):
        tag = desc[i]
        n = (0, 1, 2, 4)[tag & 3]
        if tag == 0xfe or i + n >= len(desc):
            return False
        value = int.from_bytes(desc[i+1:i+n+1], 'little')
        i += n + 1
        op = tag & 0xfc
        if op == 0x04:
            page = value
        elif op == 0x74:
            bits = value
        elif op == 0x84:
            report = value
        elif op == 0x94:
            count = value
        elif op == 0xa4:
            stack.append((page, report, bits, count))
        elif op == 0xb4:
            if not stack:
                return False
            page, report, bits, count = stack.pop()
        elif op in (0x80, 0x90) and report in (15, 16, 18):
            if not 0xff00 <= page <= 0xffff or not bits or not count:
                return False
            key = report, op
            sizes[key] = sizes.get(key, 0) + bits * count
    return not stack and sizes == expected


def descriptor(device, pid, index, driver):
    interface = device / f'{device.name}:1.{index}'
    paths = [p for p in interface.glob('0003:3537:*')
             if not p.is_symlink() and re.fullmatch(
                 rf'0003:3537:{pid:04x}\.[0-9a-f]{{4,}}', p.name, re.I)]
    if not paths:
        raise FileNotFoundError('HID descriptor not ready')
    if len(paths) != 1:
        return None
    if owner(paths[0]) != driver:
        raise FileNotFoundError('Waiting for the managed HID driver')
    with (paths[0]/'report_descriptor').open('rb') as f:
        data = f.read(4097)
    return data if 0 < len(data) <= 4096 else None


def compatible(device, pid):
    if pid == int(DIRECT, 16):
        for i, expected in enumerate(DIRECT_HASHES):
            data = descriptor(device, pid, i, 'hid-generic')
            if not data or hashlib.sha256(data).hexdigest() != expected:
                return False
        return True
    data = descriptor(device, pid, 1, 'gs8_sensors')
    return bool(data and _vendor_descriptor(data))


def request(action, token):
    if action not in ('acquire', 'release_xpad') or len(token) != 6:
        raise ValueError('Invalid operation')
    message = (' '.join(map(str, token)) + '\n').encode('ascii')
    with (DRIVER/action).open('wb', buffering=0) as f:
        if f.write(message) != len(message):
            raise OSError('Incomplete driver operation')


def published(device):
    a = device / f'{device.name}:1.0'
    if field(a/'motion_state') not in ('waiting', 'live'):
        return False
    pairs = {}
    for p in (a/'input').glob('input*/event*'):
        if (DEV/'input'/p.name).exists():
            pairs[field(p.parent/'name')] = field(p.parent/'uniq')
    common = pairs.get('GameSir G7 Pro 8K', '')
    return (common.startswith('gsn-') and pairs.get('GameSir G7 Pro Motion Sensors') == common
            and field(a/'pad_state') in ('waiting', 'confirmed'))


def attach(device, expected, deadline):
    try:
        identity = target(device, expected)
    except FileNotFoundError:
        return
    if not identity:
        return
    direct = identity[2] == int(DIRECT, 16)
    stock = 'usbhid' if direct else 'xpad'
    while True:
        try:
            token, (first, second) = snapshot(device, identity)
            if first == 'gs8_motion':
                return
            if (first and first != stock) or (second and second != 'usbhid'):
                return
            if first and second:
                if not compatible(device, identity[2]):
                    print(device.name, 'unknown HID format, keeping', stock)
                    return
                break
        except FileNotFoundError:
            if not device.exists():
                return
        if time.monotonic() >= deadline:
            print(device.name, 'interfaces not ready, leaving existing ownership unchanged')
            return
        time.sleep(.10)
    if DISABLED.exists() or snapshot(device, identity) != (token, (stock, 'usbhid')):
        return
    # The kernel owns detach and probe rollback. Never issue port-name unbinds.
    try:
        request('acquire', token)
    except OSError:
        print(device.name, 'handoff failed, observed IF0:', owner(device / f'{device.name}:1.0') or 'unbound or absent', flush=True)
        raise
    try:
        end = time.monotonic() + 2.0
        while True:
            try:
                if snapshot(device, identity) != (token, ('gs8_motion', 'usbhid')):
                    raise RuntimeError('USB instance or ownership changed')
                if published(device):
                    print(device.name, 'paired Linux sensor and gamepad registered', flush=True)
                    return
            except FileNotFoundError:
                pass
            if time.monotonic() >= end:
                raise RuntimeError('Missing paired inputs or native motion')
            time.sleep(.05)
    except Exception:
        # Exact token only. A replacement must never be touched.
        if direct:
            # There is no verified command to restore the simple HID stream.
            print(device.name, '10b8 not confirmed. Power the controller off and on.', flush=True)
        else:
            request('release_xpad', token)
        raise


def devices(instance):
    if instance == 'boot':
        return [(p, None) for p in sorted(USB.iterdir()) if PORT.fullmatch(p.name)]
    port, _, number = instance.partition('_')
    if not PORT.fullmatch(port) or not re.fullmatch('[0-9]{1,3}', number) or not 1 <= int(number) <= 127:
        raise ValueError('Invalid device event')
    return [(USB/port, int(number))]


def release_all():
    """Package guard only. Never return an unchecked or replacement device."""
    pending = []
    for interface in sorted(DRIVER.glob('*:*')):
        if not interface.is_symlink():
            continue
        name, _, suffix = interface.name.partition(':')
        if not PORT.fullmatch(name) or suffix != '1.0':
            raise RuntimeError('Unexpected 8K binding')
        device = USB/name
        identity = target(device, None)
        if not identity or not interface.samefile(device/interface.name):
            raise RuntimeError('Unknown 8K device')
        token, state = snapshot(device, identity)
        if state != ('gs8_motion', 'usbhid'):
            raise RuntimeError('Unexpected interface owners')
        if identity[2] == int(DIRECT, 16):
            raise RuntimeError('Power off the 10b8 controller before changing the driver')
        pending.append((device, identity, token))
    for device, identity, token in pending:
        request('release_xpad', token)
        if snapshot(device, identity) != (token, ('xpad', 'usbhid')):
            raise RuntimeError('Unconfirmed 8K return to xpad')


def main(instance):
    if os.geteuid():
        raise PermissionError('Motion pairing unavailable')
    entries = devices(instance) if instance != 'release-all' else []
    with LOCK.open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if instance == 'release-all':
            return release_all()
        if DISABLED.exists() or not BASE.is_dir():
            return
        deadline = time.monotonic() + 4
        for device, expected in entries:
            attach(device, expected, deadline)


if __name__ == '__main__':
    main(*sys.argv[1:])
