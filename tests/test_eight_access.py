# SPDX-License-Identifier: GPL-2.0-only
"""8K access rule tests in throwaway directories. No pkexec, udev or real devices."""
import hashlib
import io
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, call, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools/control_center'))
import eight_access as access
from eight_hid import EightError, PREVIEW, RECEIVERS, WIRED


class AccessRule(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.rules = self.root / 'rules.d'
        self.rules.mkdir(mode=0o700)
        self.path = self.rules / access.NAME
        self.enterContext(patch.object(access, 'DIRECTORY', self.rules))
        self.run = self.enterContext(patch.object(subprocess, 'run', side_effect=AssertionError))
        # Root CI still uses the private test-directory path, never /etc.
        self.uid = os.getuid() or 1
        if not os.getuid():
            check = access._check
            self.enterContext(patch.object(access, '_check', lambda st, uid, kind:
                                           check(st, 0 if uid == self.uid else uid, kind)))

    def change(self, enable):
        return access._change(self.rules, enable, self.uid)

    def test_exact_vendor_hid_sibling_and_reviewed_products_only(self):
        self.assertEqual(access.NAME, '70-gamesir-native-g7-8k.rules')
        pids = access.PRODUCTS.split('|')
        self.assertCountEqual(pids, WIRED | RECEIVERS | PREVIEW)
        self.assertTrue(set(pids).isdisjoint({'0575', '10b8', '10cc', '109c', '100a', '1022'}))
        lines = [line for line in access.RULE.decode('ascii').splitlines() if not line.startswith('#')]
        self.assertEqual(lines, [
            'SUBSYSTEM=="hidraw", KERNELS=="*:1.1", ATTRS{bInterfaceClass}=="03", ENV{.GSN_8K_IF}="1"',
            'SUBSYSTEM=="hidraw", ENV{.GSN_8K_IF}=="1", ATTRS{idVendor}=="3537", '
            f'ATTRS{{idProduct}}=="{access.PRODUCTS}", TAG+="uaccess"'])

    def test_add_and_remove_idempotent_only_own_file(self):
        neighbor = self.rules / '70-gamesir.rules'
        neighbor.write_text('leave me alone')
        self.assertFalse(self.change(False))
        self.assertTrue(self.change(True))
        self.assertEqual(self.path.read_bytes(), access.RULE)
        before = self.path.stat()
        self.assertEqual((stat.S_IMODE(before.st_mode), before.st_nlink), (0o644, 1))
        self.assertFalse(self.change(True))
        self.assertTrue(os.path.samestat(before, self.path.stat()))
        self.assertTrue(self.change(False))
        self.assertFalse(self.change(False))
        self.assertEqual(list(self.rules.iterdir()), [neighbor])
        self.assertEqual(neighbor.read_text(), 'leave me alone')

    def test_existing_foreign_rule_is_never_replaced_or_removed(self):
        for content in (b'', access.RULE[:-1], access.RULE + b'x', b'foreign rule'):
            self.path.write_bytes(content)
            for enabled in (True, False):
                with self.assertRaises(ValueError):
                    self.change(enabled)
                self.assertEqual(self.path.read_bytes(), content)

    def test_links_and_nonregular_file_refused(self):
        other = self.root / 'mine'
        other.write_bytes(access.RULE)
        for link in (lambda: self.path.symlink_to(other), lambda: self.path.hardlink_to(other),
                     lambda: os.mkfifo(self.path, 0o600)):
            link()
            for enabled in (False, True):
                with self.assertRaises(ValueError):
                    self.change(enabled)
            self.assertFalse(access.installed())
            self.path.unlink()
            self.assertEqual(other.read_bytes(), access.RULE)

    def test_directory_symlink_and_insecure_paths(self):
        alias = self.root / 'alias'
        alias.symlink_to(self.rules, target_is_directory=True)
        with self.assertRaises(ValueError):
            access._change(alias, True, self.uid)
        self.rules.chmod(0o777)
        with self.assertRaises(ValueError):
            self.change(True)
        self.rules.chmod(0o700)
        self.assertTrue(self.change(True))
        self.path.chmod(0o666)
        with self.assertRaises(ValueError):
            self.change(False)
        self.assertFalse(access.installed())
        self.path.chmod(0o644)
        with self.assertRaises(ValueError):
            access._change(self.rules, False, self.uid + 100)

    def test_atomic_install_cleans_up_on_short_write_and_conflict(self):
        with patch.object(os, 'write', return_value=2), self.assertRaises(OSError):
            self.change(True)
        self.assertFalse(list(self.rules.iterdir()))
        def race(*args, **kwargs):
            self.path.write_bytes(b'other')
            raise FileExistsError
        with patch.object(os, 'link', side_effect=race), self.assertRaises(FileExistsError):
            self.change(True)
        self.assertEqual(list(self.rules.iterdir()), [self.path])
        self.assertEqual(self.path.read_bytes(), b'other')

    def test_failed_directory_sync_restores_prior_state(self):
        for enable in (True, False):
            with patch.object(os, 'fsync', side_effect=([None] if enable else []) + [OSError(), None, None]):
                with self.assertRaises(OSError):
                    self.change(enable)
            self.assertEqual(self.path.exists(), not enable)
            if enable:
                self.change(True)
        self.assertEqual(self.path.read_bytes(), access.RULE)

    def test_installed_requires_exact_bytes_owned_by_root(self):
        self.assertFalse(access.installed())
        self.assertEqual(access.LEGACY, access.RULE.replace(b'|0927|', b'|'))
        for rule in (access.LEGACY, access.RULE):
            self.path.write_bytes(rule)
            root_stat = SimpleNamespace(st_uid=0, st_gid=0, st_nlink=1, st_size=len(rule),
                                        st_mode=stat.S_IFREG | 0o644)
            with patch.object(Path, 'lstat', return_value=root_stat):
                self.assertTrue(access.installed())
                self.assertEqual(self.path.read_bytes(), rule)
                root_stat.st_gid = 100
                self.assertFalse(access.installed())
                root_stat.st_gid = 0
                self.path.write_bytes(b'!' + rule[1:])
                self.assertFalse(access.installed())


class USBSetup(unittest.TestCase):
    """Run the file transaction only inside a private tree. No system commands."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.rules = self.root / 'rules.d'
        self.system = self.root / 'system'
        self.rules.mkdir(mode=0o700)
        self.system.mkdir(mode=0o700)
        self.rule = self.rules / access.NAME
        self.script = self.root / 'boot.py'
        self.unit = self.system / access.SERVICE
        self.link = self.system / 'sysinit.target.wants' / access.SERVICE
        self.param, self.receipt = self.root / 'quirks', self.root / 'receipt'
        self.enterContext(patch.multiple(access, DIRECTORY=self.rules, SYSTEM=self.system, SCRIPT=self.script))
        self.enterContext(patch.multiple(access.eight_usb, PARAMETER=self.param, RECEIPT=self.receipt))
        self.run = self.enterContext(patch.object(subprocess, 'run'))
        self.apply = self.enterContext(patch.object(access.eight_usb, 'apply'))
        self.uid = os.getuid()
        if self.uid == 0:
            # /tmp outside the simulated system tree is world-writable in CI.
            def trusted(directory, uid):
                self.assertTrue(directory.is_relative_to(self.root))
                access._check(directory.lstat(), uid, stat.S_ISDIR)
            self.enterContext(patch.object(access, '_trusted', trusted))

    def change(self, enable=True, *, setup=True):
        return access._change(self.rules, enable, self.uid, system=True, setup=enable and setup)

    def assert_boot(self, present):
        if not present:
            for path in (self.script, self.unit, self.link):
                self.assertFalse(os.path.lexists(path))
            return
        self.assertEqual(self.script.read_bytes(), Path(access.eight_usb.__file__).read_bytes())
        self.assertEqual(self.unit.read_bytes(), access.UNIT)
        for path in (self.script, self.unit):
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o644)
            self.assertEqual(path.stat().st_nlink, 1)
        self.assertEqual(os.readlink(self.link), '../' + access.SERVICE)
        self.assertEqual(self.link.resolve(), self.unit)

    def test_setup_link_visible_under_restrictive_umask(self):
        old = os.umask(0o077)
        try:
            self.change()
        finally:
            os.umask(old)
        self.assertEqual(stat.S_IMODE(self.link.parent.stat().st_mode), 0o755)
        self.assert_boot(True)

    def test_setup_migrates_exact_legacy_and_revoke_removes_only_owned_files(self):
        neighbor = self.system / 'other.service'
        neighbor.write_text('leave me alone')
        self.rule.write_bytes(access.LEGACY)
        self.assertTrue(self.change())
        self.assertEqual(self.rule.read_bytes(), access.RULE)
        self.assert_boot(True)
        self.assertIn(b'ExecStart=/usr/bin/python3 -ISB /etc/gamesir-native-8k-usb.py\n', access.UNIT)
        self.assertIn(b'systemd-udev-trigger.service', access.UNIT)
        self.assertIn(b'NoNewPrivileges=yes', access.UNIT)
        old = [p.lstat() for p in (self.rule, self.script, self.unit, self.link)]
        self.assertFalse(self.change())
        for st, p in zip(old, (self.rule, self.script, self.unit, self.link)):
            self.assertTrue(os.path.samestat(st, p.lstat()))
        self.assertTrue(self.change(False))
        self.assertFalse(self.rule.exists())
        self.assert_boot(False)
        self.assertFalse(self.change(False))
        self.assertEqual(self.apply.call_args_list, [call(True), call(True), call(False)])
        self.assertEqual(neighbor.read_text(), 'leave me alone')

    def test_standard_grant_only_reloads_and_never_touches_usb(self):
        self.assertTrue(self.change(setup=False))
        self.assert_boot(False)
        self.assertTrue(self.change(False))
        self.assertFalse(self.link.parent.exists())
        self.apply.assert_not_called()
        self.assertEqual(self.run.call_args_list, [
            call(['/usr/bin/udevadm', 'control', '--reload'], timeout=12, check=True,
                 env={'PATH': '/usr/bin:/bin'}, stdin=subprocess.DEVNULL)] * 2)

    def test_deleting_legacy_rule_without_setup_and_recovering_receipt_only(self):
        self.rule.write_bytes(access.LEGACY)
        self.change(False)
        self.assertFalse(self.rule.exists())
        self.apply.assert_not_called()
        self.receipt.touch(mode=0o600)
        self.change(False)
        self.apply.assert_called_once_with(False)
        self.assert_boot(False)

    def test_foreign_boot_contents_and_symlinks_refused_before_any_changes(self):
        self.rule.write_bytes(access.LEGACY)
        self.link.parent.mkdir(mode=0o755)
        for path in (self.script, self.unit, self.link):
            with self.subTest(path=path):
                if path == self.link:
                    path.symlink_to('../foreign.service')
                else:
                    path.write_bytes(b'foreign')
                for enable in (True, False):
                    with self.assertRaises(ValueError):
                        self.change(enable)
                    self.assertEqual(self.rule.read_bytes(), access.LEGACY)
                    self.assertTrue(os.path.lexists(path))
                path.unlink()
                self.assert_boot(False)
        self.apply.assert_not_called()
        self.run.assert_not_called()

    def test_partial_boot_install_failure_preserves_existing_files(self):
        self.script.write_bytes(access._boot_code())
        self.rule.write_bytes(access.LEGACY)
        with patch.object(os, 'symlink', side_effect=OSError), self.assertRaises(OSError):
            self.change()
        self.assertFalse(self.unit.exists())
        self.assertFalse(os.path.lexists(self.link))
        self.assertEqual(self.script.read_bytes(), access._boot_code())
        self.assertEqual(self.rule.read_bytes(), access.LEGACY)
        self.assertFalse(list(self.root.rglob('.gamesir-8k-*')))
        self.run.assert_not_called()
        self.apply.assert_not_called()

    def test_reload_failure_rolls_back_migration_before_runtime_change(self):
        self.rule.write_bytes(access.LEGACY)
        for error in (OSError(), subprocess.CalledProcessError(1, 'mock'),
                      subprocess.TimeoutExpired('mock', 12)):
            self.run.reset_mock()
            self.run.side_effect = [error, None]
            with self.assertRaises(type(error)):
                self.change()
            self.assertEqual(self.rule.read_bytes(), access.LEGACY)
            self.assert_boot(False)
            self.assertEqual(self.run.call_count, 2)
            self.apply.assert_not_called()

    def test_parameter_conflict_restores_exact_files_on_setup_and_revoke(self):
        self.apply.side_effect = ValueError('external override')
        for before in (None, access.LEGACY, access.RULE):
            if before:
                self.rule.write_bytes(before)
            with self.assertRaisesRegex(ValueError, 'external override'):
                self.change()
            self.assert_boot(False)
            self.assertEqual(self.rule.read_bytes() if self.rule.exists() else None, before)
        self.apply.side_effect = None
        self.change()
        self.apply.side_effect = ValueError('external override')
        with self.assertRaisesRegex(ValueError, 'external override'):
            self.change(False)
        self.assert_boot(True)
        self.assertEqual(self.rule.read_bytes(), access.RULE)
        self.apply.assert_called_with(False)

    def test_reload_failure_on_revoke_restores_unit_link_helper_and_rule(self):
        self.change()
        self.apply.reset_mock()
        self.run.side_effect = [OSError('reload failed'), None]
        with self.assertRaisesRegex(OSError, 'reload failed'):
            self.change(False)
        self.assert_boot(True)
        self.assertEqual(self.rule.read_bytes(), access.RULE)
        self.apply.assert_not_called()

    def test_short_rule_write_restores_legacy_and_removes_new_boot_files(self):
        self.rule.write_bytes(access.LEGACY)
        original = os.write

        def short_write(fd, value):
            return 0 if value == access.RULE else original(fd, value)

        with patch.object(os, 'write', short_write), self.assertRaises(OSError):
            self.change()
        self.assertEqual(self.rule.read_bytes(), access.LEGACY)
        self.assertFalse(list(self.root.rglob('.gamesir-8k-*')))
        self.assert_boot(False)
        self.run.assert_not_called()
        self.apply.assert_not_called()

    def test_read_only_status_checks_root_group_even_as_desktop_user(self):
        actual = Path.lstat
        def as_root(path):
            st = list(actual(path))
            st[stat.ST_UID] = st[stat.ST_GID] = 0
            return os.stat_result(st)
        self.assertEqual(access.usb_status(), 'missing')
        self.change()
        self.apply.reset_mock()
        self.run.reset_mock()
        with patch.object(Path, 'lstat', as_root), patch.object(os, 'getegid', return_value=1000):
            self.param.write_bytes(b'\n')
            self.assertEqual(access.usb_status(), 'repair')
            self.param.write_bytes(b'3537:0927:r,3537:0928:r\n')
            self.assertEqual(access.usb_status(), 'ready')
            self.link.unlink()
            self.assertEqual(access.usb_status(), 'repair')
            self.assertFalse(os.path.lexists(self.link))
            self.link.symlink_to('../' + access.SERVICE)
            self.rule.write_bytes(access.LEGACY)
            self.assertEqual(access.usb_status(), 'repair')
            self.assertEqual(self.rule.read_bytes(), access.LEGACY)
            self.rule.write_bytes(access.RULE)
            self.unit.write_bytes(b'!' + access.UNIT[1:])
            self.assertEqual(access.usb_status(), 'conflict')
            self.assertEqual(self.unit.read_bytes(), b'!' + access.UNIT[1:])
        self.apply.assert_not_called()
        self.run.assert_not_called()


class EntryPoints(unittest.TestCase):
    def setUp(self):
        self.run = self.enterContext(patch.object(subprocess, 'run'))
        self.change = self.enterContext(patch.object(access, '_change'))
        self.directory = Path('/unused/mock-rules.d')
        self.enterContext(patch.object(access, 'DIRECTORY', self.directory))
        self.enterContext(patch.object(sys, 'argv', ['-c', 'add']))
        self.enterContext(patch.dict(os.environ, {'PKEXEC_UID': '1000'}, clear=True))
        self.enterContext(patch.object(os, 'getuid', return_value=0))
        self.enterContext(patch.object(os, 'geteuid', return_value=0))
        self.enterContext(patch.object(os, 'getegid', return_value=0))

    def test_root_entry_rejects_bad_invocation(self):
        for name in ('getuid', 'geteuid', 'getegid'):
            with patch.object(os, name, return_value=1000):
                self.assertEqual(access._root(), 2)
        for uid in ('', '0', '-1', 'user'):
            with patch.dict(os.environ, {'PKEXEC_UID': uid}):
                self.assertEqual(access._root(), 2)
        for argv in (['-c'], ['-c', 'add', 'extra'], ['-c', 'update']):
            with patch.object(sys, 'argv', argv):
                self.assertEqual(access._root(), 2)
        self.change.assert_not_called()
        self.run.assert_not_called()

    def test_three_fixed_actions_and_explicit_error_status(self):
        for action in ('add', 'remove', 'phantom'):
            for error, result in ((None, 0), (ValueError(), 4), (OSError(), 3),
                                  (subprocess.TimeoutExpired('mock', 12), 3)):
                self.change.reset_mock()
                self.change.side_effect = error
                with patch.object(sys, 'argv', ['-c', action]):
                    self.assertEqual(access._root(), result)
                self.change.assert_called_once_with(self.directory, action != 'remove', 0,
                                                    system=True, setup=action == 'phantom')
        self.run.assert_not_called()


class Authorization(unittest.TestCase):
    def setUp(self):
        self.run = self.enterContext(patch.object(subprocess, 'run'))
        self.run.return_value.returncode = 0
        self.installed = self.enterContext(patch.object(access, 'installed', return_value=True))
        self.status = self.enterContext(patch.object(access, 'usb_status', return_value='ready'))
        self.uid = self.enterContext(patch.object(os, 'getuid', return_value=1000))
        self.enterContext(patch.object(os, 'geteuid', return_value=1000))
        self.code = Path(access.__file__).read_bytes()
        self.boot = Path(access.eight_usb.__file__).read_bytes()
        self.pins = SimpleNamespace(EIGHT_ACCESS=hashlib.sha256(self.code).hexdigest(),
                                    EIGHT_USB=hashlib.sha256(self.boot).hexdigest())
        self.protected = Mock(side_effect=lambda path: Path(path))
        self.enterContext(patch.dict(sys.modules, {'desktop_pins': self.pins,
                                                   'package_host': SimpleNamespace(protected=self.protected)}))
        self.python = Path('/mock/python3.14')
        self.enterContext(patch.object(Path, 'resolve', return_value=self.python))

    def test_fixed_isolated_command_both_digests_and_payload_for_three_actions(self):
        for enabled, action in ((True, 'add'), (False, 'remove'), (True, 'phantom')):
            self.installed.return_value = enabled
            self.run.reset_mock()
            self.protected.reset_mock()
            access.authorize(enabled, setup=action == 'phantom')
            self.assertEqual(self.protected.call_args_list, [call('/usr/bin/pkexec'), call(self.python)])
            self.run.assert_called_once()
            argv, = self.run.call_args.args
            self.assertEqual(argv[:5], ['/usr/bin/pkexec', '--disable-internal-agent',
                                        str(self.python), '-ISB', '-c'])
            self.assertEqual(argv[6:], [action])
            self.assertIn(f'sys.stdin.buffer.read({len(self.code)})', argv[5])
            self.assertIn(f'sys.stdin.buffer.read({len(self.boot)})', argv[5])
            self.assertIn(f'hashlib.sha256(code).hexdigest()!={self.pins.EIGHT_ACCESS!r}', argv[5])
            self.assertIn(f'hashlib.sha256(boot).hexdigest()!={self.pins.EIGHT_USB!r}', argv[5])
            self.assertEqual(self.run.call_args.kwargs,
                             dict(cwd='/', env={'PATH': '/usr/bin:/bin'}, input=self.code + self.boot,
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))

    def test_isolated_loader_checks_both_inputs_without_running_either_main(self):
        access.authorize(True, setup=True)
        argv, = self.run.call_args.args
        payload = self.code + self.boot
        for data in (payload[1:], b'!' + payload[1:], payload[:-1] + b'!', payload):
            scope = {'__name__': 'offline_test'}
            with patch.dict(sys.modules), patch.object(sys, 'stdin', SimpleNamespace(buffer=io.BytesIO(data))):
                if data == payload:
                    exec(argv[5], scope)
                    self.assertEqual(scope['_boot_code'](), self.boot)
                    self.assertEqual(scope['RULE'], access.RULE)
                else:
                    with self.assertRaises(SystemExit) as failure:
                        exec(argv[5], scope)
                    self.assertEqual(failure.exception.code, 2)
                    self.assertNotIn('usb', scope)

    def test_never_authorize_unpinned_helper_or_unexpected_actions(self):
        for invalid in (None, '', 1, 0, 'add'):
            with self.assertRaisesRegex(EightError, 'permission'):
                access.authorize(invalid)
            with self.assertRaisesRegex(EightError, 'permission'):
                access.authorize(True, setup=invalid)
        with self.assertRaisesRegex(EightError, 'permission'):
            access.authorize(False, setup=True)
        for uid in (0, 1001):
            self.uid.return_value = uid
            with self.assertRaisesRegex(EightError, 'permission'):
                access.authorize(True)
        self.uid.return_value = 1000
        for pin in ('EIGHT_ACCESS', 'EIGHT_USB'):
            with patch.object(self.pins, pin, '0' * 64):
                with self.assertRaisesRegex(EightError, 'access_failed'):
                    access.authorize(False)
        self.protected.assert_not_called()
        self.run.assert_not_called()

    def test_cancel_failure_and_unconfirmed_postcondition(self):
        for status, expected in ((126, 'cancelled'), (127, 'access_failed'), (3, 'access_failed'),
                                 (0, 'access_failed'), (4, 'usb_conflict')):
            self.run.return_value.returncode = status
            self.installed.return_value = False
            with self.assertRaisesRegex(EightError, expected):
                access.authorize(True)

    def test_successful_process_does_not_override_postconditions(self):
        for status in ('missing', 'repair', 'conflict'):
            self.status.return_value = status
            with self.assertRaisesRegex(EightError, 'access_failed'):
                access.authorize(True, setup=True)
        with self.assertRaisesRegex(EightError, 'access_failed'):
            access.authorize(False)


if __name__ == '__main__':
    unittest.main()
