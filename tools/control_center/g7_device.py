# SPDX-License-Identifier: GPL-2.0-only
"""One explicitly requested G7 Pro transaction. Linux x86_64 usbfs, interface 0.

The game driver is released only by a conditional USBDEVFS_DISCONNECT_CLAIM
for xpad. Never change identity, reset a device, unbind gs_native, send to a
replacement, install permissions or change the service. No persistent handle.
"""
import array
import errno
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import struct
import time

import g7_fields
from g7_protocol import ProfileError, Protocol

USB = Path('/sys/bus/usb/devices')
NODES = Path('/dev/bus/usb')
STATUS = Path('/run/gamesir-native-status.json')
BOOT = Path('/proc/sys/kernel/random/boot_id')
PORT = re.compile('[1-9][0-9]*-[1-9][0-9]*(?:[.][1-9][0-9]*)*')
# Deadband v0.9.1 models/g7pro/protocol.py. -37 keeps a separate xpad
# handoff record on exactly two PIDs. The others cannot exclude concurrent
# resume during a usbfs claim. Use their cable instead.
CABLE = frozenset(('109b', '10ba', '1003', '10a7', '105d', '106a'))
RECEIVER = frozenset(('109c', '106b'))
CABLE_ONLY = frozenset(('10bb', '1004', '10a8', '105e'))
_CLAIM_XPAD = 0x8108551b
_RELEASE = 0x80045510
_INTERFACE = 0xc0105512
_CONNECT = 0x5517
_TRANSFER = 0xc0185502
_DRIVER = 0x41045508


def require(ok, code='changed'):
    if not ok:
        raise ProfileError(code)


def _text(path):
    with path.open(encoding='ascii') as f:
        v = f.read(129)
    require(len(v) <= 128)
    return v.strip()


def _owner(path):
    link = path / 'driver'
    try:
        return link.readlink().name
    except FileNotFoundError:
        require(path.is_dir())
        return ''


def inspect_usb():
    """Only public sysfs attributes. Refuse ambiguous, wrong-mode and 8K devices."""
    devices = [d for d in USB.iterdir() if PORT.fullmatch(d.name) and _text(d/'idVendor').lower() == '3537']
    require(len(devices) == 1, 'multiple' if devices else 'absent')
    d, = devices
    before = d.stat()
    pid = _text(d/'idProduct').lower()
    require(pid not in CABLE_ONLY, 'cable')
    require(pid in RECEIVER | CABLE, 'unsupported')
    bus, number = int(_text(d/'busnum')), int(_text(d/'devnum'))
    require(1 <= bus <= 255 and 1 <= number <= 127 and d.name.startswith(str(bus) + '-'))
    require(_text(d/'bConfigurationValue') == '1')
    iface = d / (d.name + ':1.0')
    def fields(p, names):
        return tuple(int(_text(p/n), 16) for n in names)
    require(fields(iface, ('bInterfaceNumber', 'bAlternateSetting', 'bInterfaceClass',
                           'bInterfaceSubClass', 'bInterfaceProtocol')) == (0, 0, 0xff, 0x47, 0xd0), 'layout')
    endpoints = sorted(fields(e, ('bEndpointAddress','bmAttributes','wMaxPacketSize'))
                       for e in iface.glob('ep_*'))
    require(endpoints == [(2, 3, 64), (0x82, 3, 64)], 'layout')
    other = d/(d.name + ':1.1')
    if pid in RECEIVER:
        require(sorted(d.glob(d.name + ':*')) == [iface, other]
                and fields(other, ('bInterfaceNumber', 'bAlternateSetting', 'bInterfaceClass',
                                   'bInterfaceSubClass', 'bInterfaceProtocol')) == (1, 0, 0xff, 0x47, 0xd0)
                and not list(other.glob('ep_*')) and not _owner(other), 'layout')
    owner = _owner(iface)
    node = NODES / f'{bus:03d}' / f'{number:03d}'
    s = node.lstat()
    require(stat.S_ISCHR(s.st_mode) and _text(d/'dev') == f'{os.major(s.st_rdev)}:{os.minor(s.st_rdev)}')
    boot = _text(BOOT)
    require(boot and os.path.samestat(before, d.stat()))
    identity = (boot, pid, d.name, bus, number, before.st_dev, before.st_ino, s.st_dev, s.st_ino, s.st_rdev)
    instance = hashlib.sha256(repr(identity).encode('ascii')).hexdigest()
    return dict(pid=pid, instance=instance, kind='receiver' if pid in RECEIVER else 'wired',
                owner=owner, node=str(node), inode=s.st_ino, device=s.st_rdev)


