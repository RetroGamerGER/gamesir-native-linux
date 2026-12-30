#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Artificial USB metadata and an in-memory evdev adapter. No real device I/O."""
import hashlib
import json
import os
from pathlib import Path
import stat
import struct
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools/control_center'))
import desktop_inputs as inputs
import desktop_vibration as vibration
from g7_family import EXPERIMENTAL_PIDS, EDITIONS


class FakeNodes(dict):
    def __truediv__(self, name):
        return self[name]


class InputTests(unittest.TestCase):
    def setUp(self):
        tree = tempfile.TemporaryDirectory()
        self.addCleanup(tree.cleanup)
        root = Path(tree.name)
        self.usb = root / 'usb'
        self.driver = root / 'driver'
        self.driver.mkdir()
        self.boot = root / 'boot_id'
        self.boot.write_text('89007cf0-14c3-4ad0-9822-aa988d8b023e\n')
        self.nodes = FakeNodes()
        self.fds = {}
        self.opened = []
        self.denied = set()
        self.now = 1
        self.uid = 1000
        self.failed_node = None
        self.os = SimpleNamespace(**vars(os))
        self.os.geteuid = lambda: self.uid
        self.os.open = self.open
        self.os.fstat = lambda fd: self.fds[fd].info
        self.os.close = self.fds.pop
        self.os.access = lambda node, mode: node.name not in self.denied and mode == os.R_OK
        adapter = patch.multiple(inputs, USB=self.usb, DRIVER=self.driver, INPUT=self.nodes, BOOT_ID=self.boot,
                                 os=self.os, fcntl=SimpleNamespace(ioctl=self.ioctl),
                                 time=SimpleNamespace(monotonic=lambda: self.now))
        adapter.start()
        self.addCleanup(adapter.stop)
        self.reader = inputs.LiveReader()
        self.addCleanup(self.reader.close)
        self.buttons = set()
        self.axes = [0, -1, 0, 0, -1, 0] + [None] * 10 + [0, 0]
        self.gyro = [7, -229376, 229369]

    def bind(self, port='2-1.3', pid='109c', n=4, motion=True):
        usb = self.usb / port
        interface = usb / (port + ':1.0')
        interface.mkdir(parents=True)
        (usb / 'idVendor').write_text('3537\n')
        (usb / 'idProduct').write_text(pid)
        (usb / 'busnum').write_text('2\n')
        (usb / 'devnum').write_text(str(n))
        if pid in EXPERIMENTAL_PIDS:
            (usb / 'bConfigurationValue').write_text('1')
            (usb / 'product').write_text('GameSir-G7 Pro')
            for index in range(2):
                part = usb / f'{port}:1.{index}'
                part.mkdir(exist_ok=True)
                for key, value in (('bInterfaceNumber', str(index)), ('bAlternateSetting', '0'),
                                   ('bInterfaceClass', 'ff'), ('bInterfaceSubClass', '47'),
                                   ('bInterfaceProtocol', 'd0')):
                    (part / key).write_text(value)
            for endpoint in ('02', '82'):
                ep = interface / ('ep_' + endpoint)
                ep.mkdir()
                (ep / 'bEndpointAddress').write_text(endpoint)
                (ep / 'bmAttributes').write_text('03')
                (ep / 'wMaxPacketSize').write_text('0040')
        (interface / 'driver').symlink_to(self.driver)
        (self.driver / interface.name).symlink_to(interface)
        supply = interface / 'power_supply' / ('gsnative-battery-' + interface.name)
        supply.mkdir(parents=True)
        (supply / 'capacity').write_text('67\n')
        (supply / 'online').write_text('1\n')
        uniq = 'gsn-' + interface.name + '-15' if motion else ''
        for index in range(1 + int(motion)):
            number = n + index
            event = 'event' + str(number)
            device = interface / 'input' / ('input' + str(number))
            (device / event).mkdir(parents=True)
            (device / event / 'dev').write_text(f'13:{64 + number}')
            name = 'GameSir G7 Pro' + (' Motion Sensors' if index else '')
            phys = 'usb-0000:03:00.0-' + port + '/input' + str(index)
            (device / 'name').write_text(name + '\n')
            (device / 'phys').write_text(phys + '\n')
            (device / 'uniq').write_text(uniq + '\n')
            info = SimpleNamespace(st_mode=stat.S_IFCHR, st_dev=7, st_ino=number,
                                   st_rdev=os.makedev(13, 64 + number))
            node = SimpleNamespace(name=event, info=info, path=device, motion=index, pid=pid,
                                   strings={6: name, 7: phys, 8: uniq})
            node.lstat = lambda node=node: node.info
            self.nodes[event] = node
        return interface, supply

    def open(self, node, flags):
        self.assertEqual(flags, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW | os.O_CLOEXEC)
        if node.name in self.denied:
            raise PermissionError
        self.opened.append(node.name)
        fd = len(self.opened) + 10
        self.fds[fd] = node
        return fd

    def ioctl(self, fd, request, buf):
        node = self.fds[fd]
        if self.failed_node == node.name:
            raise OSError
        self.assertEqual(buf, bytes((request >> 16) & 0x3fff))
        if request == 0x80084502:
            return struct.pack('=4H', 3, 0x3537, int(node.pid, 16), 0x100)
        if request in (0x81004506, 0x81004507, 0x81004508):
            return node.strings[request & 255].encode('ascii').ljust(256, b'\0')
        if request == 0x80604518:
            self.assertFalse(node.motion)
            return sum(1 << key for key in self.buttons).to_bytes(96, 'little')
        self.assertEqual(request & ~31, 0x80184540)
        axis = request & 31
        if node.pid == '10b8' and node.strings[6] == 'GameSir-G7 Pro 8K':
            self.assertIn(axis, (0, 1, 2, 5, 9, 10, 16, 17))
            low, high = (-1, 1) if axis >= 16 else (0, 255)
            if axis in (9, 10):
                low, high = getattr(node, 'trigger_range', (0, 255))
            return struct.pack('=6i', self.axes[axis], low, high, 0, 0, 0)
        if node.motion:
            self.assertIn(axis, (3, 4, 5))
            return struct.pack('=6i', self.gyro[axis - 3], -229376, 229369, 0, 0, 100)
        self.assertIn(axis, (0, 1, 2, 3, 4, 5, 16, 17))
        low, high = (0, 1023) if axis in (2, 5) else (-1, 1) if axis >= 16 else (-32768, 32767)
        return struct.pack('=6i', self.axes[axis], low, high, 0, 0, 0)

    def basic_hid(self):
        import eight_hid
        for stub in (patch.object(eight_hid, 'BOOT', self.boot),
                     patch.object(inputs, '_BASIC_HASHES', tuple(
                         hashlib.sha256(bytes([i])).hexdigest() for i in (0, 1)))):
            stub.start()
            self.addCleanup(stub.stop)
        first, _ = self.bind(pid='10b8', motion=False)
        usb = first.parent
        (first / 'driver').unlink()
        for key, value in dict(product='GameSir-G7 Pro 8K', speed='12', bConfigurationValue='1',
                               authorized='1', bcdDevice='0152').items():
            (usb / key).write_text(value)
        for driver in ('usbhid', 'hid-generic'):
            (self.driver.parent / driver).mkdir()
        for i in (0, 1):
            part = usb / f'{usb.name}:1.{i}'
            part.mkdir(exist_ok=True)
            for key, value in dict(bInterfaceNumber=f'0{i}', bAlternateSetting='0', bInterfaceClass='03',
                                   bInterfaceSubClass='00', bInterfaceProtocol='00', authorized='1').items():
                (part / key).write_text(value)
            for endpoint in (('02', '82'), ('04', '84'))[i]:
                ep = part / ('ep_' + endpoint)
                ep.mkdir()
                (ep / 'bEndpointAddress').write_text(endpoint)
                (ep / 'bmAttributes').write_text('03')
                (ep / 'wMaxPacketSize').write_text('0040')
            (part / 'driver').symlink_to(self.driver.parent / 'usbhid')
            hid = part / f'0003:3537:10B8.000{i}'
            hid.mkdir()
            (hid / 'driver').symlink_to(self.driver.parent / 'hid-generic')
            (hid / 'report_descriptor').write_bytes(bytes([i]))
            if i == 0:
                (first / 'input').rename(hid / 'input')
                node = self.nodes['event4']
                node.path = hid / 'input/input4'
                node.strings[6] = 'GameSir-G7 Pro 8K'
                (node.path / 'name').write_text(node.strings[6])
        self.axes = [0, 0, 128, None, None, 255, None, None, None, 255, 0] + [None] * 5 + [-1, 1]
        return usb, eight_hid._instance(usb, '10b8')[0]

    def test_generic_10b8_snapshots_use_the_observed_layout_at_any_revision(self):
        usb, instance = self.basic_hid()
        self.buttons = {304, 305, 318, 704, 167}
        for revision in ('0137', '0142', '0152', '0229', '0242', 'ffff'):
            with self.subTest(revision=revision):
                (usb / 'bcdDevice').write_text(revision)
                self.assertTrue(inputs.basic_hid_layout(usb))
                reader = inputs.BasicHidInputs(usb, instance)
                try:
                    self.assertEqual(reader.sample(), dict(lx=-1., ly=1., rx=0., ry=-1., lt=0., rt=1.,
                                                           buttons=['A', 'B', 'R3', 'Left', 'Down']))
                finally:
                    reader.close()
                self.assertFalse(self.fds)
        self.assertEqual(self.opened, ['event4'] * 6)

    def test_generic_10b8_trigger_range_comes_from_linux(self):
        usb, instance = self.basic_hid()
        reader = inputs.BasicHidInputs(usb, instance)
        self.addCleanup(reader.close)
        self.nodes['event4'].trigger_range = (1, 1023)
        self.axes[9:11] = [512, 1023]
        sample = reader.sample()
        self.assertEqual((sample['lt'], sample['rt']), (1., .5))
        for limits in ((0, 0), (0, 65536), (1, 512), (1, -1)):
            self.nodes['event4'].trigger_range = limits
            with self.assertRaises(ValueError):
                reader.sample()

    def test_generic_10b8_rejects_descriptor_and_product_collisions_before_open(self):
        usb, instance = self.basic_hid()
        for path in [usb / 'product', usb / 'idProduct', usb / 'authorized',
                     *usb.glob('*/0003:*/report_descriptor'), *usb.glob('*/ep_*/wMaxPacketSize')]:
            with self.subTest(path=path):
                data = path.read_bytes()
                path.write_bytes(b'0')
                self.assertFalse(inputs.basic_hid_layout(usb))
                with self.assertRaises(ValueError):
                    inputs.BasicHidInputs(usb, instance)
                path.write_bytes(data)
        self.assertFalse(self.opened)

    def test_generic_10b8_rechecks_usb_instance_and_event_permissions(self):
        usb, instance = self.basic_hid()
        reader = inputs.BasicHidInputs(usb, instance)
        self.addCleanup(reader.close)
        reader.sample()
        self.denied.add('event4')
        with self.assertRaises(PermissionError):
            reader.sample()
        self.denied.clear()
        (usb / 'devnum').write_text('11')
        with self.assertRaises(ValueError):
            reader.sample()
        with self.assertRaises(ValueError):
            inputs.BasicHidInputs(usb, instance)
        self.assertEqual(self.opened, ['event4'])

    def test_generic_10b8_rejects_invalid_values_and_changed_hid_owner(self):
        usb, instance = self.basic_hid()
        reader = inputs.BasicHidInputs(usb, instance)
        self.addCleanup(reader.close)
        self.axes[0] = 256
        with self.assertRaises(ValueError):
            reader.sample()
        self.axes[0] = 128
        driver = reader.receiver.interface / 'driver'
        driver.unlink()
        driver.symlink_to(self.driver)
        self.assertFalse(inputs.basic_hid_layout(usb))
        with self.assertRaises(ValueError):
            reader.sample()

    def inactive(self, reason):
        result = self.reader.sample()
        self.assertEqual(result['error'], reason)
        self.assertFalse(result['connected'])
        self.assertEqual(result['battery'], -1)
        self.assertEqual(result['buttons'], [])
        self.assertEqual(result['gyro'], [])
        self.assertFalse(any(result[name] for name in ('lx', 'ly', 'rx', 'ry', 'lt', 'rt')))
        self.assertFalse(self.fds)
        self.now += 1

    def test_native_axes_buttons_sensor_and_close(self):
        interface, _ = self.bind()
        usb = interface.parent.resolve()
        info = usb.stat()
        identity = f'{self.boot.read_text().strip()}:{usb}:{info.st_dev}:{info.st_ino}:2:4:109c'
        self.axes[:6] = [-32768, -32768, 1023, 32767, 32767, 511]
        self.axes[16:] = [1, -1]
        self.buttons = {304, 314, 316, 704, 707}
        self.assertEqual(self.reader.sample(), dict(
            connected=True, port='2-1.3', pid='109c', error='', battery=67,
            instance=hashlib.sha256(identity.encode()).hexdigest(),
            lx=-1., ly=1., rx=1., ry=-1., lt=1., rt=511 / 1023,
            buttons=['A', 'Select', 'Home', 'L4', 'R5', 'Right', 'Up'],
            gyro=[0.07, -2293.76, 2293.69]))
        self.axes[:6] = [0, -1, 0, 0, -1, 0]
        self.axes[16:] = [-1, 1]
        self.buttons.clear()
        centered = self.reader.sample()
        self.assertEqual(centered['buttons'], ['Left', 'Down'])
        for key in ('lx', 'ly', 'rx', 'ry', 'lt', 'rt'):
            self.assertEqual(centered[key], 0.)
        self.now += 1
        self.assertEqual(self.reader.sample(), centered)
        self.assertEqual(self.opened, ['event4', 'event5'])
        self.reader.close()
        self.reader.close()
        self.assertFalse(self.fds)

    def test_all_paddle_combinations_independent_on_105e_without_motion(self):
        self.bind(pid='105e', motion=False)
        for mask in range(16):
            indices = [i for i in range(4) if mask & (1 << i)]
            self.buttons = {307} | {704 + i for i in indices}
            value = self.reader.sample()
            self.assertEqual(value['pid'], '105e')
            self.assertEqual(value['gyro'], [])
            self.assertEqual(value['buttons'], ['X'] + [('L4', 'R4', 'L5', 'R5')[i] for i in indices])
        self.assertEqual(self.opened, ['event4'])

    def test_dd2_live_input_keeps_share_m_and_all_four_paddles_separate(self):
        self.check_edition_inputs('106b')

    def test_sunset_keeps_share_m_and_all_four_paddles_separate(self):
        self.check_edition_inputs('0924')

    def test_experimental_receivers_keep_inputs_separate_and_require_verified_gip(self):
        self.assertEqual(len(EDITIONS), 20)
        self.assertEqual(len(EXPERIMENTAL_PIDS), 16)
        for i, pid in enumerate(sorted(EXPERIMENTAL_PIDS), start=1):
            with self.subTest(pid=pid):
                port = f'2-{i}'
                interface, _ = self.bind(port=port, pid=pid, n=i * 2)
                reader = inputs.LiveReader(port=port)
                self.buttons = {167, 704, 705, 706, 707, 708}
                data = reader.sample()
                self.assertEqual(data['pid'], pid)
                self.assertEqual(data['battery'], 67)
                self.assertEqual(data['buttons'], ['L4', 'R4', 'L5', 'R5', 'Share', 'M'])
                self.assertEqual(len(data['gyro']), 3)
                reader.close()
                self.assertEqual(inputs.unrecognized_usb(), ())
                (interface / 'ep_02' / 'bmAttributes').write_text('02')
                self.assertEqual(reader.sample()['error'], 'absent')
                self.assertIn('3537:' + pid, inputs.unrecognized_usb()[0])
                (interface / 'ep_02' / 'bmAttributes').write_text('03')
        self.assertFalse(self.fds)

    def test_t4_collision_and_unknown_usb_metadata_are_never_control_targets(self):
        interface, _ = self.bind(pid='1004')
        device = interface.parent
        (device / 'product').write_text('GameSir T4 Kaleid')
        (device / 'serial').write_text('NEVER-COPY-ME')
        (device / 'bcdDevice').write_text('0155')
        self.inactive('absent')
        self.assertEqual(inputs.unrecognized_usb(),
                         ('3537:1004  bcdDevice=0155  IF0=ff/47/d0  IF1=ff/47/d0  '
                          'IF0_EP=02/03/0040,82/03/0040  driver=other  product=other',))
        (device / 'idProduct').write_text('aaBB')
        (device / 'product').write_text('NEVER-COPY-ME')
        (device / 'bcdDevice').write_text('1234\nprivate-path')
        (interface / 'bInterfaceClass').write_text('NEVER-COPY-ME')
        self.inactive('absent')
        self.assertEqual(inputs.unrecognized_usb(),
                         ('3537:aabb  bcdDevice=?  IF0=?/47/d0  IF1=ff/47/d0  '
                          'IF0_EP=02/03/0040,82/03/0040  driver=other  product=other',))
        for pid in ('100a', '1022', '0575', 'foo', '0001\nprivate', 'aaaaa'):
            (device / 'idProduct').write_text(pid)
            self.assertEqual(inputs.unrecognized_usb(), ())
        (device / 'idProduct').write_text('aaBB')
        (device / 'idVendor').write_text('1111')
        self.assertEqual(inputs.unrecognized_usb(), ())
        self.assertFalse(self.opened)

    def check_edition_inputs(self, pid):
        interface, supply = self.bind(pid=pid)
        usb = interface.parent.resolve()
        info = usb.stat()
        token = f'{self.boot.read_text().strip()}:{usb}:{info.st_dev}:{info.st_ino}:2:4:{pid}'
        self.axes[:6] = [32767, 32767, 511, -32768, -32768, 1023]
        self.buttons = {167, 704, 705, 706, 707, 708}
        self.assertEqual(self.reader.sample(), dict(
            connected=True, port='2-1.3', pid=pid, error='', battery=67,
            instance=hashlib.sha256(token.encode()).hexdigest(),
            lx=1., ly=-1., rx=-1., ry=1., lt=511 / 1023, rt=1.,
            buttons=['L4', 'R4', 'L5', 'R5', 'Share', 'M'], gyro=[.07, -2293.76, 2293.69]))
        (supply / 'online').write_text('0')
        self.inactive('offline')
        (supply / 'online').write_text('1')
        self.nodes['event4'].pid = '109c'
        self.inactive('unavailable')

    def test_dd2_multiple_receivers_allow_selection_without_merging_streams(self):
        self.bind(pid='106b')
        self.bind(port='2-3', pid='106b', n=7)
        for _ in range(2):
            sample = self.reader.sample()
            self.assertEqual(sample['error'], 'multiple')
            self.assertTrue(sample['selection_available'])
            self.assertFalse(sample['connected'] or sample['instance'])
        self.bind(port='2-4', pid='105e', n=10)
        self.now += 1
        self.assertTrue(self.reader.sample()['selection_available'])
        self.assertFalse(self.opened)

    def test_held_keys_and_release(self):
        self.bind()
        self.buttons = {167, 304, 305, 307, 308, 310, 311, 314, 315, 316, 317, 318, 708}
        self.assertCountEqual(self.reader.sample()['buttons'],
                              'Share A B X Y LB RB Select Start Home L3 R3 M'.split())
        self.buttons.clear()
        self.assertEqual(self.reader.sample()['buttons'], [])

    def test_wrong_parent_driver_vid_pid_or_name(self):
        interface, _ = self.bind(pid='100a')
        self.inactive('absent')
        (interface.parent / 'idProduct').write_text('109c')
        (interface.parent / 'idVendor').write_text('dead')
        self.inactive('absent')
        (interface.parent / 'idVendor').write_text('3537')
        (interface / 'driver').unlink()
        (interface / 'driver').symlink_to(self.usb)
        self.inactive('absent')
        (interface / 'driver').unlink()
        (interface / 'driver').symlink_to(self.driver)
        (self.nodes['event4'].path / 'name').write_text('Other pad')
        self.inactive('unavailable')
        self.assertFalse(self.opened)

    def test_no_ambiguous_controller_selection(self):
        self.inactive('absent')
        self.bind()
        self.bind(port='2-3', pid='105e', n=7)
        self.inactive('multiple')
        self.assertFalse(self.opened)
        self.reader = inputs.LiveReader(port='2-3')
        self.assertEqual(self.reader.sample()['pid'], '105e')
        self.assertEqual(self.opened, ['event7', 'event8'])
        self.reader.close()

    def test_loss_of_access_revokes_display_and_supported_user_can_retry(self):
        self.bind()
        self.uid = 0
        self.inactive('permission')
        self.uid = 1000
        self.denied.add('event4')
        self.inactive('permission')
        self.assertFalse(self.opened)
        self.denied.clear()
        self.assertTrue(self.reader.sample()['connected'])
        self.denied.add('event4')
        self.failed_node = 'event4'  # A query after revocation would incorrectly yield 'unavailable'.
        self.inactive('permission')

    def test_offline_capacity_never_shown_and_optional_supply(self):
        _, supply = self.bind()
        self.buttons = {707}
        self.assertTrue(self.reader.sample()['connected'])
        (supply / 'online').write_text('0')
        self.inactive('offline')
        (supply / 'online').write_text('1')
        for level, expected in (('0', 0), ('100', 100), ('101', -1), ('?', -1)):
            (supply / 'capacity').write_text(level)
            self.assertEqual(self.reader.sample()['battery'], expected)
        supply.rename(supply.parent / 'unrelated')
        self.assertTrue(self.reader.sample()['connected'])
        self.assertEqual(self.reader.sample()['battery'], -1)

    def test_mismatch_or_denial_of_sensor_keeps_gamepad_usable(self):
        self.bind()
        sensor = self.nodes['event5']
        (sensor.path / 'uniq').write_text('gsn-2-1.3:1.0-16')
        self.assertEqual(self.reader.sample()['gyro'], [])
        self.assertEqual(self.opened, ['event4'])
        (sensor.path / 'uniq').write_text(sensor.strings[8])
        self.denied.add('event5')
        self.now += 1
        self.assertTrue(self.reader.sample()['connected'])
        self.assertEqual(self.reader.sample()['gyro'], [])
        self.denied.clear()
        self.now += 1
        self.assertTrue(self.reader.sample()['gyro'])
        self.failed_node = 'event5'
        self.assertEqual(self.reader.sample()['gyro'], [])
        self.assertEqual(len(self.fds), 1)

    def test_wrong_node_and_open_race(self):
        self.bind()
        node = self.nodes['event4']
        node.info.st_mode = stat.S_IFLNK
        self.inactive('unavailable')
        node.info.st_mode = stat.S_IFCHR
        node.info.st_rdev = os.makedev(13, 101)
        self.inactive('unavailable')
        self.assertFalse(self.opened)
        node.info.st_rdev = os.makedev(13, 68)
        self.os.fstat = lambda fd: self.nodes['event5'].info
        self.inactive('unavailable')

    def test_fd_identity_checks_precede_control_queries(self):
        self.bind()
        node = self.nodes['event4']
        node.pid = '105e'
        self.inactive('unavailable')
        node.pid = '109c'
        for key in (6, 7, 8):
            with patch.dict(node.strings, {key: 'mismatch'}):
                self.inactive('unavailable')

    def test_device_replacement_and_io_failure_clear_old_readings(self):
        self.bind()
        self.axes[0] = 8192
        self.assertGreater(self.reader.sample()['lx'], 0)
        node = self.nodes['event4']
        node.info = SimpleNamespace(**vars(node.info))
        node.info.st_ino += 20
        self.inactive('unavailable')
        self.assertTrue(self.reader.sample()['connected'])
        self.failed_node = 'event4'
        self.inactive('unavailable')
        self.failed_node = None
        self.axes[2] = 1024
        self.inactive('unavailable')

    def broker(self, pid='109c'):
        interface, _ = self.bind(pid=pid)
        self.sample = self.reader.sample()
        self.target = dict(name='GameSir G7 Pro', port=self.sample['port'],
                           instance=self.sample['instance'], busy=False)
        self.factory = MagicMock()
        self.client = self.factory.return_value.__enter__.return_value
        self.client.devices.return_value = [self.target]
        self.client.set_motor.return_value = self.client.stop.return_value = dict(accepted=True)
        self.timer = MagicMock()
        self.timer.monotonic.return_value = 10
        self.os.getuid = self.os.getegid = lambda: 1000
        self.os.getgroups = lambda: [1000, 998]
        self.members = set()
        self.process = MagicMock()
        self.process.SubprocessError = subprocess.SubprocessError
        for module in vibration.MODULES:
            (self.usb.parent / module).write_text('# simulated application module')
        for stub in (patch.dict(sys.modules, gamesir_haptics=SimpleNamespace(Client=self.factory)),
                     patch.object(vibration, '__file__', str(self.usb.parent / 'desktop_vibration.py')),
                     patch('desktop_haptics.local_identity', return_value=(
                         'tester', 1000, 952, self.members, {1000, 998, 952})),
                     patch.object(vibration, 'subprocess', self.process),
                     patch('package_host.checked_executable', return_value=Path('/usr/bin/newgrp')),
                     patch.multiple(vibration, os=self.os, time=self.timer)):
            stub.start()
            self.addCleanup(stub.stop)
        return interface

    def test_explicit_single_channel_broker_pulses_stop_and_close(self):
        self.assert_motor_channels('109c')

    def test_zzz_motor_requests(self):
        self.assert_motor_channels('105e')

    def test_dd2_motor_requests(self):
        self.assert_motor_channels('106b')

    def test_sunset_all_four_motor_channels(self):
        self.assert_motor_channels('0924')

    def assert_motor_channels(self, pid):
        self.broker(pid)
        self.assertEqual(self.sample['pid'], pid)
        for channel in range(4):
            self.assertEqual(vibration.pulse(self.sample, channel), 'ok')
            self.client.set_motor.assert_called_once_with(self.target['instance'], channel, 40, 350)
            self.timer.sleep.assert_called_once_with(.35)
            self.client.stop.assert_called_once_with(self.target['instance'], mask=1 << channel)
            self.factory.return_value.__exit__.assert_called_once()
            self.assertEqual(len(self.fds), 2)
            self.timer.reset_mock()
            self.factory.reset_mock()

    def test_stock_or_unknown_receivers_cannot_start_a_motor_or_ask_for_access(self):
        self.broker('106b')
        self.assertTrue(self.sample['connected'])
        for pid in ('100a', '1022', '0575', '106c', '106B', 0x106b, '', None):
            for motor in range(4):
                self.assertEqual(vibration.pulse(dict(self.sample, pid=pid), motor), 'unavailable')
        self.factory.assert_not_called()
        self.process.run.assert_not_called()

    def test_dd2_motor_request_cannot_follow_a_replacement_or_foreign_product(self):
        interface = self.broker('106b')
        self.assertEqual(vibration.pulse(dict(self.sample, pid='109c'), 0), 'changed')
        (interface.parent / 'devnum').write_text('12')
        self.assertEqual(vibration.pulse(self.sample, 1), 'changed')
        self.client.set_motor.assert_not_called()
        self.client.stop.assert_not_called()

    def test_pulse_requires_unprivileged_access_and_known_instance(self):
        self.broker()
        self.uid = 0
        self.assertEqual(vibration.pulse(self.sample, 1), 'permission')
        self.uid = 1000
        for bad in (-1, 4, True, 0.0, '0'):
            self.assertEqual(vibration.pulse(self.sample, bad), 'error')
        for bad in (dict(self.sample, connected=False), dict(self.sample, instance=''), None):
            self.assertEqual(vibration.pulse(bad, 0), 'unavailable')
        self.factory.assert_not_called()
        for failure, outcome in ((PermissionError, 'permission'), (FileNotFoundError, 'unavailable'),
                                 (ConnectionRefusedError, 'unavailable'), (RuntimeError, 'error')):
            self.factory.side_effect = failure
            self.assertEqual(vibration.pulse(self.sample, 0), outcome)
        self.client.set_motor.assert_not_called()
        self.process.run.assert_not_called()

    def test_denied_before_connect_can_use_new_membership_once(self):
        self.broker()
        self.factory.side_effect = PermissionError
        self.members.add('tester')
        def verify_private_child(*args, **kwargs):
            folder = Path(kwargs['cwd'])
            self.assertEqual(stat.S_IMODE(folder.stat().st_mode), 0o700)
            self.assertEqual({p.name for p in folder.iterdir()}, set(vibration.MODULES))
            self.assertEqual(kwargs['env']['HOME'], str(folder))
            return SimpleNamespace(returncode=0, stdout=b'ok\n')
        self.process.run.side_effect = verify_private_child
        self.assertEqual(vibration.pulse(self.sample, 1), 'ok')
        self.process.run.assert_called_once()
        args, opts = self.process.run.call_args
        self.assertEqual(args[0], ['/usr/bin/newgrp', 'gamesir-native-haptics', '-c', vibration.COMMAND])
        self.assertTrue(opts['start_new_session'])
        self.assertFalse(opts.get('shell'))
        self.assertNotIn(self.sample['instance'], vibration.COMMAND)
        uid, gid, deadline, data, motor = json.loads(opts['input'])
        self.assertEqual((uid, gid, deadline, motor), (1000, 952, 12, 1))
        self.assertFalse(Path(opts['cwd']).exists())
        self.assertEqual(data, {k: self.sample[k] for k in ('connected', 'instance', 'port', 'pid')})
        self.client.set_motor.assert_not_called()

    def test_active_group_or_nested_failure_never_reenters(self):
        self.broker()
        self.factory.side_effect = PermissionError
        self.members.add('tester')
        self.assertEqual(vibration.pulse(self.sample, 2, _renew=False), 'permission')
        self.os.getgroups = lambda: [1000, 952]
        self.assertEqual(vibration.pulse(self.sample, 2), 'permission')
        self.process.run.assert_not_called()

    def test_denied_after_connect_never_replays_pulse(self):
        self.broker()
        self.members.add('tester')
        self.client.stop.side_effect = PermissionError
        self.assertEqual(vibration.pulse(self.sample, 2), 'permission')
        self.client.set_motor.assert_called_once()
        self.process.run.assert_not_called()

    def test_child_cannot_claim_success_after_error_or_timeout(self):
        self.broker()
        self.factory.side_effect = PermissionError
        self.members.add('tester')
        for failure in (FileNotFoundError, subprocess.TimeoutExpired('newgrp', 5),
                        SimpleNamespace(returncode=1, stdout=b'ok'),
                        SimpleNamespace(returncode=0, stdout=b'untrusted')):
            self.process.run.reset_mock()
            self.process.run.side_effect = [failure]
            self.assertEqual(vibration.pulse(self.sample, 0), 'relogin')
            self.process.run.assert_called_once()
        self.client.set_motor.assert_not_called()

    def test_pulse_refuses_busy_changed_or_ambiguous_broker_and_stale_sample(self):
        interface = self.broker()
        for devices in ([], [self.target, self.target], [dict(self.target, instance='f' * 64)],
                        [dict(self.target, port='2-1.4')], [dict(self.target, name='Other')]):
            self.client.devices.return_value = devices
            self.assertEqual(vibration.pulse(self.sample, 0), 'changed')
        self.client.devices.return_value = [dict(self.target, busy=True)]
        self.assertEqual(vibration.pulse(self.sample, 0), 'unavailable')
        self.client.devices.return_value = [self.target]
        (interface.parent / 'devnum').write_text('12')
        self.assertEqual(vibration.pulse(self.sample, 0), 'changed')
        (interface.parent / 'devnum').write_text('4')
        self.bind(port='2-3', n=7)
        self.assertEqual(vibration.pulse(self.sample, 0), 'changed')
        self.client.set_motor.assert_not_called()

    def test_pulse_interrupt_still_stops_selected_motor_and_closes(self):
        self.broker()
        self.timer.sleep.side_effect = OSError
        self.assertEqual(vibration.pulse(self.sample, 2), 'error')
        self.client.stop.assert_called_once_with(self.target['instance'], mask=4)
        self.factory.return_value.__exit__.assert_called_once()

    def test_real_client_and_broker_protocol_with_memory_transport(self):
        with patch.object(sys, 'path', [str(ROOT / 'tools/haptics'), str(ROOT / 'tools/service'), *sys.path]):
            import gamesir_haptics
            from haptics_broker import Broker
        self.bind()
        sample = self.reader.sample()
        instance = sample['instance']
        backend = MagicMock()
        backend.devices.return_value = {instance: dict(name='GameSir G7 Pro', port='2-1.3', busy=False)}
        broker = Broker(backend, clock=lambda: 0.)
        peer = broker.connect(1000)
        transport = MagicMock()
        stream = transport.socket.return_value

        def send(data):
            reply = broker.request(peer, json.loads(data))
            stream.recv.return_value = (json.dumps(dict(version=1, ok=True, **reply)) + '\n').encode()
            broker.tick()

        stream.sendall.side_effect = send
        with patch.object(gamesir_haptics, 'socket', transport), patch.multiple(vibration, os=self.os, time=MagicMock()):
            self.assertEqual(vibration.pulse(sample, 3), 'ok')
        self.assertEqual([call.args for call in backend.apply.call_args_list],
                         [(instance, [(3, 40, 350, False)]), (instance, [(3, 0, 0, True)])])
        self.assertFalse(broker.effects)
        stream.close.assert_called_once()


if __name__ == '__main__':
    unittest.main()
