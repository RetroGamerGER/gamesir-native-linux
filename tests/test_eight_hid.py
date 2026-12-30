# SPDX-License-Identifier: GPL-2.0-only
"""Isolated fake sysfs, hidraw fd and monotonic clock. No host USB access."""
from collections import deque
import errno
import os
from pathlib import Path
import stat
import struct
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools/control_center'))
import eight_hid as h
import eight_motion as imu
import desktop_inputs as inputs


# Vendor-defined FF00 page, 63-byte reports (64 including ID).
DESCRIPTOR = bytes.fromhex('06 00 ff 09 01 a1 01 75 08 95 3f '
                           '85 0f 91 02 85 10 81 02 85 12 81 02 c0')

# The 36 profile 1 and lighting fields read from both Phantom Blade Zero
# connections on 2026-12-30. No raw input, serial numbers or host metadata.
PHANTOM_PROFILE = {
    32: '4b', 33: '4b', 46: '02', 48: '00',
    178: '01110000', 183: '00', 347: '01120000', 352: '00',
    516: '00000000', 521: '00', 685: '00000000', 690: '00',
    855: '0032', 857: '03b6', 872: '00' * 10, 887: '0032', 889: '03b6', 904: '00' * 10,
    919: '0032', 921: '03e8', 928: '00' * 12, 955: '0032', 957: '03e8', 964: '00' * 12,
    988: '00', 1015: '00', 1021: '02',
}
PHANTOM_LIGHTS = {
    0: '01', 1: '64', 161: '0a', 162: '01', 163: '64',
    12: '000064', 16: '000064', 20: '000064', 24: '000064',
}


def telemetry():
    data = bytearray(64)
    data[:6] = bytes([18, 128, 128, 128, 128, 8])
    data[36] = 87
    return data


class Codec(unittest.TestCase):
    def test_strict_firmware_scope_shape_and_identity(self):
        response = b'\x10\x0a' + '02420142'.encode('utf-16le') + bytes(46)
        for pid, rev, data in (
                ('0928', '0142', response[:-1]), ('0928', '0142', response + b'\0'),
                ('0928', '0142', response[:-1] + b'\x01'),
                ('0928', '0142', b'\x10\x0c' + response[2:]),
                ('0928', '0142', response[:3] + b'\x01' + response[4:]),
                ('0928', '0142', response[:4] + b'a' + response[5:]),
                ('0928', '0142', response[:8] + b'3' + response[9:]),
                ('0928', '0142', response[:10] + bytes(54)),
                ('0928', '0137', response), ('0928', '0138', response),
                ('0927', '0242', response), ('0927', '0229', response[:10] + bytes(54)),
                ('10b8', '0142', response), ('1035', '0142', response)):
            with self.subTest(pid=pid, rev=rev, data=data), self.assertRaisesRegex(h.EightError, 'protocol'):
                h.decode_firmware(data, pid, rev)

    def test_strict_report_lengths_types_and_directions(self):
        self.assertTrue(h._vendor_descriptor(DESCRIPTOR))
        for bad in (b'', DESCRIPTOR[:-4], DESCRIPTOR + b'\x85',
                    DESCRIPTOR.replace(b'\x00\xff', b'\x01\x00'),
                    DESCRIPTOR.replace(b'\x91', b'\x81'),
                    DESCRIPTOR.replace(b'\x3f', b'\x40'),
                    DESCRIPTOR.replace(b'\x10', b'\x11'),
                    DESCRIPTOR + DESCRIPTOR):
            with self.subTest(bad=bad):
                self.assertFalse(h._vendor_descriptor(bad))

    def test_all_controls(self):
        data = telemetry()
        zero = h.decode(data)
        self.assertEqual((zero['lx'], zero['ly'], zero['buttons'], zero['gyro']), (0., 0., [], []))
        data[1:7] = bytes((0, 0, 255, 255, 0xf1, 0xff))
        data[8:10] = bytes((255, 127))
        data[60], data[63] = 0x3b, 3
        s = h.decode(data)
        self.assertEqual((s['lx'], s['ly'], s['rx'], s['ry']), (-1., 1., 1., -1.))
        self.assertEqual((s['lt'], s['rt']), (1., 127/255))
        self.assertCountEqual(s['buttons'], 'A B X Y LB RB Select Start L3 R3 Home Share L4 R4 M L5 R5 Up Right'.split())
        for bit, label in ((1, 'L5'), (2, 'R5')):
            data = telemetry()
            data[63] = bit
            self.assertEqual(h.decode(data)['buttons'], [label])

    def test_edition_specific_charging_and_bad_percentage(self):
        data = telemetry()
        for b30, b35, expected in ((10, 0, False), (27, 0, True), (26, 1, True), (0, 1, True)):
            data[30], data[35] = b30, b35
            self.assertEqual(h.decode(data)['charging'], expected)
        for value in (0, 100, 101, 255):
            data[36] = value
            self.assertEqual(h.decode(data)['battery'], value if value <= 100 else -1)

    def test_empty_short_other_and_oversized(self):
        for data in (b'', bytes(64), b'\x12' + bytes(63), telemetry()[:-1], telemetry() + b'\x00'):
            with self.assertRaises(h.EightError):
                h.decode(data)


def movement(tick, axes=(16384, -8192, 0, 0, 8192, 0)):
    report = telemetry()
    struct.pack_into('<Hx6h', report, 10, tick & 0xffff, *axes)
    return bytes(report)


