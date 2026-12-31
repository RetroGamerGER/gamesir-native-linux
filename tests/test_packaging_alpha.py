#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Package/filesystem and uninstall-state tests. No service, DKMS or device calls."""
import importlib.util
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import tarfile
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


package = module('alpha_package', ROOT / 'scripts/package_alpha.py')
remove = module('alpha_remove', ROOT / 'packaging/prepare_remove.py')
activation = module('alpha_activation', ROOT / 'packaging/activate_first_install.py')


class FakeHost(remove.Host):
    def __init__(self, *, active='active', loaded=True, refs=0, bindings=(),
                 release_fail=False, unload_fail=False, rebound=False,
                 pending=False, release_keeps_pending=False, pending_after_stop=False,
                 initial_status=None, stopped_status=None):
        self.active, self.loaded, self.refs = active, loaded, refs
        self.bindings = list(bindings)
        self.release_fail, self.unload_fail, self.rebound = release_fail, unload_fail, rebound
        self.pending, self.release_keeps_pending = pending, release_keeps_pending
        self.pending_after_stop = pending_after_stop
        self.status = {'LoadState': 'loaded', 'ActiveState': active,
                       'SubState': {'active': 'running', 'inactive': 'dead',
                                    'failed': 'failed'}.get(active, 'start'),
                       'MainPID': 123 if active == 'active' else 0, 'ControlPID': 0,
                       'Result': 'success', 'ExecMainCode': 0, 'ExecMainStatus': 0,
                       'ExecMainStartTimestampMonotonic': 0,
                       'ExecMainExitTimestampMonotonic': 0}
        self.status.update(initial_status or {})
        self.stopped_status = stopped_status or {}
        self.calls = []

    def run(self, argv, **_kwargs):
        self.calls.append(tuple(argv))
        if argv[1] == 'show':
            return subprocess.CompletedProcess(argv, 0, '\n'.join(
                f'{key}={value}' for key, value in self.status.items()) + '\n', '')
        if argv[0] == '/usr/bin/gamesir-native':
            if self.release_fail:
                raise remove.RemovalBlocked('simulated return failure')
            self.bindings = []
            if not self.release_keeps_pending:
                self.pending = False
        elif argv[1] == 'stop':
            self.active = 'inactive'
            self.status.update(ActiveState='inactive', SubState='dead', MainPID=0, ControlPID=0)
            self.status.update(self.stopped_status)
            self.pending = self.pending_after_stop
            if self.rebound:
                self.bindings = ['2-3.4:1.0']
        elif argv[0] == '/usr/bin/rmmod':
            if self.unload_fail:
                raise remove.RemovalBlocked('simulated module busy')
            self.loaded = False
        return subprocess.CompletedProcess(argv, 0, '', '')

    def module_loaded(self):
        return self.loaded

    def check_direct_input(self):
        pass

    def motion_loaded(self):
        return False

    def native_bindings(self):
        return self.bindings

    def module_references(self):
        return self.refs

    def manager_present(self):
        return False

    def unresolved_ownership(self, *, allow_prior_boot=False):
        return self.pending


