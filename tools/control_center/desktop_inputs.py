# SPDX-License-Identifier: GPL-2.0-only
"""Passive, unprivileged snapshots of a native G7 Pro and its optional gyro.

Only follow verified native bindings, never scan /dev/input. EVIOCG* snapshots work
even when a button was held before launch or the evdev queue overflowed. No
grabs, event stream processing, writes, helper, or receiver control.
"""
from dataclasses import dataclass
import fcntl
import hashlib
import os
from pathlib import Path
import re
import stat
import struct
import time

from g7_family import EXPERIMENTAL_PIDS, G7_NAMES, NATIVE_PIDS, START_PIDS, matches_experimental_receiver


USB = Path('/sys/bus/usb/devices')
DRIVER = Path('/sys/bus/usb/drivers/gs_native')
INPUT = Path('/dev/input')
BOOT_ID = Path('/proc/sys/kernel/random/boot_id')
INTERFACE = re.compile(r'([1-9][0-9]*-[1-9][0-9]*(?:\.[1-9][0-9]*)*):1\.0')
PAD = 'GameSir G7 Pro'
MOTION = PAD + ' Motion Sensors'
ERRORS = (OSError, ValueError, RuntimeError, struct.error)
KEYS = {
    304: 'A', 305: 'B', 307: 'X', 308: 'Y', 310: 'LB', 311: 'RB',
    314: 'Select', 315: 'Start', 316: 'Home', 317: 'L3', 318: 'R3',
    704: 'L4', 705: 'R4', 706: 'L5', 707: 'R5',
    167: 'Share', 708: 'M',  # KEY_RECORD / fifth extra, physical labels provisional.
}


def _require(condition):
    if not condition:
        raise ValueError('Unverified native input')


def _text(path):
    with path.open(encoding='ascii') as source:
        value = source.read(257)
    _require(len(value) <= 256)
    return value.strip()


def _identity(path):
    info = path.stat()
    return info.st_dev, info.st_ino


def _hex_field(path, digits=2):
    try:
        value = _text(path).lower()
        if len(value) == digits and re.fullmatch('[0-9a-f]+', value):
            return value
    except ERRORS:
        pass
    return '?'


def _interface_summary(interface):
    return '/'.join(_hex_field(interface / ('bInterface' + field))
                    for field in ('Class', 'SubClass', 'Protocol'))


def unrecognized_usb():
    """Public USB metadata only, for the explicit copy action. No /dev or serials.

    An unknown 3537 device might be a different model. A matching PID alone
    is insufficient, particularly for 1004 (also used by the T4 Kaleid).
    """
    records = []
    try:
        devices = list(USB.iterdir())
    except OSError:
        return ()
    for device in devices:
        if not INTERFACE.fullmatch(device.name + ':1.0'):
            continue
        try:
            stamp = _identity(device)
            if _hex_field(device / 'idVendor', 4) != '3537':
                continue
            pid = _hex_field(device / 'idProduct', 4)
            if pid in ('?', '1022', '0575') or (pid in START_PIDS and (
                    pid not in EXPERIMENTAL_PIDS or matches_experimental_receiver(device, pid))):
                continue
            interface = device / (device.name + ':1.0')
            first = _interface_summary(interface)
            second = _interface_summary(device / (device.name + ':1.1'))
            endpoints = sorted('/'.join((_hex_field(ep / 'bEndpointAddress'), _hex_field(ep / 'bmAttributes'),
                                         _hex_field(ep / 'wMaxPacketSize', 4))) for ep in interface.glob('ep_*'))
            revision = _hex_field(device / 'bcdDevice', 4)
            try:
                driver = (interface / 'driver').readlink().name
                owner = driver if driver in ('xpad', 'gs_native', 'gs8_motion', 'usbhid', 'xone-wired') else 'other'
            except OSError:
                owner = '?'
            try:
                model = 'G7 Pro' if _text(device / 'product') in G7_NAMES else 'other'
            except ERRORS:
                model = '?'
            if (stamp == _identity(device) and _hex_field(device / 'idVendor', 4) == '3537'
                    and _hex_field(device / 'idProduct', 4) == pid):
                records.append(f'3537:{pid}  bcdDevice={revision}  IF0={first}  IF1={second}  '
                               f'IF0_EP={",".join(endpoints) or "?"}  driver={owner}  product={model}')
        except ERRORS:
            continue  # Disconnected or replaced during this passive scan.
    return tuple(sorted(records))


@dataclass(frozen=True)
class _Receiver:
    interface: Path
    port: str
    pid: str
    identity: tuple
    instance: str

    def event(self, name):
        matches = []
        for device in (self.interface / 'input').glob('input[0-9]*'):
            if (re.fullmatch(r'input[0-9]+', device.name) and not device.is_symlink()
                    and _text(device / 'name') == name):
                matches.extend(event for event in device.glob('event[0-9]*')
                               if re.fullmatch(r'event[0-9]+', event.name) and not event.is_symlink())
        _require(len(matches) == 1)
        return matches[0]

    def battery(self):
        supply = self.interface / 'power_supply' / ('gsnative-battery-' + self.interface.name)
        if not supply.is_dir():  # Optional in gs_native.
            return True, -1
        online = _text(supply / 'online')
        _require(online in ('0', '1'))
        if online == '0':  # Kernel retains last capacity even after disconnect.
            return False, -1
        try:
            capacity = int(_text(supply / 'capacity'))
            return True, capacity if 0 <= capacity <= 100 else -1
        except (OSError, ValueError):
            return True, -1


