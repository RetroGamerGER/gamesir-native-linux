# SPDX-License-Identifier: GPL-2.0-only
"""Serial vendor protocol for the original G7 Pro, never for 8K or 100a.

Based on broroeror/deadband v0.9.1, reader.py, vendors/gamesir/control.py
and models/g7pro/protocol.py (MIT, copyright (c) 2026 broroeror, see
Deadband-MIT.txt). The caller owns a single verified USB lifetime, the edit
snapshot, readback and recovery. No opening, detaching or rebinding here.
"""
import time


class ProfileError(Exception):
    """Stable public code. Do not expose paths, transfer payloads or exceptions."""


# Number of neighbouring bytes consumed by each deadzone setting. These
# MUST come from a fresh read of this bank, not a prior profile or capture.
_SUFFIX = {}
for _base, _sizes in ((0x13f, (13, 12, 12, 11)), (0x15f, (13, 12, 12, 11)),
                      (0x0cf, (19, 20, 20, 19)), (0x0eb, (19, 20, 20, 19))):
    _SUFFIX.update({_base + i: n for i, n in enumerate(_sizes)})


def _check_range(bank, address, length):
    if (not all(type(n) is int for n in (bank, address, length))
            or bank not in (1, 2, 3, 4, 0x20) or address < 0 or length <= 0
            or address + length > (511 if bank == 0x20 else 480)):
        raise ProfileError('unsupported')


def _where(bank, address, length):
    return bytes((bank, address >> 8, address & 255, length))


def firmware_versions(data):
    """GIP 0a response body, or its bounded 16-byte ioctl representation."""
    if type(data) is not bytes or len(data) not in (16, 59) or any(data[16:]):
        return None
    result = {}
    for offset, key in ((0, 'controller'), (8, 'receiver')):
        raw = data[offset:offset+8]
        if offset and not any(raw):
            break
        digits = raw[::2]
        if any(raw[1::2]) or not digits.isdigit() or digits == b'0000':
            return None
        version = digits.decode('ascii')
        result[key] = f'{int(version[:2])}.{version[2]}.{version[3]}'
    return result


def allowed_payload(bank, address, data):
    """Additional wire constraints shared by both profile adapters."""
    import g7_fields
    if not g7_fields.writable(bank, address, len(data)):
        return False
    if bank != 32:
        if len(data) == 10:
            return g7_fields.allowed_curve(address, data)
        if address == 0x2b:
            return data in (b'\0\0', b'\x01\x01')
        if address == 0x88:
            return data in (b'\0\0', b'\x01\x09')
        if address in (0x24, 0x25):
            return data[0] <= 2
        if address in (0x2d, 0x13d, 0x15d, 0x1b3, 0x1b4, 0x1d4):
            return data[0] <= 1
    return True