class MotionTests(unittest.TestCase):
    def test_signed_little_endian_rates_separate_from_sticks(self):
        data = bytearray(movement(32, (-32768, 0, 32767, 8192, -8192, 4096)))
        data[1:5] = bytes([0, 255, 255, 0])
        tick, gyro, accel = imu.unpack(data)
        self.assertEqual(tick, 32)
        self.assertEqual(gyro, (-2000., 0., 32767 * 2000 / 32768))
        self.assertEqual(accel, (1., -1., .5))
        self.assertIsNone(imu.unpack(telemetry()))
        for i in [0, 12, 25]:
            bad = bytearray(data)
            bad[i] = 123
            self.assertIsNone(imu.unpack(bad))
        for bad in (b'', data[:-1], data + b'0', data[:1] + bytes(4) + data[5:]):
            self.assertIsNone(imu.unpack(bad))

    def test_rollover_preserves_every_sample_and_ignores_duplicates(self):
        stream = imu.Motion()
        for i in range(5):
            stream.push(movement(65000 + 1728 * i), 3.)
        p = stream.take(3.)
        self.assertTrue(p['motionReset'])
        self.assertEqual(p['gyro'], [1000., -500., 0.])
        self.assertEqual(p['accel'], [0., 1., 0.])
        for i, (stamp, rates) in enumerate(p['motion']):
            self.assertAlmostEqual(stamp, 3. - .008 * (4 - i))
            self.assertEqual(rates, (1000., -500., 0.))
        self.assertEqual(len(p['motion']), 5)
        stream.push(movement(65000 + 1728 * 4), 3.01)
        self.assertNotIn('motion', stream.take(3.02))
        self.assertEqual(stream.take(3.21), {})

    def test_gap_and_stalled_queue(self):
        stream = imu.Motion()
        stream.push(movement(2000), 0.)
        stream.take(0.)
        stream.push(movement(2864), .004)
        self.assertFalse(stream.take(.004)['motionReset'])
        stream.push(movement(32000), .006)
        self.assertTrue(stream.take(.006)['motionReset'])
        stream.push(movement(32864), 1.0)
        self.assertTrue(stream.take(1.0)['motionReset'])
        stream.push(telemetry(), 1.001)
        self.assertEqual(stream.take(1.001), {})
        for i in range(1000):
            stream.push(movement(i*864), 2.)
        p = stream.take(2.)
        self.assertLessEqual(len(p['motion']), 51)
        self.assertGreaterEqual(p['motion'][0][0], 1.8)
        self.assertLessEqual(p['motion'][-1][0], 2.)

    def test_local_motion_cannot_announce_linux_or_retain_raw_reports(self):
        stream = imu.Motion()
        stream.push(movement(1000), 2.)
        self.assertNotIn(movement(1000), stream.pending[0])
        sample = stream.take(2.)
        self.assertEqual(sample['gyro'][0], 1000)
        self.assertNotIn('linuxMotion', sample)
        self.assertNotIn('linuxMotionState', sample)
        self.assertFalse(hasattr(imu, 'open_feed'))
        self.assertFalse(hasattr(stream, '_send'))


class Nodes(dict):
    __truediv__ = dict.__getitem__