class PackageTests(unittest.TestCase):
    def test_missing_license_prevents_archive_and_staging_before_output(self):
        for missing in package.LICENSE_FILES:
            with self.subTest(missing=missing), tempfile.TemporaryDirectory(dir=ROOT / 'build') as tmp:
                tmp = Path(tmp)
                fixture = tmp / 'fixture'
                for relative in package.source_files():
                    if relative == missing:
                        continue
                    item = fixture / relative
                    item.parent.mkdir(parents=True, exist_ok=True)
                    item.write_bytes(b'')
                (fixture / 'packaging/VERSION').write_text(package.version() + '\n')
                archive_dest, staged_dest = tmp / 'archive', tmp / 'stage'
                with self.assertRaisesRegex(ValueError, re.escape(missing)):
                    package.source_archive(archive_dest, root=fixture)
                with self.assertRaisesRegex(ValueError, re.escape(missing)):
                    package.stage(staged_dest, tmp / 'unused-client', root=fixture)
                self.assertFalse(archive_dest.exists())
                self.assertFalse(staged_dest.exists())

    def test_package_version_matches_kernel_module_version(self):
        for module in ('gs_native_usb.c', 'gs8_motion.c'):
            source = (ROOT / 'kernel' / module).read_text()
            declared = re.findall(r'^\s*MODULE_VERSION\s*\(\s*"([^"\n]+)"\s*\)\s*;',
                                  source, re.MULTILINE)
            self.assertEqual(declared, [package.version()],
                             'The installed module must report exactly the packaged release version')

    def test_complete_removal_guide_lists_all_packages_in_dependency_order(self):
        guide = (ROOT / 'docs/INSTALLATION.md').read_text().split('## 7. Complete removal', 1)[1]
        removals = re.findall(r'^sudo pacman -R (gamesir-native-[a-z-]+)$', guide, re.M)
        checks = re.findall(r'^pacman -Q (gamesir-native-[a-z-]+)$', guide, re.M)
        expected = set()
        for recipe in (ROOT / 'packaging').glob('*/PKGBUILD.in'):
            text = recipe.read_text()
            name = re.search(r'^pkgname=(.+)$', text, re.M)[1]
            expected.add(name)
            deps = re.search(r'^depends=\((.*?)\)', text, re.M | re.S)[1]
            for dependency in re.findall(r'gamesir-native-[a-z-]+', deps):
                self.assertLess(removals.index(name), removals.index(dependency))
        self.assertCountEqual(removals, expected)
        self.assertCountEqual(checks, expected)

    def test_reproducible_allowlisted_archive(self):
        with tempfile.TemporaryDirectory(dir=ROOT / 'build') as tmp:
            first = package.source_archive(Path(tmp) / 'one')
            second = package.source_archive(Path(tmp) / 'two')
            self.assertEqual(first['sha256'], second['sha256'])
            with tarfile.open(first['archive']) as archive:
                names = archive.getnames()
                self.assertTrue(any(p.endswith('/kernel/Kbuild') for p in names))
                self.assertTrue(any(p.endswith('/src/gs_startup.c') for p in names))
                self.assertTrue(any(p.endswith('/include/uapi/gs_native.h') for p in names))
                self.assertTrue(any(p.endswith('/scripts/kernel_toolchain.py') for p in names))
                for doc in package.DOCUMENT_FILES:
                    self.assertIn(f'gamesir-native-{package.version()}/{doc}', names)
                for relative in package.LICENSE_FILES:
                    member = archive.getmember(f'gamesir-native-{package.version()}/{relative}')
                    self.assertEqual(archive.extractfile(member).read(),
                                     (ROOT / relative).read_bytes())
                    self.assertEqual(member.mode, 0o644)
                uapi = archive.extractfile(
                    f'gamesir-native-{package.version()}/include/uapi/gs_native.h').read()
                self.assertIn(b'SPDX-License-Identifier: GPL-2.0-only WITH Linux-syscall-note',
                              uapi)
                self.assertFalse(any('/build/' in p or '.pcap' in p or '.local/' in p for p in names))
                self.assertTrue(all(m.uid == m.gid == 0 for m in archive.getmembers()))
            text = (Path(tmp) / 'one/PKGBUILD').read_text()
            self.assertIn(first['sha256'], text)
            with self.assertRaises(ValueError):
                package.source_archive(Path(tmp) / 'one')

    def test_stage_includes_first_install_hook_without_activating(self):
        with tempfile.TemporaryDirectory(dir=ROOT / 'build') as tmp:
            tmp = Path(tmp)
            client = tmp / 'gsnative-ctl'
            subprocess.run(['cc', '-std=c11', '-Wall', '-Wextra', '-Werror', '-O2',
                            str(ROOT / 'tools/native/gsnative-ctl.c'), '-o', str(client)], check=True)
            subprocess.run([str(client), '--self-test'], check=True, capture_output=True)
            staged = tmp / 'dest'
            package.stage(staged, client)
            base = staged / f'usr/src/gamesir-native-{package.version()}'
            for relative in package.DKMS_SOURCE_FILES:
                with self.subTest(relative=relative):
                    self.assertEqual((base / relative).read_bytes(), (ROOT / relative).read_bytes())
            subprocess.run(['cc', '-std=c11', '-fsyntax-only', str(base / 'src/gs_protocol.c')],
                           check=True)
            self.assertEqual((base / 'scripts/kernel_toolchain.py').read_bytes(),
                             (ROOT / 'scripts/kernel_toolchain.py').read_bytes())
            for module in ('haptics_broker.py','gamesir_haptics.py','gamesir_mapping.py',
                           'g7_family.py', 'tmr_maintenance.py', 'tmr_native.py', 'profile_native.py',
                           'profile_service.py', 'g7_protocol.py', 'g7_fields.py'):
                self.assertTrue((staged / 'usr/lib/gamesir-native' / module).is_file())
            self.assertFalse((staged / 'usr/lib/gamesir-native/g7_device.py').exists())
            rule = staged / 'usr/lib/udev/rules.d/70-gamesir-native-sensors.rules'
            self.assertEqual(rule.read_bytes(), (ROOT / 'packaging/udev/70-gamesir-native-sensors.rules').read_bytes())
            self.assertFalse((staged / 'etc/modprobe.d').exists())
            vendor_wait = staged / 'usr/lib/modprobe.d/91-gamesir-native-receiver-wait.conf'
            self.assertEqual(vendor_wait.read_bytes(), (ROOT /
                'packaging/modprobe.d/91-gamesir-native-receiver-wait.conf').read_bytes())
            self.assertEqual(stat.S_IMODE(vendor_wait.stat().st_mode), 0o644)
            # Parse only the staged configuration: -c cannot load a module.
            parsed = subprocess.run(['/usr/bin/modprobe', '-c', '-C', str(vendor_wait)],
                                    capture_output=True, text=True, check=True)
            self.assertIn('options gs_native receiver_wait=1', parsed.stdout)
            self.assertNotIn('blacklist xpad', parsed.stdout)
            groups = (staged / 'usr/lib/sysusers.d/gamesir-native.conf').read_text()
            self.assertEqual([line for line in groups.splitlines() if line and not line.startswith('#')],
                             ['g gamesir-native-haptics -', 'g gamesir-native-profiles -'])
            self.assertEqual((staged / 'usr/share/licenses/gamesir-native-dkms/Deadband-MIT.txt').read_bytes(),
                             (ROOT / 'tools/control_center/Deadband-MIT.txt').read_bytes())
            dkms = (base / 'dkms.conf').read_text()
            self.assertNotIn('@VERSION@', dkms)
            for index, name in enumerate(('gs_native', 'gs8_motion')):
                self.assertIn(f'BUILT_MODULE_NAME[{index}]="{name}"', dkms)
                self.assertIn(f'BUILT_MODULE_LOCATION[{index}]="kernel"', dkms)
                self.assertIn(f'DEST_MODULE_LOCATION[{index}]="/updates/dkms"', dkms)
                self.assertIn(f'{name}.o', (base / 'kernel/Kbuild').read_text())
            for source, target in package.MOTION_FILES.items():
                self.assertEqual((staged / target).read_bytes(),
                                 (ROOT / 'experimental/gs8_motion' / source).read_bytes())
            motion_unit = (staged / 'usr/lib/systemd/system/gamesir-8k-motion@.service').read_text()
            self.assertIn('ConditionPathExists=/sys/module/gs_native', motion_unit)
            self.assertIn('PartOf=gamesir-native.service', motion_unit)
            self.assertIn('/usr/lib/gamesir-native/gs8_manage.py %i', motion_unit)
            self.assertNotIn('/usr/local/', motion_unit)
            self.assertNotIn('uaccess', (staged / 'usr/lib/udev/rules.d/70-gamesir-8k-motion.rules').read_text())
            self.assertIn('/scripts/kernel_toolchain.py', dkms)
            self.assertNotIn('LLVM=1', dkms)
            self.assertFalse((staged / 'etc').exists())
            self.assertFalse(any(staged.rglob('*.ko')))
            self.assertFalse(any(p.is_symlink() for p in staged.rglob('*')))
            docroot = staged / 'usr/share/doc/gamesir-native'
            for doc in package.DOCUMENT_FILES:
                self.assertEqual((docroot / doc).read_bytes(), (ROOT / doc).read_bytes())
            for relative in package.LICENSE_FILES:
                expected = (ROOT / relative).read_bytes()
                for distributed in (
                        base / relative,
                        docroot / relative,
                        staged / 'usr/share/licenses/gamesir-native-dkms' / Path(relative).name):
                    with self.subTest(license_path=distributed):
                        self.assertEqual(distributed.read_bytes(), expected)
                        self.assertEqual(stat.S_IMODE(distributed.stat().st_mode), 0o644)
            self.assertIn('docs/LICENSING.md', package.DOCUMENT_FILES)
            self.assertIn('tools/offline/docs/source-map.json', package.DOCUMENT_FILES)
            # The licensing report's local provenance/text references remain
            # usable in the installed documentation as well as the repository.
            licensing = docroot / 'docs/LICENSING.md'
            for link in re.findall(r'\]\(([^)]+)\)', licensing.read_text()):
                if not link.startswith(('https:', 'http:', '#')):
                    self.assertTrue((licensing.parent / link.split('#')[0]).is_file(), link)
            # Check links and screenshots in the installed guides, including
            # relative references from the gallery back to both READMEs.
            for name in ('README.md', 'README.de.md', 'MAINTENANCE.md', 'docs/SHOWCASE.md',
                         'docs/RELEASE_ALPHA_4.md', 'docs/RELEASE_ALPHA_3.md',
                         'docs/RELEASE_ALPHA_2.md', 'docs/COMPACT_ALPHA37.md',
                         'docs/RELEASE_ALPHA_1.md', 'docs/RELEASE_PRE_ALPHA_6.md',
                         'docs/COMPACT_UPDATES.md', 'docs/RELEASE_AUDIT.md'):
                guide = docroot / name
                for link in re.findall(r'\]\(([^)]+)\)', guide.read_text()):
                    if not link.startswith(('https:', 'http:', '#')):
                        self.assertTrue((guide.parent / link.split('#')[0]).is_file(), (name, link))
            hook = (staged / 'usr/share/libalpm/hooks/60-gamesir-native-release.hook').read_text()
            self.assertIn('AbortOnFail', hook)
            self.assertIn('When = PreTransaction', hook)
            hook_dir = staged / 'usr/share/libalpm/hooks'
            self.assertEqual(sorted(p.name for p in hook_dir.iterdir()), list(package.ALPM_HOOKS))
            install_hook = hook_dir / '99-gamesir-native-first-install.hook'
            self.assertEqual([s for s in install_hook.read_text().splitlines()
                              if s.startswith(('Operation', 'Type', 'Target', 'When', 'Exec'))],
                             ['Operation = Install', 'Type = Package', 'Target = gamesir-native-dkms',
                              'When = PostTransaction', 'Exec = /usr/bin/python -I -B '
                              '/usr/lib/gamesir-native/activate_first_install.py'])
            installed_helper = staged / 'usr/lib/gamesir-native/activate_first_install.py'
            self.assertEqual((stat.S_IMODE(install_hook.stat().st_mode),
                              stat.S_IMODE(installed_helper.stat().st_mode)), (0o644, 0o644))
            self.assertEqual(installed_helper.read_text(),
                             (ROOT / 'packaging/activate_first_install.py').read_text().replace(
                                 '@VERSION@', package.version()))
            self.assertFalse((staged / 'usr/lib/modules-load.d').exists())
            self.assertFalse((staged / 'usr/lib/initcpio').exists())
            unit = (staged / 'usr/lib/systemd/system/gamesir-native.service').read_text()
            self.assertIn('Wants=gamesir-8k-motion@boot.service', unit)
            self.assertIn('persistent_mode=1', unit)
            # Waiting is a vendor configuration default; no forced command-line
            # value may prevent a same-name local override from taking effect.
            self.assertNotIn('receiver_wait=1', unit)
            # The candidate must ship both ends of the ZZZ profile, but
            # installing it alone must never opt hardware into the experiment.
            self.assertIn('experimental_gyro_105e', (base / 'kernel/gs_native_usb.c').read_text())
            manager = staged / 'usr/lib/gamesir-native/gamesir_native.py'
            self.assertIn('readiness_105e_enabled', manager.read_text())
            self.assertNotIn('experimental_gyro_105e', unit)
            self.assertNotIn('experimental_tmr', unit)
            for config in (staged / 'usr/lib/modprobe.d').glob('*.conf'):
                self.assertNotIn('experimental_gyro_105e', config.read_text())
                self.assertNotIn('experimental_tmr', config.read_text())
            for name in ('ZZZ_GYRO_EXTENSION.md',):
                document = docroot / 'docs' / name
                for link in re.findall(r'\]\(([^)]+)\)', document.read_text()):
                    if not link.startswith(('https:', 'http:', '#')):
                        self.assertTrue((document.parent / link.split('#')[0]).is_file(), link)
            self.assertIn('docs/RECEIVER_WAIT_KERNEL.md', package.DOCUMENT_FILES)
            self.assertIn('docs/RECEIVER_WAIT_UPDATE.md', package.DOCUMENT_FILES)
            self.assertIn('docs/evidence/RECEIVER_WAIT_OFFLINE_20261020.json',
                          package.DOCUMENT_FILES)
            for name in ('RECEIVER_WAIT_KERNEL.md', 'RECEIVER_WAIT_UPDATE.md',
                         'RF_PID_TRANSITION_COMPARISON.md',
                         'RF_LINK_CONNECTION_WITNESS.md'):
                document = docroot / 'docs' / name
                for link in re.findall(r'\]\(([^)]+)\)', document.read_text()):
                    if not link.startswith(('https:', 'http:', '#')):
                        self.assertTrue((document.parent / link.split('#')[0]).is_file(),
                                        (name, link))
            self.assertIn('SendSIGKILL=no', unit)
            self.assertNotIn('xpad/unbind', unit)
            self.assertNotIn('Restart=always', unit)
            self.assertIn('Documentation=file:/usr/share/doc/gamesir-native/docs/ALPHA_INSTALLATION.md', unit)

    def test_refuses_system_or_privileged_build(self):
        for path in ('/', '/usr/local/foo', '/etc/foo', '/run/foo', '/var/tmp/stage'):
            with self.subTest(path=path), self.assertRaises(ValueError):
                package.safe_destination(path)
        with patch.object(package, 'real_effective_uid', return_value=0):
            with self.assertRaises(ValueError):
                package.safe_destination(ROOT / 'build/unused')


class FirstInstallTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(dir=ROOT / 'build')
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.unit = activation.UNIT
        self.sctl = activation.SYSTEMCTL
        self.version = package.version()
        self.kernel = '7.3.6-3-cachyos'
        self.arch = 'x86_64'
        self.dkms = ('/usr/bin/dkms', 'status', '-m', 'gamesir-native', '-v', self.version,
                     '-k', self.kernel, '-a', self.arch)
        modinfo = ('/usr/bin/modinfo', '-k', self.kernel, '-F')
        self.mod_version = (*modinfo, 'version', 'gs_native')
        self.vermagic = (*modinfo, 'vermagic', 'gs_native')
        self.motion_version = (*modinfo, 'version', 'gs8_motion')
        self.motion_magic = (*modinfo, 'vermagic', 'gs8_motion')
        self.enable = (self.sctl, 'enable', self.unit)
        self.start = (self.sctl, 'start', self.unit)
        self.active = (self.sctl, 'is-active', '--quiet', self.unit)
        self.enabled = (self.sctl, 'is-enabled', self.unit)
        self.manager = ('/usr/bin/gamesir-native', 'status')
        self.detection = ('/usr/bin/systemd-detect-virt', '--container', '--quiet')
        self.disk_enable = (self.sctl, f'--root={self.root}', '--no-reload', 'enable', self.unit)
        self.disk_enabled = (self.sctl, f'--root={self.root}', 'is-enabled', self.unit)
        self.expected = f'gamesir-native/{self.version}, {self.kernel}, {self.arch}: installed'
        self.replies = {self.dkms: (0, self.expected), self.mod_version: (0, self.version),
                        self.vermagic: (0, self.kernel + ' SMP preempt mod_unload'),
                        self.motion_version: (0, self.version), self.motion_magic: (0, self.kernel + ' SMP'),
                        self.enable: (0, ''), self.start: (0, ''), self.active: (0, ''),
                        self.manager: (0, ''), self.detection: (1, ''), self.disk_enable: (0, ''),
                        self.disk_enabled: (0, 'enabled'), self.enabled: (0, 'enabled')}
        self.calls = []

        def fake_run(*argv, timeout=90):
            self.calls.append(argv)
            code, output = self.replies[argv]
            return subprocess.CompletedProcess(argv, code, output + '\n', '')

        patches = (patch.object(activation, 'MODULE_VERSION', self.version),
                   patch.object(activation, 'run', side_effect=fake_run),
                   patch.dict(os.environ, {'SYSTEMD_OFFLINE': ''}),
                   patch.object(activation.os, 'uname', return_value=SimpleNamespace(
                       release=self.kernel, machine=self.arch)))
        for p in patches:
            p.start()
            self.addCleanup(p.stop)

    def make_live(self):
        (self.root / 'run/systemd/system').mkdir(parents=True)
        (self.root / 'proc/1').mkdir(parents=True)
        (self.root / 'proc/1/comm').write_text('systemd\n')
        (self.root / 'proc/1/root').symlink_to(self.root)

    def test_live_first_install_uses_only_package_and_running_kernel(self):
        self.make_live()
        self.assertIn('answering status', activation.activate(self.root))
        self.assertEqual(self.calls, [self.detection, self.dkms, self.mod_version, self.vermagic,
                                     self.motion_version, self.motion_magic,
                                     self.enable, self.start, self.manager, self.active, self.enabled])

    def test_masks_in_etc_and_run_preserve_opt_out_without_probes(self):
        self.make_live()
        for base in ('run', 'etc'):
            unit = self.root / base / 'systemd/system' / self.unit
            unit.parent.mkdir(parents=True, exist_ok=True)
            for kind in ('null', 'empty'):
                with self.subTest(base=base, kind=kind):
                    if kind == 'null':
                        unit.symlink_to('/dev/null')
                    else:
                        unit.touch()
                    self.assertIn('masked', activation.activate(self.root))
                    self.assertEqual(self.calls, [])
                    unit.unlink()

    def test_offline_image_chroot_and_container_only_enable_on_disk(self):
        def only_enable(prefix=()):
            self.calls.clear()
            self.assertIn('next systemd boot', activation.activate(self.root))
            self.assertEqual(self.calls, [*prefix, self.disk_enable, self.disk_enabled])

        only_enable()
        self.make_live()
        with patch.dict(os.environ, {'SYSTEMD_OFFLINE': 'yes'}):
            only_enable()
        self.replies[self.detection] = (0, '')
        only_enable([self.detection])
        (self.root / 'proc/1/root').unlink()
        (self.root / 'proc/1/root').symlink_to(self.root / 'proc/1')
        only_enable()

    def test_unverified_modules_never_enable_or_start(self):
        self.make_live()
        for cmd, bad in ((self.dkms, (0, self.expected + ' (WARNING! Diff between built and installed module!)')),
                         (self.dkms, (0, self.expected.replace(self.arch, 'aarch64'))),
                         (self.dkms, (1, self.expected)), (self.mod_version, (0, 'other')),
                         (self.motion_version, (0, 'other')), (self.motion_magic, (0, 'wrong-kernel SMP')),
                         (self.vermagic, (0, self.kernel + '-other SMP')), (self.vermagic, (0, ''))):
            with self.subTest(cmd=cmd, reply=bad), patch.dict(self.replies, {cmd: bad}):
                self.calls.clear()
                with self.assertRaises(RuntimeError):
                    activation.activate(self.root)
                self.assertNotIn(self.enable, self.calls)
                self.assertNotIn(self.start, self.calls)
        for module in ('gs8_motion', 'gs_native'):
            path = self.root / 'sys/module' / module
            path.mkdir(parents=True)
            with self.assertRaisesRegex(RuntimeError, 'already loaded'):
                activation.activate(self.root)
            self.assertNotIn(self.enable, self.calls)
            path.rmdir()

    def test_failures_leave_post_transaction_state_visible_and_never_retry_start(self):
        self.make_live()
        for cmd in (self.enable, self.start, self.active):
            with self.subTest(cmd=cmd), patch.dict(self.replies, {cmd: (1, '')}):
                self.calls.clear()
                with self.assertRaisesRegex(RuntimeError, 'failed'):
                    activation.activate(self.root)
                self.assertEqual(self.calls[-1], cmd)
                self.assertLessEqual(self.calls.count(self.start), 1)

    def test_readiness_subprocess_and_sleep_share_one_deadline(self):
        expired = subprocess.TimeoutExpired(self.manager, 0.05)
        with patch.object(activation, 'run', side_effect=[
                subprocess.CompletedProcess(self.manager, 1), expired]) as probe, patch.object(
                activation.time, 'monotonic', side_effect=[10, 10.5, 19.75, 19.95]), patch.object(
                activation.time, 'sleep') as delay:
            with self.assertRaisesRegex(RuntimeError, 'within 10 seconds'):
                activation.wait_for_manager()
        self.assertEqual([c.args for c in probe.call_args_list], [self.manager, self.manager])
        self.assertAlmostEqual(probe.call_args_list[0].kwargs['timeout'], 9.5)
        self.assertAlmostEqual(probe.call_args_list[1].kwargs['timeout'], 0.05)
        delay.assert_called_once_with(0.2)
        with patch.object(activation.time, 'monotonic', side_effect=[10, 19.99, 20]):
            with self.assertRaisesRegex(RuntimeError, 'within 10 seconds'):
                activation.wait_for_manager()

    def test_successful_enable_command_requires_persistent_enabled_readback(self):
        with patch.dict(self.replies, {self.disk_enabled: (0, 'static')}):
            with self.assertRaisesRegex(RuntimeError, 'not enabled persistently'):
                activation.activate(self.root)
        self.make_live()
        for state in ('static', 'enabled-runtime', 'indirect'):
            with self.subTest(state=state), patch.dict(self.replies, {self.enabled: (0, state)}):
                with self.assertRaisesRegex(RuntimeError, 'not enabled persistently'):
                    activation.activate(self.root)
                self.assertEqual(self.calls[-2:], [self.active, self.enabled])


