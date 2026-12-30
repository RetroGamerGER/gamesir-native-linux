# SPDX-License-Identifier: GPL-2.0-only
"""Clean-room USB enumeration tests. No host paths, I/O to hardware or module loads."""
from pathlib import Path
import re
import tempfile
import unittest
from unittest.mock import patch

import manage as m


class InputNodesTest(unittest.TestCase):
    def test_published_uses_input_subdirectory_and_matches_both_nodes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            d = root/'1-2'
            a = d/'1-2:1.0'
            a.mkdir(parents=True)
            (a/'pad_state').write_text('waiting')
            (a/'motion_state').write_text('waiting')
            (root/'dev/input').mkdir(parents=True)
            for i, name in enumerate(('GameSir G7 Pro 8K', 'GameSir G7 Pro Motion Sensors')):
                src = a/'input'/f'input{i}'
                (src/f'event{i}').mkdir(parents=True)
                (src/'name').write_text(name)
                (src/'uniq').write_text('gsn-abc')
                (root/'dev/input'/f'event{i}').touch()
            with patch.object(m,'DEV',root/'dev'):
                self.assertTrue(m.published(d))
                (a/'motion_state').write_text('stopped')
                self.assertFalse(m.published(d))
                (a/'motion_state').write_text('live')
                (a/'pad_state').write_text('confirmed')
                self.assertTrue(m.published(d))
                (src/'uniq').write_text('gsn-wrong')
                self.assertFalse(m.published(d))
                (src/'uniq').write_text('gsn-abc')
                (root/'dev/input/event1').unlink()
                (root/'dev/event1').touch()
                self.assertFalse(m.published(d))


class ManagerTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        for key in ('USB', 'DRIVER', 'DEV', 'BASE'):
            dest = root/key
            dest.mkdir()
            self.replace(key, dest)
        self.replace('DISABLED', root/'disabled')
        self.replace('LOCK', root/'lock')
        self.device = m.USB/'1-3.1'
        self.device.mkdir()
        for key, value in dict(busnum='1', devnum='4', idVendor='3537', idProduct='0927',
                               bcdDevice='0229', bConfigurationValue='1', authorized='1').items():
            (self.device/key).write_text(value)
        self.a, self.b = (self.device/f'1-3.1:1.{i}' for i in range(2))
        for sub, driver in ((self.a, 'xpad'), (self.b, 'usbhid')):
            sub.mkdir()
            (sub/'authorized').write_text('1')
            self.bind(sub, driver)
        self.descriptor = self.b/'0003:3537:0927.000A'/'report_descriptor'
        self.descriptor.parent.mkdir()
        self.bind(self.descriptor.parent, 'gs8_sensors')
        self.descriptor.write_bytes(bytes.fromhex('06 00 ff 09 01 a1 01 75 08 95 3f '
                                                   '85 0f 91 02 85 10 81 02 85 12 81 02 c0'))
        self.requests = []
        self.replace('request', self.request)
        self.replace('published', lambda device: True)

    def replace(self, name, value):
        p = patch.object(m, name, value)
        p.start()
        self.addCleanup(p.stop)

    def bind(self, interface, name):
        link = interface/'driver'
        link.unlink(missing_ok=True)
        if name:
            link.symlink_to(m.DRIVER.parent/name)

    def request(self, action, token):
        self.requests.append((action, token))
        self.bind(self.a, 'gs8_motion' if action == 'acquire' else 'xpad')

    def test_family(self):
        for pid in sorted(m.EXPERIMENTAL):
            with self.subTest(pid=pid):
                self.bind(self.a, 'xpad')
                (self.device/'idProduct').write_text(pid)
                (self.device/'bcdDevice').write_text('01ab')
                hid = self.b/f'0003:3537:{pid.upper()}.000B'
                self.descriptor.parent.rename(hid)
                m.attach(self.device, 4, 0)
                self.assertEqual(self.requests[-1][1][2], int(pid,16))
                hid.rename(self.descriptor.parent)
        self.assertEqual(len(self.requests), 12)

    def test_parser_and_allowlist_match_app(self):
        import ast
        import inspect
        app = Path(__file__).resolve().parents[2]/'tools/control_center/eight_hid.py'
        tree = ast.parse(app.read_text())
        func, = (n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name == '_vendor_descriptor')
        self.assertEqual(ast.dump(func), ast.dump(ast.parse(inspect.getsource(m._vendor_descriptor)).body[0]))
        pairs, = (ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign)
                  and getattr(n.targets[0], 'id', None) == '_PAIRS')
        self.assertEqual({i for _,a,b in pairs for i in (a,b)}, (set(m.REVISIONS) - {m.DIRECT}) | m.EXPERIMENTAL)

    def direct(self):
        for key, value in dict(idProduct='10b8', bcdDevice='0137', speed='12',
                               product='GameSir-G7 Pro 8K').items():
            (self.device/key).write_text(value)
        self.bind(self.a, 'usbhid')
        paths = []
        for i, sub in enumerate((self.a, self.b)):
            hid = sub/f'0003:3537:10B8.000{i}'
            hid.mkdir()
            self.bind(hid, 'hid-generic')
            paths.append(hid/'report_descriptor')
            paths[-1].write_bytes(bytes([i]))
        self.replace('DIRECT_HASHES', tuple(m.hashlib.sha256(p.read_bytes()).hexdigest() for p in paths))
        return paths

    def test_direct_10b8_claim_with_checked_descriptors_only(self):
        paths = self.direct()
        for i, p in enumerate(paths):
            p.write_bytes(b'wrong')
            m.attach(self.device, 4, 0)
            p.write_bytes(bytes([i]))
            self.bind(p.parent, 'other')
            m.attach(self.device, 4, 0)
            self.bind(p.parent, 'hid-generic')
        for key, bad in [('bcdDevice','0229'), ('bcdDevice','0143'), ('speed','480'), ('product','Gamepad')]:
            before = (self.device/key).read_text()
            (self.device/key).write_text(bad)
            m.attach(self.device, 4, 0)
            (self.device/key).write_text(before)
        self.bind(self.a, 'xpad')
        m.attach(self.device, 4, 0)
        self.bind(self.a, 'usbhid')
        m.attach(self.device, 5, 0)
        self.assertFalse(self.requests)
        m.attach(self.device, 4, 0)
        self.assertEqual(self.requests, [('acquire', (1, 4, 0x10b8,
            self.device.stat().st_ino, self.a.stat().st_ino, self.b.stat().st_ino))])
        m.attach(self.device, 4, 0)
        self.assertEqual(len(self.requests), 1)
        self.assertEqual(m.owner(self.b), 'usbhid')

    def test_direct_upgrade_and_hotplug_use_same_checked_route(self):
        paths = self.direct()
        (self.device/'bcdDevice').write_text('0142')
        # A known USB revision alone must never suffice for either interface.
        for i, path in enumerate(paths):
            path.write_bytes(b'changed')
            m.attach(self.device, 4, 0)
            path.write_bytes(bytes([i]))
        self.assertFalse(self.requests)
        with patch.object(m.os, 'geteuid', return_value=0):
            m.main('boot')
            m.main('1-3.1_004')
        self.assertEqual(self.requests, [('acquire', (1, 4, 0x10b8,
                         self.device.stat().st_ino, self.a.stat().st_ino, self.b.stat().st_ino))])
        self.assertEqual((m.owner(self.a), m.owner(self.b)), ('gs8_motion', 'usbhid'))
        (m.DRIVER/self.a.name).symlink_to(self.a)
        with self.assertRaisesRegex(RuntimeError, 'Power off'):
            m.release_all()
        self.assertEqual(len(self.requests), 1)

    def test_direct_unknown_firmware_keeps_stock_even_with_matching_descriptors(self):
        self.direct()
        with patch.object(m, 'descriptor', side_effect=AssertionError('unexpected probe')), \
                patch.object(m.os, 'geteuid', return_value=0):
            for bcd in ('0000', '0136', '0138', '0141', '0143', '0242', 'ffff', '01420', 'no'):
                with self.subTest(revision=bcd):
                    (self.device/'bcdDevice').write_text(bcd)
                    m.main('boot')
                    m.main('1-3.1_004')
                    self.assertFalse(self.requests)
                    self.assertEqual((m.owner(self.a), m.owner(self.b)), ('usbhid', 'usbhid'))

    def test_direct_revision_change_before_request_keeps_stock(self):
        self.direct()
        (self.device/'bcdDevice').write_text('0142')
        def revision_changed(*args):
            (self.device/'bcdDevice').write_text('0143')
            return True
        with patch.object(m, 'compatible', side_effect=revision_changed), self.assertRaises(RuntimeError):
            m.attach(self.device, 4, 0)
        self.assertFalse(self.requests)
        self.assertEqual((m.owner(self.a), m.owner(self.b)), ('usbhid', 'usbhid'))

    def test_direct_publication_failure_never_requests_xpad(self):
        self.direct()
        self.replace('published', lambda p: False)
        with patch.object(m.time, 'monotonic', side_effect=[1, 4]), self.assertRaises(RuntimeError):
            m.attach(self.device, 4, 0)
        self.assertEqual([action for action, _ in self.requests], ['acquire'])
        self.assertEqual(m.owner(self.a), 'gs8_motion')
        (m.DRIVER/self.a.name).symlink_to(self.a)
        with self.assertRaisesRegex(RuntimeError, 'Power off'):
            m.release_all()
        self.assertEqual(len(self.requests), 1)

    def test_direct_never_claim_after_descriptor_race(self):
        self.direct()
        def replace_device(*args):
            (self.device/'devnum').write_text('5')
            return True
        with patch.object(m, 'compatible', side_effect=replace_device), self.assertRaises(RuntimeError):
            m.attach(self.device, 4, 0)
        self.assertFalse(self.requests)

    def test_release_all_requires_matching_instance_and_xpad(self):
        self.bind(self.a, 'gs8_motion')
        (m.DRIVER/self.a.name).symlink_to(self.a)
        m.DISABLED.touch()
        with patch.object(m.os, 'geteuid', return_value=0):
            m.main('release-all')
        self.assertEqual(self.requests, [('release_xpad', (1, 4, 0x927,
            self.device.stat().st_ino, self.a.stat().st_ino, self.b.stat().st_ino))])
        self.assertEqual(m.owner(self.a), 'xpad')
        self.bind(self.a, 'gs8_motion')
        with patch.object(m, 'request'), self.assertRaises(RuntimeError):
            m.release_all()
        (self.device/'devnum').write_text('5')
        def replaced(*args):
            (self.device/'devnum').write_text('6')
            self.bind(self.a, 'xpad')
        with patch.object(m, 'request', side_effect=replaced), self.assertRaises(RuntimeError):
            m.release_all()

    def test_no_attach_during_package_removal_or_without_root(self):
        m.BASE.rmdir()
        with patch.object(m.os, 'geteuid', return_value=0):
            m.main('boot')
        with patch.object(m.os, 'geteuid', return_value=1000), self.assertRaises(PermissionError):
            m.main('release-all')
        self.assertFalse(self.requests)

    def test_wait_for_hid_companion_before_claim(self):
        self.bind(self.descriptor.parent, 'hid-generic')
        m.attach(self.device, 4, 0)
        self.assertFalse(self.requests)
        self.bind(self.descriptor.parent, 'gs8_sensors')
        m.attach(self.device, 4, 0)
        self.assertEqual(len(self.requests), 1)

    def test_bad_descriptor(self):
        for desc in (b'', bytes(4097), self.descriptor.read_bytes()[:-4]):
            self.descriptor.write_bytes(desc)
            m.attach(self.device, 4, 0)
        self.assertFalse(self.requests)

    def test_strict_request(self):
        for v in ('1-3.1', '1-3.1_128', '1-3.1_0', '1-3.1_004\n', 'x_4', '../1-3_4', '/', '0-0_1'):
            with self.assertRaises(ValueError):
                m.devices(v)
        self.assertEqual(m.devices('1-3.1_004'), [(self.device, 4)])

    def test_acquire_exact_then_ignore_repeat(self):
        m.attach(self.device, 4, 0)
        m.attach(self.device, None, 0)
        inos = tuple(p.stat().st_ino for p in (self.device, self.a, self.b))
        self.assertEqual(self.requests, [('acquire', (1, 4, 0x0927, *inos))])
        self.assertEqual(m.owner(self.b), 'usbhid')

    def test_boot_radio(self):
        (self.device/'idProduct').write_text('0928')
        (self.device/'bcdDevice').write_text('0137')
        self.descriptor.parent.rename(self.b/'0003:3537:0928.000A')
        with patch.object(m.os, 'geteuid', return_value=0):
            m.main('boot')
        self.assertEqual(self.requests[0][1][:3], (1, 4, 0x928))

    def test_exact_firmware_pairs_and_add_rules(self):
        rules = Path(__file__).with_name('70-gamesir-8k-motion.rules').read_text()
        pairs = re.findall(r'ATTR\{idProduct\}=="([^"]+)", ATTR\{bcdDevice\}=="([^"]+)"', rules)
        expected = {'0927': ('0229', '0242'), '0928': ('0137', '0142'), '10b8': ('0137', '0142')}
        self.assertEqual(len(pairs), len(expected))
        self.assertEqual({pid: tuple(v.split('|')) for pid, v in pairs}, expected)
        self.assertEqual(m.REVISIONS, expected)
        for pid, bcd in [('0927','0242'), ('0928','0142')]:
            with self.subTest(pid=pid):
                self.bind(self.a, 'xpad')
                (self.device/'idProduct').write_text(pid)
                (self.device/'bcdDevice').write_text(bcd)
                hid = self.b/f'0003:3537:{pid}.000A'
                self.descriptor.parent.rename(hid)
                m.attach(self.device, 4, 0)
                self.assertEqual(self.requests[-1][1][:3], (1, 4, int(pid,16)))
                hid.rename(self.descriptor.parent)
        self.assertEqual(len(self.requests), 2)

    def test_unchanged_on_unrelated_product_or_revision(self):
        for pid, bcd in [('10b8','0141'), ('109c','0229'), ('0927','0137'), ('0928','0229'), ('0575','0137'),
                         ('0927','0230'), ('0928','0141'), ('0927','0142'), ('0928','0242')]:
            (self.device/'idProduct').write_text(pid)
            (self.device/'bcdDevice').write_text(bcd)
            self.assertIsNone(m.target(self.device, 4))
            m.attach(self.device, None, 0)
        self.assertFalse(self.requests)

    def test_blocked_unavailable_or_stale(self):
        m.attach(self.device, 5, 0)
        self.bind(self.a, 'other')
        m.attach(self.device, 4, 0)
        self.bind(self.a, 'xpad')
        self.bind(self.b, None)
        m.attach(self.device, None, 0)
        self.bind(self.b, 'usbhid')
        m.DISABLED.touch()
        m.attach(self.device, 4, 0)
        self.assertFalse(self.requests)

    def test_failure_after_claim_returns_only_original(self):
        token = m.snapshot(self.device, m.target(self.device, 4))[0]
        self.replace('published', lambda p: False)
        with patch.object(m.time, 'monotonic', side_effect=[1, 4]), self.assertRaises(RuntimeError):
            m.attach(self.device, 4, 0)
        self.assertEqual(self.requests, [('acquire', token), ('release_xpad', token)])

    def test_replaced_interface_never_used_for_release(self):
        token = m.snapshot(self.device, m.target(self.device, 4))[0]
        def changed(action, item):
            self.requests.append((action, item))
            if action == 'acquire':
                self.a.rename(self.device/'old')
                self.a.mkdir()
                (self.a/'authorized').write_text('1')
                self.bind(self.a, 'xpad')
        self.replace('request', changed)
        with self.assertRaises(RuntimeError):
            m.attach(self.device, 4, 0)
        self.assertEqual(self.requests, [('acquire', token), ('release_xpad', token)])
        self.assertEqual(m.owner(self.a), 'xpad')

    def test_claim_rejected_no_second_request(self):
        with patch.object(m,'request',side_effect=OSError('rejected')) as write:
            with self.assertRaises(OSError):
                m.attach(self.device, None, 0)
            self.assertEqual(write.call_count, 1)


if __name__ == '__main__':
    unittest.main()
