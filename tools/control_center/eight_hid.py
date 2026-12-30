# SPDX-License-Identifier: GPL-2.0-only
# Protocol reference and button map adapted from broroeror/deadband v0.9.1
# (MIT, copyright (c) 2026 broroeror). See the bundled Deadband license.
"""G7 Pro 8K PC only. The passive inventory never opens a device.

One worker owns each Session. It never grabs input, changes drivers, probes
other interfaces or follows the controller into a new USB lifetime.
"""
import errno
import fcntl
import hashlib
import os
from pathlib import Path
import re
import select
import stat
import struct
import time
from functools import wraps

import eight_motion


USB = Path('/sys/bus/usb/devices')
BOOT = Path('/proc/sys/kernel/random/boot_id')
DEV = Path('/dev')
PORT = re.compile(r'[1-9][0-9]*-[1-9][0-9]*(?:\.[1-9][0-9]*)*')
# Explicit pairs only. 10b8 is *not* the receiver for 10b7.
_PAIRS = (
    ('Nioh 3', '10c7', '10c8'), ('Aimlabs', '10c5', '10c6'),
    ('Royal2', '1032', '1033'), ('Championship', '10b7', '10b9'),
    ('Black', '1034', '1035'), ('White', '0913', '0914'),
    ('Phantom Blade Zero', '0927', '0928'),
)
WIRED = frozenset(a for _, a, b in _PAIRS)
RECEIVERS = frozenset(b for _, a, b in _PAIRS)
PHANTOM = frozenset(('0927', '0928'))
# Revisions with a measured extended-input request. Others can still supply
# basic Linux input or an already verified kernel pair, without any command.
DIRECT_REVISIONS = frozenset(('0137', '0142'))
EXPERIMENTAL_MOTION = (WIRED | RECEIVERS) - PHANTOM
PREVIEW = frozenset()
_NAMES = {pid: name for name, a, b in _PAIRS for pid in (a, b)}
_UNVERIFIED = frozenset('10c9 10ca 10cb 10cc 10cd 10ce 10fb 10fc 10fd 10fe'.split())


class EightError(Exception):
    """Stable diagnostic codes only; no HID payload or device paths."""


def _require(ok, reason='protocol'):
    if not ok:
        raise EightError(reason)


def _text(path):
    with path.open(encoding='ascii') as f:
        value = f.read(257)
    _require(len(value) <= 256)
    return value.strip()


def _instance(device, pid):
    before = device.stat()
    bus, devnum = int(_text(device / 'busnum')), int(_text(device / 'devnum'))
    boot = _text(BOOT)
    _require(boot and 1 <= bus <= 255 and 1 <= devnum <= 127 and
             device.name.startswith(str(bus) + '-') and
             _text(device / 'idVendor').lower() == '3537' and
             _text(device / 'idProduct').lower() == pid and
             os.path.samestat(before, device.stat()), 'changed')
    value = f'{boot}:{device.name}:{before.st_dev}:{before.st_ino}:{bus}:{devnum}:{pid}'
    return hashlib.sha256(value.encode()).hexdigest(), devnum


def _motion_layout(device, *, direct=False):
    """Verify the two interfaces. 10b8 has HID rather than XInput on IF0."""
    interfaces = [device / f'{device.name}:1.{i}' for i in (0, 1)]
    _require(_text(device / 'bConfigurationValue') == '1' and
             sorted(device.glob(device.name + ':*')) == interfaces, 'unverified')
    expected = (
        (('usbhid', 'gs8_motion'), (0, 0, 3, 0, 0), [(2, 3, 64), (0x82, 3, 64)]) if direct else
        (('xpad', 'gs8_motion'), (0, 0, 0xff, 0x5d, 1), [(2, 3, 32), (0x82, 3, 32)]),
        (('usbhid',), (1, 0, 3, 0, 0), [(4, 3, 64), (0x84, 3, 64)]),
    )
    owners = [(interface / 'driver').readlink().name for interface in interfaces]
    for interface, owner, (drivers, identity, endpoints) in zip(interfaces, owners, expected):
        fields = ('bInterfaceNumber', 'bAlternateSetting', 'bInterfaceClass',
                  'bInterfaceSubClass', 'bInterfaceProtocol')
        ep_fields = ('bEndpointAddress', 'bmAttributes', 'wMaxPacketSize')
        _require(owner in drivers and
                 tuple(int(_text(interface / key), 16) for key in fields) == identity and
                 sorted(tuple(int(_text(ep / k), 16) for k in ep_fields)
                        for ep in interface.glob('ep_*')) == endpoints, 'unverified')
    return owners[0]


