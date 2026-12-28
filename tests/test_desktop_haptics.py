#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Use fake local accounts, NSS responses and child processes throughout."""
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools/control_center'))
import desktop_haptics as h
from artifacts import BackendError


class EnrollmentTests(unittest.TestCase):
    def setUp(self):
        self.user = SimpleNamespace(pw_name='tester', pw_uid=1001, pw_gid=1001, pw_shell='/bin/bash')
        self.group = SimpleNamespace(gr_name=h.GROUP, gr_gid=952, gr_mem=['player'])
        self.profile = SimpleNamespace(gr_name=h.PROFILES, gr_gid=953, gr_mem=['developer'])
        self.groups = [1001, 980]
        self.accounts = {'/etc/passwd': 'root:x:0:0::/root:/bin/bash\ntester:x:1001:1001::/home/tester:/bin/bash',
                         '/etc/group': 'wheel:x:980:tester\ngamesir-native-haptics:x:952:player\ngamesir-native-profiles:x:953:developer'}
        self.stub(h, 'os', Mock())
        h.os.getuid.return_value = h.os.geteuid.return_value = 0
        h.os.getgrouplist.return_value = self.groups
        self.stub(h, 'pwd', Mock())
        h.pwd.getpwuid.return_value = h.pwd.getpwnam.return_value = self.user
        self.stub(h, 'grp', Mock())
        h.grp.getgrnam.side_effect = {h.GROUP: self.group, h.PROFILES: self.profile}.__getitem__
        h.grp.getgrgid.side_effect = {952: self.group, 953: self.profile}.__getitem__
        self.stub(h, 'protected', Mock(side_effect=lambda path: path))
        self.stub(h, 'read', Mock(side_effect=self.accounts.__getitem__))
        self.stub(h, 'checked_executable', Mock(return_value=Path(h.USERMOD)))
        self.run_command = Mock(side_effect=self.enroll)
        self.stub(h.subprocess, 'run', self.run_command)

    def stub(self, obj, name, value):
        change = patch.object(obj, name, value)
        change.start()
        self.addCleanup(change.stop)

    def enroll(self, *args, **kwargs):
        group_names = args[0][3].split(',') if args else [h.GROUP, h.PROFILES]
        for group in (self.group, self.profile):
            if group.gr_name in group_names:
                old = f'{group.gr_name}:x:{group.gr_gid}:' + ','.join(group.gr_mem)
                self.accounts['/etc/group'] = self.accounts['/etc/group'].replace(old, old + ',tester')
                group.gr_mem.append('tester')
                self.groups.append(group.gr_gid)

    def rejected(self, uid=1001):
        with self.assertRaises(BackendError) as caught:
            h.ensure_access(uid)
        self.assertEqual(caught.exception.code, 'haptics_setup_failed')

    def test_only_caller_enrolled_once_and_rechecked(self):
        h.ensure_access(1001)
        h.ensure_access(1001)
        self.run_command.assert_called_once_with(
            ['/usr/bin/usermod', '--append', '--groups', 'gamesir-native-haptics,gamesir-native-profiles', 'tester'],
            executable=Path('/usr/bin/usermod'), env=h.ENV, check=True, timeout=30,
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        h.checked_executable.assert_called_once_with('/usr/bin/usermod')
        self.assertEqual(h.pwd.getpwuid.call_count, 6)
        h.pwd.getpwuid.assert_called_with(1001)
        h.grp.getgrnam.assert_called_with('gamesir-native-profiles')
        h.os.getgrouplist.assert_called_with('tester', 1001)

    def test_upgrade_preserves_existing_haptics_and_adds_only_profiles(self):
        self.enroll([h.USERMOD, '--append', '--groups', h.GROUP])
        h.ensure_access(1001)
        self.assertEqual(self.run_command.call_args.args[0], [h.USERMOD, '--append', '--groups', h.PROFILES, 'tester'])
        self.assertEqual(self.groups, [1001, 980, 952, 953])

    def test_untrusted_or_missing_profile_group_aborts_before_any_enrollment(self):
        for row in ('', 'gamesir-native-profiles:x:952:player', 'gamesir-native-profiles:x:953:other'):
            groups = self.accounts['/etc/group'].rsplit('\n', 1)[0] + '\n' + row
            with patch.dict(self.accounts, {'/etc/group':groups}):
                self.rejected()
        self.run_command.assert_not_called()

    def test_no_write_when_enrolled(self):
        self.enroll()
        h.ensure_access(1001)
        self.run_command.assert_not_called()
        h.checked_executable.assert_not_called()

    def test_root_worker_and_ordinary_user_required(self):
        for uid in (0, 999, 65534, -1, '1001', True, 1001.0):
            self.rejected(uid)
        for check in (h.os.geteuid, h.os.getuid):
            check.return_value = 1001
            self.rejected()
            check.return_value = 0
        h.pwd.getpwuid.assert_not_called()
        self.run_command.assert_not_called()

    def test_ambiguous_or_nonlocal_accounts_and_groups(self):
        for path, rows in (
                ('/etc/passwd', ('', 'another:x:1001:1002::/home/another:/bin/bash',
                                 'tester:x:1010:1010::/home/tester:/bin/bash',
                                 'service:x:951:952::/:/bin/false', 'broken')),
                ('/etc/group', ('', 'other:x:952:', 'gamesir-native-haptics:x:953:', 'broken'))):
            for row in rows:
                with self.subTest(path=path, row=row):
                    data = self.accounts[path] + '\n' + row if row else ''
                    with patch.dict(self.accounts, {path: data}):
                        self.rejected()
        self.run_command.assert_not_called()

    def test_identity_conflicts_and_untrusted_files(self):
        for lookup in (h.pwd.getpwnam, h.grp.getgrgid):
            with patch.object(lookup, 'side_effect', None), patch.object(lookup, 'return_value', None):
                self.rejected()
        for lookup in (h.pwd.getpwuid, h.grp.getgrnam):
            with patch.object(lookup, 'side_effect', KeyError):
                self.rejected()
        for gid in (0, 10, 1001, 65534):
            with patch.object(self.group, 'gr_gid', gid):
                self.rejected()
        for name in ('root', '-x', 'bad user', 'bad;name'):
            with patch.object(self.user, 'pw_name', name):
                self.rejected()
        with patch.object(h.os.getgrouplist, 'return_value', [952, 1001]):
            self.rejected()
        for check in (h.protected, h.checked_executable):
            with patch.object(check, 'side_effect', BackendError('unsafe_package_helper_installation')):
                self.rejected()
        self.run_command.assert_not_called()

    def test_failure_does_not_retry_or_leak_details(self):
        for failure in (PermissionError, subprocess.TimeoutExpired('command', 30),
                        subprocess.CalledProcessError(1, 'command')):
            self.run_command.reset_mock()
            self.run_command.side_effect = failure
            self.rejected()
            self.run_command.assert_called_once()

    def test_successful_exit_without_membership_is_not_enough(self):
        self.run_command.side_effect = None
        self.rejected()
        self.run_command.assert_called_once()

    def test_prior_memberships_must_survive(self):
        def drop_group(*args, **kwargs):
            self.enroll()
            self.groups.remove(980)
        self.run_command.side_effect = drop_group
        self.rejected()
        self.run_command.assert_called_once()


if __name__ == '__main__':
    unittest.main()
