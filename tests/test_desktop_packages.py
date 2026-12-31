#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Desktop package policy and libalpm in a temporary unprivileged synthetic root."""
from contextlib import ExitStack
import hashlib
import io
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools/control_center'))
import desktop_packages as pkg
from artifacts import BackendError
from desktop_plan import ACTIVATION_FILES, GUARDS, PREVIOUS, TARGET, TARGET_ACTIVATION_FILES

KERNEL = '7.3.9-2-cachyos'
BASE = 'linux-cachyos'
HEADERS = BASE + '-headers'
KVERSION = '7.3.9-2'
SHA = 'a' * 64
CONFIG = {'hooks': [], 'arch': ['x86_64'], 'LogFile': '', 'NoUpgrade': '',
          'NoExtract': '', 'HoldPkg': '', 'IgnorePkg': ''}


class Inspection(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.inv = dict.fromkeys(pkg.DEPENDENCIES, '1-1')
        self.inv.update({BASE: KVERSION, HEADERS: KVERSION})
        for name, result in (('_configuration', dict(CONFIG)), ('_check_guards', None),
                             ('_intact', True), ('_header', (None, None)), ('_conf', []),
                             ('helper_installed', False), ('override_enabled', None), ('_gamescope_supported', True),
                             ('_repositories', {}), ('version_compare', -1)):
            setattr(self, name, stack.enter_context(patch.object(pkg, name, return_value=result)))
        self.command = stack.enter_context(patch.object(pkg, 'command', side_effect=AssertionError))
        self.lock = stack.enter_context(patch.object(pkg.os.path, 'lexists', return_value=False))
        self.db = stack.enter_context(patch.object(pkg, 'DesktopAlpm', side_effect=AssertionError))

    def inspect(self):
        return pkg.inspect_packages(KERNEL, TARGET, self.inv, GUARDS)

    def test_standalone_fresh_plan_and_inert_repeat(self):
        result = self.inspect()
        self.assertEqual(self.inspect(), result)
        self.assertEqual(result['dependencies'], [])
        self.assertEqual(result['remove'], [])
        self.assertTrue(result['reinstall'])
        self.assertFalse(result['install_error'])
        self.db.assert_not_called()

    def test_kernel_refresh_preserves_policy_but_not_full_transaction_token(self):
        old = self.inspect()
        self.inv.update({BASE: '7.3.10-1', HEADERS: '7.3.10-1'})
        fresh = pkg.inspect_packages('7.3.10-1-cachyos', TARGET, self.inv, GUARDS)
        self.assertEqual(old['policy'], fresh['policy'])
        self.assertNotEqual(old['token'], fresh['token'])
        self._conf.return_value = ['PackageOptional']
        self.assertNotEqual(fresh['policy'], self.inspect()['policy'])
        self._conf.return_value = []
        self._configuration.return_value['IgnorePkg'] = 'unrelated'
        self.assertNotEqual(fresh['policy'], self.inspect()['policy'])

    def test_only_reinstall_for_changed_files_or_approved_older_releases(self):
        self.inv[pkg.CORE] = TARGET
        self.assertFalse(self.inspect()['reinstall'])
        self._intact.return_value = False
        self.assertTrue(self.inspect()['reinstall'])
        self.inv[pkg.CORE] = '0.1.0.alpha3-20.1'
        self._intact.reset_mock()
        self.assertTrue(self.inspect()['reinstall'])
        self._intact.assert_not_called()

    def test_reviewed_previous_upgrade_preserves_existing_optional_packages(self):
        self.inv.update({pkg.CORE: PREVIOUS, pkg.TMR: pkg.VERSIONS[pkg.TMR], 'bash': '5',
                         pkg.STEAM: pkg.VERSIONS[pkg.STEAM], 'gamesir-native-trigger-bridge': '0.1.0.alpha1-2'})
        self.helper_installed.return_value = True
        with patch.object(pkg, '_verified_previous', return_value=True) as pristine:
            plan = self.inspect()
            self.assertTrue(plan['verified_previous'] and plan['reinstall'])
            self.assertFalse(plan['install_error'] or plan['remove_error'])
            self.assertFalse(plan['add_helper'] or plan['repair_integrations'] or plan['dependencies'])
            pristine.return_value = False
            self.assertFalse(self.inspect()['verified_previous'])
        self.db.assert_not_called()

    def test_unrecognized_downgrade_and_changed_guards_block_every_action(self):
        self.inv[pkg.CORE] = '0.1.0.alpha3-45'
        self.assertEqual(self.inspect()['install_error'], 'unsupported_version')
        self.assertEqual(self.inspect()['remove_error'], 'unsupported_version')
        self._check_guards.assert_not_called()
        self.inv[pkg.CORE] = TARGET
        self._check_guards.side_effect = BackendError('installed_core_guard_changed')
        plan = self.inspect()
        self.assertEqual((plan['install_error'], plan['remove_error']), ('package_changed',) * 2)

    def test_standalone_motion_components_block_install_and_handover_without_deleting_them(self):
        for conflict in (*pkg.MOTION_CONFLICTS, '/sys/module/gs8_motion'):
            with self.subTest(path=conflict):
                self.lock.side_effect = lambda path: str(path) == conflict
                self.inv.pop(pkg.CORE, None)
                self.assertEqual(self.inspect()['install_error'], 'runtime_conflict')
                self.inv[pkg.CORE] = pkg.PUBLIC_38
                self.assertEqual(self.inspect()['install_error'], 'runtime_conflict')
                self.inv[pkg.CORE] = TARGET
                self.assertEqual(self.inspect()['install_error'],
                                 '' if conflict == '/sys/module/gs8_motion' else 'runtime_conflict')
        self.db.assert_not_called()

    def test_integrated_predecessors_can_upgrade_with_loaded_motion_but_not_trial_override(self):
        for version in (pkg.LOCAL_39, pkg.LOCAL_40, pkg.LOCAL_41, pkg.LOCAL_42, pkg.LOCAL_43):
            self.inv[pkg.CORE] = version
            self.lock.side_effect = lambda path: str(path) == '/sys/module/gs8_motion'
            with patch.object(pkg, '_verified_previous', return_value=True) as pristine:
                plan = self.inspect()
                pristine.assert_called_once_with(version)
                self.assertTrue(plan['verified_previous'] and plan['reinstall'])
                self.assertFalse(plan['install_error'])
            for conflict in pkg.MOTION_CONFLICTS:
                self.lock.side_effect = lambda path: str(path) == conflict
                self.assertEqual(self.inspect()['install_error'], 'runtime_conflict')

    def test_removal_keeps_system_software_and_covers_only_known_components(self):
        self.inv.update({p: versions[0] for p, versions in pkg.OPTIONAL.items()})
        self.inv[pkg.CORE] = TARGET
        self.inv['some-game'] = '1-1'
        self._header.side_effect = BackendError('missing_headers')
        plan = self.inspect()
        self.assertEqual(plan['remove'], [*pkg.OPTIONAL, pkg.CORE])
        self.assertEqual(plan['install_error'], 'missing_headers')
        self.assertFalse(plan['remove_error'])
        self.inv['gamesir-native-tmr-helper'] = '9-1'
        self.assertTrue(self.inspect()['remove_error'])
        self.inv.pop('gamesir-native-tmr-helper')
        self._configuration.return_value['HoldPkg'] = 'gamesir-*'
        self.assertTrue(self.inspect()['remove_error'])

    def test_header_and_dependencies_include_approved_transitive_closure_and_pin_hashes(self):
        self.inv.pop(HEADERS)
        self.inv.pop('dkms')
        self._header.return_value = (HEADERS, KVERSION)
        self.command.side_effect = None
        self.command.return_value = (f'cachyos {HEADERS} {KVERSION} {SHA} x86_64\n'
                                     f'core dkms 3-1 {SHA} any\nextra awk 1-3 {SHA} any')
        plan = self.inspect()
        self.assertEqual(plan['dependencies'], ['awk', 'dkms', HEADERS])
        self.assertEqual(self.command.call_args.args[0],
                         [pkg.PACMAN, '-Sp', '--print-format', '%r %n %v %h %a', '--', 'dkms', HEADERS])
        self.command.return_value = self.command.return_value.replace(SHA, 'b' * 64)
        self.assertNotEqual(self.inspect()['token'], plan['token'])

    def test_unrelated_upgrade_wrong_header_or_untrusted_repository_rejected(self):
        self.inv.pop(HEADERS)
        self._header.return_value = (HEADERS, KVERSION)
        self.command.side_effect = None
        good = f'core {HEADERS} {KVERSION} {SHA} x86_64'
        for line in (good + f'\ncore python 4-1 {SHA} x86_64', good.replace(KVERSION, '7.4-1'),
                     good.replace('core', 'foreign'), good.replace(SHA, 'INVALID'), good + '\n' + good,
                     good.replace('x86_64', 'arm'), good.replace(HEADERS, 'linux-headers')):
            with self.subTest(line=line):
                self.command.return_value = line
                self.assertTrue(self.inspect()['install_error'])
                self.db.assert_not_called()

    def test_invalid_confirmation_and_altered_facts_prevent_acquisition(self):
        plan = self.inspect()
        progress = Mock()
        self.inv['another-package'] = '2-1'
        with patch.object(pkg.os, 'geteuid', return_value=0):
            for action in ('install', 'remove', 'repair', 'anything'):
                with self.assertRaisesRegex(BackendError, 'host_changed'):
                    pkg.apply_packages(action, KERNEL, TARGET, self.inv, GUARDS, plan, b'x', progress)
        progress.assert_not_called()
        self.db.assert_not_called()

    def test_no_reinstall_for_intact_runtime_repair(self):
        self.inv[pkg.CORE] = TARGET
        self.inv[pkg.TMR] = pkg.VERSIONS[pkg.TMR]
        self.helper_installed.return_value = True
        with patch.object(pkg.os, 'geteuid', return_value=0):
            pkg.apply_packages('repair', KERNEL, TARGET, self.inv, GUARDS, self.inspect(), b'', Mock())
        self.db.assert_not_called()

    def test_public_upgrade_checks_replacement_mtree_even_when_payload_is_intact(self):
        for version in (pkg.PUBLIC_25, pkg.PUBLIC_30):
            with self.subTest(version=version):
                self.check_replacement_mtree(version)

    def check_replacement_mtree(self, version):
        self.inv.update({pkg.CORE: version, pkg.TMR: pkg.VERSIONS[pkg.TMR]})
        self.helper_installed.return_value = True
        self.db.side_effect = None
        with (tempfile.TemporaryDirectory() as cache,
              patch.object(pkg.os, 'geteuid', return_value=0),
              patch.object(pkg, 'protected', return_value=Path(cache)),
              patch.object(pkg, '_verified_previous', return_value=True),
              patch.object(pkg, '_commit') as commit,
              patch.object(pkg, '_matches_mtree', return_value=False) as matches):
            plan = self.inspect()
            self.assertTrue(plan['verified_previous'])
            with self.assertRaisesRegex(BackendError, 'verification_failed'):
                pkg.apply_packages('repair', KERNEL, TARGET, self.inv, GUARDS, plan, b'new', Mock())
            commit.assert_called_once()
            matches.assert_called_once_with(TARGET, pkg.TARGET_MTREE)

    def test_helper_fresh_upgrade_repair_and_guards(self):
        self.assertTrue(self.inspect()['add_helper'])
        self.inv[pkg.CORE] = TARGET
        for version in ('0.1.0.alpha1-2', '0.1.0.alpha1-3', '0.1.0.alpha1-4', '0.1.0.alpha1-5', '0.1.0.alpha1-6',
                        '0.1.0.alpha1-7', '0.1.0.alpha1-8', '0.1.0.alpha1-9', pkg.VERSIONS[pkg.TMR]):
            self.inv[pkg.TMR] = version
            plan = self.inspect()
            self.assertTrue(plan['add_helper'])
            self.assertFalse(plan['reinstall'])
            self.assertFalse(plan['install_error'])
        self._conf.return_value = ['PackageRequired']
        self.assertEqual(self.inspect()['install_error'], 'verification_failed')
        self._conf.return_value = []
        self.override_enabled.return_value = False
        self.assertEqual(self.inspect()['install_error'], 'runtime_conflict')
        self.assertFalse(self.inspect()['remove_error'])
        self.override_enabled.return_value = None
        self.inv[pkg.TMR] = '0.1.0.alpha1-11'
        plan = self.inspect()
        self.assertEqual((plan['install_error'], plan['remove_error']), ('unsupported_version',) * 2)

    def test_manual_legacy_helper_is_upgraded_even_with_valid_configuration(self):
        self.inv.update({pkg.CORE: TARGET, pkg.TMR: '0.1.0.alpha1-2', 'bash': '5'})
        self.helper_installed.return_value = True
        self.override_enabled.return_value = True
        plan = self.inspect()
        self.assertTrue(plan['helper'])
        self.assertTrue(plan['add_helper'])
        self.assertEqual(plan['integrations'], [])
        self.assertFalse(plan['install_error'])
        self.assertFalse(plan['reinstall'])

    def test_repair_only_existing_damaged_integrations_and_respect_session(self):
        self.inv.update({pkg.CORE: TARGET, 'bash': '5', pkg.SESSION: '1'})
        self.helper_installed.return_value = True
        self._intact.side_effect = lambda version, name=pkg.CORE: name == pkg.CORE
        self.assertEqual(self.inspect()['repair_integrations'], [])
        self.inv.update(pkg.VERSIONS)
        self.assertEqual(self.inspect()['repair_integrations'], [pkg.STEAM, pkg.GAMESCOPE])
        self._gamescope_supported.assert_called_with(repairing=True)
        self._gamescope_supported.return_value = False
        self.assertEqual(self.inspect()['repair_integrations'], [pkg.STEAM])
        self._configuration.return_value['IgnorePkg'] = pkg.STEAM
        self.assertEqual(self.inspect()['repair_integrations'], [])
        self._configuration.return_value['IgnorePkg'] = ''
        self.inv[pkg.STEAM] = '9-1'
        self.assertEqual(self.inspect()['repair_integrations'], [])

    def test_existing_mapping_upgrade_only_for_reviewed_packages_and_policy(self):
        self.inv.update({pkg.CORE: TARGET, 'bash': '5', pkg.TMR: pkg.VERSIONS[pkg.TMR]})
        self.helper_installed.return_value = True
        self.assertFalse(self.inspect()['upgrade_steam'])
        for previous in ('0.1.0.alpha1-1', '0.1.0.alpha2-1', '0.1.0.alpha3-1',
                         '0.1.0.alpha3-2', '0.1.0.alpha3-3'):
            self.inv[pkg.STEAM] = previous
            result = self.inspect()
            self.assertTrue(result['upgrade_steam'])
            self.assertFalse(result['repair_integrations'] or result['reinstall'])
            self.assertNotIn('gamescope_on', result['integrations'])
        self.version_compare.return_value = 1
        self.assertFalse(self.inspect()['upgrade_steam'])
        self.version_compare.return_value = -1
        for key in ('HoldPkg', 'IgnorePkg'):
            self._configuration.return_value[key] = 'gamesir-native-ste*'
            self.assertFalse(self.inspect()['upgrade_steam'])
            self._configuration.return_value[key] = ''
        self._conf.return_value = ['PackageRequired']
        self.assertFalse(self.inspect()['upgrade_steam'])
        self._conf.return_value = []
        self._intact.side_effect = lambda version, name=pkg.CORE: name != pkg.STEAM
        self.assertFalse(self.inspect()['upgrade_steam'])
        self.assertEqual(self.inspect()['repair_integrations'], [pkg.STEAM])
        self._intact.side_effect = None
        for version in (pkg.VERSIONS[pkg.STEAM], '0.1.0.alpha3-5', '9-1'):
            self.inv[pkg.STEAM] = version
            self.assertFalse(self.inspect()['upgrade_steam'])

    def test_only_steam_is_staged_on_current_driver_and_only_while_still_eligible(self):
        self.inv.update({pkg.CORE: TARGET, 'bash': '5', pkg.TMR: pkg.VERSIONS[pkg.TMR],
                         pkg.STEAM: '0.1.0.alpha3-3', pkg.GAMESCOPE: pkg.VERSIONS[pkg.GAMESCOPE], pkg.SESSION: '1'})
        self.helper_installed.return_value = True
        self.db.side_effect = None
        plan = self.inspect()
        self.assertTrue(plan['upgrade_steam'])
        self.assertFalse(plan['reinstall'] or plan['add_helper'] or plan['repair_integrations'] or plan['dependencies'])
        phases = []
        with (tempfile.TemporaryDirectory() as cache,
              patch.object(pkg.os, 'geteuid', return_value=0),
              patch.object(pkg, 'protected', return_value=Path(cache)),
              patch.object(pkg, 'archive_bytes', return_value=('steam.pkg.tar.zst', b'mapping')) as archives,
              patch.object(pkg, '_commit') as commit):
            pkg.apply_packages('repair', KERNEL, TARGET, self.inv, GUARDS, plan, None, phases.append)
            self.assertEqual(phases, ['repairing'])
            archives.assert_called_once_with(pkg.STEAM)
            self.assertEqual(commit.call_args.args[2:6], ({pkg.STEAM: pkg.VERSIONS[pkg.STEAM]}, [], {}, None))
            self.assertIsNone(commit.call_args.kwargs['handover'])
            self._intact.assert_any_call(pkg.VERSIONS[pkg.STEAM], pkg.STEAM)
            for replacement in (None, pkg.VERSIONS[pkg.STEAM], '0.1.0.alpha3-5'):
                changed = self.inv.copy()
                changed.pop(pkg.STEAM)
                if replacement is not None:
                    changed[pkg.STEAM] = replacement
                with self.assertRaisesRegex(BackendError, 'host_changed'):
                    pkg.apply_packages('repair', KERNEL, TARGET, changed, GUARDS, plan, None, phases.append)
            self.assertEqual(commit.call_count, 1)

    def test_existing_steam_upgrade_shares_verified_26_transaction_and_keeps_gamescope(self):
        self.inv.update({pkg.CORE: pkg.PUBLIC_26, 'bash': '5', pkg.TMR: pkg.VERSIONS[pkg.TMR],
                         pkg.STEAM: '0.1.0.alpha2-1', pkg.GAMESCOPE: pkg.VERSIONS[pkg.GAMESCOPE], pkg.SESSION: '1'})
        self.helper_installed.return_value = True
        self.db.side_effect = None
        with (tempfile.TemporaryDirectory() as cache,
              patch.object(pkg.os, 'geteuid', return_value=0),
              patch.object(pkg, 'protected', return_value=Path(cache)),
              patch.object(pkg, '_verified_previous', return_value=True),
              patch.object(pkg, 'archive_bytes', return_value=('steam.pkg.tar.zst', b'mapping')) as archives,
              patch.object(pkg, '_commit') as commit,
              patch.object(pkg, '_matches_mtree', return_value=True) as matches):
            plan = self.inspect()
            self.assertTrue(plan['verified_previous'] and plan['upgrade_steam'])
            self.assertFalse(plan['repair_integrations'] or plan['remove_error'] or plan['install_error'])
            pkg.apply_packages('repair', KERNEL, TARGET, self.inv, GUARDS, plan, b'new', Mock())
            archives.assert_called_once_with(pkg.STEAM)
            self.assertEqual(commit.call_args.args[2:4], ({pkg.CORE: TARGET, pkg.STEAM: pkg.VERSIONS[pkg.STEAM]}, []))
            matches.assert_called_once_with(TARGET, pkg.TARGET_MTREE)
            self._intact.assert_any_call(pkg.VERSIONS[pkg.STEAM], pkg.STEAM)

    def test_integrations_never_cascade_or_install_a_session(self):
        self.inv.update({pkg.CORE: TARGET, pkg.TMR: pkg.VERSIONS[pkg.TMR]})
        self.helper_installed.return_value = True
        self.assertEqual(self.inspect()['integrations'], [])
        self.inv['bash'] = '5'
        self.assertEqual(self.inspect()['integrations'], ['steam_on'])
        self._conf.return_value = ['PackageRequired']
        self.assertEqual(self.inspect()['integrations'], [])
        self._conf.return_value = []
        self.inv[pkg.STEAM] = pkg.VERSIONS[pkg.STEAM]
        self.assertEqual(self.inspect()['integrations'], ['steam_off'])
        self.inv[pkg.SESSION] = '1'
        self._gamescope_supported.return_value = False
        self.assertEqual(self.inspect()['integrations'], ['steam_off'])
        self._gamescope_supported.return_value = True
        self.assertEqual(self.inspect()['integrations'], ['steam_off', 'gamescope_on'])
        self.inv[pkg.GAMESCOPE] = pkg.VERSIONS[pkg.GAMESCOPE]
        self.assertEqual(self.inspect()['integrations'], ['gamescope_off'])
        self._configuration.return_value['HoldPkg'] = pkg.GAMESCOPE
        self.assertEqual(self.inspect()['integrations'], [])
        self._configuration.return_value['HoldPkg'] = ''
        self.inv[pkg.GAMESCOPE] = '9-1'
        self.assertEqual(self.inspect()['integrations'], [])

    def test_busy_or_untrusted_local_signing_policy_cannot_be_bypassed(self):
        self.lock.return_value = True
        self.assertEqual(self.inspect()['install_error'], 'package_database_locked')
        self._configuration.assert_not_called()
        self.lock.return_value = False
        self._conf.return_value = ['PackageRequired', 'PackageTrustedOnly']
        self.assertEqual(self.inspect()['install_error'], 'verification_failed')
        self._conf.side_effect = lambda option: [] if option == 'LocalFileSigLevel' else ['PackageRequired']
        self.assertEqual(self.inspect()['install_error'], 'verification_failed')
        self.db.assert_not_called()


class Evidence(unittest.TestCase):
    def test_gamescope_vendor_contract_and_system_overrides(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            unit = root / 'steam-launcher.service'
            launcher = root / 'steam-launcher'
            config = '[Service]\nType=exec\nExecStart=/usr/lib/steamos/steam-launcher\n'
            vendor = root / 'etc'
            vendor.mkdir()
            launcher.touch(0o755)
            with (patch.object(pkg, 'LAUNCH_UNIT', unit), patch.object(pkg, 'LAUNCHER', launcher),
                  patch.object(pkg, 'UNIT_DIRS', (vendor,)), patch.object(pkg, 'protected'),
                  patch.object(pkg, 'command', return_value=pkg.SESSION) as owner):
                for bad in (config.rstrip() + ' --new-option', config.replace('exec', 'simple'),
                            config.replace('steam-launcher', 'custom'), config + 'ExecStart=\n'):
                    unit.write_text(bad)
                    self.assertFalse(pkg._gamescope_supported())
                unit.write_text(config)
                self.assertTrue(pkg._gamescope_supported())
                owner.return_value = 'unreviewed'
                self.assertFalse(pkg._gamescope_supported())
                owner.return_value = pkg.SESSION
                launcher.chmod(0o644)
                self.assertFalse(pkg._gamescope_supported())
                launcher.chmod(0o755)
                folder = vendor / 'steam-launcher.service.d'
                folder.mkdir()
                (folder / 'local.conf').touch()
                self.assertFalse(pkg._gamescope_supported())

    def test_kernel_variant_package_owner_and_exact_headers(self):
        with tempfile.TemporaryDirectory() as work:
            for name in ('linux-zen', 'linux-cachyos', 'linux-cachyos-lts'):
                with self.subTest(name=name):
                    release = '7.0-1-' + name
                    root = Path(work) / release
                    base = root / 'pkgbase'
                    root.mkdir()
                    base.write_text(name)
                    headers = name + '-headers'
                    inv = {name: KVERSION}
                    with patch.object(pkg, 'Path', return_value=Path(work)), \
                            patch.object(pkg, 'protected', side_effect=lambda p, **kw: p), \
                            patch.object(pkg, 'command') as owner:
                        owner.return_value = name
                        self.assertEqual(pkg._header(release, inv), (headers, KVERSION))
                        inv[headers] = '7.4-1'
                        with self.assertRaisesRegex(BackendError, 'system_update_required'):
                            pkg._header(release, inv)
                        inv[headers] = KVERSION
                        for path in ('Makefile', 'Module.symvers', 'include/config/auto.conf',
                                     'include/generated/compile.h', 'include/generated/utsrelease.h'):
                            target = root / 'build' / path
                            target.parent.mkdir(parents=True, exist_ok=True)
                            target.write_text('fixture')
                        target.write_text(f'#define UTS_RELEASE "{release}"\n')
                        owner.side_effect = [name, headers]
                        self.assertEqual(pkg._header(release, inv), (None, None))
                        owner.side_effect = None
                        owner.return_value = 'foreign'
                        with self.assertRaisesRegex(BackendError, 'missing_headers'):
                            pkg._header(release, inv)

    def test_mirror_selection_and_signature_enforcement(self):
        levels = ['PackageRequired', 'PackageTrustedOnly', 'DatabaseRequired', 'DatabaseTrustedOnly']
        conf = {'CacheDir': ['/var/cache/pacman/pkg/'], 'GPGDir': ['/etc/pacman.d/gnupg/'],
                'DownloadUser': ['alpm'], 'SigLevel': levels, 'Usage': ['All'],
                'Server': ['file:///tmp/redirect', 'http://example.test/unsafe',
                           'https://example.test/$repo', 'https://example.test/core/os/x86_64']}
        rows = {'dkms': ('core', '3-1', SHA)}
        with patch.object(pkg, 'protected'), patch.object(pkg, '_conf',
                side_effect=lambda option, repo=None: conf[option]):
            self.assertEqual(pkg._repositories(rows), {'core': (['https://example.test/core/os/x86_64'], False)})
            with patch.dict(conf, {'DownloadUser': []}):
                self.assertEqual(pkg._repositories(rows), {'core': (['https://example.test/core/os/x86_64'], False)})
            for field, value in (('SigLevel', ['PackageOptional']), ('SigLevel', levels + ['PackageTrustAll']),
                                 ('Usage', ['Search']),
                                 ('DownloadUser', ['root']), ('Server', ['http://example.test/'])):
                with self.subTest(field=field), patch.dict(conf, {field: value}):
                    with self.assertRaisesRegex(BackendError, 'missing_dependencies'):
                        pkg._repositories(rows)

    def test_previous_inventory_must_match_local_package_and_all_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            mtree = Path(tmp) / 'mtree'
            mtree.write_bytes(b'local metadata')
            actual = hashlib.sha256(mtree.read_bytes()).hexdigest()
            with (patch.object(pkg, 'protected', return_value=mtree) as protect,
                  patch.object(pkg, 'PREVIOUS_MTREE', actual),
                  patch.object(pkg, '_intact', return_value=True) as intact):
                self.assertTrue(pkg._verified_previous())
                protect.assert_called_once_with(pkg.DATABASE / 'local' / (pkg.CORE + '-' + PREVIOUS) / 'mtree')
                intact.assert_called_once_with(PREVIOUS)
                intact.return_value = False
                self.assertFalse(pkg._verified_previous())
                intact.reset_mock()
                mtree.write_bytes(b'unknown build')
                self.assertFalse(pkg._verified_previous())
                intact.assert_not_called()

    def test_local_activation_hook_and_helper_require_extra_ownership_and_hash_checks(self):
        handovers = pkg.HANDOVER_PREDECESSORS
        for version in (pkg.LEGACY, PREVIOUS, *handovers, TARGET):
            with (patch.object(pkg.SystemPackages, 'attest_core_guard') as attest,
                  patch.object(pkg.os.path, 'lexists', return_value=False)):
                pkg._check_guards(CONFIG, GUARDS, version)
                checked = dict(attest.call_args.args[1].guards)
                activation = TARGET_ACTIVATION_FILES if version in (pkg.LOCAL_39, pkg.LOCAL_40, pkg.LOCAL_41, pkg.LOCAL_42, pkg.LOCAL_43, TARGET) else ACTIVATION_FILES
                self.assertTrue(activation.items() <= checked.items())
                self.assertEqual(checked, GUARDS[version])
                direct = (pkg.PUBLIC_35, pkg.PUBLIC_36, pkg.PUBLIC_37, pkg.PUBLIC_38)
                self.assertEqual(checked == GUARDS[pkg.PUBLIC_25], version in handovers and version not in (*direct, pkg.LOCAL_39, pkg.LOCAL_40, pkg.LOCAL_41, pkg.LOCAL_42, pkg.LOCAL_43))
                self.assertEqual(checked == GUARDS[pkg.PUBLIC_38], version in direct)
                self.assertEqual(checked == GUARDS[pkg.LOCAL_39], version == pkg.LOCAL_39)
                self.assertEqual(checked == GUARDS[TARGET], version in (pkg.LOCAL_40, pkg.LOCAL_41, pkg.LOCAL_42, pkg.LOCAL_43, TARGET))
                self.assertEqual(len(checked), 5)
                for name in activation:
                    forged = dict(GUARDS[version])
                    forged[name] = '0' * 64
                    with self.assertRaisesRegex(BackendError, 'package_changed'):
                        pkg._check_guards(CONFIG, {version: forged}, version)
                with self.assertRaisesRegex(BackendError, 'package_changed'):
                    pkg._check_guards(CONFIG, {version: GUARDS['0.1.0.alpha3-20.2']}, version)
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / '99-gamesir-native-first-install.hook').touch()
            with patch.object(pkg.SystemPackages, 'attest_core_guard'):
                for version in (None, '0.1.0.alpha3-20.2', PREVIOUS, TARGET):
                    with self.assertRaisesRegex(BackendError, 'runtime_conflict'):
                        pkg._check_guards(dict(CONFIG, hooks=[tmp]), GUARDS, version)

    def test_public_25_requires_its_own_mtree_and_intact_payload(self):
        with (patch.object(pkg, '_matches_mtree', return_value=True) as matches,
              patch.object(pkg, '_intact', return_value=True) as intact):
            self.assertTrue(pkg._verified_previous(pkg.PUBLIC_25))
            matches.assert_called_once_with(pkg.PUBLIC_25, pkg.PUBLIC_25_MTREE)
            self.assertNotIn(pkg.PUBLIC_25_MTREE, (pkg.LEGACY_MTREE, pkg.PREVIOUS_MTREE, pkg.TARGET_MTREE))
            self.assertFalse(pkg._verified_previous(TARGET))
            intact.return_value = False
            self.assertFalse(pkg._verified_previous(pkg.PUBLIC_25))
            intact.reset_mock()
            matches.return_value = False
            self.assertFalse(pkg._verified_previous(pkg.PUBLIC_25))
            intact.assert_not_called()

    def test_26_keeps_the_published_mtree(self):
        with (patch.object(pkg, '_matches_mtree', return_value=True) as matches,
              patch.object(pkg, '_intact', return_value=True) as intact):
            self.assertTrue(pkg._verified_previous(pkg.PUBLIC_26))
            matches.assert_called_once_with(pkg.PUBLIC_26,
                'e34a29e40c650583f78d562b0f4fc964707a76dc6c612f71d02f5e6cc9adf8fb')
            intact.return_value = False
            self.assertFalse(pkg._verified_previous(pkg.PUBLIC_26))
            intact.reset_mock()
            matches.return_value = False
            self.assertFalse(pkg._verified_previous(pkg.PUBLIC_26))
            intact.assert_not_called()

    def test_recent_builds_keep_distinct_mtrees_for_attested_upgrades(self):
        for version, digest in (
                (pkg.LOCAL_27, 'dee3b8f61ab28a0dedcbc1cea8784a43a6c10fa5355c0b3a3cc19aec4e6c584a'),
                (pkg.PUBLIC_28, 'b1da8918708ce5106bdb24c179141560629295c6e3991f5bb07b9d887403df4b'),
                (pkg.LOCAL_29, 'dc902fbdf7278ea83e9ee655ca1fe5fa7cc81d3c913bfc4e21e54d2d35551624'),
                (pkg.PUBLIC_30, '2a19e2bf8455bf7964802883d1feb9fc9fe63ff0915875806331708a625219a6'),
                (pkg.PUBLIC_31, '479d45c512104224932295519095049ecdba54ac550977d0aa6eb443b89a5416'),
                (pkg.PUBLIC_32, 'c2b57ad2dd36655bc36dc7783abeea4e0f5699de85e861e80c9ea2bfa319b504'),
                (pkg.LOCAL_33, '408e96e1a7598297f72aca5f62540cb8737429f1e46ce80c6851bf0f7362e849'),
                (pkg.LOCAL_34, '30d2e90ed321654682132853eafcba87cd3a399cfd71423d2eca0f1cf9bcfcb6'),
                (pkg.PUBLIC_35, '75c2422e0a2a75c67793747015c47827c02e5a2c2fea03b16c1d383be99cd554'),
                (pkg.PUBLIC_37, '1e010cedea802e709784e66059c7d6e5dad85eb12085856a5da61e0910d6ced7'),
                (pkg.LOCAL_43, 'bfd4a24178f461f893671cc3d7ebbddbc7e29919f4783d244df41cb15e1e295a'),
                (pkg.LOCAL_42, '3ce5230df6141049d60168a29b15f14426886a2bba12bd6a45f824cb35735a58'),
                (pkg.LOCAL_41, '967e346315f652200cde0ba2bb1676113e046ecb2adb9da959881ff1d7f5ed34'),
                (pkg.LOCAL_40, '338dcc7e01e55b6a7237ab8c8c91b09ef9e227f499fbaa3af88d13261a098530'),
                (pkg.LOCAL_39, '5f1886d5e746ea5e76034a268ed4c83ceb81e483a2743da0f33a71f039b65fe3'),
                (pkg.PUBLIC_38, '3ce924adf0413f750e9618f2840a883114ab6f22673ba369d3ac53f3fd0fe7dd'),
                (pkg.PUBLIC_36, 'd309d47295c7314c2345f808c88220e01d4bcd07750f88ab4b8786b324fd79fd')):
            with (patch.object(pkg, '_matches_mtree', return_value=True) as matches,
                  patch.object(pkg, '_intact', return_value=True) as intact):
                self.assertTrue(pkg._verified_previous(version))
                matches.assert_called_once_with(version, digest)
                self.assertNotEqual(digest, pkg.TARGET_MTREE)
                intact.return_value = False
                self.assertFalse(pkg._verified_previous(version))
                intact.reset_mock()
                matches.return_value = False
                self.assertFalse(pkg._verified_previous(version))
                intact.assert_not_called()

    def test_package_integrity_requires_complete_check_and_trusted_metadata(self):
        with patch.object(pkg, 'protected') as protect, patch.object(pkg, 'command') as run:
            for count in (0, 5):
                run.return_value = f'{pkg.CORE}: 210 total files, {count} altered files'
                self.assertEqual(pkg._intact(TARGET), count == 0)
            run.return_value = ''
            with self.assertRaisesRegex(BackendError, 'package_changed'):
                pkg._intact(TARGET)
            protect.side_effect = FileNotFoundError
            with self.assertRaises(FileNotFoundError):
                pkg._intact(TARGET)


class PrivateAlpm(unittest.TestCase):
    """No root, system database, system hooks, network, devices or activation."""
    @classmethod
    def setUpClass(cls):
        if not Path('/usr/include/alpm.h').is_file() or not Path('/usr/bin/cc').is_file():
            raise unittest.SkipTest('Optional libalpm development files absent')
        cls.temp = tempfile.TemporaryDirectory()
        cls.library = Path(cls.temp.name) / 'alpm_bridge.so'
        subprocess.run(['/usr/bin/cc', '-std=c11', '-Wall', '-Wextra', '-Werror', '-fPIC', '-shared',
                        '-Wl,-z,relro,-z,now', str(ROOT / 'tools/control_center/alpm_bridge.c'),
                        '-o', str(cls.library), '-lalpm'], check=True, capture_output=True)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.root = Path(self.stack.enter_context(tempfile.TemporaryDirectory(dir=self.temp.name)))
        self.database = self.root / 'db'
        hooks = self.root / 'hooks'
        for path in (hooks, self.database):
            path.mkdir()
        self.config = dict(CONFIG, hooks=[str(hooks)])
        self.marker = Path('usr/share/desktop-offline-fixture/marker')

    def locked(self):
        db = pkg.DesktopAlpm(self.library, str(self.root) + '/', self.database, self.config, {})
        self.stack.callback(db.close)
        db.acquire()
        return db

    def archive(self, marker, *, name=pkg.CORE, version=TARGET, dependencies=''):
        package = self.root / f'fixture-{marker}.pkg.tar.gz'
        with tarfile.open(package, 'w:gz') as archive:
            info = f'pkgname = {name}\npkgver = {version}\narch = x86_64\n{dependencies}'
            target = self.marker if name == pkg.CORE else self.marker.with_name('dependency')
            for path, data in [('.PKGINFO', info), (str(target), marker)]:
                member = tarfile.TarInfo(path)
                member.size, member.mode = len(data), 0o644
                archive.addfile(member, io.BytesIO(data.encode()))
        return package

    def repository(self, signature):
        # Offline, no mirrors or production keyring. The fixture mimics a
        # locally cached dependency. The bogus signature must fail at commit.
        blob = self.archive('dkms', name='dkms', version='3-1')
        sha = hashlib.sha256(blob.read_bytes()).hexdigest()
        fields = dict(FILENAME=blob.name, NAME='dkms', VERSION='3-1', SHA256SUM=sha,
                      ARCH='x86_64', CSIZE=blob.stat().st_size, ISIZE=4)
        if signature:
            fields['PGPSIG'] = signature
        desc = ''.join(f'%{key}%\n{value}\n\n' for key, value in fields.items()).encode()
        (self.database / 'sync').mkdir()
        with tarfile.open(self.database / 'sync/core.db', 'w:gz') as archive:
            item = tarfile.TarInfo('dkms-3-1/desc')
            item.size = len(desc)
            archive.addfile(item, io.BytesIO(desc))
        keyring = self.root / 'keyring'
        keyring.mkdir(mode=0o700)
        db = pkg.DesktopAlpm(self.library, str(self.root) + '/', self.database, self.config, {})
        self.stack.callback(db.close)
        db.call('option', b'GPGDir', os.fsencode(keyring))
        db.call('option', b'CacheDir', os.fsencode(self.root))
        db.call('repo', b'core', 1)
        db.acquire()
        return db, sha

    def test_missing_signature_fails_before_preparing(self):
        db, sha = self.repository('')
        with self.assertRaisesRegex(BackendError, 'alpm_dependency_failed'):
            db.call('dependency', b'core', b'dkms', b'3-1', sha.encode())
        self.assertEqual(db.rows(1), ())

    def test_invalid_cached_dependency_blocks_both_packages_in_same_transaction(self):
        db, sha = self.repository('ZmFrZQ==')
        for version, digest in ((b'4-1', sha), (b'3-1', SHA)):
            with self.assertRaisesRegex(BackendError, 'alpm_dependency_failed'):
                db.call('dependency', b'core', b'dkms', version, digest.encode())
        core = self.archive('driver', dependencies='depend = dkms\n')
        progress = Mock()
        with self.assertRaisesRegex(BackendError, 'alpm_commit_failed'):
            pkg._commit(db, {}, {'dkms': '3-1', pkg.CORE: TARGET}, [],
                        {'dkms': ('core', '3-1', sha)}, core, progress)
        progress.assert_called_once_with('building')
        self.assertEqual(db.rows(), ())
        self.assertFalse((self.root / self.marker.parent).exists())

    def test_only_new_dependencies_receive_dependency_reason(self):
        # Substitute a local, inert test package for the signed network source.
        # Everything from ALPM prepare through persisted package reasons is real.
        core = self.archive('driver', dependencies='depend = dkms\n')
        dependency = self.archive('dkms', name='dkms', version='3-1')
        db = self.locked()
        call = db.call
        def private_source(phase, *args):
            if phase == 'dependency':
                return call('add', os.fsencode(dependency))
            return call(phase, *args)
        with patch.object(db, 'call', side_effect=private_source):
            pkg._commit(db, {}, {'dkms': '3-1', pkg.CORE: TARGET}, [],
                        {'dkms': ('core', '3-1', SHA)}, core, Mock())
        db.close()
        local = self.database / 'local'
        self.assertIn('%REASON%\n1\n', (local / 'dkms-3-1/desc').read_text())
        self.assertNotIn('%REASON%\n1\n', (local / f'{pkg.CORE}-{TARGET}/desc').read_text())
        db = self.locked()
        call = db.call
        with patch.object(db, 'call', side_effect=private_source) as calls:
            pkg._commit(db, dict(db.rows()), {'dkms': '3-1'}, [], {'dkms': ('core', '3-1', SHA)}, None, Mock())
            self.assertNotIn('as_dependency', [c.args[0] for c in calls.call_args_list])

    def test_only_native_retrieval_error_becomes_offline(self):
        db = self.locked()
        with patch.object(pkg.Alpm, 'commit', side_effect=BackendError('alpm_commit_failed')):
            with self.assertRaisesRegex(BackendError, 'alpm_commit_failed'):
                db.commit()
            with patch.object(db.lib, 'gs_alpm_download_failed', return_value=1):
                with self.assertRaisesRegex(BackendError, 'offline'):
                    db.commit()

    def test_upgrade_23_to_24_preserves_existing_helper_in_private_database(self):
        db = self.locked()
        helper = self.archive('helper', name=pkg.TMR, version=pkg.VERSIONS[pkg.TMR],
                              dependencies=f'depend = {pkg.CORE}>=0.1.0.alpha3-20\n')
        before = {pkg.CORE: PREVIOUS, pkg.TMR: pkg.VERSIONS[pkg.TMR]}
        pkg._commit(db, {}, before, [], {}, self.archive('old', version=PREVIOUS), Mock(), extra=[helper])
        db.close()
        db = self.locked()
        self.assertEqual(dict(db.rows()), before)
        progress = Mock()
        def verify_handover():
            self.assertEqual(dict(db.rows()), before)
            self.assertEqual(dict(db.rows(1)), {pkg.CORE: TARGET})
            self.assertEqual((self.root / self.marker).read_text(), 'old')
            return True

        self.assertEqual(pkg._commit(db, before, {pkg.CORE: TARGET}, [], {}, self.archive('pending'),
                                    progress, handover=verify_handover), 'scheduled')
        progress.assert_not_called()
        db.close()
        db = self.locked()
        self.assertEqual(dict(db.rows()), before)
        self.assertEqual((self.root / self.marker).read_text(), 'old')
        pkg._commit(db, before, {pkg.CORE: TARGET}, [], {}, self.archive('new'), progress)
        progress.assert_called_once_with('building')
        self.assertEqual(dict(db.rows()), {**before, pkg.CORE: TARGET})
        self.assertEqual((self.root / self.marker).read_text(), 'new')
        self.assertEqual((self.root / self.marker.with_name('dependency')).read_text(), 'helper')
        db.close()

    def test_install_reinstall_remove_lock_and_no_extra_files(self):
        db = self.locked()
        with self.assertRaises(BackendError):
            self.locked()
        expected = {pkg.CORE: TARGET}
        pkg._commit(db, {}, expected, [], {}, self.archive('first'), Mock())
        self.assertEqual((self.root / self.marker).read_text(), 'first')
        db.close()
        db = self.locked()
        pkg._commit(db, expected, expected, [], {}, self.archive('restored'), Mock())
        self.assertEqual((self.root / self.marker).read_text(), 'restored')
        db.close()
        db = self.locked()
        pkg._commit(db, expected, {}, [pkg.CORE], {}, None, Mock())
        self.assertFalse((self.root / self.marker).exists())
        db.close()
        self.assertFalse((self.database / 'db.lck').exists())

    def test_worker_staging_and_recheck_under_real_private_lock(self):
        native = pkg.DesktopAlpm
        phases = []
        def private_db(library, root, database, config, repos):
            self.assertEqual(database, self.database)
            self.assertEqual(repos, {})
            archives = list(self.root.glob('gamesir-*/*.pkg.tar.gz'))
            self.assertEqual(len(archives), 2)
            for archive in archives:
                self.assertEqual(archive.stat().st_mode & 0o777, 0o600)
                self.assertEqual(archive.parent.stat().st_mode & 0o777, 0o700)
            return native(self.library, str(self.root) + '/', self.database, self.config, {})

        payload = self.archive('trial').read_bytes()
        helper = self.archive('tmr', name=pkg.TMR, version=pkg.VERSIONS[pkg.TMR],
                              dependencies=f'depend = {pkg.CORE}>=0.1.0.alpha3-20\n').read_bytes()
        for name, value in (('DATABASE', self.database), ('DesktopAlpm', private_db),
                            ('DEPENDENCIES', ()), ('protected', Mock(return_value=self.root)),
                            ('archive_bytes', Mock(return_value=('tmr.pkg.tar.gz', helper))),
                            ('helper_installed', lambda inv: pkg.TMR in inv), ('override_enabled', lambda: None),
                            ('_check_guards', Mock()), ('_configuration', Mock(return_value=self.config)),
                            ('_motion_conflict', Mock(return_value=False)),
                            ('_header', Mock(return_value=(None, None))), ('_intact', Mock(return_value=True)),
                            ('_conf', Mock(return_value=['PackageOptional']))):
            self.stack.enter_context(patch.object(pkg, name, value))
        self.stack.enter_context(patch.object(pkg.os, 'geteuid', return_value=0))
        args = (KERNEL, TARGET, {}, GUARDS)
        plan = pkg.inspect_packages(*args)
        changed = dict(self.config, IgnorePkg=pkg.CORE)
        pkg._configuration.side_effect = lambda: changed if (self.database / 'db.lck').exists() else self.config
        with self.assertRaisesRegex(BackendError, 'host_changed'):
            pkg.apply_packages('install', *args, plan, payload, phases.append)
        self.assertFalse((self.root / self.marker).exists())
        self.assertFalse(list(self.root.glob('gamesir-*')))
        self.assertFalse((self.database / 'db.lck').exists())
        pkg._configuration.side_effect = None
        phases.clear()
        pkg.apply_packages('install', *args, plan, payload, phases.append)
        self.assertEqual(phases, ['installing', 'building'])
        self.assertEqual((self.root / self.marker).read_text(), 'trial')
        self.assertEqual((self.root / self.marker.with_name('dependency')).read_text(), 'tmr')
        self.assertFalse(list(self.root.glob('gamesir-*')))
        self.assertFalse((self.database / 'db.lck').exists())

    def test_wrong_version_in_actual_package_cannot_commit(self):
        db = self.locked()
        with self.assertRaisesRegex(BackendError, 'host_changed'):
            pkg._commit(db, {}, {pkg.CORE: '2-1'}, [], {}, self.archive('bad'), Mock())
        self.assertFalse((self.root / self.marker).exists())
        self.assertEqual(db.rows(), ())

    def test_unregistered_repository_not_accepted(self):
        db = self.locked()
        with self.assertRaisesRegex(BackendError, 'alpm_dependency_failed'):
            pkg._commit(db, {}, {'dkms': '3-1'}, [], {'dkms': ('core', '3-1', SHA)}, None, Mock())
        self.assertEqual(db.rows(), ())


if __name__ == '__main__':
    unittest.main()