def _motion_revision(device, pid):
    """Keep the original HID controls available when only motion cannot be verified."""
    try:
        revision = _text(device / 'bcdDevice')
        if (pid not in _NAMES or not re.fullmatch('[0-9a-fA-F]{4}', revision)
                or pid in PHANTOM and revision not in eight_motion.REVISIONS[pid]):
            return None
        interfaces = [device / f'{device.name}:1.{i}' for i in (0, 1)]
        if not all(_text(path / 'authorized') == '1' for path in (device, *interfaces)):
            return None
        if not all(0 < int(_text(interface / f'ep_{address:02x}' / 'bInterval'), 16) <= 255
                   for interface, out in zip(interfaces, (2, 4)) for address in (out, 0x80 + out)):
            return None
        return revision
    except (OSError, ValueError, EightError):
        return None


def _autonomous(device):
    """A stable capability, unlike the changing live/waiting value.

    The earlier stand-alone module had the same driver name but no
    motion_state. Never start a second heartbeat when this node exists.
    """
    path = device / (device.name + ':1.0') / 'motion_state'
    try:
        mode = path.lstat().st_mode
    except FileNotFoundError:
        return False
    _require(stat.S_ISREG(mode), 'unverified')
    return True


def _state(device):
    try:
        value = _text(device / (device.name + ':1.0') / 'motion_state')
        return value if value in ('live', 'waiting', 'stopped') else ''
    except (OSError, ValueError, EightError):
        return ''


def _direct_owner(device):
    """10b8 is shared. Only expose the measured full-speed receiver layout.

    The kernel checks the IF0 report format during handoff. The app never
    accesses a raw HID interface, even when the kernel driver is absent.
    """
    try:
        interfaces = [device / f'{device.name}:1.{i}' for i in (0, 1)]
        if (_text(device / 'speed') == '12'
                and _text(device / 'product') == 'GameSir-G7 Pro 8K'
                and all(_text(path / 'authorized') == '1' for path in (device, *interfaces))
                and all(int(_text(path / f'ep_{ep:02x}' / 'bInterval'), 16) == (10 if ep == 2 else 1)
                        for path, pair in zip(interfaces, ((2, 0x82), (4, 0x84))) for ep in pair)):
            owner = _motion_layout(device, direct=True)
            if owner == 'gs8_motion':
                return owner if _autonomous(device) else ''
            from desktop_inputs import basic_hid_layout
            if basic_hid_layout(device):
                return owner
    except (OSError, ValueError, EightError):
        pass
    return ''


