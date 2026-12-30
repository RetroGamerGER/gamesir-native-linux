# SPDX-License-Identifier: GPL-2.0-only
"""Profile ioctl, fixed fake devnode and mutable in-memory controller. No hardware."""
from pathlib import Path
import errno
import os
import stat
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch, Mock

from test_g7_fields import sample_blobs
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools/service'))
import profile_native as native
import g7_fields
from g7_protocol import ProfileError


class Controller:
    def __init__(self):
        self.current = 3
        self.epoch = 101
        self.tokens = (4, 17)
        self.calls = []
        self.profiles = {b: sample_blobs()[0] for b in (1, 2, 3, 4)}
        self.profiles[32] = sample_blobs()[1]
        self.write_error = 0
        self.firmware = '06390615'.encode('utf-16-le')
        self.firmware_error = 0

    def ioctl(self, fd, number, packet, mutable):
        assert fd == 55 and number == 0xc068477d and len(packet) == 104 and mutable
        abi, op, port, instance, epoch, bank, addr, n, flags, data = native.PACKET.unpack(packet)
        assert abi == 1 and not flags and (port, instance) == self.tokens
        assert data[n:] == bytes(56 - n)
        assert op == 3 or data == bytes(56)
        prev = self.calls[-1] if self.calls else None
        self.calls.append((op, bank, addr, n, data[:n]))
        if op == 0:
            assert not bank and not epoch and not n and not addr
        elif epoch != self.epoch:
            raise OSError(errno.ESTALE, 'epoch mismatch')
        elif op == 1:
            assert not bank and not addr and n == 1
            data = bytes([self.current])
        elif op == 2:
            assert 0 < n <= 55 and 0 <= addr <= len(self.profiles[bank]) - n
            data = self.profiles[bank][addr:addr+n]
        elif op == 4:
            assert not bank and not addr and n == 16
            if self.firmware_error:
                raise OSError(self.firmware_error, 'firmware query failed')
            data = self.firmware
        else:
            assert op == 3 and 0 < n <= 55 and addr % 256 + n <= 256
            if addr == 0x100:
                assert prev[0:2] == (3, bank) and prev[2] + prev[3] == addr
            elif addr in native._SUFFIX and bank != 32:
                assert prev[:4] == (2, bank, addr+1, native._SUFFIX[addr])
                assert data[1:n] == self.profiles[bank][addr+1:addr+n]
            else:
                assert prev[:4] == (2, bank, addr, 10 if addr == 0xf8 else n)
            self.profiles[bank][addr:addr+n] = data[:n]
            if self.write_error:
                raise OSError(self.write_error, 'write interrupted')
        native.PACKET.pack_into(packet, 0, abi, op, port, instance, self.epoch,
                                bank, addr, n, flags, data)

    @property
    def writes(self):
        return [v for v in self.calls if v[0] == 3]