def _instance(usb, pid):
    """Same opaque USB lifetime ID as Host.describe and HapticBackend.selections."""
    try:
        before = usb.stat()
        boot = _text(BOOT_ID)
        bus, address = int(_text(usb / 'busnum')), int(_text(usb / 'devnum'))
        _require(boot and 1 <= bus <= 255 and 1 <= address <= 127 and os.path.samestat(before, usb.stat()))
        token = f'{boot}:{usb}:{before.st_dev}:{before.st_ino}:{bus}:{address}:{pid}'
        return hashlib.sha256(token.encode()).hexdigest()
    except (OSError, ValueError):
        return ''  # Missing broker identity must not disable live inputs.


def _discover(port):
    devices = []
    for link in DRIVER.glob('*:1.0'):
        match = INTERFACE.fullmatch(link.name)
        if not match or (port and match[1] != port):
            continue
        interface = link.resolve(strict=True)
        usb = (USB / match[1]).resolve(strict=True)
        if (interface != usb / link.name or not (interface / 'driver').samefile(DRIVER)
                or _text(usb / 'idVendor').lower() != '3537'):
            continue
        pid = _text(usb / 'idProduct').lower()
        if pid in NATIVE_PIDS and (pid not in EXPERIMENTAL_PIDS or matches_experimental_receiver(usb, pid)):
            devices.append(_Receiver(interface, match[1], pid, _identity(interface), _instance(usb, pid)))
    return devices


def _get(fd, nr, size):
    # Linux x86_64 <linux/input.h>: _IOC(_IOC_READ, 'E', nr, size).
    return fcntl.ioctl(fd, 0x80004500 | size << 16 | nr, bytes(size))


def _string(fd, nr):
    return _get(fd, nr, 256).split(b'\0', 1)[0].decode('ascii')


def _axis(fd, code, minimum, maximum, resolution=0):
    value, low, high, _, _, scale = struct.unpack('=6i', _get(fd, 0x40 + code, 24))
    _require((low, high, scale) == (minimum, maximum, resolution))
    _require(low <= value <= high)
    return value


def _stick(value):
    return value / (32768 if value < 0 else 32767)


def _controls(fd, trigger_max=1023):
    x, y, rx, ry = (_axis(fd, code, -32768, 32767) for code in (0, 1, 3, 4))
    lt, rt = (_axis(fd, code, 0, trigger_max) / trigger_max for code in (2, 5))
    horizontal, vertical = (_axis(fd, code, -1, 1) for code in (16, 17))
    keys = int.from_bytes(_get(fd, 0x18, 96), 'little')  # EVIOCGKEY(KEY_CNT / 8)
    buttons = [label for code, label in KEYS.items() if keys & (1 << code)]
    if horizontal:
        buttons.append('Left' if horizontal < 0 else 'Right')
    if vertical:
        buttons.append('Up' if vertical < 0 else 'Down')
    # gsn_pad() reports the bitwise complement of native Y for evdev.
    return dict(lx=_stick(x), ly=_stick(~y), rx=_stick(rx), ry=_stick(~ry),
                lt=lt, rt=rt, buttons=buttons)


class _Input:
    def __init__(self, receiver, pad=None):
        direct = receiver.pid == '10b8'
        name = MOTION if pad else 'GameSir G7 Pro 8K' if direct else PAD
        self.event = receiver.event(name)
        self.identity = _identity(self.event)
        parent = self.event.parent
        self.uniq = _text(parent / 'uniq')
        self.phys = _text(parent / 'phys')
        if pad:
            _require(self.uniq and self.uniq == pad.uniq and self.phys == pad.phys[:-1] + '1')
        else:
            _require(self.phys.startswith('usb-') and self.phys.endswith('/input0'))
            prefix = 'gsn-' + receiver.interface.name + '-'
            if direct:
                _require(re.fullmatch(re.escape(prefix) + '[0-9a-f]{16}', self.uniq))
            else:
                _require(not self.uniq or re.fullmatch(re.escape(prefix) + '[1-9][0-9]*', self.uniq))
        self.node = INPUT / self.event.name
        self.info = self.node.lstat()
        _require(stat.S_ISCHR(self.info.st_mode) and os.major(self.info.st_rdev) == 13)
        _require(_text(self.event / 'dev') == f'13:{os.minor(self.info.st_rdev)}')
        self.fd = os.open(self.node, os.O_RDONLY | os.O_NONBLOCK | os.O_CLOEXEC | os.O_NOFOLLOW)
        try:
            handle = os.fstat(self.fd)
            _require(os.path.samestat(self.info, handle) and handle.st_rdev == self.info.st_rdev)
            self.check()
            bus, vendor, product, _ = struct.unpack('=4H', _get(self.fd, 0x02, 8))
            _require((bus, vendor, product) == (3, 0x3537, int(receiver.pid, 16)))
            _require(_string(self.fd, 0x06) == name and _string(self.fd, 0x07) == self.phys)
            if self.uniq:
                _require(_string(self.fd, 0x08) == self.uniq)
        except BaseException:
            self.close()
            raise

    def check(self):
        _require(self.identity == _identity(self.event))
        _require(os.path.samestat(self.info, self.node.lstat()))
        if not os.access(self.node, os.R_OK):
            raise PermissionError

    def close(self):
        try:
            os.close(self.fd)
        except OSError:
            # Do not retry close on Linux or strand the other descriptor.
            pass