def _candidate(device):
    if not PORT.fullmatch(device.name) or _text(device / 'idVendor').lower() != '3537':
        return None
    pid = _text(device / 'idProduct').lower()
    if not re.fullmatch('[a-f0-9]{4}', pid):
        return None
    name = _NAMES.get(pid, '')
    if name:
        kind = 'wired' if pid in WIRED else 'receiver'
    elif pid in PREVIEW:
        kind = 'preview'
    elif pid == '10b8':
        kind = 'fallback'
    elif pid == '0575':
        # A standard sleeping receiver and a Cyclone can also report 0575.
        if _text(device / 'product') != 'Gamepad':
            return None
        name, kind = 'Gamepad', 'idle'
    else:
        if pid == '10cc':
            # Also an experimental GIP identity. Never route GIP to HID.
            if _text(device / (device.name + ':1.1') / 'bInterfaceClass') != '03':
                return None
        if pid not in _UNVERIFIED:
            product = re.sub('[^a-z0-9]', '', _text(device / 'product').lower())
            if 'phantombladezero' in product or 'phantomblade0' in product:
                name = 'Phantom Blade Zero?'
            elif 'g7pro8k' not in product:
                return None
        kind = 'unverified'
    owner = ''
    try:
        if pid in _NAMES:
            try:
                owner = _motion_layout(device)
            except (OSError, ValueError, EightError):
                if pid in PHANTOM:
                    raise
                # The six earlier profiles independently verify vendor HID.
                # A different XInput layout may not enable the sensor path.
        instance, number = _instance(device, pid)
    except (OSError, ValueError, EightError):
        instance, number, kind = '', 0, 'unverified'
    info = dict(pid=pid, port=device.name, name=name, kind=kind, instance=instance, devnum=number)
    if pid in PHANTOM or pid == '10b8':
        # A USB revision is a diagnostic hint only. In particular a receiver
        # never identifies the paired controller's firmware via bcdDevice.
        try:
            revision = _text(device / 'bcdDevice')
            if re.fullmatch('[0-9a-fA-F]{4}', revision):
                info['usbRevision'] = revision
        except (OSError, ValueError, EightError):
            pass
    if kind == 'fallback' and instance and 'usbRevision' in info:
        direct_owner = _direct_owner(device)
        if direct_owner == 'gs8_motion':
            info.update(kind='direct', autonomous=True, motionDriver=True, directCapable=True,
                        motionRevision=info['usbRevision'])
        elif direct_owner == 'usbhid':
            info['basicHid'] = True
            if info['usbRevision'] in DIRECT_REVISIONS:
                info['directCapable'] = True
    if owner and instance:
        if owner == 'gs8_motion':
            info['motionDriver'] = True
            info['autonomous'] = _autonomous(device)
        revision = _motion_revision(device, pid)
        if revision is not None:
            info['motionRevision'] = revision
    return info


def scan():
    """Only sysfs metadata. A wired controller may leave its idle dock present."""
    devices = []
    try:
        entries = list(USB.iterdir())
    except OSError:
        return None
    for device in entries:
        try:
            item = _candidate(device)
        except (OSError, ValueError, EightError):
            continue
        if item:
            devices.append(item)
    active = [d for d in devices if d['kind'] != 'idle'] or devices
    if len(active) > 1:
        return dict(pid='', port='', instance='', devnum=0, kind='multiple', name='')
    return active[0] if active else None


# A vendor usage page alone is insufficient. Verify the three distinct
# numbered reports, their directions and their exact bit counts.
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


def _vendor(device, pid):
    port = device.name
    interface = device / (port + ':1.1')
    _require(_text(device / 'bConfigurationValue') == '1' and
             _text(interface / 'bInterfaceNumber') == '01' and
             int(_text(interface / 'bAlternateSetting')) == 0 and
             _text(interface / 'bInterfaceClass') == '03' and
             (interface / 'driver').readlink().name == 'usbhid')
    matches = []
    for path in interface.glob('0003:3537:*'):
        if not re.fullmatch(r'0003:3537:' + pid + r'\.[0-9a-f]{4,}', path.name, re.I) or path.is_symlink():
            continue
        with (path / 'report_descriptor').open('rb') as f:
            descriptor = f.read(4097)
        if len(descriptor) <= 4096 and _vendor_descriptor(descriptor):
            matches.extend(p for p in (path / 'hidraw').glob('hidraw[0-9]*')
                           if re.fullmatch('hidraw[0-9]+', p.name) and not p.is_symlink())
    _require(len(matches) == 1, 'unverified')
    return matches[0]


