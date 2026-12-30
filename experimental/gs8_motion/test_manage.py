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
        self.send_request = m.request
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
        self.assertEqual({i for _,a,b in pairs for i in (a,b)}, set(m.REVISIONS) | m.EXPERIMENTAL)

    def test_skip_hid_before_descriptor_or_binding_checks(self):
        # A stale unit from an older package may still be queued on upgrade.
        (self.device/'idProduct').write_text('10b8')
        self.bind(self.a, 'usbhid')
        with patch.object(m, 'snapshot', side_effect=AssertionError('unexpected probe')), \
                patch.object(m.os, 'geteuid', return_value=0):
            for bcd in ('0000', '0137', '0142', '0229', '0242', 'ffff'):
                with self.subTest(revision=bcd):
                    (self.device/'bcdDevice').write_text(bcd)
                    m.main('boot')
                    m.main('1-3.1_004')
                    self.assertFalse(self.requests)
                    self.assertEqual((m.owner(self.a), m.owner(self.b)), ('usbhid', 'usbhid'))

    def test_stale_hid_token_cannot_reach_driver(self):
        for action in ('acquire', 'release_xpad'):
            with self.assertRaises(ValueError):
                self.send_request(action, (1, 4, 0x10b8, 100, 101, 102))
            self.assertFalse((m.DRIVER/action).exists())

    def test_legacy_hid_binding_blocks_release_before_any_xinput_device(self):
        self.bind(self.a, 'gs8_motion')
        (m.DRIVER/self.a.name).symlink_to(self.a)
        # Second device sorts after the XInput device. Preflight both first.
        other = m.USB/'1-4'
        legacy = other/'1-4:1.0'
        legacy.mkdir(parents=True)
        self.bind(legacy, 'gs8_motion')
        (m.DRIVER/legacy.name).symlink_to(legacy)
        (other/'idVendor').write_text('3537')
        (other/'idProduct').write_text('10b8')
        for bcd in ('0137', '0142', 'ffff'):
            (other/'bcdDevice').write_text(bcd)
            with self.assertRaisesRegex(RuntimeError, 'Power off'):
                m.release_all()
            self.assertFalse(self.requests)
            self.assertEqual((m.owner(self.a), m.owner(legacy)), ('gs8_motion', 'gs8_motion'))
        # A stock device does not block maintenance of a different controller.
        (m.DRIVER/legacy.name).unlink()
        self.bind(legacy, 'usbhid')
        m.release_all()
        self.assertEqual([a for a, _ in self.requests], ['release_xpad'])
        self.assertEqual((m.owner(self.a), m.owner(legacy)), ('xpad', 'usbhid'))

    def test_recheck_before_xinput_claim(self):
        def replace_device(*args):
            (self.device/'idProduct').write_text('10b8')
            self.bind(self.a, 'usbhid')
            return True
        with patch.object(m, 'compatible', side_effect=replace_device), self.assertRaises(RuntimeError):
            m.attach(self.device, 4, 0)
        self.assertFalse(self.requests)
        self.assertEqual(m.owner(self.a), 'usbhid')

    def test_recheck_before_xinput_release(self):
        self.bind(self.a, 'gs8_motion')
        (m.DRIVER/self.a.name).symlink_to(self.a)
        original = m.snapshot
        def replace_device(*args):
            result = original(*args)
            self.bind(self.a, 'usbhid')
            return result
        with patch.object(m, 'snapshot', side_effect=replace_device), self.assertRaises(RuntimeError):
            m.release_all()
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
        expected = {'0927': ('0229', '0242'), '0928': ('0137', '0142')}
        self.assertEqual(len(pairs), len(expected))
        self.assertEqual({pid: tuple(v.split('|')) for pid, v in pairs}, expected)
        self.assertEqual(m.REVISIONS, expected)
        products = re.findall(r'ATTR\{idProduct\}=="([^"]+)"', rules)
        self.assertEqual({p for group in products for p in group.split('|')}, set(expected) | m.EXPERIMENTAL)
        self.assertNotIn('10b8', rules.lower())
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