def _status():
    with os.fdopen(os.open(STATUS, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW), 'rb') as f:
        s = os.fstat(f.fileno())
        require(stat.S_ISREG(s.st_mode) and s.st_uid == s.st_gid == 0 and s.st_nlink == 1
                and stat.S_IMODE(s.st_mode) == 0o644 and s.st_size <= 512)
        data = json.loads(f.read(513))
    fields = {'schema', 'daemon', 'stamp', 'phase', 'paused', 'pid', 'driver', 'remaining'}
    require(isinstance(data, dict) and type(data.get('schema')) is int and data['schema'] in (1, 2)
            and data.keys() == (fields if data['schema'] == 1 else fields | {'return_state'})
            and type(data['remaining']) is int and type(data['paused']) is bool
            and all(type(data[k]) is str for k in ('phase', 'driver', 'pid'))
            and type(data.get('daemon')) is int and data['daemon'] > 0
            and type(data.get('stamp')) is int
            and 0 <= time.clock_gettime_ns(time.CLOCK_BOOTTIME) - data['stamp'] <= 3_000_000_000)
    return data


def matches_status(info, status, claimed=False):
    if info['kind'] == 'wired':
        return (not status.get('pid') and not status.get('driver') and not status.get('remaining')
                and ((status.get('phase') == 'idle' and status.get('paused') is False) or
                     (status.get('phase') == 'paused' and status.get('paused') is True
                      and status.get('return_state', '') in ('', 'absent'))))
    if status.get('paused') is not True or status.get('remaining') != 0:
        return False
    # During *our* exclusive claim -37 cannot attest xpad. Only accept its
    # transient redacted observation following a full same-instance proof.
    if claimed and status.get('phase') in ('unknown', 'returning'):
        return not any(status.get(k) for k in ('driver', 'pid', 'return_state'))
    return (status.get('phase') == 'paused' and status.get('return_state') == 'xpad'
            and status.get('pid') == info['pid'] and status.get('driver') == 'xpad')


def candidate():
    info = inspect_usb()
    require(info['owner'] == 'xpad', 'owner')
    status = _status()
    require(matches_status(info, status), 'owner')
    info['daemon'] = status['daemon']
    return info


def _driver(fd):
    buf = bytearray(260)
    try:
        fcntl.ioctl(fd, _DRIVER, buf)
    except OSError as exc:
        if exc.errno == errno.ENODATA:
            return ''
        raise
    return bytes(buf[4:]).split(b'\0', 1)[0].decode('ascii')