class RemovalTests(unittest.TestCase):
    def test_direct_receiver_requires_power_off_before_any_changes(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(remove, 'MOTION_DRIVER', Path(tmp)):
            d = Path(tmp)/'8-6'
            a = d/'8-6:1.0'
            a.mkdir(parents=True)
            (Path(tmp)/a.name).symlink_to(a)
            (d/'idProduct').write_text('10b8\n')
            host = remove.Host()
            with patch.object(host, 'run') as command:
                for disable in (True, False):
                    with self.assertRaisesRegex(remove.RemovalBlocked, 'Power off'):
                        remove.prepare_removal(host, disable=disable)
                command.assert_not_called()
            (d/'idProduct').write_text('0928\n')
            host.check_direct_input()

    def test_motion_release_requires_verified_handoff_before_unloading_or_disabling(self):
        with tempfile.TemporaryDirectory() as tmp, \
                patch.object(remove, 'MOTION_LOCK', Path(tmp)/'motion.lock'):
            for fail in ('', 'release', 'busy', 'still-loaded'):
                host = FakeHost()
                loaded = [True, fail == 'still-loaded']
                with self.subTest(fail=fail), patch.object(host, 'motion_loaded', side_effect=loaded), \
                        patch.object(host, 'release_motion', side_effect=(
                            remove.RemovalBlocked('release') if fail == 'release' else None)) as release, \
                        patch.object(host, 'motion_busy', return_value=fail == 'busy'):
                    if fail:
                        with self.assertRaises(remove.RemovalBlocked):
                            remove.prepare_removal(host, disable=True)
                    else:
                        self.assertTrue(remove.prepare_removal(host, disable=True)['safe_to_remove'])
                    release.assert_called_once_with()
                    self.assertEqual(('/usr/bin/rmmod', 'gs8_motion') in host.calls, fail in ('', 'still-loaded'))
                    self.assertEqual(('/usr/bin/systemctl', 'disable', 'gamesir-native.service') in host.calls,
                                     not fail)

    def test_motion_manager_lock_never_force_unloads_or_waits_for_another_handoff(self):
        host = FakeHost()
        with tempfile.TemporaryDirectory() as tmp, \
                patch.object(remove, 'MOTION_LOCK', Path(tmp)/'motion.lock'), \
                patch.object(host, 'motion_loaded', return_value=True), patch.object(host, 'release_motion'), \
                remove.MOTION_LOCK.open('a') as lock:
            remove.fcntl.flock(lock, remove.fcntl.LOCK_EX)
            with self.assertRaises(BlockingIOError):
                remove.prepare_removal(host)
            self.assertNotIn(('/usr/bin/rmmod', 'gs8_motion'), host.calls)

    def test_motion_release_refuses_old_trial_and_insecure_helper(self):
        host = FakeHost()
        packaged = package.version()
        metadata = SimpleNamespace(st_mode=stat.S_IFREG | 0o644, st_uid=0)
        with patch.object(Path, 'read_text', return_value='0.1.0.alpha39') as version, \
                patch.object(Path, 'lstat', return_value=metadata):
            with self.assertRaisesRegex(remove.RemovalBlocked, 'Unknown 8K'):
                host.release_motion()
            version.return_value = packaged
            metadata.st_mode |= 0o002
            with self.assertRaisesRegex(remove.RemovalBlocked, 'Untrusted 8K'):
                host.release_motion()
            self.assertFalse(host.calls)
            metadata.st_mode = stat.S_IFREG | 0o644
            host.release_motion()
            self.assertEqual(host.calls, [('/usr/bin/python3', '-ISB', str(remove.MOTION_HELPER), 'release-all')])

    def test_success_returns_stops_then_unloads_only_native(self):
        host = FakeHost(bindings=['2-3.4:1.0'])
        self.assertTrue(remove.prepare_removal(host)['safe_to_remove'])
        self.assertEqual(host.calls[1:], [('/usr/bin/gamesir-native', 'release-upgrade'),
            ('/usr/bin/systemctl', 'stop', 'gamesir-native.service'),
            ('/usr/bin/systemctl', 'show', '--property=' + ','.join(remove.SERVICE_PROPERTIES),
             'gamesir-native.service'), ('/usr/bin/rmmod', 'gs_native')])

    def test_already_inactive_and_absent(self):
        host = FakeHost(active='inactive', loaded=False)
        remove.prepare_removal(host)
        self.assertFalse(any(c[0] in ('/usr/bin/gamesir-native', '/usr/bin/rmmod') for c in host.calls))

    def test_removal_disables_only_after_successful_return(self):
        host = FakeHost()
        remove.prepare_removal(host, disable=True)
        self.assertEqual(host.calls[1], ('/usr/bin/gamesir-native', 'release'))
        self.assertEqual(host.calls[-1], ('/usr/bin/systemctl', 'disable', 'gamesir-native.service'))
        blocked = FakeHost(release_fail=True)
        with self.assertRaises(remove.RemovalBlocked):
            remove.prepare_removal(blocked, disable=True)
        self.assertFalse(any('disable' in call for call in blocked.calls))

    def test_failed_release_never_stops_or_unloads(self):
        host = FakeHost(release_fail=True)
        with self.assertRaises(remove.RemovalBlocked):
            remove.prepare_removal(host)
        self.assertEqual(len(host.calls), 2)

    def test_stale_bindings_without_manager_block(self):
        host = FakeHost(active='inactive', bindings=['8-6:1.0'])
        with self.assertRaises(remove.RemovalBlocked):
            remove.prepare_removal(host)
        self.assertEqual(len(host.calls), 1)

    def test_references_or_rebind_block_unload(self):
        for kwargs in ({'refs': 1}, {'rebound': True}):
            with self.subTest(kwargs=kwargs):
                host = FakeHost(**kwargs)
                with self.assertRaises(remove.RemovalBlocked):
                    remove.prepare_removal(host)
                self.assertFalse(any(c[0] == '/usr/bin/rmmod' for c in host.calls))

    def test_unload_error_is_not_ignored_or_retried(self):
        host = FakeHost(unload_fail=True)
        with self.assertRaises(remove.RemovalBlocked):
            remove.prepare_removal(host)
        self.assertEqual(sum(c[0] == '/usr/bin/rmmod' for c in host.calls), 1)

    def test_unclear_systemd_state_blocks(self):
        host = FakeHost(active='activating')
        with self.assertRaises(remove.RemovalBlocked):
            remove.prepare_removal(host)
        self.assertEqual(len(host.calls), 1)

    def test_failed_partial_bootstrap_without_binding_or_socket_blocks_removal(self):
        host = FakeHost(active='failed', bindings=(), pending=True,
                        initial_status={'Result': 'exit-code', 'ExecMainCode': 1,
                                        'ExecMainStatus': 1})
        with self.assertRaisesRegex(remove.RemovalBlocked, 'Unresolved manager ownership'):
            remove.prepare_removal(host, disable=True)
        self.assertEqual(len(host.calls), 1)
        self.assertTrue(host.loaded)

    def test_successful_release_must_actually_clear_recovery_record(self):
        host = FakeHost(pending=True, release_keeps_pending=True)
        with self.assertRaisesRegex(remove.RemovalBlocked, 'Unresolved manager ownership'):
            remove.prepare_removal(host)
        self.assertEqual(len(host.calls), 2)
        good = FakeHost(pending=True)
        self.assertTrue(remove.prepare_removal(good)['safe_to_remove'])

    def test_new_stop_failure_blocks_even_with_successful_stop_job_and_no_bindings(self):
        for changes in ({'Result': 'exit-code', 'ExecMainCode': 1, 'ExecMainStatus': 1},
                        {'Result': 'timeout'}, {'Result': 'success', 'ExecMainCode': 2,
                                               'ExecMainStatus': 15}):
            with self.subTest(changes=changes):
                host = FakeHost(stopped_status=changes)
                with self.assertRaisesRegex(remove.RemovalBlocked, 'New service exit/stop failure'):
                    remove.prepare_removal(host, disable=True)
                self.assertFalse(any(c[0] == '/usr/bin/rmmod' or 'disable' in c for c in host.calls))

    def test_stop_must_have_no_remaining_main_or_control_process(self):
        for changes in ({'MainPID': 123}, {'ControlPID': 456}, {'ActiveState': 'deactivating'},
                        {'SubState': 'stop-sigterm'}, {'LoadState': 'not-found'}):
            with self.subTest(changes=changes):
                host = FakeHost(stopped_status=changes)
                with self.assertRaisesRegex(remove.RemovalBlocked, 'Service stop is not complete'):
                    remove.prepare_removal(host)
                self.assertFalse(any(c[0] == '/usr/bin/rmmod' for c in host.calls))

    def test_never_started_missing_module_failure_can_be_removed(self):
        # ExecStartPre failed historically; no manager/leases/bindings exist.
        host = FakeHost(active='failed', loaded=False,
                        initial_status={'Result': 'exit-code', 'ExecMainCode': 0,
                                        'ExecMainStatus': 0})
        self.assertTrue(remove.prepare_removal(host, disable=True)['safe_to_remove'])
        self.assertFalse(any(c[0] in ('/usr/bin/gamesir-native', '/usr/bin/rmmod') for c in host.calls))

    def test_same_old_failure_is_not_a_permanent_uninstall_block(self):
        host = FakeHost(active='inactive', loaded=False,
                        initial_status={'Result': 'exit-code', 'ExecMainCode': 1,
                                        'ExecMainStatus': 1, 'ExecMainExitTimestampMonotonic': 55})
        self.assertTrue(remove.prepare_removal(host)['safe_to_remove'])
        changed = FakeHost(active='failed',
                           initial_status={'Result': 'exit-code', 'ExecMainCode': 1,
                                           'ExecMainStatus': 1, 'ExecMainExitTimestampMonotonic': 55},
                           stopped_status={'ExecMainExitTimestampMonotonic': 99})
        with self.assertRaisesRegex(remove.RemovalBlocked, 'New service exit/stop failure'):
            remove.prepare_removal(changed)

    def test_recovery_record_reappearing_after_stop_blocks_unload(self):
        host = FakeHost(pending_after_stop=True)
        with self.assertRaisesRegex(remove.RemovalBlocked, 'Unresolved manager ownership after shutdown'):
            remove.prepare_removal(host)
        self.assertFalse(any(c[0] == '/usr/bin/rmmod' for c in host.calls))


class RemovalReadbackTests(unittest.TestCase):
    def test_old_boot_ownership_requires_inactive_context_absent_module_and_valid_ids(self):
        metadata = SimpleNamespace(st_mode=stat.S_IFREG | 0o600, st_uid=0, st_size=150)
        old = '00000000-0000-0000-0000-000000000001'
        new = '00000000-0000-0000-0000-000000000002'
        cases = ((old, new, False, True, False), (old, new, True, True, True),
                 (old, new, False, False, True), (old, old, False, True, True),
                 ('invalid', new, False, True, True), (old, 'invalid', False, True, True),
                 (None, new, False, True, True), (123, new, False, True, True))
        for saved_boot, current_boot, loaded, allowed, pending in cases:
            state = json.dumps({'boot_id': saved_boot, 'leases': {'2-3.4': {'phase': 'blocked'}}})
            with self.subTest(saved=saved_boot, current=current_boot, loaded=loaded, allowed=allowed), \
                    patch.object(Path, 'lstat', return_value=metadata), \
                    patch.object(Path, 'read_text', side_effect=[state, current_boot]), \
                    patch.object(remove.Host, 'module_loaded', return_value=loaded):
                self.assertEqual(remove.Host().unresolved_ownership(allow_prior_boot=allowed), pending)

    def test_inactive_old_boot_removal_needs_no_daemon_start_or_state_rewrite(self):
        class RealReadbackFake(FakeHost):
            unresolved_ownership = remove.Host.unresolved_ownership
        host = RealReadbackFake(active='inactive', loaded=False)
        metadata = SimpleNamespace(st_mode=stat.S_IFREG | 0o600, st_uid=0, st_size=150)
        state = json.dumps({'boot_id': '00000000-0000-0000-0000-000000000001',
                            'leases': {'2-3.4': {'phase': 'blocked'}}})
        with patch.object(Path, 'lstat', return_value=metadata), \
                patch.object(Path, 'read_text', side_effect=[state,
                    '00000000-0000-0000-0000-000000000002', state,
                    '00000000-0000-0000-0000-000000000002']), \
                patch.object(Path, 'write_text') as write:
            self.assertTrue(remove.prepare_removal(host)['safe_to_remove'])
            write.assert_not_called()
        self.assertFalse(any(c[0] in ('/usr/bin/gamesir-native', '/usr/bin/rmmod') or
                             'start' in c for c in host.calls))

    def test_recovery_record_validates_ownership_not_historical_budget(self):
        metadata = SimpleNamespace(st_mode=stat.S_IFREG | 0o600, st_uid=0, st_size=100)
        for text, expected in (
                ('{"paused":true,"leases":{},"attempted":["old"],"error":"old"}', False),
                ('{"paused":true,"leases":{},"paused_xpad":{"2-3.4":{}}}', True),
                ('{"leases":{"2-3.4":{"phase":"bootstrapping","candidate":null}}}', True)):
            with self.subTest(text=text), patch.object(Path, 'lstat', return_value=metadata), \
                    patch.object(Path, 'read_text', return_value=text):
                self.assertEqual(remove.Host().unresolved_ownership(), expected)
        with patch.object(Path, 'lstat', side_effect=FileNotFoundError):
            self.assertFalse(remove.Host().unresolved_ownership())

    def test_bad_recovery_record_cannot_be_treated_as_no_ownership(self):
        metadata = SimpleNamespace(st_mode=stat.S_IFREG | 0o600, st_uid=0, st_size=100)
        for text in ('{}', '{"leases":[]}', 'null', 'not JSON'):
            with self.subTest(text=text), patch.object(Path, 'lstat', return_value=metadata), \
                    patch.object(Path, 'read_text', return_value=text), self.assertRaises(
                        (remove.RemovalBlocked, ValueError)):
                remove.Host().unresolved_ownership()
        for mode, uid, size in ((stat.S_IFLNK | 0o600, 0, 100), (stat.S_IFREG | 0o644, 0, 100),
                                (stat.S_IFREG | 0o600, 1000, 100),
                                (stat.S_IFREG | 0o600, 0, 1024 * 1024 + 1)):
            with self.subTest(mode=mode, uid=uid, size=size), patch.object(Path, 'lstat', return_value=
                    SimpleNamespace(st_mode=mode, st_uid=uid, st_size=size)), \
                    patch.object(Path, 'read_text') as read, self.assertRaises(remove.RemovalBlocked):
                remove.Host().unresolved_ownership()
            read.assert_not_called()

    def test_missing_duplicate_or_invalid_systemd_properties_block(self):
        valid = '\n'.join(f'{key}={value}' for key, value in FakeHost().status.items()) + '\n'
        invalid = (valid.replace('MainPID=123\n', ''), valid + 'MainPID=123\n',
                   valid.replace('MainPID=123', 'MainPID=invalid'), valid + 'Unknown=1\n')
        for text in invalid:
            with self.subTest(text=text), patch.object(remove.Host, 'run', return_value=
                    subprocess.CompletedProcess([], 0, text, '')), self.assertRaises(remove.RemovalBlocked):
                remove.Host().service_state()


if __name__ == '__main__':
    (ROOT / 'build').mkdir(exist_ok=True)
    unittest.main(verbosity=2)