def motion_state(info):
    """Read-only dashboard status without opening a device or starting a session."""
    if (not info.get('autonomous') or not info.get('motionRevision')
            or info.get('pid') not in _NAMES or not PORT.fullmatch(info.get('port', ''))):
        return ''
    device = USB / info['port']
    try:
        _require(_candidate(device) == info, 'changed')
        _vendor(device, info['pid'])
        state = _state(device)
        _require(_instance(device, info['pid'])[0] == info['instance'] and
                 (device / (device.name + ':1.0') / 'driver').readlink().name == 'gs8_motion', 'changed')
        return state
    except (OSError, ValueError, EightError):
        return ''


_HAT = (('Up',), ('Up', 'Right'), ('Right',), ('Down', 'Right'), ('Down',),
        ('Down', 'Left'), ('Left',), ('Up', 'Left'))
_BUTTONS = (
    (5, 16, 'X'), (5, 32, 'A'), (5, 64, 'B'), (5, 128, 'Y'),
    (6, 1, 'LB'), (6, 2, 'RB'), (6, 16, 'Select'), (6, 32, 'Start'),
    (6, 64, 'L3'), (6, 128, 'R3'), (60, 1, 'Home'), (60, 2, 'Share'),
    (60, 8, 'L4'), (60, 16, 'R4'), (60, 32, 'M'), (63, 1, 'L5'), (63, 2, 'R5'),
)


def decode(report):
    """Decode the controls common to 8K devices. Sensor layouts are gated per session."""
    _require(len(report) == 64 and report[0] == 0x12)
    _require(any(report[1:5]), 'offline')
    lx, ly, rx, ry = ((v - 128) / (128 if v < 128 else 127) for v in report[1:5])
    buttons = [label for i, mask, label in _BUTTONS if report[i] & mask]
    hat = report[5] & 15
    if hat < 8:
        buttons.extend(_HAT[hat])
    return dict(lx=lx, ly=-ly, rx=rx, ry=-ry, lt=report[8]/255, rt=report[9]/255,
                buttons=buttons, gyro=[], battery=report[36] if report[36] <= 100 else -1,
                charging=bool(report[30] & 16 or report[35] & 1))


def decode_firmware(report, pid, revision):
    """Phantom's 10 0a response contains one or two zero-padded UTF-16LE fields."""
    _require(pid in PHANTOM and revision in eight_motion.REVISIONS[pid])
    end = 10 if pid == '0927' else 18
    _require(len(report) == 64 and report[:2] == b'\x10\x0a' and not any(report[end:]))
    _require(not any(report[3:end:2]) and report[2:end:2].isdigit())
    digits = report[2:end:2].decode('ascii')
    _require(digits[-4:] == revision and digits[:4] in eight_motion.REVISIONS['0927'])
    result = {'controller': '.'.join(digits[1:4])}
    if pid == '0928':
        result['receiver'] = '.'.join(digits[5:8])
    return result


def _operation(call):
    @wraps(call)
    def checked(self, *args, **kwargs):
        try:
            return call(self, *args, **kwargs)
        except EightError:
            raise
        except PermissionError:
            raise EightError('permission') from None
        except OSError as exc:
            code = {errno.ENODEV: 'changed', errno.ENOENT: 'absent', errno.EIO: 'changed',
                    errno.EBUSY: 'busy', errno.EAGAIN: 'busy'}.get(exc.errno, 'protocol')
            raise EightError(code) from None
        except (ValueError, struct.error):
            raise EightError('protocol') from None
    return checked