def _open(info):
    fd = os.open(info['node'], os.O_RDWR | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        s = os.fstat(fd)
        require(stat.S_ISCHR(s.st_mode) and (s.st_ino, s.st_rdev) == (info['inode'], info['device']))
        descriptor = os.pread(fd, 18, 0)
        require(len(descriptor) == 18 and descriptor[:2] == b'\x12\x01'
                and struct.unpack_from('<HH', descriptor, 8) == (0x3537, int(info['pid'], 16)))
        return fd
    except BaseException:
        os.close(fd)
        raise


class Interface:
    def __init__(self, fd, info):
        self.fd, self.info = fd, info
        self.deadline = time.monotonic() + 22

    def guard(self):
        require(time.monotonic() < self.deadline, 'timeout')
        status = _status()
        require(status['daemon'] == self.info['daemon'] and matches_status(self.info, status, claimed=True))
        current = inspect_usb()
        require(current['instance'] == self.info['instance'] and current['owner'] == 'usbfs'
                and _driver(self.fd) == 'usbfs')

    def _transfer(self, endpoint, data, timeout):
        buf = array.array('B', data)
        address, size = buf.buffer_info()
        require(size == 64 and 0 < timeout <= 500)
        header = bytearray(struct.pack('=III4xQ', endpoint, size, timeout, address))
        n = fcntl.ioctl(self.fd, _TRANSFER, header, True)
        require(0 <= n <= size, 'protocol')
        return bytes(buf[:n])

    def write(self, packet):
        self.guard()
        require(len(packet) == 64 and packet[0] == 15 and packet[3] in (1, 2, 5, 0x3c), 'protocol')
        require(len(self._transfer(2, packet, 350)) == 64, 'uncertain')
        return 64

    def read(self, timeout_ms):
        require(time.monotonic() < self.deadline, 'timeout')
        try:
            return self._transfer(0x82, bytes(64), timeout_ms)
        except OSError as exc:
            if exc.errno == errno.ETIMEDOUT:
                return b''
            raise

    def transact(self, request):
        require(os.geteuid() != 0 and os.geteuid() == os.getuid(), 'permission')
        require(candidate() == self.info and _driver(self.fd) == 'xpad', 'owner')
        # Atomically reject any non-xpad owner, including a concurrent claim.
        claimed = False
        try:
            fcntl.ioctl(self.fd, _CLAIM_XPAD, struct.pack('=II256s', 0, 1, b'xpad'))
            claimed = True
            self.guard()
            protocol = Protocol(self)
            try:
                return exchange(protocol, request)
            finally:
                protocol.end()
        finally:
            # Even a failed claim can have detached xpad. Use only the original
            # handle. CONNECT asks for a kernel probe, never kicks a new owner.
            try:
                if claimed:
                    fcntl.ioctl(self.fd, _RELEASE, bytes(4))
                if not _driver(self.fd):
                    fcntl.ioctl(self.fd, _INTERFACE, struct.pack('=IIQ', 0, _CONNECT, 0))
                require(_driver(self.fd) == 'xpad')
                require(inspect_usb()['instance'] == self.info['instance'])
            except (OSError, ValueError, ProfileError):
                raise ProfileError('handoff') from None


def _read(protocol, bank):
    profile = protocol.read(bank, 0, 480)
    dock = protocol.read(32, 0, 511)
    require(len(profile) == 480 and len(dock) == 511, 'protocol')
    g7_fields.decode(profile, dock)
    return profile, dock


def _compare(actual, target, loose):
    for i, block in enumerate(actual):
        require(len(block) == len(target[i]))
        require(all(a == b or (i == 0 and n in loose) for n, (a, b) in enumerate(zip(block, target[i]))),
                'uncertain')


def exchange(protocol, request):
    bank = request['bank']
    require(type(bank) is int and 1 <= bank <= 4, 'invalid')
    protocol.start()
    current = protocol.profile()
    before = _read(protocol, bank)
    require(protocol.profile() == current)
    changes = request.get('changes')
    if changes is not None:
        require(request.get('current') == current and request.get('original') == [x.hex() for x in before])
        plan = g7_fields.plan(bank, *before, changes)
        target = [bytearray(x) for x in before]
        loose = set()
        attempted = False
        try:
            for b, addr, data in plan:
                buf = target[int(b == 32)]
                require(protocol.profile() == current)
                require(protocol.read(b, addr, len(data)) == buf[addr:addr+len(data)])
                attempted = True
                require(protocol.write(b, addr, data) is True, 'uncertain')
                buf[addr:addr+len(data)] = data
                if b != 32 and addr in g7_fields.PADDLES.values() and data == bytes(2):
                    loose.add(addr+1)
                readback = protocol.read(b, addr, len(data))
                require(len(readback) == len(data) and all(a == v or (b != 32 and addr+i in loose)
                        for i, (a, v) in enumerate(zip(readback, data))), 'uncertain')
            after = _read(protocol, bank)
            require(protocol.profile() == current)
            _compare(after, target, loose)
            require(all(g7_fields.decode(*after).get(k) == v for k, v in changes.items()), 'uncertain')
            before = after
        except Exception:
            # Never replay writes after a disconnect, refusal or uncertain state.
            if attempted:
                raise ProfileError('uncertain') from None
            raise
    return dict(bank=bank, current=current, original=[x.hex() for x in before])


def run(request, *, elevated=False):
    """The isolated helper only opens an exact node. All claims and I/O run as the caller."""
    info = candidate()
    require(info['kind'] == 'wired' and info['pid'] in CABLE, 'unsupported')
    require(info['instance'] == request['instance'] and info['daemon'] == request['daemon'])
    if elevated:
        import pwd
        uid = int(os.environ['PKEXEC_UID'])
        require(os.getuid() == os.geteuid() == 0 and uid > 0, 'permission')
        gid = pwd.getpwuid(uid).pw_gid
        require(gid > 0, 'permission')
    else:
        require(os.getuid() == os.geteuid() != 0, 'permission')
    fd = _open(info)
    try:
        if elevated:
            os.setgroups([])
            os.setresgid(gid, gid, gid)
            os.setresuid(uid, uid, uid)
            require(os.getresuid() == (uid, uid, uid) and os.getresgid() == (gid, gid, gid), 'permission')
        return Interface(fd, info).transact(request)
    finally:
        os.close(fd)