class Native(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.abi = Path(d.name)/'module/gs_native/parameters/profile_abi'
        self.abi.parent.mkdir(parents=True)
        self.abi.write_text('1\n')
        self.host = SimpleNamespace(profile_guard=Mock(), sysfs=Path(d.name))
        self.device = SimpleNamespace(node='/test/offline', pid='109c', driver='gs_native')
        self.hw = Controller()
        self.api = native.NativeProfile

    def call(self, q, epoch=None, cancel=lambda: False):
        def adapter(fd, tokens, guard):
            return self.api(fd, tokens, guard, self.hw.ioctl)
        with patch.object(native, 'NativeProfile', side_effect=adapter), \
                patch.object(os, 'open', return_value=55) as opened, \
                patch.object(os, 'fstat', return_value=SimpleNamespace(st_mode=stat.S_IFCHR)), \
                patch.object(os, 'close') as closed:
            try:
                return native.transfer(self.host, self.device, self.hw.tokens, q, cancel, epoch)
            finally:
                if opened.called:
                    opened.assert_called_once_with('/test/offline', os.O_RDWR | os.O_CLOEXEC | os.O_NOFOLLOW)
                    closed.assert_called_once_with(55)
                else:
                    closed.assert_not_called()

    def test_exact_ioctl_and_active_bank(self):
        self.assertEqual(native.IOCTL, 0xc068477d)
        self.assertEqual(native.PACKET.size, 104)
        for pid in native.PIDS:
            self.hw.calls.clear()
            self.device.pid = pid
            result, epoch = self.call(dict(bank=0))
            self.assertEqual(epoch, 101)
            self.assertEqual(result, dict(bank=3, current=3, original=[p.hex() for p in sample_blobs()]))
            self.assertEqual(len([v for v in self.hw.calls if v[0] == 2]), 19)
            self.assertFalse(self.hw.writes)

    def test_snapshot_and_full_readback_preserve_other_banks(self):
        original = {k: bytes(v) for k,v in self.hw.profiles.items()}
        result, epoch = self.call(dict(bank=1))
        changes = dict(vib_left=55, right_min=8, rt_max=91, left_anti_max=97, l4=9, sleep=16, rt_curve=2)
        after, final = self.call(dict(result, changes=changes), epoch)
        values = g7_fields.decode(*map(bytes.fromhex, after['original']))
        self.assertEqual(final, epoch)
        self.assertEqual(after['current'], 3)
        self.assertEqual({k:values[k] for k in changes}, changes)
        self.assertEqual(sum(v[2]==256 for v in self.hw.writes), 2)
        self.assertTrue(all(original[b] == self.hw.profiles[b] for b in (2,3,4)))
        self.assertGreaterEqual(self.host.profile_guard.call_count, len(self.hw.writes) + 6)

    def test_versions_only_after_opted_in_read(self):
        baseline, epoch = self.call(dict(bank=0))
        self.assertNotIn('firmware', baseline)
        self.assertNotIn(native.FIRMWARE, [c[0] for c in self.hw.calls])
        for digits, expected in (('06390615', dict(controller='6.3.9', receiver='6.1.5')),
                                 ('0628', dict(controller='6.2.8')),
                                 ('12340901', dict(controller='12.3.4', receiver='9.0.1')),
                                 ('0628x607', None), ('0628060', None), ('0000', None)):
            self.hw.firmware = digits.encode('utf-16-le')
            self.hw.calls.clear()
            reply, current = self.call(dict(bank=0, firmware=True))
            self.assertEqual(current, epoch)
            self.assertEqual(reply.pop('firmware', None), expected)
            self.assertEqual(reply, baseline)
            self.assertEqual([x[0] for x in self.hw.calls].count(native.FIRMWARE), 1)
            self.assertEqual(self.hw.calls[-1][:4], (native.FIRMWARE, 0, 0, 16))
            self.assertFalse(self.hw.writes)

    def test_optional_version_error_is_distinct_from_stale_or_cancelled(self):
        for error in (errno.ETIMEDOUT, errno.ENOTTY, errno.EOPNOTSUPP, errno.EINVAL, errno.EPROTO):
            self.hw.firmware_error = error
            result, _ = self.call(dict(bank=1, firmware=True))
            self.assertNotIn('firmware', result)
            self.assertEqual(result['bank'], 1)
        for error in (errno.ENODEV, errno.ESTALE, errno.EIO):
            self.hw.firmware_error = error
            with self.assertRaisesRegex(ProfileError, 'changed'):
                self.call(dict(bank=1, firmware=True))
        self.hw.firmware_error = 0
        self.hw.calls.clear()
        with self.assertRaisesRegex(ProfileError, 'changed'):
            self.call(dict(bank=1, firmware=True),
                      cancel=lambda: self.hw.calls and self.hw.calls[-1][0] == native.FIRMWARE)
        self.assertFalse(self.hw.writes)

    def test_shift_before_any_write_or_optional_query(self):
        previous, epoch = self.call(dict(bank=1))
        self.hw.current = 5
        for q in (dict(bank=0, firmware=True), dict(bank=1), dict(previous, changes={'vib_left': 55})):
            self.hw.calls.clear()
            with self.assertRaisesRegex(ProfileError, 'shift'):
                self.call(q, epoch)
            self.assertEqual([c[0] for c in self.hw.calls], [native.EPOCH, native.CURRENT])

    def test_invalid_new_record_never_reaches_ioctl(self):
        session = self.api(55, self.hw.tokens, lambda writing: None, self.hw.ioctl)
        for address, data in ((36, b'\x03'), (37, b'\xff'), (43, b'\x01\x00'), (44, b'\x00'),
                              (82, b'\x00'), (136, b'\x01\x08'), (136, b'\x00\x09'),
                              (317, b'\x02'), (349, b'\x02'), (45, b'\x02'), (435, b'\x02'),
                              (436, b'\x02'), (468, b'\x02'), (248, bytes(10))):
            with self.assertRaisesRegex(ProfileError, 'invalid'):
                session.write(1, address, data)
        self.assertFalse(self.hw.calls)

    def test_snapshot_for_a_different_active_profile_or_epoch_never_written(self):
        previous, epoch = self.call(dict(bank=1))
        edits = dict(previous, changes={'vib_left':40})
        for failure in ('epoch', 'active', 'bytes'):
            with self.subTest(failure):
                self.hw.epoch = epoch + int(failure=='epoch')
                self.hw.current = 1 if failure=='active' else 3
                if failure=='bytes':
                    self.hw.profiles[1][-1] ^= 0x10
                with self.assertRaisesRegex(ProfileError,'changed'):
                    self.call(edits, epoch)
                self.assertFalse(self.hw.writes)

    def test_old_module_rejected_before_fd_open(self):
        self.abi.unlink()
        with self.assertRaisesRegex(ProfileError, 'unsupported'):
            self.call(dict(bank=1))
        self.abi.write_text('2')
        with self.assertRaisesRegex(ProfileError, 'unsupported'):
            self.call(dict(bank=1))
        self.assertFalse(self.hw.calls)

    def test_deny_unapproved_or_wrong_binding(self):
        for key,value in [('pid','0924'),('pid','100a'),('driver','xpad'),('driver','usbhid')]:
            with patch.object(self.device,key,value), self.assertRaises(ProfileError):
                self.call(dict(bank=1))
        self.assertFalse(self.hw.calls)

    def test_cancellation_between_reads_is_terminal(self):
        with self.assertRaisesRegex(ProfileError,'changed'):
            self.call(dict(bank=1), cancel=lambda: len(self.hw.calls) >= 5)
        self.assertEqual(len(self.hw.calls),5)
        self.assertFalse(self.hw.writes)

    def test_timeout_after_first_continuation_does_not_replay(self):
        previous, epoch = self.call(dict(bank=2))
        self.hw.write_error = errno.ETIMEDOUT
        with self.assertRaisesRegex(ProfileError,'uncertain'):
            self.call(dict(previous, changes=dict(rt_curve=1)), epoch)
        self.assertEqual(len(self.hw.writes),1)
        self.assertEqual(self.hw.writes[0][2:4], (248,8))

    def test_disconnect_during_segmented_write(self):
        previous, epoch = self.call(dict(bank=2))
        with self.assertRaisesRegex(ProfileError,'uncertain'):
            self.call(dict(previous, changes=dict(rt_curve=2)), epoch, lambda: bool(self.hw.writes))
        self.assertEqual(len(self.hw.writes),1)

    def test_corrupt_uapi_header(self):
        def corrupt(fd,code,buf,mutate):
            buf[16] ^= 1
        with patch.object(self.hw,'ioctl',side_effect=corrupt), self.assertRaisesRegex(ProfileError,'protocol'):
            self.call(dict(bank=0))

    def test_no_retry_after_failed_transfer(self):
        for error,reason in [(errno.EBUSY,'busy'),(errno.ENODEV,'changed'),(errno.ETIMEDOUT,'timeout'),
                             (errno.EPROTO,'protocol'),(errno.ENOTTY,'unsupported')]:
            with patch.object(self.hw,'ioctl',side_effect=OSError(error,'')) as ioctl:
                with self.assertRaisesRegex(ProfileError,reason):
                    self.call(dict(bank=3))
                ioctl.assert_called_once()

    def test_zero_bank_cannot_write(self):
        with self.assertRaisesRegex(ProfileError, 'invalid'):
            self.call(dict(bank=0,changes={'rate':500}),101)
        self.assertFalse(self.hw.writes)


if __name__ == '__main__':
    unittest.main()