class DirectSession:
    """Only read the kernel's 10b8 evdev pair or stock gamepad. No output."""

    def __init__(self, info):
        self.info = dict(info)
        self.inputs = None

    def close(self):
        if self.inputs:
            self.inputs.close()
            self.inputs = None

    def _identity(self, device):
        _require(_instance(device, '10b8')[0] == self.info['instance'], 'changed')
        _require(_text(device / 'bcdDevice') == self.info['usbRevision'], 'changed')
        interface = device / (device.name + ':1.0')
        if self.info.get('basicHid'):
            _require((interface / 'driver').readlink().name == 'usbhid', 'changed')
            return ''
        _require((interface / 'driver').readlink().name == 'gs8_motion', 'changed')
        _require(_text(interface / 'pad_state') == 'confirmed', 'offline')
        return _state(device)

    @_operation
    def _sample(self):
        from desktop_inputs import DirectInputs
        _require(os.geteuid() != 0, 'permission')
        info = self.info
        basic = bool(info.get('basicHid'))
        _require(info.get('pid') == '10b8' and info.get('usbRevision') and
                 info.get('kind') == ('fallback' if basic else 'direct') and
                 info.get('instance') and PORT.fullmatch(info.get('port', '')), 'unverified')
        device = USB / info['port']
        state = self._identity(device)
        if not self.inputs:
            _require(_candidate(device) == info, 'changed')
            if basic:
                from desktop_inputs import BasicHidInputs
                self.inputs = BasicHidInputs(device, info['instance'])
            else:
                self.inputs = DirectInputs(device, info['instance'])
        sample = self.inputs.sample() if basic else self.inputs.sample(state == 'live')
        _require(self._identity(device) == state, 'changed')
        sample.update(linuxMotionState=state, linuxMotion=state == 'live' and bool(sample.get('motion')))
        return sample

    def sample(self):
        data = dict(connected=False, battery=-1, charging=False, buttons=[], gyro=[],
                    lx=0., ly=0., rx=0., ry=0., lt=0., rt=0.)
        try:
            data.update(self._sample(), connected=True, error='')
        except EightError as exc:
            self.close()
            data['error'] = str(exc)
        return dict(data, pid=self.info['pid'], port=self.info['port'], instance=self.info['instance'])


