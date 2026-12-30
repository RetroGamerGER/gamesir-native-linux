# SPDX-License-Identifier: GPL-2.0-only
"""Isolated G7 Pro discovery and Linux transport, no real USB, service or credentials."""
import array
import errno
import io
import json
import os
from pathlib import Path
import stat
import struct
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools/control_center'))
import g7_device as usb
from g7_protocol import ProfileError


def status(**overrides):
    return dict(schema=2, daemon=987, stamp=20_000_000_000, phase='paused', paused=True,
                remaining=0, pid='109c', driver='xpad', return_state='xpad') | overrides


class FakePath:
    def __init__(self, path, node):
        self.path, self.node = path, node

    def __truediv__(self, name):
        return FakePath(self.path / name, self.node)

    def __str__(self):
        return str(self.path)

    def lstat(self):
        return self.node


class Isolated(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.usb = self.root / 'usb'
        self.usb.mkdir()
        self.boot = self.root / 'boot'
        self.boot.write_text('fake-boot\n')
        self.node = SimpleNamespace(st_mode=stat.S_IFCHR | 0o660, st_dev=11, st_ino=18,
                                    st_rdev=os.makedev(189, 133))
        self.sys = SimpleNamespace(**vars(os))
        self.sys.environ = {}
        for op in ('open', 'pread', 'fstat', 'close', 'fdopen', 'setgroups', 'setresuid', 'setresgid',
                   'getresuid', 'getresgid'):
            setattr(self.sys, op, Mock(side_effect=AssertionError('unexpected ' + op)))
        self.sys.getuid = self.sys.geteuid = Mock(return_value=1000)
        self.ioctl = Mock(side_effect=AssertionError('unexpected ioctl'))
        self.enterContext(patch.multiple(usb, USB=self.usb, BOOT=self.boot,
            NODES=FakePath(self.root / 'nodes', self.node), STATUS=self.root / 'status',
            os=self.sys, fcntl=SimpleNamespace(ioctl=self.ioctl)))
        self.clock = Mock()
        self.clock.clock_gettime_ns.return_value = 20_000_000_001
        self.clock.monotonic.return_value = 100.
        self.enterContext(patch.object(usb, 'time', self.clock))

    @staticmethod
    def attributes(path, **values):
        path.mkdir(parents=True, exist_ok=True)
        for key, value in values.items():
            (path / key).write_text(value + '\n')

    def make_device(self, pid='109c', port='2-5.7', owner='xpad'):
        device = self.usb / port
        self.attributes(device, idVendor='3537', idProduct=pid, bConfigurationValue='1',
                        busnum='2', devnum='6', dev='189:133', product='GameSir-G7 Pro')
        for n in (0, 1):
            iface = device / f'{port}:1.{n}'
            self.attributes(iface, bInterfaceNumber=f'0{n}', bAlternateSetting=' 0',
                            bInterfaceClass='ff', bInterfaceSubClass='47', bInterfaceProtocol='d0')
            if n == 0:
                for ep in ('02', '82'):
                    self.attributes(iface / ('ep_' + ep), bEndpointAddress=ep, bmAttributes='03',
                                    wMaxPacketSize='0040', bInterval='01')
                if owner:
                    (iface / 'driver').symlink_to(self.root / owner)
        return device


class Inventory(Isolated):
    def test_exact_identity_and_replacement(self):
        d = self.make_device()
        info = usb.inspect_usb()
        self.assertEqual(info['kind'], 'receiver')
        self.assertEqual(info['owner'], 'xpad')
        self.assertEqual(info['node'], str(self.root / 'nodes/002/006'))
        self.assertEqual(usb.inspect_usb(), info)
        for change in (lambda: self.boot.write_text('next-boot'),
                       lambda: self.attributes(d, devnum='14'),
                       lambda: setattr(self.node, 'st_ino', 25)):
            old = usb.inspect_usb()
            change()
            self.assertNotEqual(usb.inspect_usb()['instance'], old['instance'])
        self.sys.open.assert_not_called()

    def test_allowlist_and_diagnostic_modes(self):
        d = self.make_device()
        for pid in ('109b', '10ba', '1003', '10a7', '105d', '106a', '109c', '106b'):
            self.attributes(d, idProduct=pid.upper())
            info = usb.inspect_usb()
            self.assertEqual((info['pid'], info['kind']), (pid, 'receiver' if pid in ('109c', '106b') else 'wired'))
        for pid in ('10bb', '1004', '10a8', '105e', '10b8', '100a', '1022', '0928', '10c7', '10cc', '0000'):
            self.attributes(d, idProduct=pid)
            with self.assertRaises(ProfileError):
                usb.inspect_usb()
        self.sys.open.assert_not_called()

    def test_layout_mismatch_rejected(self):
        d = self.make_device()
        main, second = d / '2-5.7:1.0', d / '2-5.7:1.1'
        for path, key, value in ((main, 'bInterfaceClass', '03'), (main, 'bInterfaceProtocol', '01'),
                                 (second, 'bAlternateSetting', '1'), (second, 'bInterfaceNumber', '02'),
                                 (main / 'ep_02', 'bEndpointAddress', '04'),
                                 (main / 'ep_82', 'bmAttributes', '02'), (main / 'ep_82', 'wMaxPacketSize', '20')):
            old = (path / key).read_text()
            self.attributes(path, **{key: value})
            with self.assertRaisesRegex(ProfileError, 'layout'):
                usb.inspect_usb()
            (path / key).write_text(old)
        (second / 'driver').symlink_to(self.root / 'usbhid')
        with self.assertRaisesRegex(ProfileError, 'layout'):
            usb.inspect_usb()
        (second / 'driver').unlink()
        (second / 'ep_83').mkdir()
        with self.assertRaisesRegex(ProfileError, 'layout'):
            usb.inspect_usb()

    def test_node_must_be_same_character_device(self):
        d = self.make_device()
        for value in ('189:132', '187:133'):
            self.attributes(d, dev=value)
            with self.assertRaises(ProfileError):
                usb.inspect_usb()
        self.attributes(d, dev='189:133')
        self.node.st_mode = stat.S_IFREG | 0o660
        with self.assertRaises(ProfileError):
            usb.inspect_usb()

    def test_one_gamesir_only(self):
        with self.assertRaisesRegex(ProfileError, 'absent'):
            usb.inspect_usb()
        self.make_device()
        other = self.make_device(pid='10c8', port='2-6')
        with self.assertRaisesRegex(ProfileError, 'multiple'):
            usb.inspect_usb()
        self.attributes(other, idVendor='1234')
        self.assertEqual(usb.inspect_usb()['pid'], '109c')

    def test_owner_and_public_status_both_required(self):
        d = self.make_device()
        with patch.object(usb, '_status', return_value=status()) as manager:
            self.assertEqual(usb.candidate()['daemon'], 987)
            for phase in ('unknown', 'returning', 'active', 'receiver_wait', 'blocked', 'cooldown'):
                manager.return_value = status(phase=phase)
                with self.assertRaisesRegex(ProfileError, 'owner'):
                    usb.candidate()
            manager.return_value = status()
            link = d / '2-5.7:1.0' / 'driver'
            for owner in ('usbfs', 'gs_native', 'usbhid', ''):
                link.unlink()
                if owner:
                    link.symlink_to(self.root / owner)
                with self.assertRaisesRegex(ProfileError, 'owner'):
                    usb.candidate()

    def test_wired_requires_unoccupied_receiver_state(self):
        self.make_device(pid='109b')
        info = usb.inspect_usb()
        idle = status(phase='idle', pid='', driver='', schema=1, paused=False)
        del idle['return_state']
        self.assertTrue(usb.matches_status(info, idle))
        self.assertTrue(usb.matches_status(info, status(pid='', driver='', return_state='absent')))
        for blocked in (status(), idle | dict(pid='109c'), idle | dict(driver='usbfs'), idle | dict(remaining=1),
                        idle | dict(phase='unknown'), idle | dict(phase='blocked')):
            self.assertFalse(usb.matches_status(info, blocked))

    def test_transient_manager_view_only_during_own_claim(self):
        self.make_device()
        info = usb.inspect_usb()
        for change in (dict(pid='106b'), dict(remaining=3), dict(paused=False),
                       dict(return_state='native'), dict(driver='gs_native')):
            for claimed in (True, False):
                self.assertFalse(usb.matches_status(info, status(**change), claimed=claimed))
        for phase in ('unknown', 'returning'):
            s = status(schema=1, pid='', driver='', phase=phase)
            del s['return_state']
            self.assertFalse(usb.matches_status(info, s))
            self.assertTrue(usb.matches_status(info, s, claimed=True))
            self.assertFalse(usb.matches_status(info, s | {'pid': '106b'}, claimed=True))

    def test_status_age_file_type_owner_and_permissions(self):
        self.sys.open = Mock(return_value=110)
        self.meta = SimpleNamespace(st_uid=0, st_gid=0, st_mode=stat.S_IFREG | 0o644, st_size=180, st_nlink=1)
        self.sys.fstat = Mock(return_value=self.meta)
        def read(row):
            stream = io.BytesIO(json.dumps(row).encode())
            stream.fileno = lambda: 110
            self.sys.fdopen = Mock(return_value=stream)
            return usb._status()
        self.assertEqual(read(status()), status())
        self.sys.open.assert_called_once_with(usb.STATUS, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
        idle = status(phase='idle', pid='', driver='', schema=1, paused=False)
        del idle['return_state']
        self.assertEqual(read(idle), idle)
        for changes in (dict(stamp=1), dict(stamp=20_000_000_002), dict(schema=3), dict(daemon=0), dict(daemon=True),
                        dict(schema=1), dict(schema=True), dict(remaining=False), dict(paused=1), dict(pid=None),
                        dict(driver=False), dict(phase=['paused']), dict(extra='unexpected')):
            with self.assertRaises(ProfileError):
                read(status(**changes))
        for key in status():
            row = status()
            del row[key]
            with self.assertRaises(ProfileError):
                read(row)
        for field, value in (('st_uid', 1000), ('st_gid', 1000), ('st_nlink', 2), ('st_size', 513),
                             ('st_mode', stat.S_IFREG | 0o666), ('st_mode', stat.S_IFIFO | 0o644)):
            with patch.object(self.meta, field, value), self.assertRaises(ProfileError):
                read(status())


class Interface(Isolated):
    def setUp(self):
        super().setUp()
        self.dev = self.make_device('109b')
        self.link = self.dev / '2-5.7:1.0/driver'
        self.owner = 'xpad'
        self.manager = self.enterContext(patch.object(usb, '_status', return_value=status(pid='', driver='', return_state='absent')))
        self.info = usb.candidate()
        self.fd = 109
        self.sys.open = Mock(return_value=self.fd)
        self.sys.fstat = Mock(return_value=self.node)
        self.sys.close = Mock()
        self.desc = bytes.fromhex('12 01 00 02 00 00 00 40 37 35 9b 10') + bytes(6)
        self.sys.pread = Mock(return_value=self.desc)
        self.request = dict(instance=self.info['instance'], daemon=self.info['daemon'], bank=1)
        self.ioctl.side_effect = self.call
        self.operations = []
        self.failure = None
        self.transport = usb.Interface(self.fd, self.info)
        self.exchange = self.enterContext(patch.object(usb, 'exchange', return_value={'ok': True}))
        self.sys.getresuid = Mock(return_value=(1000,)*3)
        self.sys.getresgid = Mock(return_value=(1000,)*3)

    def set_owner(self, owner):
        self.owner = owner
        self.link.unlink(missing_ok=True)
        if owner:
            self.link.symlink_to(self.root / owner)

    def call(self, fd, op, buf, *args):
        self.assertEqual(fd, self.fd)
        self.assertEqual(self.sys.getuid(), 1000)
        self.assertEqual(self.sys.geteuid(), 1000)
        if op == 0x41045508:
            self.assertEqual(buf, bytes(260))
            if not self.owner:
                raise OSError(errno.ENODATA, 'simulation')
            buf[4:4+len(self.owner)] = self.owner.encode('ascii')
            return 0
        self.operations.append(op)
        if op == 0x8108551B:
            self.assertEqual(self.owner, 'xpad')
            self.assertEqual(buf, struct.pack('=II256s', 0, 1, b'xpad'))
            if self.failure in ('claim', 'race'):
                self.set_owner('foreign' if self.failure == 'race' else '')
                raise OSError(errno.EBUSY, 'simulation')
            self.set_owner('usbfs')
        elif op == 0x80045510:
            self.assertEqual(buf, bytes(4))
            self.assertEqual(self.owner, 'usbfs')
            if self.failure == 'release':
                raise OSError(errno.ENODEV, 'simulation')
            self.set_owner('xpad' if self.failure == 'auto' else '')
        elif op == 0xC0105512:
            self.assertFalse(self.owner)
            self.assertEqual(buf, struct.pack('=IIQ', 0, 0x5517, 0))
            if self.failure == 'probe':
                raise OSError(errno.ENODEV, 'simulation')
            self.set_owner('xpad')
        else:
            self.fail(f'unexpected ioctl {op:#x}')
        return 0

    def test_no_direct_receiver_access_even_with_confirmed_pause(self):
        self.attributes(self.dev, idProduct='109c')
        self.manager.return_value = status()
        info = usb.candidate()
        with self.assertRaisesRegex(ProfileError, 'unsupported'):
            usb.run(dict(self.request, instance=info['instance']))
        self.sys.open.assert_not_called()
        self.ioctl.assert_not_called()

    def test_exact_device_node_and_descriptor(self):
        self.assertEqual(usb._open(self.info), self.fd)
        self.sys.open.assert_called_once_with(self.info['node'], os.O_RDWR | os.O_NOFOLLOW | os.O_CLOEXEC)
        self.sys.pread.assert_called_once_with(self.fd, 18, 0)
        self.sys.close.assert_not_called()
        for invalid in (self.desc[:-1], bytes(18), self.desc[:8]+bytes(4)+self.desc[12:]):
            self.sys.pread.return_value = invalid
            with self.assertRaises(ProfileError):
                usb._open(self.info)
        self.assertEqual(self.sys.close.call_count, 3)

    def test_bad_fd_type_and_replaced_node_closed_before_probe(self):
        for name, value in (('st_mode', stat.S_IFREG), ('st_ino', 99), ('st_rdev', os.makedev(189, 50))):
            with patch.object(self.node, name, value), self.assertRaises(ProfileError):
                usb._open(self.info)
        self.assertEqual(self.sys.close.call_count, 3)
        self.sys.pread.assert_not_called()

    def test_only_exact_xpad_claim_then_restore(self):
        self.assertEqual(usb.run(self.request), {'ok': True})
        self.assertEqual(self.operations, [usb._CLAIM_XPAD, usb._RELEASE, usb._INTERFACE])
        self.assertEqual(self.owner, 'xpad')
        self.sys.close.assert_called_once_with(self.fd)
        self.exchange.assert_called_once()
        self.assertIs(self.exchange.call_args.args[1]['firmware'], True)

    def test_rebound_driver_does_not_need_second_probe(self):
        self.failure = 'auto'
        usb.run(self.request)
        self.assertEqual(self.operations, [usb._CLAIM_XPAD, usb._RELEASE])

    def test_refused_or_stale_preflight_never_claims(self):
        for different in (dict(instance='old'), dict(daemon=100)):
            with self.assertRaises(ProfileError):
                usb.run(self.request | different)
        self.sys.open.assert_not_called()
        self.owner = 'gs_native'  # Descriptor owner differs from the sysfs snapshot.
        with self.assertRaisesRegex(ProfileError, 'owner'):
            usb.run(self.request)
        self.assertFalse(self.operations)
        self.sys.close.assert_called_once_with(self.fd)

    def test_claim_failed_after_detach_only_probes_unowned_fd(self):
        self.failure = 'claim'
        with self.assertRaises(OSError):
            usb.run(self.request)
        self.assertEqual(self.operations, [usb._CLAIM_XPAD, usb._INTERFACE])
        self.assertEqual(self.owner, 'xpad')
        self.exchange.assert_not_called()
        self.sys.close.assert_called_once_with(self.fd)

    def test_foreign_driver_between_check_and_claim_left_untouched(self):
        self.failure = 'race'
        with self.assertRaisesRegex(ProfileError, 'handoff'):
            usb.run(self.request)
        self.assertEqual(self.operations, [usb._CLAIM_XPAD])
        self.assertEqual(self.owner, 'foreign')
        self.exchange.assert_not_called()

    def test_failures_during_release_or_probe_never_report_success(self):
        for failure in ('release', 'probe'):
            self.set_owner('xpad')
            self.failure = failure
            with self.assertRaisesRegex(ProfileError, 'handoff'):
                usb.run(self.request)
        self.assertEqual(self.sys.close.call_count, 2)

    def test_protocol_error_still_restores_driver(self):
        self.exchange.side_effect = ProfileError('offline')
        with self.assertRaisesRegex(ProfileError, 'offline'):
            usb.run(self.request)
        self.assertEqual(self.operations, [usb._CLAIM_XPAD, usb._RELEASE, usb._INTERFACE])
        self.assertEqual(self.owner, 'xpad')

    def test_reenumerated_device_never_gets_success(self):
        self.exchange.side_effect = lambda *a: self.attributes(self.dev, devnum='14')
        with self.assertRaisesRegex(ProfileError, 'handoff'):
            usb.run(self.request)
        self.assertEqual(self.sys.open.call_count, 1)
        self.sys.close.assert_called_once_with(self.fd)

    def test_owner_instance_daemon_and_deadline_rechecked_before_command(self):
        packet = bytes.fromhex('0f 00 01 02 f2') + bytes(59)
        self.set_owner('usbfs')
        self.transport.guard()
        self.owner = 'xpad'
        with self.assertRaises(ProfileError):
            self.transport.write(packet)
        self.owner = 'usbfs'
        self.manager.return_value = status(daemon=988, pid='', driver='', return_state='absent')
        with self.assertRaises(ProfileError):
            self.transport.write(packet)
        self.manager.return_value = status(pid='', driver='', return_state='absent')
        self.boot.write_text('another-boot')
        with self.assertRaises(ProfileError):
            self.transport.write(packet)
        self.clock.monotonic.return_value += 30
        with self.assertRaisesRegex(ProfileError, 'timeout'):
            self.transport.write(packet)
        self.assertFalse(self.operations)

    def test_transfer_layout_and_short_write(self):
        self.set_owner('usbfs')
        packet = bytes.fromhex('0f 00 01 02 f2') + bytes(59)
        pending = []
        def capture(tag, data):
            buf = array.array(tag, data)
            pending.append(buf)
            return buf
        self.enterContext(patch.object(usb, 'array', SimpleNamespace(array=capture)))
        def handle(fd, op, header, *args):
            if op != 0xC0185502:
                return self.call(fd, op, header, *args)
            self.assertEqual(args, (True,))
            endpoint, size, timeout, address = struct.unpack('=III4xQ', header)
            buf = pending.pop()
            self.assertEqual((address, size), buf.buffer_info())
            if endpoint == 2:
                self.assertEqual((bytes(buf), timeout), (packet, 350))
                return 6 if self.failure == 'short' else 64
            self.assertEqual((endpoint, size, timeout), (0x82, 64, 230))
            buf[:3] = array.array('B', [0x10, 0, 1])
            return 3
        self.ioctl.side_effect = handle
        self.assertEqual(self.transport.write(packet), 64)
        self.assertEqual(self.transport.read(230), bytes([16, 0, 1]))
        self.failure = 'short'
        with self.assertRaisesRegex(ProfileError, 'uncertain'):
            self.transport.write(packet)

    def test_invalid_packet_and_timeout_limits(self):
        self.set_owner('usbfs')
        for packet in (bytes(64), bytes([15, 0, 1, 0xFF]) + bytes(60), b'\x0f',
                       bytes.fromhex('0f 00 00 01 09'), bytes.fromhex('0f 00 01 01 07'),
                       bytes.fromhex('0f 01 01 01 09'), bytes.fromhex('0f 00 01 01 09 00')):
            with self.assertRaises(ProfileError):
                self.transport.write(packet)
        for timeout in (0, 501):
            with self.assertRaises(ProfileError):
                self.transport.read(timeout)
        self.clock.monotonic.return_value += 30
        with self.assertRaisesRegex(ProfileError, 'timeout'):
            self.transport.read(200)
        self.assertFalse(self.operations)

    def test_exact_five_byte_wired_version_request(self):
        self.set_owner('usbfs')
        def capture(fd, op, header, *args):
            if op != usb._TRANSFER:
                return self.call(fd, op, header, *args)
            self.assertEqual(struct.unpack('=III4xQ', header)[:3], (2, 5, 350))
            return 5 if not self.failure else 4
        self.ioctl.side_effect = capture
        query = bytes.fromhex('0f 00 01 01 09')
        self.assertEqual(self.transport.write(query), 5)
        self.failure = 'short'
        with self.assertRaisesRegex(ProfileError, 'uncertain'):
            self.transport.write(query)

    def test_read_timeout_disconnected_and_invalid_lengths(self):
        self.set_owner('usbfs')
        def error(number):
            def op(fd, code, buf, *args):
                if code == usb._TRANSFER:
                    if number < 0:
                        return number
                    raise OSError(number, 'simulation')
                return self.call(fd, code, buf, *args)
            return op
        self.ioctl.side_effect = error(errno.ETIMEDOUT)
        self.assertEqual(self.transport.read(50), b'')
        self.ioctl.side_effect = error(errno.ENODEV)
        with self.assertRaises(OSError):
            self.transport.read(50)
        self.ioctl.side_effect = error(-1)
        with self.assertRaisesRegex(ProfileError, 'protocol'):
            self.transport.read(50)

    def simulate_privileges(self):
        self.sys.getuid.return_value = 0
        self.sys.environ = {'PKEXEC_UID': '1000'}
        self.enterContext(patch.dict(sys.modules, {'pwd': SimpleNamespace(
            getpwuid=Mock(return_value=SimpleNamespace(pw_gid=1000)))}))
        self.sys.setgroups = Mock()
        self.sys.setresgid = Mock()
        self.sys.setresuid = Mock(side_effect=lambda *a: setattr(self.sys.getuid, 'return_value', a[0]))

    def test_only_open_uses_privileged_identity(self):
        self.simulate_privileges()
        self.sys.open.side_effect = lambda *a: self.fd if self.sys.geteuid() == 0 else self.fail('expected root')
        self.assertTrue(usb.run(self.request, elevated=True)['ok'])
        self.sys.setgroups.assert_called_once_with([])
        self.sys.setresgid.assert_called_once_with(1000, 1000, 1000)
        self.sys.setresuid.assert_called_once_with(1000, 1000, 1000)
        self.sys.close.assert_called_once_with(self.fd)

    def test_failed_drop_aborts_before_ioctl(self):
        self.simulate_privileges()
        self.sys.getresgid.return_value = (1000, 1000, 0)
        with self.assertRaisesRegex(ProfileError, 'permission'):
            usb.run(self.request, elevated=True)
        self.ioctl.assert_not_called()
        self.sys.close.assert_called_once_with(self.fd)

    def test_no_root_session_or_caller_uid_zero(self):
        self.simulate_privileges()
        self.sys.environ['PKEXEC_UID'] = '0'
        for elevated in (True, False):
            with self.assertRaisesRegex(ProfileError, 'permission'):
                usb.run(self.request, elevated=elevated)
        self.ioctl.assert_not_called()
        self.sys.open.assert_not_called()


if __name__ == '__main__':
    unittest.main()
