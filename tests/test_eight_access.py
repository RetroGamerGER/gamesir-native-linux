# SPDX-License-Identifier: GPL-2.0-only
"""8K access rule tests in throwaway directories. No pkexec, udev or real devices."""
import hashlib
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
        self.change(True)
        root_stat = SimpleNamespace(st_uid=0, st_gid=0, st_nlink=1, st_size=len(access.RULE),
                                    st_mode=stat.S_IFREG | 0o644)
        with patch.object(Path, 'lstat', return_value=root_stat):
            self.assertTrue(access.installed())
            root_stat.st_gid = 100
            self.assertFalse(access.installed())
            root_stat.st_gid = 0
            self.path.write_bytes(b'!' + access.RULE[1:])
            self.assertFalse(access.installed())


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

    def test_only_reload_no_device_trigger(self):
        self.assertEqual(access._root(), 0)
        self.change.assert_called_once_with(self.directory, True, 0)
        self.run.assert_called_once_with(['/usr/bin/udevadm', 'control', '--reload'],
                                         timeout=12, check=True, env={'PATH': '/usr/bin:/bin'},
                                         stdin=subprocess.DEVNULL)

    def test_reload_failure_reverses_only_changes_made_by_this_invocation(self):
        for action in ('add', 'remove'):
            for changed in (True, False):
                for error in (OSError(), subprocess.CalledProcessError(1, 'mock'),
                              subprocess.TimeoutExpired('mock', 12)):
                    self.change.reset_mock()
                    self.change.return_value = changed
                    self.run.side_effect = error
                    with patch.object(sys, 'argv', ['-c', action]):
                        self.assertEqual(access._root(), 3)
                    expected = [call(self.directory, action == 'add', 0)]
                    if changed:
                        expected.append(call(self.directory, action != 'add', 0))
                    self.assertEqual(self.change.call_args_list, expected)


class Authorization(unittest.TestCase):
    def setUp(self):
        self.run = self.enterContext(patch.object(subprocess, 'run'))
        self.run.return_value.returncode = 0
        self.installed = self.enterContext(patch.object(access, 'installed', return_value=True))
        self.uid = self.enterContext(patch.object(os, 'getuid', return_value=1000))
        self.code = Path(access.__file__).read_bytes()
        self.pins = SimpleNamespace(EIGHT_ACCESS=hashlib.sha256(self.code).hexdigest())
        self.protected = Mock(side_effect=lambda path: Path(path))
        self.enterContext(patch.dict(sys.modules, {'desktop_pins': self.pins,
                                                   'package_host': SimpleNamespace(protected=self.protected)}))
        self.python = Path('/mock/python3.14')
        self.enterContext(patch.object(Path, 'resolve', return_value=self.python))

    def test_fixed_isolated_command_digest_and_payload_for_both_actions(self):
        for enabled, action in ((True, 'add'), (False, 'remove')):
            self.installed.return_value = enabled
            self.run.reset_mock()
            self.protected.reset_mock()
            access.authorize(enabled)
            self.assertEqual(self.protected.call_args_list, [call('/usr/bin/pkexec'), call(self.python)])
            self.run.assert_called_once()
            argv, = self.run.call_args.args
            self.assertEqual(argv[:5], ['/usr/bin/pkexec', '--disable-internal-agent',
                                        str(self.python), '-ISB', '-c'])
            self.assertEqual(argv[6:], [action])
            self.assertIn(f'sys.stdin.buffer.read({len(self.code)})', argv[5])
            self.assertIn(f'hashlib.sha256(code).hexdigest()=={self.pins.EIGHT_ACCESS!r}', argv[5])
            self.assertIn('else sys.exit(2)', argv[5])
            self.assertEqual(self.run.call_args.kwargs,
                             dict(cwd='/', env={'PATH': '/usr/bin:/bin'}, input=self.code,
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))

    def test_never_authorize_unpinned_helper_or_unexpected_actions(self):
        for invalid in (None, '', 1, 0, 'add'):
            with self.assertRaisesRegex(EightError, 'permission'):
                access.authorize(invalid)
        self.uid.return_value = 0
        with self.assertRaisesRegex(EightError, 'permission'):
            access.authorize(True)
        self.uid.return_value = 1000
        self.pins.EIGHT_ACCESS = '0' * 64
        with self.assertRaisesRegex(EightError, 'access_failed'):
            access.authorize(False)
        self.protected.assert_not_called()
        self.run.assert_not_called()

    def test_cancel_failure_and_unconfirmed_postcondition(self):
        for status, expected in ((126, 'cancelled'), (127, 'access_failed'), (3, 'access_failed'),
                                 (0, 'access_failed')):
            self.run.return_value.returncode = status
            self.installed.return_value = False
            with self.assertRaisesRegex(EightError, expected):
                access.authorize(True)


if __name__ == '__main__':
    unittest.main()