class Session:
    """Single worker, one USB lifetime. Reads and configuration share one FD."""

    def __init__(self, info):
        self.info = dict(info)
        self._selection = dict(info)
        self._fd = self._last = None
        self._stamp = self._heartbeat = self._sent = -1.
        self._device = USB / self.info['port']
        self._motion = None

    def close(self):
        if self._motion is not None:
            self._motion.reset()
            self._motion = None
        if self._fd is not None:
            try:
                os.close(self._fd)
            except OSError:
                pass
        self._fd = self._last = None
        self._stamp = self._heartbeat = self._sent = -1.

    def _identity(self):
        _require(self.info == self._selection, 'changed')
        pid, kind = self.info['pid'], self.info['kind']
        _require((pid in RECEIVERS and kind == 'receiver') or
                 (pid in WIRED and kind == 'wired') or
                 (pid in PREVIEW and kind == 'preview'), 'unverified')
        _require(PORT.fullmatch(self.info['port']) and self._device == USB / self.info['port']
                 and self.info.get('instance') and
                 _instance(self._device, pid)[0] == self.info['instance'], 'changed')
        if pid in PHANTOM or 'motionRevision' in self.info or self.info.get('motionDriver'):
            driver = (self._device / (self.info['port'] + ':1.0') / 'driver').readlink().name
            _require(driver == ('gs8_motion' if self.info.get('motionDriver') else 'xpad'), 'changed')
            if driver == 'gs8_motion':
                _require(_autonomous(self._device) == self.info.get('autonomous'), 'changed')
        if 'motionRevision' in self.info:
            _require(_text(self._device / 'bcdDevice') == self.info['motionRevision'], 'changed')
        if self._fd is not None:
            _require(os.path.samestat(self._handle, self._node.lstat()) and
                     os.path.samestat(self._raw_stamp, self._raw.stat()), 'changed')
            _require(os.access(self._node, os.R_OK | os.W_OK), 'permission')

    def _open(self):
        _require(os.geteuid() != 0, 'permission')
        self._identity()
        if self._fd is not None:
            if self._last is not None and not self._live():
                # The worker may have been asleep. Buffer contents have no
                # timestamps and cannot be treated as proof the pad is awake.
                self._drain()
                if self._motion is not None:
                    self._motion.reset()
                self._last = None
            return
        _require(scan() == self.info, 'changed')
        pid = self.info['pid']
        if pid in _NAMES and 'motionRevision' in self.info:
            self._motion = eight_motion.Motion()
        self._raw = _vendor(self._device, pid)
        self._raw_stamp = self._raw.stat()
        self._node = DEV / self._raw.name
        before = self._node.lstat()
        _require(stat.S_ISCHR(before.st_mode) and
                 _text(self._raw / 'dev') == f'{os.major(before.st_rdev)}:{os.minor(before.st_rdev)}')
        fd = os.open(self._node, os.O_RDWR | os.O_NONBLOCK | os.O_CLOEXEC | os.O_NOFOLLOW)
        try:
            self._handle = os.fstat(fd)
            _require(os.path.samestat(before, self._handle) and before.st_rdev == self._handle.st_rdev)
            # HIDIOCGRAWINFO (Linux x86_64). VID/PID re-checked on the actual fd.
            info = fcntl.ioctl(fd, 0x80084803, bytes(8))
            _require(struct.unpack('=IHH', info) == (3, 0x3537, int(pid, 16)))
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self._fd = fd
            self._identity()
        except BaseException:
            self._fd = None
            os.close(fd)
            raise

    def _receive(self):
        try:
            data = os.read(self._fd, 65)
        except BlockingIOError:
            return None
        _require(data, 'changed')
        if data[0] in (0x10, 0x12):
            _require(len(data) == 64)
            if data[0] == 0x12:
                self._last = data if any(data[1:5]) else None
                self._stamp = time.monotonic()
                if self._motion is not None:
                    self._motion.push(data, self._stamp)
        # Ignore all non-vendor traffic on a composite interface.
        return data

    def _drain(self):
        # Linux hidraw queues up to 64 reports. Bound work even on a noisy pad.
        for _ in range(128):
            if self._receive() is None:
                return
        raise EightError('busy')

    def _prepare(self, payload):
        if self.info['pid'] in PREVIEW:
            # Only the keepalive and the two read operations on the preview PID.
            _require(payload[:2] in (b'\x0f\xf2', b'\x0f\x0b', b'\x0f\x04'), 'unverified')
        delay = self._sent + .025 - time.monotonic()
        if delay > 0:
            time.sleep(delay)
        self._identity()
        self._drain()  # Discard replies already queued before this request.
        if payload[1] in (3, 7, 32):
            _require(self._live(), 'offline')
            _require(scan() == self._selection, 'changed')

    def _send(self, payload):
        self._prepare(payload)
        _require(os.write(self._fd, payload.ljust(64, b'\0')) == 64)
        self._sent = time.monotonic()

    def _keep_alive(self):
        if not self.info.get('autonomous') and time.monotonic() - self._heartbeat >= .48:
            self._send(b'\x0f\xf2')
            self._heartbeat = self._sent

    def _live(self):
        return self._last is not None and time.monotonic() - self._stamp < .30

    def _ready(self):
        opening = self._fd is None
        self._open()
        if opening and self.info['pid'] in PHANTOM and not self.info.get('autonomous'):
            # Both measured links started reporting after this read. Discard
            # its reply and verify the active profile in the normal request.
            self._send(b'\x0f\x0b')
        self._keep_alive()
        self._drain()
        until = time.monotonic() + .35
        while not self._live() and time.monotonic() < until:
            if not select.select([self._fd], [], [], max(0., until - time.monotonic()))[0]:
                break
            self._receive()
        _require(self._live(), 'offline')

    @_operation
    def _sample(self):
        # A motor test or suspend can leave a full queue of stale reports.
        # Allow a new frame to arrive after discarding them.
        self._ready()
        state = _state(self._device) if self._motion and self.info.get('autonomous') else ''
        self._identity()
        decoded = decode(self._last)
        if self._motion is not None:
            decoded.update(self._motion.take(time.monotonic()))
        decoded.update(linuxMotionState=state, linuxMotion=state == 'live')
        return decoded

    def sample(self):
        kind = self.info['kind']
        try:
            if kind not in ('receiver', 'wired', 'preview'):
                raise EightError('offline' if kind == 'idle' else kind)
            data = self._sample()
            data.update(connected=True, error='')
        except EightError as exc:
            if str(exc) != 'offline':
                self.close()
            data = dict(connected=False, error=str(exc), battery=-1, charging=False,
                        buttons=[], gyro=[], lx=0., ly=0., rx=0., ry=0., lt=0., rt=0.)
        return dict(data, pid=self.info['pid'], port=self.info['port'], instance=self.info['instance'])

    def _request(self, payload, expected, *, attempts=2):
        self._ready()
        for _ in range(attempts):
            self._keep_alive()
            self._send(payload)
            until = self._sent + .25
            while time.monotonic() < until:
                if not select.select([self._fd], [], [], max(0., until - time.monotonic()))[0]:
                    break
                data = self._receive()
                if data and data.startswith(expected):
                    self._identity()
                    return data
        raise EightError('timeout')

    def confirm_rate(self, hz):
        if self._motion is not None and self.info['pid'] in PHANTOM:
            self._motion.confirm_rate(hz, self.info['kind'])

    @_operation
    def firmware(self):
        """One optional read, only on the measured XInput links."""
        pid, revision = self.info['pid'], self.info.get('motionRevision')
        _require(pid in PHANTOM and revision in eight_motion.REVISIONS[pid], 'unverified')
        report = self._request(b'\x0f\x09', b'\x10\x0a', attempts=1)
        return decode_firmware(report, pid, revision)

    @_operation
    def profile(self):
        value = self._request(b'\x0f\x0b', b'\x10\x0c')[2]
        _require(1 <= value <= 4 or value == 5 and self.info['pid'] in PHANTOM
                 and self.info.get('motionRevision') in eight_motion.REVISIONS[self.info['pid']])
        return value

    @_operation
    def select(self, profile):
        _require(self.info['pid'] in _NAMES, 'unverified')
        _require(type(profile) is int and 1 <= profile <= 4)
        self._ready()
        self._send(bytes((15, 7, profile)))
        time.sleep(.2)
        _require(self.profile() == profile, 'changed')
        return True

    @staticmethod
    def _range(bank, address, length, limit):
        _require(all(type(i) is int for i in (bank, address, length))
                 and bank in (1, 2, 3, 4, 32) and 1 <= length <= limit and
                 0 <= address <= 65536 - length)
        return bytes((bank, address >> 8, address & 255, length))

    @_operation
    def read(self, bank, address, length):
        where = self._range(bank, address, length, 56)
        reply = self._request(b'\x0f\x04' + where, b'\x10\x05' + where)
        return reply[6:6+length]

    @_operation
    def write(self, bank, address, data):
        from eight_settings import writable
        _require(self.info['pid'] in _NAMES, 'unverified')
        _require(isinstance(data, (bytes, bytearray, list, tuple)) and
                 all(type(v) is int and 0 <= v <= 255 for v in data))
        where = self._range(bank, address, len(data), 48)
        _require(writable(bank, address, len(data)))
        # Reconfirm active bank even during a previously approved transaction.
        if bank != 32:
            _require(self.profile() == bank, 'changed')
        else:
            self._ready()
        self._send(b'\x0f\x03' + where + bytes(data))
        return True

    @_operation
    def pulse(self, side):
        _require(self.info['pid'] in _NAMES, 'unverified')
        _require(side in ('left', 'right'))
        self._ready()
        levels = (102, 0) if side == 'left' else (0, 102)
        command = bytes((15, 32, 102, 85, *levels))
        self._prepare(command)
        try:
            _require(os.write(self._fd, command.ljust(64, b'\0')) == 64)
            time.sleep(.4)
        finally:
            # Stop always targets the very same open handle. Never re-enumerate.
            _require(os.write(self._fd, b'\x0f\x20\x66\x55' + bytes(60)) == 64)
            self._sent = time.monotonic()
        return True