def _empty(error, receiver):
    return dict(connected=False, error=error, port=receiver.port if receiver else '',
                pid=receiver.pid if receiver else '', instance='', battery=-1, buttons=[], gyro=[],
                lx=0., ly=0., rx=0., ry=0., lt=0., rt=0.)


class DirectInputs:
    """Read the paired inputs of one verified 10b8 interface. No hidraw access."""

    def __init__(self, usb, instance):
        interface = usb / (usb.name + ':1.0')
        self.receiver = _Receiver(interface, usb.name, '10b8', _identity(interface), instance)
        self.pad = self.sensor = None

    def close(self):
        for handle in (self.sensor, self.pad):
            if handle:
                handle.close()
        self.pad = self.sensor = None

    def _check(self):
        interface = self.receiver.interface
        _require(os.geteuid() and self.receiver.identity == _identity(interface)
                 and (interface / 'driver').readlink().name == 'gs8_motion')
        if self.pad:
            self.pad.check()

    def sample(self, motion):
        self._check()
        if not self.pad:
            self.pad = _Input(self.receiver)
        data = _controls(self.pad.fd, 255)
        if motion:
            try:
                if not self.sensor:
                    self.sensor = _Input(self.receiver, self.pad)
                self.sensor.check()
                gyro = [_axis(self.sensor.fd, code, -2048000, 2048000, 1000) / 1000
                        for code in (3, 4, 5)]
                self.sensor.check()
                data.update(gyro=gyro, motion=[(time.monotonic(), gyro)])
            except ERRORS:
                # Missing or mismatched sensors must never hide valid pad input.
                if self.sensor:
                    self.sensor.close()
                    self.sensor = None
        self._check()
        return data


class LiveReader:
    """Call sample() and close() serially from one worker. Construction is inert."""

    def __init__(self, port=''):
        self._port = port
        self._pad = self._sensor = self._receiver = None
        self._scan_at = 0.
        self._error = 'absent'
        self._selection_available = False

    def close(self):
        for device in (self._sensor, self._pad):
            if device:
                device.close()
        self._pad = self._sensor = self._receiver = None
        self._scan_at = 0.
        self._selection_available = False

    def _inactive(self):
        data = _empty(self._error, self._receiver)
        if self._error == 'multiple':
            data['selection_available'] = self._selection_available
        return data

    def _motion(self, scan):
        if not self._pad.uniq:
            return []
        try:
            if self._sensor:
                self._sensor.check()
            elif scan:
                self._sensor = _Input(self._receiver, self._pad)
            if self._sensor:
                result = [_axis(self._sensor.fd, code, -32768 * 7, 32767 * 7, 100) / 100
                          for code in (3, 4, 5)]
                self._sensor.check()
                return result
        except ERRORS:
            if self._sensor:
                self._sensor.close()
                self._sensor = None
        return []

    def sample(self):
        now = time.monotonic()
        if os.geteuid() == 0:
            self.close()
            return _empty('permission', None)
        scan = now >= self._scan_at
        if not scan and not self._pad:
            return self._inactive()
        try:
            if scan:
                devices = _discover(self._port)
                if len(devices) != 1:
                    self.close()
                    self._error = 'multiple' if devices else 'absent'
                    self._selection_available = any(d.pid in NATIVE_PIDS for d in devices)
                    self._scan_at = now + .4
                    return self._inactive()
                if self._receiver != devices[0]:
                    self.close()
                    self._receiver = devices[0]
                self._scan_at = now + .4
            receiver = self._receiver
            online, battery = receiver.battery()
            if online:
                if self._pad:
                    self._pad.check()
                else:
                    self._pad = _Input(receiver)
                data = _controls(self._pad.fd)
                gyro = self._motion(scan)
                self._pad.check()
                _require(receiver.identity == _identity(receiver.interface)
                         and (receiver.interface / 'driver').samefile(DRIVER))
                return dict(connected=True, error='', port=receiver.port, pid=receiver.pid,
                            instance=receiver.instance, battery=battery, gyro=gyro, **data)
            self._error = 'offline'
        except PermissionError:
            self._error = 'permission'
        except ERRORS:
            self._error = 'unavailable'
        receiver = self._receiver
        self.close()
        self._receiver = receiver
        self._scan_at = now + .4
        return _empty(self._error, receiver)
