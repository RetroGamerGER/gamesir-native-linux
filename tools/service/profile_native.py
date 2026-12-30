# SPDX-License-Identifier: GPL-2.0-only
"""Pinned profile operations on one already managed controller.

No USB access, mode switch, session start or heartbeat in this adapter.
The kernel owns the uninterrupted game stream. Only the manager can choose a
device and supply its bootstrap tokens. The wire encodings are those of
g7_protocol.py (Deadband v0.9.1, MIT, copyright (c) 2026 broroeror).
"""
import errno
import fcntl
import os
import stat
import struct
import time

from g7_protocol import (ProfileError, _check_range, _SUFFIX, allowed_payload,
                         exchange, firmware_versions, require)

PIDS = frozenset(('109c', '106b', '105e', '10bb', '10a8', '1004'))
PACKET = struct.Struct('=IIQQQIIII56s')
IOCTL = (3 << 30) | (PACKET.size << 16) | (ord('G') << 8) | 0x7d
EPOCH, CURRENT, READ, WRITE, FIRMWARE = range(5)
MAX_SECONDS = 20


class NativeProfile:
    def __init__(self, fd, tokens, guard, ioctl=fcntl.ioctl):
        self.fd, self.tokens, self.guard, self.ioctl = fd, tokens, guard, ioctl
        self.epoch = 0
        self.attempted = False

    def _command(self, op, bank=0, address=0, length=0, data=b''):
        self.guard(op == WRITE)
        packet = bytearray(PACKET.pack(1, op, *self.tokens, self.epoch,
                                       bank, address, length, 0, data))
        if op == WRITE:
            self.attempted = True
        try:
            self.ioctl(self.fd, IOCTL, packet, True)
        except OSError as exc:
            # Querying versions is the last operation of a read-only FD.
            # Older modules reject this extra operation before any USB I/O.
            if op == FIRMWARE and exc.errno in (errno.EINVAL, errno.ENOTTY, errno.EOPNOTSUPP,
                                                errno.ETIMEDOUT, errno.EPROTO):
                return None
            code = {errno.ENOTTY: 'unsupported', errno.EOPNOTSUPP: 'unsupported',
                    errno.ETIMEDOUT: 'timeout', errno.EBUSY: 'busy',
                    errno.EPROTO: 'protocol', errno.EAGAIN: 'offline',
                    errno.ENODATA: 'offline'}.get(exc.errno, 'changed')
            raise ProfileError(code) from None
        abi, command, port, instance, epoch, b, offset, n, reserved, value = PACKET.unpack(packet)
        require((abi, command, port, instance, b, offset, n, reserved) ==
                (1, op, *self.tokens, bank, address, length, 0), 'protocol')
        require(epoch and (epoch == self.epoch if op != EPOCH else not self.epoch))
        self.epoch = epoch
        self.guard(False)
        return value[:length]

    def start(self):
        if not self.epoch:
            self._command(EPOCH)

    def profile(self):
        bank = self._command(CURRENT, length=1)[0]
        require(bank != 5, 'shift')
        require(1 <= bank <= 4, 'protocol')
        return bank

    def firmware(self):
        return firmware_versions(self._command(FIRMWARE, length=16))

    def read(self, bank, address, length):
        _check_range(bank, address, length)
        return b''.join(self._command(READ, bank, address + i, min(55, length - i))
                        for i in range(0, length, 55))

    def write(self, bank, address, data):
        # exchange() computes the plan from a fresh device snapshot. Only
        # logical field writes arrive here. The kernel checks the final wire
        # records again, including neighbouring bytes and page continuations.
        require(type(data) is bytes and allowed_payload(bank, address, data), 'invalid')
        _check_range(bank, address, len(data))
        if bank != 32:
            if address in _SUFFIX:
                data += self.read(bank, address + 1, _SUFFIX[address])
        while data:
            n = min(len(data), 256 - (address & 255), 55)
            self._command(WRITE, bank, address, n, data[:n])
            address += n
            data = data[n:]
        return True


def transfer(host, device, tokens, request, cancelled, expected_epoch=None):
    """Run on a worker; no manager state changes or automatic retries."""
    deadline = time.monotonic() + MAX_SECONDS

    def stopped():
        return cancelled() or time.monotonic() >= deadline

    def guard(writing):
        require(not stopped())
        if writing:
            host.profile_guard(device, stopped)
            require(not stopped())

    guard(True)
    require(device.pid in PIDS and device.driver == 'gs_native' and len(tokens) == 2
            and all(type(t) is int and 0 < t < 2**64 for t in tokens))
    # Refuse a mixed installation before opening a legacy control FD.
    path = host.sysfs / 'module/gs_native/parameters/profile_abi'
    require(path.is_file() and path.read_text().strip() == '1', 'unsupported')
    fd = os.open(device.node, os.O_RDWR | os.O_CLOEXEC | os.O_NOFOLLOW)
    backend = NativeProfile(fd, tokens, guard)
    try:
        try:
            require(stat.S_ISCHR(os.fstat(fd).st_mode))
            guard(True)
            backend.start()
            if 'changes' in request:
                require(expected_epoch == backend.epoch)
            active = None
            if request['bank'] == 0:
                require('changes' not in request, 'invalid')
                active = backend.profile()
                request = dict(request, bank=active)
            result = exchange(backend, request)
            require(active is None or result['current'] == active)
            guard(True)
        finally:
            os.close(fd)
    except Exception:
        if backend.attempted:
            raise ProfileError('uncertain') from None
        raise
    return result, backend.epoch