class Protocol:
    """One worker per handle. Only reads may retry. Never switch profiles."""

    def __init__(self, io, *, clock=time.monotonic, sleep=time.sleep):
        self.io, self.clock, self.sleep = io, clock, sleep
        self._active = self._closed = False
        self._seq = 0
        self._sent = self._beat = self._live = None

    def _fail(self, reason):
        self._closed = True
        raise ProfileError(reason)

    def _receive(self, timeout):
        try:
            frame = self.io.read(max(1, int(timeout * 1000)))
        except ProfileError:
            self._closed = True
            raise
        except OSError:
            self._fail('changed')
        if not isinstance(frame, (bytes, bytearray)) or len(frame) > 64:
            self._fail('protocol')
        if not frame:
            return b''
        if frame[0] != 0x10:
            # Standard GIP and Xbox input alone never prove a live vendor channel.
            return None
        if len(frame) != 64 or frame[1] or frame[3] != 0x3c:
            self._fail('protocol')
        if frame[4] == 0xe0:
            if any(frame[5:]):
                self._live = self.clock()
            return None
        if frame[4] == 0x06 and frame[5]:
            # Some firmware rejects *all* requests after a refused setting.
            # Do not keep resending, or try to repair via a different session.
            self._fail('uncertain')
        return bytes(frame[4:])

    def _pump(self, duration, match=None):
        """Service spontaneous input while pacing commands. One read in flight."""
        deadline = self.clock() + duration
        # Also bound work if an endpoint returns junk continuously.
        for _ in range(4096):
            remaining = deadline - self.clock()
            if remaining <= 0:
                return None
            packet = self._receive(remaining)
            if packet == b'':
                # A millisecond timeout may round down.
                wait = deadline - self.clock()
                if wait > 0:
                    self.sleep(wait)
                return None
            if packet and match and packet.startswith(match):
                return packet[len(match):]
        self._fail('protocol')

    def _send(self, command, payload, gap=.030):
        if self._closed:
            raise ProfileError('changed')
        if self._sent is not None:
            # Old replies observed during the gap are not answers to this request.
            self._pump(max(.002, self._sent + gap - self.clock()))
        # A stale pad may leave a perfectly responsive *receiver*. Do not
        # submit a setting after even one missed heartbeat interval of input.
        if self._active and self.clock() - self._live >= (.45 if command == 0x3c else 2.):
            self._fail('offline')
        self._seq = self._seq % 255 + 1
        packet = bytes((0x0f, 0, self._seq, command)) + payload
        if len(packet) > 64:
            self._fail('protocol')
        try:
            # The captured firmware query is exactly five bytes on IF0.
            if packet[3:] != b'\x01\x09':
                packet = packet.ljust(64, b'\0')
            sent = self.io.write(packet)
        except ProfileError:
            self._closed = True
            raise
        except OSError:
            self._fail('changed')
        if sent is not None and sent is not True and sent != len(packet):
            self._fail('protocol')
        self._sent = self.clock()

    def _heartbeat(self, gap=.030):
        self._send(0x02, b'\xf2\x00', gap)
        self._beat = self._sent

    def start(self):
        if self._active or self._closed:
            raise ProfileError('changed')
        for _ in range(3):
            self._heartbeat(.050)
        self._pump(.050)
        # A receiver may be present while its controller is off. Accept only
        # fresh 0x10/3c/e0 telemetry, never an acknowledgement or Xbox input.
        for _ in range(16):
            if self._live is not None:
                break
            if self.clock() - self._beat >= .45:
                self._heartbeat()
            self._pump(.120)
        if self._live is None:
            self._fail('offline')
        self._active = True
        return True

    def _check(self):
        if not self._active or self._closed:
            raise ProfileError('changed')
        if self.clock() - self._live >= 2.:
            self._fail('offline')

    def keepalive(self):
        self._check()
        if self.clock() - self._beat >= .45:
            self._heartbeat()
            self._pump(.030)
        return True

    def _query(self, cmd, payload, expected):
        for _ in range(2):
            self.keepalive()
            self._send(cmd, payload)
            reply = self._pump(.25, expected)
            if reply is not None:
                return reply
        self._fail('timeout')

    def profile(self):
        current = self._query(0x01, b'\x0b', b'\x0c')[0]
        if current == 5:
            self._fail('shift')
        if current not in (1, 2, 3, 4):
            self._fail('protocol')
        return current

    def firmware(self):
        # Optional last query after a successful read. Never retry or send
        # anything else on this handle if a receiver does not answer.
        self.keepalive()
        self._send(0x01, b'\x09')
        return firmware_versions(self._pump(.25, b'\x0a'))

    def select(self, bank):
        # The physical button chooses the active profile. An editor instead
        # issues addressed operations to a specific stored bank (1..4).
        raise ProfileError('unsupported')

    def read(self, bank, address, length):
        _check_range(bank, address, length)
        result = bytearray()
        while len(result) < length:
            n = min(55, length - len(result))
            where = _where(bank, address + len(result), n)
            payload = self._query(0x05, b'\x04' + where, b'\x05' + where)
            result.extend(payload[:n])
        return bytes(result)

    def write(self, bank, address, data):
        """Successful submission is not proof of persistence. Read back in exchange()."""
        import g7_fields
        if not isinstance(data, (bytes, bytearray)):
            raise ProfileError('unsupported')
        data = bytes(data)
        _check_range(bank, address, len(data))
        if not allowed_payload(bank, address, data):
            raise ProfileError('unsupported')
        if bank != 0x20:
            if address in g7_fields.PADDLES.values() and not data[0]:
                # Allocate two bytes, but disable the mapping with a single
                # zero. Its old target code may be stale in a recovery record.
                data = bytes(2)
        self._check()
        self._heartbeat()
        if bank != 0x20 and address in _SUFFIX:
            data += self.read(bank, address + 1, _SUFFIX[address])
        # Each continuation needs its own heartbeat. In particular the RT
        # preset at 00f8 cannot be sent as one ten-byte, page-crossing write.
        try:
            while data:
                n = min(len(data), 55, 256 - (address & 255))
                self._send(0x3c, b'\x03' + _where(bank, address, n) + data[:n])
                address += n
                data = data[n:]
                self._heartbeat()
            self._pump(.030)
        except ProfileError:
            # Once submission was possible, never replay a write automatically.
            self._fail('uncertain')
        return True

    def end(self):
        self._closed = True
        return True


def require(ok, code='changed'):
    if not ok:
        raise ProfileError(code)


def _read(protocol, bank):
    import g7_fields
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
    """Same read, edit plan and readback for the driver adapter and the cable."""
    import g7_fields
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
    result = dict(bank=bank, current=current, original=[x.hex() for x in before])
    if changes is None and request.get('firmware') is True:
        versions = protocol.firmware()
        if versions:
            result['firmware'] = versions
    return result
