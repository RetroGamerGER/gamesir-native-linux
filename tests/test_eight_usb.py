# SPDX-License-Identifier: GPL-2.0-only
"""Phantom Blade Zero USB setup on a simulated kernel parameter and private /run."""
import fcntl
import os
from pathlib import Path
import stat
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools/control_center'))
import eight_usb as usb

CABLE = b'3537:0927:r'
RADIO = b'3537:0928:r'
BOTH = CABLE + b',' + RADIO
OTHER = b'1234:ABcd:ak,3537:1035:r'


class USBCompatibility(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.parameter = self.root / 'quirks'
        self.receipt = self.root / 'before'
        self.enterContext(patch.object(usb, 'PARAMETER', self.parameter))
        self.enterContext(patch.object(usb, 'RECEIPT', self.receipt))
        self.writes = []
        self.original_write = os.write
        self.reset(b'')
        # Like param_get_string, each simulated read includes one extra LF.
        # An empty write has no effect, a NUL clears the list.
        def write(fd, data):
            if not os.path.samestat(self.parameter.stat(), os.fstat(fd)):
                return self.original_write(fd, data)
            self.writes.append(data)
            if data:
                self.reset(data.split(b'\0', 1)[0])
            return len(data)
        self.write = write
        self.enterContext(patch.object(os, 'write', write))

    def reset(self, value):
        self.parameter.write_bytes(value + b'\n')

    def test_setup_idempotent_and_empty_restore_requires_a_nul(self):
        self.assertFalse(usb.active())
        usb.apply(True)
        self.assertTrue(usb.active())
        self.assertEqual(usb.current(), BOTH)
        self.assertEqual(self.receipt.read_bytes(), b'')
        self.assertEqual(stat.S_IMODE(self.receipt.stat().st_mode), 0o600)
        usb.apply(True)
        self.assertEqual(self.writes, [BOTH])
        usb.apply(False)
        usb.apply(False)
        self.assertEqual(self.writes, [BOTH, b'\0'])
        self.assertEqual(usb.current(), b'')
        self.assertFalse(usb.active())
        self.assertFalse(self.receipt.exists())

    def test_other_devices_and_preexisting_partial_overrides_preserved(self):
        for before, suffix in ((OTHER, BOTH), (RADIO, CABLE),
                               (OTHER + b',3537:0927:brk', RADIO)):
            with self.subTest(before=before):
                self.reset(before)
                usb.apply(True)
                self.assertEqual(self.receipt.read_bytes(), before)
                self.assertEqual(usb.current(), before + b',' + suffix)
                self.assertTrue(usb.active())
                usb.apply(False)
                self.assertEqual(usb.current(), before)
                self.assertFalse(self.receipt.exists())

    def test_echo_newline_is_preserved_once_and_counts_towards_the_limit(self):
        for before in (b'\n', OTHER + b'\n', RADIO + b'\n'):
            with self.subTest(before=before):
                self.reset(before)
                usb.apply(True)
                self.assertEqual(usb.current(), usb.merged(before[:-1]) + b'\n')
                self.assertTrue(usb.active())
                self.assertEqual(self.receipt.read_bytes(), before)
                usb.apply(False)
                self.assertEqual(usb.current(), before)
                self.assertFalse(self.receipt.exists())
        self.reset(BOTH + b'\n')
        usb.apply(True)
        self.assertTrue(usb.active())
        self.assertFalse(self.receipt.exists())
        self.assertRaises(ValueError, usb.merged, b','.join(b'1234:%04x:ak' % idx for idx in range(8)) + b'\n')

    def test_parameter_symlink_rejected_even_with_valid_contents(self):
        foreign = self.root / 'foreign'
        self.parameter.rename(foreign)
        self.parameter.symlink_to(foreign)
        self.assertFalse(usb.active())
        for enable in (True, False):
            with self.assertRaises(OSError):
                usb.apply(enable)
        self.assertEqual(foreign.read_bytes(), b'\n')
        self.assertFalse(self.receipt.exists())

    def test_complete_foreign_settings_never_claimed_or_removed(self):
        before = RADIO + b',' + OTHER + b',3537:0927:ar'
        self.reset(before)
        self.assertTrue(usb.active())
        usb.apply(True)
        self.assertFalse(self.receipt.exists())
        usb.apply(False)
        self.assertEqual(usb.current(), before)
        self.assertEqual(self.writes, [])

    def test_ambiguous_malformed_or_conflicting_lists_unchanged(self):
        for original in (CABLE + b',' + CABLE, BOTH + b',' + RADIO, b'3537:0927:k',
                         b'3537:0928:ab,' + RADIO, b'broken', b'1234:abcd:',
                         b'3537:0928:?', OTHER + b',', b'1234:abcd:a,,3537:0928:r',
                         OTHER + b'\r\n', OTHER + b'\n\n', b'1234:abcd:a\n3537:0928:r'):
            with self.subTest(original=original):
                self.reset(original)
                self.assertFalse(usb.active())
                with self.assertRaises(ValueError):
                    usb.apply(True)
                self.assertFalse(self.receipt.exists())
                self.assertEqual(usb.current(), original)
        self.assertEqual(self.writes, [])

    def test_kernel_buffer_includes_terminating_nul(self):
        before = b','.join(b'1234:%04x:ak' % idx for idx in range(8))
        self.reset(before)
        usb.apply(True)
        self.assertEqual(len(usb.current()), 127)
        usb.apply(False)
        self.assertEqual(usb.current(), before)
        self.reset(before + b'b')
        with self.assertRaises(ValueError):
            usb.apply(True)
        self.assertEqual(usb.current(), before + b'b')
        self.assertFalse(self.receipt.exists())
        self.assertEqual(len(self.writes), 2)

    def test_missing_or_unexpected_sysfs_value_is_not_success(self):
        self.parameter.write_bytes(BOTH)
        self.assertFalse(usb.active())
        with self.assertRaises(ValueError):
            usb.apply(True)
        self.parameter.unlink()
        self.assertFalse(usb.active())
        with self.assertRaises(OSError):
            usb.apply(True)
        self.assertFalse(self.receipt.exists())
        self.assertEqual(self.writes, [])

    def test_next_boot_gets_a_new_baseline_and_restores_only_that_boot(self):
        self.reset(OTHER)
        usb.apply(True)
        self.receipt.unlink()  # /run cleared on boot
        self.reset(RADIO)  # Simulate different command-line options on the next boot.
        usb.apply(True)
        usb.apply(True)
        self.assertEqual(self.receipt.read_bytes(), RADIO)
        self.assertEqual(usb.current(), RADIO + b',' + CABLE)
        usb.apply(False)
        self.assertEqual(usb.current(), RADIO)
        self.assertFalse(self.receipt.exists())

    def test_retry_after_interruption_before_apply_or_after_restoration(self):
        self.reset(OTHER)
        self.receipt.write_bytes(OTHER)
        self.receipt.chmod(0o600)
        usb.apply(True)
        self.assertEqual(usb.current(), OTHER + b',' + BOTH)
        self.reset(OTHER)
        usb.apply(False)
        self.assertEqual(self.writes, [OTHER + b',' + BOTH])
        self.assertFalse(self.receipt.exists())

    def test_external_change_blocks_both_update_and_removal(self):
        usb.apply(True)
        for new in (OTHER, OTHER + b',' + BOTH):
            self.reset(new)
            for enable in (True, False):
                with self.assertRaises(ValueError):
                    usb.apply(enable)
                self.assertEqual(usb.current(), new)
                self.assertEqual(self.receipt.read_bytes(), b'')
        self.assertEqual(self.writes, [BOTH])

    def test_second_open_cannot_write_while_the_first_holds_the_lock(self):
        with self.parameter.open('rb') as guard:
            fcntl.flock(guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
            for enable in (True, False):
                with self.assertRaises(BlockingIOError):
                    usb.apply(enable)
            self.assertFalse(self.receipt.exists())
            self.assertEqual(self.writes, [])
        usb.apply(True)
        self.assertTrue(usb.active())

    def test_other_writer_before_apply_is_neither_rolled_back_nor_claimed(self):
        for external in (OTHER, BOTH):
            with self.subTest(external=external):
                self.reset(b'')
                with patch.object(os, 'fsync', side_effect=lambda _: self.reset(external)):
                    with self.assertRaises(ValueError):
                        usb.apply(True)
                self.assertFalse(self.receipt.exists())
                usb.apply(False)
                self.assertEqual(usb.current(), external)
                self.assertEqual(self.writes, [])

    def test_concurrent_change_before_restore_is_left_untouched(self):
        usb.apply(True)
        real_open = os.open
        def race(path, flags, *args, **kwargs):
            if path == self.parameter and flags & os.O_WRONLY:
                self.reset(OTHER)
            return real_open(path, flags, *args, **kwargs)
        with patch.object(os, 'open', side_effect=race), self.assertRaises(ValueError):
            usb.apply(False)
        self.assertEqual(usb.current(), OTHER)
        self.assertEqual(self.writes, [BOTH])
        self.assertEqual(self.receipt.read_bytes(), b'')

    def test_receipt_must_be_private_regular_single_link_and_valid(self):
        foreign = self.root / 'foreign'
        foreign.write_bytes(OTHER)
        foreign.chmod(0o600)
        for create in (lambda: self.receipt.symlink_to(foreign),
                       lambda: self.receipt.hardlink_to(foreign),
                       lambda: os.mkfifo(self.receipt, 0o600),
                       lambda: self.receipt.mkdir(mode=0o700)):
            create()
            for enable in (True, False):
                with self.assertRaises(ValueError):
                    usb.apply(enable)
            self.assertEqual(foreign.read_bytes(), OTHER)
            if self.receipt.is_dir():
                self.receipt.rmdir()
            else:
                self.receipt.unlink()
        for contents, mode in ((OTHER, 0o644), (BOTH, 0o600), (b'?', 0o600), (b'x' * 129, 0o600)):
            self.receipt.write_bytes(contents)
            self.receipt.chmod(mode)
            with self.assertRaises(ValueError):
                usb.apply(False)
            self.assertEqual(self.receipt.read_bytes(), contents)
        self.assertEqual(self.writes, [])

    def test_receipt_created_mid_transaction_is_not_overwritten(self):
        real_open = os.open
        def race(path, flags, *args, **kwargs):
            if path == self.receipt and flags & os.O_CREAT:
                self.receipt.write_bytes(OTHER)
            return real_open(path, flags, *args, **kwargs)
        with patch.object(os, 'open', side_effect=race), self.assertRaises(FileExistsError):
            usb.apply(True)
        self.assertEqual(self.receipt.read_bytes(), OTHER)
        self.assertEqual(self.writes, [])

    def test_receipt_short_write_or_sync_failure_prevents_apply(self):
        self.reset(OTHER)
        for fail in (patch.object(os, 'write', return_value=1),
                     patch.object(os, 'fsync', side_effect=OSError('full'))):
            with fail, self.assertRaises(OSError):
                usb.apply(True)
            self.assertEqual(usb.current(), OTHER)
            self.assertFalse(self.receipt.exists())
        self.assertEqual(self.writes, [])

    def test_kernel_failed_after_applying_rolls_back_to_previous_value(self):
        self.reset(OTHER)
        write = self.write
        def short(fd, data):
            count = write(fd, data)
            return count - 1 if data.endswith(BOTH) else count
        with patch.object(os, 'write', short), self.assertRaises(OSError):
            usb.apply(True)
        self.assertEqual(self.writes, [OTHER + b',' + BOTH, OTHER])
        self.assertEqual(usb.current(), OTHER)
        self.assertFalse(self.receipt.exists())

    def test_failed_restore_keeps_receipt_for_retry(self):
        usb.apply(True)
        with patch.object(os, 'write', return_value=1), self.assertRaises(OSError):
            usb.apply(False)
        self.assertEqual(usb.current(), BOTH)
        self.assertEqual(self.receipt.read_bytes(), b'')
        usb.apply(False)
        self.assertEqual(usb.current(), b'')
        self.assertFalse(self.receipt.exists())


if __name__ == '__main__':
    unittest.main()