class Rig(unittest.TestCase):
    """Use only fabricated device nodes, never /sys or /dev."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.usb = self.root / 'usb'
        self.usb.mkdir()
        boot = self.root / 'boot'
        boot.write_text('a-unique-boot-id')
        self.clock = 10.
        self.node = SimpleNamespace(st_mode=stat.S_IFCHR, st_dev=11, st_ino=15, st_rdev=os.makedev(244, 2))
        self.opens, self.closed, self.writes = [], [], []
        self.queue = deque()
        self.access = self.online = self.respond = self.switch = True
        self.bank = 1
        self.version_reply = None
        self.uid = 1000
        self.short_command = None
        self.runtime_pid = None
        self.message = telemetry()
        self.register = {(1, 0x2e): b'\x02'}
        endpoint = SimpleNamespace(lstat=lambda: self.node)
        fake = SimpleNamespace(**vars(os))
        fake.geteuid = lambda: self.uid
        fake.access = lambda node, mode: self.access
        fake.open = self.open_fd
        fake.fstat = lambda fd: self.node
        fake.close = self.closed.append
        fake.read, fake.write = self.read, self.write
        self.stat = SimpleNamespace(ioctl=self.ioctl, flock=lambda fd, flags: None, LOCK_EX=2, LOCK_NB=4)
        replacement = patch.multiple(h, USB=self.usb, BOOT=boot, DEV=Nodes(hidraw2=endpoint),
                                     os=fake, fcntl=self.stat,
                                     select=SimpleNamespace(select=self.wait),
                                     time=SimpleNamespace(monotonic=lambda: self.clock, sleep=self.advance))
        replacement.start()
        self.addCleanup(replacement.stop)

    def advance(self, seconds):
        self.clock += seconds

    def wait(self, read, write, error, timeout):
        if not self.queue:
            self.advance(timeout)
        return ([55] if self.queue else [], [], [])

    def create(self, pid='1035', port='3-2.1', name='Xbox 360 Controller for Windows', desc=DESCRIPTOR,
               layout=False):
        usb = self.usb / port
        usb.mkdir()
        for key, value in (('idVendor', '3537'), ('idProduct', pid), ('busnum', '3'),
                           ('devnum', '21'), ('bConfigurationValue', '1'), ('product', name)):
            (usb / key).write_text(value + '\n')
        interface = usb / (port + ':1.1')
        interface.mkdir()
        (interface / 'driver').symlink_to(self.root / 'usbhid')
        for field, value in [('bInterfaceClass', '03'), ('bInterfaceNumber', '01'), ('bAlternateSetting', ' 0')]:
            (interface / field).write_text(value)
        if layout or pid in ('0927', '0928'):
            (usb / 'authorized').write_text('1')
            xpad = usb / (port + ':1.0')
            xpad.mkdir()
            (xpad / 'driver').symlink_to(self.root / 'xpad')
            for path, number, klass, sub, proto, ep, size in (
                    (xpad, '00', 'ff', '5d', '01', 2, '0020'),
                    (interface, '01', '03', '00', '00', 4, '0040')):
                for field, value in [('authorized', '1'), ('bInterfaceClass', klass), ('bInterfaceNumber', number),
                                     ('bAlternateSetting', ' 0'), ('bInterfaceSubClass', sub),
                                     ('bInterfaceProtocol', proto)]:
                    (path / field).write_text(value)
                for address in (ep, 0x80 + ep):
                    endpoint = path / f'ep_{address:02x}'
                    endpoint.mkdir()
                    (endpoint / 'bEndpointAddress').write_text(f'{address:02x}')
                    (endpoint / 'bmAttributes').write_text('03')
                    (endpoint / 'wMaxPacketSize').write_text(size)
                    (endpoint / 'bInterval').write_text('01')
        hid = interface / ('0003:3537:' + pid.upper() + '.0001')
        raw = hid / 'hidraw' / 'hidraw2'
        raw.mkdir(parents=True)
        (hid / 'report_descriptor').write_bytes(desc)
        (raw / 'dev').write_text('244:2')
        self.runtime_pid = int(pid, 16)
        return usb

    def session(self):
        s = h.Session(h.scan())
        self.addCleanup(s.close)
        return s

    def open_fd(self, node, flags):
        self.assertTrue(flags & os.O_NOFOLLOW)
        self.assertTrue(flags & os.O_NONBLOCK)
        self.opens.append(node)
        if not self.access:
            raise PermissionError
        return 55

    def ioctl(self, fd, code, buffer):
        self.assertEqual((fd, code, len(buffer)), (55, 0x80084803, 8))
        return struct.pack('=IHH', 3, 0x3537, self.runtime_pid)

    def read(self, fd, n):
        self.assertEqual((fd, n), (55, 65))
        if not self.queue:
            raise BlockingIOError
        return bytes(self.queue.popleft())

    def write(self, fd, packet):
        self.assertEqual((fd, len(packet), packet[0]), (55, 64, 15))
        self.writes.append(packet)
        op = packet[1]
        if self.short_command == op:
            return 15
        if self.online and op != 32:
            self.queue.append(self.message)
        if op == 11 and self.respond:
            self.queue.append(bytes((16, 12, self.bank)) + bytes(61))
        if op == 9 and self.version_reply is not None:
            self.queue.append(self.version_reply)
        if op == 7 and self.switch:
            self.bank = packet[2]
        if op in (3, 4):
            key = packet[2], int.from_bytes(packet[3:5], 'big')
            width = packet[5]
            if op == 3:
                self.register[key] = packet[6:6+width]
            elif self.respond:
                part = self.register.get(key, bytes(width))
                self.queue.append((b'\x10\x05' + packet[2:6] + part).ljust(64, b'\0'))
        return 64


class DirectReceiver(Rig):
    """Only verified evdev inputs are eligible, never IF1 or a raw HID node."""

    def setUp(self):
        super().setUp()
        self.device = self.create('10b8', name='GameSir-G7 Pro 8K', layout=True)
        (self.device / 'bcdDevice').write_text('0137')
        (self.device / 'speed').write_text('12')
        interface = self.device / '3-2.1:1.0'
        self.interface = interface
        self.bind('gs8_motion')
        for field in ('bInterfaceClass', 'bInterfaceSubClass', 'bInterfaceProtocol'):
            (interface / field).write_text('03' if field == 'bInterfaceClass' else '00')
        for ep in ('ep_02', 'ep_82'):
            (interface / ep / 'wMaxPacketSize').write_text('0040')
        (interface / 'ep_02/bInterval').write_text('0a')
        (interface / 'motion_state').write_text('live')
        (interface / 'pad_state').write_text('confirmed')
        self.nodes = Nodes()
        self.handles = {}
        self.buttons = {304, 316, 167, 704, 707}
        self.controls = [-32768, -32768, 255, 32767, 32767, 128]
        self.rates = [-2048000, 61500, 2048000]
        self.gyro_resolution = 1000
        for i, name in enumerate(('GameSir G7 Pro 8K', 'GameSir G7 Pro Motion Sensors')):
            d = interface / 'input' / f'input{i}'
            ev = f'event{i}'
            (d / ev).mkdir(parents=True)
            (d / ev / 'dev').write_text(f'13:{64+i}')
            strings = [name, f'usb-0000:03:00.0-2.1/input{i}', 'gsn-3-2.1:1.0-0123456789abcdef']
            for key, value in zip(('name', 'phys', 'uniq'), strings):
                (d / key).write_text(value)
            info = SimpleNamespace(st_mode=stat.S_IFCHR, st_dev=7, st_ino=i, st_rdev=os.makedev(13, 64+i))
            self.nodes[ev] = SimpleNamespace(index=i, strings=strings, lstat=lambda st=info: st)
        os_fake = SimpleNamespace(**vars(os))
        os_fake.open = self.open_event
        os_fake.fstat = lambda fd: self.handles[fd].lstat()
        os_fake.access = lambda node, mode: self.access and mode == os.R_OK
        os_fake.close = self.handles.pop
        os_fake.geteuid = lambda: self.uid
        self.enterContext(patch.multiple(inputs, INPUT=self.nodes, os=os_fake,
                                         fcntl=SimpleNamespace(ioctl=self.ioctl_event)))
        self.info = h.scan()
        self.direct = h.DirectSession(self.info)
        self.addCleanup(self.direct.close)

    def bind(self, name):
        (self.interface / 'driver').unlink()
        (self.interface / 'driver').symlink_to(self.root / name)

    def open_event(self, node, flags):
        self.assertEqual(flags, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW | os.O_CLOEXEC)
        self.handles[20+node.index] = node
        return 20+node.index

    def ioctl_event(self, fd, request, buf):
        node = self.handles[fd]
        if request == 0x80084502:
            return struct.pack('=4H', 3, 0x3537, self.runtime_pid, 0x0137)
        if request in (0x81004506, 0x81004507, 0x81004508):
            return node.strings[(request & 255) - 6].encode().ljust(256, b'\0')
        if request == 0x80604518:
            self.assertFalse(node.index)
            return sum(1 << key for key in self.buttons).to_bytes(96, 'little')
        self.assertEqual(request & ~31, 0x80184540)
        code = request & 31
        if node.index:
            return struct.pack('=6i', self.rates[code-3], -2048000, 2048000, 0, 0, self.gyro_resolution)
        low, high = (0, 255) if code in (2, 5) else (-1, 1) if code >= 16 else (-32768, 32767)
        return struct.pack('=6i', {16: 1, 17: -1}.get(code, 0) if code >= 16 else self.controls[code],
                           low, high, 0, 0, 0)

    def test_driver_only_pad_gyro_and_held_paddles(self):
        self.assertEqual(self.info['kind'], 'direct')
        data = self.direct.sample()
        self.assertTrue(data['connected'] and data['linuxMotion'])
        self.assertEqual(data['battery'], -1)
        self.assertEqual(data['gyro'], [-2048., 61.5, 2048.])
        self.assertEqual(data['motion'][0][1], data['gyro'])
        self.assertEqual([data[k] for k in ('lx','ly','rx','ry','lt','rt')], [-1.,1.,1.,-1.,1.,128/255])
        self.assertCountEqual(data['buttons'], ['A', 'Home', 'Share', 'L4', 'R5', 'Up', 'Right'])
        for bits in range(16):
            self.buttons = {704 + i for i in range(4) if bits & 1 << i}
            self.assertCountEqual(self.direct.sample()['buttons'],
                                  ['Up', 'Right'] + [n for i, n in enumerate(('L4', 'R4', 'L5', 'R5'))
                                                     if bits & 1 << i])
        self.direct.close()
        self.assertFalse(self.handles or self.opens or self.writes)

    def test_direct_is_not_an_hid_or_profile_target(self):
        vendor = self.session()
        self.assertFalse(vendor.sample()['connected'])
        for action in (vendor.profile, lambda: vendor.select(1), lambda: vendor.pulse('left'),
                       lambda: vendor.read(1, 46, 1), lambda: vendor.write(1, 46, b'\x02')):
            with self.assertRaises(h.EightError):
                action()
        self.assertFalse(self.opens or self.writes or self.handles)

    def test_missing_sensor_or_wrong_pair_keeps_only_pad(self):
        self.nodes['event1'].strings[2] = 'foreign'
        data = self.direct.sample()
        self.assertTrue(data['connected'])
        self.assertFalse(data['linuxMotion'])
        self.assertFalse(data['gyro'] or data.get('motion'))
        self.nodes['event1'].strings[2] = self.nodes['event0'].strings[2]
        self.gyro_resolution = 100
        self.assertFalse(self.direct.sample()['gyro'])
        self.gyro_resolution = 1000
        self.assertTrue(self.direct.sample()['gyro'])
        (self.interface/'motion_state').write_text('stopped')
        self.assertFalse(self.direct.sample()['gyro'])

    def test_no_stale_state_after_stream_loss_or_usb_replacement(self):
        self.assertTrue(self.direct.sample()['connected'])
        for field in ('waiting', 'stopped'):
            (self.interface / 'pad_state').write_text(field)
            sample = self.direct.sample()
            self.assertFalse(sample['connected'] or sample['buttons'] or sample['gyro'] or self.handles)
        (self.interface / 'pad_state').write_text('confirmed')
        self.assertTrue(self.direct.sample()['connected'])
        (self.device / 'devnum').write_text('22')
        self.assertEqual(self.direct.sample()['error'], 'changed')
        self.assertFalse(self.handles or self.opens or self.writes)

    def test_no_access_on_wrong_layout_permissions_or_new_owner(self):
        self.uid = 0
        self.assertEqual(self.direct.sample()['error'], 'permission')
        self.uid = 1000
        self.assertTrue(self.direct.sample()['connected'])
        self.access = False
        self.assertEqual(self.direct.sample()['error'], 'permission')
        self.assertFalse(self.handles)
        self.access = True
        self.bind('usbhid')
        self.assertEqual(h.scan()['kind'], 'fallback')
        self.assertNotIn('directCapable', h.scan())  # No matching descriptor pair.
        self.assertNotIn('basicHid', h.scan())
        self.assertFalse(self.direct.sample()['connected'])
        self.bind('gs8_motion')
        for file, value in [('bcdDevice', '1.42'), ('speed', '480'), ('authorized', '0'),
                            ('3-2.1:1.0/ep_02/bInterval', '01'), ('3-2.1:1.1/ep_04/bInterval', '02'),
                            ('3-2.1:1.0/ep_82/wMaxPacketSize', '0020'), ('product', 'Gamepad')]:
            path = self.device / file
            orig = path.read_text()
            path.write_text(value)
            self.assertNotIn('directCapable', h.scan())
            self.assertFalse(self.direct.sample()['connected'])
            path.write_text(orig)
        self.assertFalse(self.handles or self.opens or self.writes)

    def test_direct_pair_uses_actual_revision_and_invalidates_old_session(self):
        self.assertTrue(self.direct.sample()['connected'])
        for revision in ('0142', '019a', '0137'):
            with self.subTest(revision=revision):
                (self.device / 'bcdDevice').write_text(revision)
                self.assertEqual(self.direct.sample()['error'], 'changed')
                self.assertFalse(self.handles)
                info = h.scan()
                self.assertEqual(info['kind'], 'direct')
                self.assertEqual(info['motionRevision'], revision)
                self.assertEqual(info['usbRevision'], revision)
                self.assertNotIn('basicHid', info)
                self.direct = h.DirectSession(info)
                self.addCleanup(self.direct.close)
                self.assertTrue(self.direct.sample()['linuxMotion'])
                self.assertIn('L4', self.direct.sample()['buttons'])
                self.assertFalse(self.opens or self.writes)

    def test_stock_gamepad_with_verified_layout_is_read_only_on_every_revision(self):
        self.bind('usbhid')
        pad = dict(lx=.5, ly=-.2, rx=-.1, ry=.1, lt=.45, rt=.87, buttons=['A', 'Right'])
        with patch.object(inputs, 'basic_hid_layout', return_value=True) as matches, \
                patch.object(inputs, 'BasicHidInputs') as reader:
            reader.return_value.sample.return_value = pad
            for revision in ('0137', '0142', '0143', '0229', '0242', 'abcd'):
                with self.subTest(revision=revision):
                    (self.device / 'bcdDevice').write_text(revision)
                    info = h.scan()
                    self.assertTrue(info['basicHid'])
                    self.assertEqual(info['kind'], 'fallback')
                    self.assertEqual(bool(info.get('directCapable')), revision in ('0137', '0142'))
                    self.assertNotIn('motionRevision', info)
                    session = h.DirectSession(info)
                    data = session.sample()
                    reader.assert_called_with(self.device, info['instance'])
                    self.assertTrue(data['connected'])
                    self.assertFalse(data['linuxMotion'] or data['gyro'] or data.get('motion'))
                    self.assertEqual(data['buttons'], ['A', 'Right'])
                    self.assertEqual(data['lx'], .5)
                    self.bind('gs8_motion')
                    self.assertFalse(session.sample()['connected'])
                    self.assertIsNone(session.inputs)
                    self.bind('usbhid')
                    matches.return_value = False
                    self.assertFalse(session.sample()['connected'])
                    self.assertNotIn('basicHid', h.scan())
                    matches.return_value = True
            self.assertFalse(self.handles or self.opens or self.writes)


class Inventory(Rig):
    def test_profile_pairs(self):
        pairs = (('10c7', '10c8'), ('10c5', '10c6'), ('1032', '1033'), ('10b7', '10b9'),
                 ('1034', '1035'), ('0913', '0914'), ('0927', '0928'))
        self.assertEqual(h.WIRED, {k for k, _ in pairs})
        self.assertEqual(h.RECEIVERS, {k for _, k in pairs})
        self.assertEqual(h.WIRED & h.RECEIVERS, set())
        self.assertEqual(h.PHANTOM, {'0927', '0928'})
        self.assertEqual(h.EXPERIMENTAL_MOTION, (h.WIRED | h.RECEIVERS) - h.PHANTOM)
        self.assertFalse(h.PREVIEW & (h.WIRED | h.RECEIVERS))

    def test_inventory_ignores_standard_models_and_ambiguous_names(self):
        self.assertIsNone(h.scan())
        for number, pid in enumerate('100a 109c 0924 106b 105e 1004 0575 0926'.split(), 1):
            self.create(pid, f'3-{number}', name='GameSir-Cyclone 2' if pid == '0575' else 'GameSir G7 Pro')
        self.assertIsNone(h.scan())
        u = self.create('10cc', '3-11')
        (u / '3-11:1.1' / 'bInterfaceClass').write_text('ff')
        self.assertIsNone(h.scan())
        self.assertFalse(self.opens)

    def test_unverified_never_opens_or_transmits(self):
        for i, pid in enumerate('10c9 10ca 10cb 10cc 10cd 10ce 10fb 10fc 10fd 10fe 10b8 0575'.split(), 1):
            with self.subTest(pid=pid):
                u = self.create(pid, name='Gamepad')
                s = self.session()
                self.assertEqual(s.info['kind'], {'10b8': 'fallback', '0575': 'idle'}.get(pid, 'unverified'))
                self.assertFalse(s.sample()['connected'])
                for method, args in [(s.profile, ()), (s.write, (1, 46, [2])),
                                     (s.select, (1,)), (s.pulse, ('left',)), (s.read, (1, 46, 1))]:
                    with self.assertRaises(h.EightError):
                        method(*args)
                u.rename(self.root / f'gone-{i}')
        self.assertFalse(self.opens or self.writes)

    def test_name_alone_does_not_authorize_an_unknown_pid(self):
        for name in ('GameSir-G7 Pro 8K', 'GameSir Phantom Blade Zero', 'PHANTOM-BLADE 0'):
            device = self.create('ffff', name=name)
            self.assertEqual(h.scan()['kind'], 'unverified')
            self.assertFalse(self.session().sample()['connected'])
            device.rename(self.root / name)
        self.assertFalse(self.opens or self.writes)

    def test_phantom_incomplete_or_wrong_layout_is_diagnostic_only(self):
        for pid in ('0927', '0928'):
            usb = self.create(pid)
            for suffix, value in [('0/bInterfaceNumber', '01'), ('0/bInterfaceClass', '03'),
                                  ('0/bInterfaceSubClass', '47'), ('0/bInterfaceProtocol', 'd0'),
                                  ('0/ep_02/wMaxPacketSize', '0040'), ('0/ep_82/bmAttributes', '02'),
                                  ('1/bInterfaceProtocol', '01'), ('1/bInterfaceClass', 'ff'),
                                  ('1/bAlternateSetting', '1'), ('1/ep_04/bEndpointAddress', '02'),
                                  ('1/ep_84/wMaxPacketSize', '0020')]:
                with self.subTest(pid=pid, field=suffix):
                    field = usb / ('3-2.1:1.' + suffix)
                    original = field.read_text()
                    field.write_text(value)
                    s = self.session()
                    self.assertEqual((s.info['kind'], s.info['instance']), ('unverified', ''))
                    self.assertFalse(s.sample()['connected'])
                    field.write_text(original)
            (usb / '3-2.1:1.2').mkdir()
            self.assertEqual(h.scan()['kind'], 'unverified')
            (usb / '3-2.1:1.2').rmdir()
            (usb / '3-2.1:1.0/driver').unlink()
            self.assertEqual(h.scan()['kind'], 'unverified')
            usb.rename(self.root / pid)
        self.assertFalse(self.opens or self.writes)

    def test_multiple_and_dock(self):
        self.create('0575', '3-1', 'Gamepad')
        self.create('10c7')
        self.assertEqual(h.scan()['kind'], 'wired')
        self.create('1035', '3-3')
        self.assertEqual(h.scan()['kind'], 'multiple')
        self.assertFalse(self.session().sample()['connected'])
        self.assertFalse(self.opens)


class Session(Rig):
    def test_phantom_version_reads_both_sides_including_receiver_first_update(self):
        for pid, digits, controller, receiver in (
                ('0927', '0229', '2.2.9', ''), ('0927', '0242', '2.4.2', ''),
                ('0928', '02290137', '2.2.9', '1.3.7'), ('0928', '02290142', '2.2.9', '1.4.2'),
                ('0928', '02420142', '2.4.2', '1.4.2')):
            with self.subTest(pid=pid, digits=digits):
                source = self.create(pid)
                (source / 'bcdDevice').write_text(digits[-4:])
                self.version_reply = (b'\x10\x0a' + digits.encode('utf-16le')).ljust(64, b'\0')
                self.writes.clear()
                s = self.session()
                expected = dict(controller=controller)
                if receiver:
                    expected['receiver'] = receiver
                self.assertEqual(s.firmware(), expected)
                self.assertEqual(self.writes[-1], b'\x0f\x09' + bytes(62))
                self.assertEqual([x[1] for x in self.writes], [11, 242, 9])
                (source / 'bcdDevice').write_text('9999')
                with self.assertRaisesRegex(h.EightError, 'changed'):
                    s.firmware()
                self.assertEqual(len(self.writes), 3)
                s.close()
                source.rename(self.root / digits)

    def test_optional_firmware_does_not_retry_or_trust_old_queue(self):
        source = self.create('0928')
        (source / 'bcdDevice').write_text('0142')
        self.queue.append(b'\x10\x0a' + '02420142'.encode('utf-16le') + bytes(46))
        s = self.session()
        with self.assertRaisesRegex(h.EightError, 'timeout'):
            s.firmware()
        self.assertEqual([x[1] for x in self.writes], [11, 242, 9])
        self.assertEqual(s.profile(), 1)

    def test_no_version_command_or_shift_on_other_hardware_or_unknown_revision(self):
        for pid, revision in (('0927', '0243'), ('0928', '0138'), ('10b8', '0142'), ('1035', '0142')):
            with self.subTest(pid=pid):
                source = self.create(pid, layout=True)
                (source / 'bcdDevice').write_text(revision)
                s = self.session()
                self.writes.clear()
                with self.assertRaisesRegex(h.EightError, 'unverified'):
                    s.firmware()
                self.assertFalse(self.writes)
                if pid != '10b8':
                    self.bank = 5
                    with self.assertRaisesRegex(h.EightError, 'protocol'):
                        s.profile()
                self.assertFalse(any(x[1] in (3, 7, 9, 32) for x in self.writes))
                s.close()
                source.rename(self.root / pid)

    def test_shift_is_a_read_only_layer_not_selectable_bank_five(self):
        source = self.create('0927')
        (source / 'bcdDevice').write_text('0242')
        self.bank = 5
        s = self.session()
        self.assertEqual(s.profile(), 5)
        for fn, args in ((s.select, (5,)), (s.write, (5, 0x20, b'\x50')),
                         (s.write, (1, 0x20, b'\x50')), (s.read, (5, 0x20, 1))):
            with self.assertRaises(h.EightError):
                fn(*args)
        self.assertTrue(s.sample()['connected'])
        self.assertEqual({x[1] for x in self.writes}, {11, 242})

    def test_phantom_revisions_and_vendor_only_control_without_motion(self):
        for pid, rev, yes in [('0927', '0229', True), ('0928', '0137', True),
                              ('0927', '0242', True), ('0928', '0142', True),
                              ('0928', '0242', False), ('0927', '0142', False),
                              ('0927', '0137', False), ('0928', '0138', False),
                              ('1035', '0137', False)]:  # no IF0 in this fixture
            with self.subTest(pid=pid, rev=rev):
                usb = self.create(pid)
                (usb / 'bcdDevice').write_text(rev)
                self.message = movement(1234)
                session = self.session()
                sample = session.sample()
                self.assertTrue(sample['connected'])
                self.assertEqual(bool(sample['gyro']), yes)
                self.assertEqual(bool(sample.get('motion')), yes)
                self.assertFalse(sample.get('linuxMotion'))
                session.close()
                usb.rename(self.root / (pid + rev))
        self.assertTrue(all(b[1] in (11, 242) for b in self.writes))

    def test_motion_on_all_fourteen_links_requires_matching_driver_and_lifetime(self):
        for pid in sorted(h.WIRED | h.RECEIVERS):
            with self.subTest(pid=pid):
                usb = self.create(pid, layout=True)
                (usb / 'bcdDevice').write_text(min(imu.REVISIONS.get(pid, {'01AF'})))
                self.check_motion_feed(usb)
                self.queue.clear()
                usb.rename(self.root / pid)
        self.assertTrue(all(b[1] in (11, 242) for b in self.writes))

    def check_motion_feed(self, usb):
        owner = usb / '3-2.1:1.0/driver'
        self.message = movement(1000)
        old = self.session()
        self.assertTrue(old.sample()['gyro'])
        owner.unlink()
        owner.symlink_to(self.root/'gs8_motion')
        self.assertEqual(old.sample()['error'], 'changed')
        path = owner.with_name('motion_state')
        path.write_text('live\n')
        sent = list(self.writes)
        fresh = self.session()
        self.assertTrue(fresh.info['autonomous'])
        self.assertEqual(h.motion_state(fresh.info), 'live')
        self.queue.append(movement(1000))
        self.assertTrue(fresh.sample()['linuxMotion'])
        for i, state in enumerate(('waiting', 'stopped', 'live'), 1):
            self.advance(.1)
            path.write_text(state)
            self.queue.append(movement(1000 + 1728 * i))
            sample = fresh.sample()
            self.assertEqual(h.scan(), fresh.info)
            self.assertEqual(h.motion_state(fresh.info), state)
            self.assertEqual(sample['linuxMotionState'], state)
            self.assertEqual(sample['linuxMotion'], state == 'live')
            self.assertTrue(sample['gyro'])
        self.assertEqual(self.writes, sent)
        (usb/'devnum').write_text('22')
        self.assertEqual(h.motion_state(fresh.info), '')
        self.assertEqual(fresh.sample()['error'], 'changed')
        self.assertEqual(self.writes, sent)

    def bind_motion(self, state='live'):
        usb = self.create('0928')
        (usb / 'bcdDevice').write_text('0137')
        owner = usb / '3-2.1:1.0/driver'
        owner.unlink()
        owner.symlink_to(self.root/'gs8_motion')
        path = owner.with_name('motion_state')
        if state is not None:
            path.write_text(state)
        return path

    def test_native_sampling_never_starts_an_extra_heartbeat_or_sends_sensor_data(self):
        path = self.bind_motion()
        info = h.scan()
        self.assertEqual(h.motion_state(info), 'live')
        self.assertFalse(self.writes or self.opens)
        s = self.session()
        for i in range(90):
            self.advance(1 / 30)
            self.queue.append(movement(2000 + i * 1728))
            self.assertTrue(s.sample()['linuxMotion'])
        self.assertFalse(self.writes)
        self.assertEqual(s.profile(), 1)
        self.assertEqual(s.read(1, 46, 1), b'\x02')
        self.assertTrue(s.write(1, 46, b'\x05'))
        self.assertTrue(s.pulse('left'))
        self.assertEqual([x[1] for x in self.writes], [11, 4, 11, 3, 32, 32])
        s.close()
        self.assertEqual(h.motion_state(info), 'live')
        self.assertEqual(path.read_text(), 'live')
        self.assertEqual(len(self.opens), 1)
        self.assertEqual(self.closed, [55])

    def test_motion_status_rejects_malformed_unverified_and_missing_state(self):
        path = self.bind_motion()
        s = self.session()
        for bad in ('Live', '1', 'true', 'live now', 'live\nstopped', 'x'*257):
            path.write_text(bad)
            self.assertEqual(h.motion_state(s.info), '')
            self.queue.append(movement(1000))
            sample = s.sample()
            self.assertFalse(sample['linuxMotion'])
            self.assertTrue(sample['gyro'])
        path.unlink()
        self.assertEqual(s.sample()['error'], 'changed')
        self.assertEqual(h.motion_state(s.info), '')
        path.symlink_to(self.root/'boot')
        self.assertEqual(h.motion_state(s.info), '')
        self.assertFalse(self.writes)

    def test_motion_status_rejects_wrong_descriptor_and_stale_device(self):
        path = self.bind_motion()
        info = h.scan()
        self.assertEqual(h.motion_state(info), 'live')
        desc, = self.usb.glob('*/*:1.1/*/report_descriptor')
        desc.write_bytes(DESCRIPTOR[:-4])
        self.assertEqual(h.motion_state(info), '')
        desc.write_bytes(DESCRIPTOR)
        old = h._state
        def replace_device(usb):
            state = old(usb)
            (usb/'devnum').write_text('22')
            return state
        with patch.object(h, '_state', side_effect=replace_device):
            self.assertEqual(h.motion_state(info), '')
        self.assertEqual(h.motion_state(h.scan()), 'live')
        self.assertFalse(self.writes or self.opens)

    def test_legacy_module_can_still_configure_but_never_claim_linux_motion(self):
        path = self.bind_motion(None)
        s = self.session()
        self.message = movement(1000)
        self.assertFalse(s.info['autonomous'])
        self.assertEqual(h.motion_state(s.info), '')
        self.assertFalse(s.sample()['linuxMotion'])
        self.assertEqual([x[1] for x in self.writes], [11, 242])
        self.assertTrue(s.profile())
        path.write_text('live')
        self.assertEqual(s.sample()['error'], 'changed')

    def test_experimental_revision_and_layout_guards_preserve_vendor_hid(self):
        usb = self.create('1035', layout=True)
        (usb / 'bcdDevice').write_text('0123')
        self.message = movement(1000)
        for field, value in (
                ('bcdDevice', ''), ('bcdDevice', 'ab1'), ('bcdDevice', '11r3'),
                ('bcdDevice', '00100'), ('authorized', '0'),
                ('3-2.1:1.0/authorized', '0'), ('3-2.1:1.1/authorized', '0'),
                ('3-2.1:1.0/bInterfaceProtocol', '02'), ('3-2.1:1.1/bInterfaceSubClass', '01'),
                ('3-2.1:1.0/ep_02/bInterval', '0'), ('3-2.1:1.0/ep_82/wMaxPacketSize', '0040'),
                ('3-2.1:1.1/ep_04/bmAttributes', '02'), ('3-2.1:1.1/ep_84/bInterval', ''),
                ('3-2.1:1.1/ep_84/bEndpointAddress', '85')):
            with self.subTest(field=field, value=value):
                saved = (usb / field).read_text()
                (usb / field).write_text(value)
                session = self.session()
                sample = session.sample()
                self.assertTrue(sample['connected'])
                self.assertFalse(sample.get('gyro') or sample.get('motion') or sample.get('linuxMotion'))
                self.assertEqual(session.profile(), 1)
                session.close()
                (usb / field).write_text(saved)
        for rev in ('0000', 'ffff'):
            (usb / 'bcdDevice').write_text(rev)
            session = self.session()
            self.assertTrue(session.sample()['gyro'])
            (usb / 'bcdDevice').write_text('1234')
            self.assertEqual(session.sample()['error'], 'changed')

    def test_matching_motion_layout_cannot_authorize_another_pid(self):
        for pid in ('10b8', '10c9', 'f00d'):
            with self.subTest(pid=pid):
                usb = self.create(pid, layout=True, name='GameSir G7 Pro 8K')
                (usb / 'bcdDevice').write_text('0137')
                self.assertNotIn('motionRevision', h.scan())
                self.assertFalse(self.session().sample()['connected'])
                usb.rename(self.root / pid)
        self.assertFalse(self.opens or self.writes)

    def test_all_fourteen_active_identities_and_zero_accidental_changes(self):
        for pid in sorted(h.WIRED | h.RECEIVERS):
            with self.subTest(pid=pid):
                source = self.create(pid)
                s = self.session()
                self.assertEqual(s.info['kind'], 'wired' if pid in h.WIRED else 'receiver')
                self.assertTrue(s.sample()['connected'])
                self.assertEqual(s.profile(), 1)
                s.close()
                source.rename(self.root / pid)
        self.assertEqual({x[1] for x in self.writes}, {242, 11})

    def test_phantom_connections_replay_measured_fields_and_simulate_edits(self):
        import eight_settings
        for pid, kind, battery in (('0927', 'wired', 100), ('0928', 'receiver', 91)):
            with self.subTest(pid=pid):
                source = self.create(pid)
                self.register = {(bank, addr): bytes.fromhex(value)
                                 for bank, items in ((1, PHANTOM_PROFILE), (32, PHANTOM_LIGHTS))
                                 for addr, value in items.items()}
                self.writes.clear()
                s = self.session()
                self.assertEqual((s.info['name'], s.info['kind']), ('Phantom Blade Zero', kind))
                self.message[36] = battery
                self.message[30] = 16 if pid == '0927' else 0
                snapshot = eight_settings.load(s)
                self.assertEqual(snapshot.raw, self.register)
                self.assertEqual(len(snapshot.raw), 36)
                self.assertEqual((snapshot['profile'], snapshot['bits'], snapshot['rate']), (1, 12, 1000))
                self.assertEqual((snapshot['vib_left'], snapshot['vib_right']), (75, 75))
                self.assertEqual((snapshot['left_min'], snapshot['lt_max'], snapshot['gyro']), (5, 95, 0))
                sample = s.sample()
                self.assertEqual((sample['battery'], sample['charging']), (battery, pid == '0927'))
                self.assertEqual(self.writes[0], b'\x0f\x0b' + bytes(62))
                self.assertEqual({x[1] for x in self.writes}, {242, 11, 4})
                # Only reads above were captured on hardware. Everything below
                # changes the simulated register image / fake USB session only.
                for level in (74, 75):
                    self.assertEqual(eight_settings.apply(s, s.info, snapshot, {'vib_left': level},
                                                         self.root / 'backups'), 'saved')
                    snapshot = eight_settings.load(s)
                    self.assertEqual(snapshot['vib_left'], level)
                self.assertTrue(s.select(4))
                self.assertTrue(s.select(1))
                for side, levels in (('left', (102, 0)), ('right', (0, 102))):
                    self.assertTrue(s.pulse(side))
                    self.assertEqual(self.writes[-2][:6], bytes((15, 32, 102, 85, *levels)))
                    self.assertEqual(self.writes[-1], bytes((15, 32, 102, 85)) + bytes(60))
                    self.advance(.1)
                self.assertEqual(eight_settings.apply(s, s.info, snapshot, {'rate': 8000},
                                                     self.root / 'backups'), 'reconnect')
                self.assertEqual(self.writes[-1][:7], bytes((15, 3, 1, 0, 46, 1, 5)))
                (source / 'devnum').write_text('23')
                with self.assertRaisesRegex(h.EightError, 'changed'):
                    s.pulse('left')
                s.close()
                self.queue.clear()
                fresh = self.session()
                self.assertEqual(eight_settings.load(fresh)['rate'], 8000)
                fresh.close()
                source.rename(self.root / pid)

    def test_phantom_profile_read_starts_stream_but_cannot_replace_live_check(self):
        self.create('0928')
        s = self.session()
        self.online = False
        self.assertEqual(s.sample()['error'], 'offline')
        self.assertEqual([x[1] for x in self.writes], [11, 242])
        self.assertFalse(any(x[1] in (3, 7, 32) for x in self.writes))

    def test_phantom_descriptor_and_layout_checked_before_mutation(self):
        source = self.create('0927', desc=DESCRIPTOR[:-4])
        s = self.session()
        self.assertEqual(s.sample()['error'], 'unverified')
        self.assertFalse(self.writes or self.opens)
        (source / '3-2.1:1.1/0003:3537:0927.0001/report_descriptor').write_bytes(DESCRIPTOR)
        self.assertTrue(s.sample()['connected'])
        (source / '3-2.1:1.0/ep_82/bmAttributes').write_text('02')
        for method, args in ((s.pulse, ('left',)), (s.write, (1, 46, [2])), (s.select, (2,))):
            with self.assertRaisesRegex(h.EightError, 'changed'):
                method(*args)
        self.assertFalse(any(x[1] in (3, 7, 32) for x in self.writes))

    def test_8000_reports_per_second_over_a_bounded_hidraw_queue(self):
        # 8,000 reports arrive every second. As in Linux hidraw, discard
        # overflow. The displayed value should come from the newest retained
        # packet, never the first frame left over from a previous cycle.
        self.create()
        s = self.session()
        self.assertTrue(s.sample()['connected'])
        self.online = False  # stream model below supplies all the reports
        generated = 0
        for tick in range(1, 91):
            self.advance(1/30)
            deadline = 8000 * tick // 30
            while generated < deadline:
                if len(self.queue) < 63:
                    frame = telemetry()
                    frame[36] = generated % 101
                    self.queue.append(frame)
                generated += 1
            last_charge = self.queue[-1][36]
            self.assertEqual(s.sample()['battery'], last_charge)
            self.assertFalse(self.queue)
        self.assertEqual(generated, 24000)
        self.assertTrue(all(packet[1] == 242 for packet in self.writes))
        self.assertLessEqual(len(self.writes), 7)

    def test_full_settings_load_and_rate_reconnect(self):
        import eight_settings
        d = self.create()
        s = self.session()
        for a in (0x357, 0x377, 0x397, 0x3bb):
            self.register[1, a] = bytes.fromhex('0037')
            self.register[1, a+2] = bytes.fromhex('03e8')
        initial = eight_settings.load(s)
        self.assertLess(self.clock, 11.2)
        self.assertEqual(initial['rate'], 1000)
        self.assertEqual(eight_settings.apply(s, s.info, initial, {'rate': 8000},
                                             self.root / 'backups'), 'reconnect')
        self.assertEqual(self.writes[-1][:7], bytes((15, 3, 1, 0, 46, 1, 5)))
        (d / 'devnum').write_text('33')
        with self.assertRaisesRegex(h.EightError, 'changed'):
            s.read(1, 46, 1)
        s.close()
        self.queue.clear()
        reopened = self.session()
        self.assertNotEqual(s.info['instance'], reopened.info['instance'])
        self.assertEqual(eight_settings.load(reopened)['rate'], 8000)
        self.assertEqual([x[1] for x in self.writes].count(3), 1)

    def test_second_receiver_blocks_changes_during_active_session(self):
        self.create()
        s = self.session()
        self.assertTrue(s.sample()['connected'])
        self.create('10c6', '3-3')
        for method, args in ((s.pulse, ('left',)), (s.write, (1, 46, [2])), (s.select, (2,))):
            with self.assertRaisesRegex(h.EightError, 'changed'):
                method(*args)
        self.assertFalse(any(packet[1] in (3, 7, 32) for packet in self.writes))

    def test_wrong_interface_untrusted_descriptor_and_unexpected_fd(self):
        usb = self.create(desc=DESCRIPTOR.replace(b'\x0f', b'\x0e'))
        s = self.session()
        self.assertEqual(s.sample()['error'], 'unverified')
        interface = usb / '3-2.1:1.1'
        (interface / '0003:3537:1035.0001/report_descriptor').write_bytes(DESCRIPTOR)
        (interface / 'bInterfaceClass').write_text('ff')
        self.assertEqual(s.sample()['error'], 'protocol')
        self.assertFalse(self.opens)
        (interface / 'bInterfaceClass').write_text('03')
        self.runtime_pid = 0x109c
        self.assertEqual(s.sample()['error'], 'protocol')
        self.assertFalse(self.writes)
        self.assertEqual(self.closed, [55])

    def test_permissions_conflicts_and_recovery(self):
        self.create()
        s = self.session()
        self.uid = 0
        self.assertEqual(s.sample()['error'], 'permission')
        self.uid, self.access = 1000, False
        self.assertEqual(s.sample()['error'], 'permission')
        self.access = True
        with patch.object(self.stat, 'flock', side_effect=BlockingIOError(errno.EAGAIN, 'locked')):
            self.assertEqual(s.sample()['error'], 'busy')
        self.assertFalse(self.writes)
        self.assertTrue(s.sample()['connected'])
        self.access = False
        self.assertEqual(s.sample()['error'], 'permission')
        self.assertEqual(len(self.writes), 1)

    def test_reenumeration_does_not_follow_reused_pid_and_path(self):
        u = self.create()
        s = self.session()
        self.assertTrue(s.sample()['connected'])
        (u / 'devnum').write_text('22')
        self.assertEqual(s.sample()['error'], 'changed')
        with self.assertRaisesRegex(h.EightError, 'changed'):
            s.select(2)
        self.assertNotEqual(h.scan()['instance'], s.info['instance'])
        self.assertEqual(len(self.writes), 1)
        self.assertEqual(self.closed, [55])

    def test_latest_report_wins_and_heartbeat_is_not_per_frame(self):
        self.create()
        s = self.session()
        for n in range(60):
            self.advance(1/30)
            for x in range(63):
                data = telemetry()
                data[1] = x + n
                self.queue.append(data)
            self.message = data
            self.assertEqual(s.sample()['lx'], (62 + n - 128)/128)
        self.assertEqual(self.writes, [b'\x0f\xf2' + bytes(62)]*4)
        self.online = False
        self.advance(.35)
        self.queue.append(telemetry())
        self.assertEqual(s.sample()['error'], 'offline')
        self.queue.append(telemetry())
        self.assertTrue(s.sample()['connected'])
        self.queue.append(b'\x12' + bytes(63))
        self.assertEqual(s.sample()['error'], 'offline')
        self.queue.append(b'\x12')
        self.assertEqual(s.sample()['error'], 'protocol')

    def test_configuration_round_trip_and_select_guard(self):
        self.create()
        s = self.session()
        self.assertEqual(s.profile(), 1)
        self.assertEqual(s.read(1, 46, 1), b'\x02')
        self.assertTrue(s.write(1, 46, b'\x05'))
        self.assertIn(b'\x0f\x03\x01\x00\x2e\x01\x05' + bytes(57), self.writes)
        self.assertEqual(s.read(1, 46, 1), b'\x05')
        self.assertTrue(s.select(4))
        self.assertEqual(s.profile(), 4)
        self.switch = False
        with self.assertRaisesRegex(h.EightError, 'changed'):
            s.select(1)
        with self.assertRaisesRegex(h.EightError, 'changed'):
            s.write(1, 46, [2])

    def test_refuse_arbitrary_registers_and_profile_numbers(self):
        self.create()
        s = self.session()
        for args in ((1, 47, [2]), (1, 46, [2, 0]), (0, 46, [2]), (1, 46, []),
                     (1, 46, [True]), (1, 46, ['unknown']), (1, 65535, [2, 3])):
            with self.assertRaises(h.EightError):
                s.write(*args)
        for n in (False, 0, 5, 255):
            with self.assertRaises(h.EightError):
                s.select(n)
        with self.assertRaises(h.EightError):
            s.read(32, 0, 57)
        with self.assertRaises(h.EightError):
            s.pulse('lt')
        self.assertFalse(self.opens or self.writes)

    def test_discard_stale_and_mismatched_register_replies(self):
        self.create()
        s = self.session()
        self.respond = False
        self.queue.append(b'\x10\x05\x01\x00\x2e\x01\x05' + bytes(57))
        def unrelated(read, write, error, timeout):
            self.advance(.05)
            self.queue.append(b'\x10\x05\x02\x00\x2e\x01\x05' + bytes(57))
            return [55], [], []
        with patch.object(h.select, 'select', side_effect=unrelated):
            with self.assertRaisesRegex(h.EightError, 'timeout'):
                s.read(1, 46, 1)
        self.assertEqual([x[1] for x in self.writes].count(4), 2)
        self.assertLess(self.clock, 11)

    def test_pulse_is_limited_and_stops_even_on_short_write(self):
        self.create()
        s = self.session()
        self.assertTrue(s.pulse('right'))
        self.assertEqual(self.writes[-2][:6], bytes((15, 32, 102, 85, 0, 102)))
        self.assertEqual(self.writes[-1], bytes((15, 32, 102, 85)) + bytes(60))
        self.assertLess(self.clock, 10.5)
        self.advance(.1)
        self.short_command = 32
        with self.assertRaisesRegex(h.EightError, 'protocol'):
            s.pulse('left')
        self.assertEqual(self.writes[-2][:6], bytes((15, 32, 102, 85, 102, 0)))
        self.assertEqual(self.writes[-1], bytes((15, 32, 102, 85)) + bytes(60))

    def test_pulse_resumes_only_with_fresh_report(self):
        self.create()
        s = self.session()
        self.assertTrue(s.pulse('left'))
        self.queue.append(telemetry())
        def fresh(read, write, error, timeout):
            self.advance(.004)
            after = telemetry()
            after[36] = 64
            self.queue.append(after)
            return read, [], []
        with patch.object(h.select, 'select', side_effect=fresh):
            self.assertEqual(s.sample()['battery'], 64)
        self.assertLess(self.clock, 10.5)


if __name__ == '__main__':
    unittest.main()
