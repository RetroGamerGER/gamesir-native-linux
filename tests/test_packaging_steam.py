#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Offline package and shell-adapter tests. Never invoke the installed Steam client."""
import importlib.util
import json
import os
from pathlib import Path
import shlex
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('steam_package', ROOT / 'scripts/package_steam.py')
package = importlib.util.module_from_spec(spec)
spec.loader.exec_module(package)
GUID = '03004535373500009c10000053010000'
ZZZ_GUID = '03004535373500005e10000007060000'
DD2_GUID = '03004535373500006b10000053010000'
SUNSET_GUID = '03004535373500002409000053010000'
# Independent fixture for the isolated source archive, which has no service.
EXTRA_PIDS = ('1004', '10bb', '10a8', '0926', '0931', '092f', '10e3', '1021',
              '090c', '10f7', '10fa', '10c1', '10c3', '0920', '10df', '10cc')
EXTRA_GUIDS = ['0300453537350000' + bytes.fromhex(pid)[::-1].hex() + '000000000000'
               for pid in EXTRA_PIDS]
INSTALLED_HELPER = '/usr/share/gamesir-native-steam/session.sh'


class SteamPackageTests(unittest.TestCase):
    def temporary(self):
        temporary = tempfile.TemporaryDirectory(dir=ROOT / 'build')
        self.addCleanup(temporary.cleanup)
        return Path(temporary.name)

    def copy_sources(self, dest):
        for relative in package.SOURCE_FILES:
            target = dest / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / relative, target)
        return dest

    def test_reproducible_allowlist_and_archive_permissions(self):
        tmp = self.temporary()
        with patch.dict(os.environ, {'SOURCE_DATE_EPOCH': '12345'}):
            first = package.source_archive(tmp / 'one')
            second = package.source_archive(tmp / 'two')
        self.assertEqual(first['sha256'], second['sha256'])
        prefix = f'gamesir-native-steam-{package.version()}/'
        with tarfile.open(first['archive']) as archive:
            self.assertEqual(archive.getnames(), [prefix + p for p in package.source_files()])
            for member in archive.getmembers():
                self.assertTrue(member.isfile())
                self.assertEqual((member.uid, member.gid, member.mode, member.mtime),
                                 (0, 0, 0o644, 12345))
                self.assertEqual(archive.extractfile(member).read(),
                                 (ROOT / member.name.removeprefix(prefix)).read_bytes())
        recipe = (tmp / 'one/PKGBUILD').read_text()
        self.assertIn(first['sha256'], recipe)
        self.assertNotIn('@VERSION@', recipe)
        self.assertNotIn('@SOURCE_SHA256@', recipe)

    def test_exact_payload_and_source_only_hooks(self):
        dest = self.temporary() / 'dest'
        result = package.stage(dest)
        self.assertEqual(result['files'], 6)
        self.assertFalse(result['installed'])
        expected = {
            'usr/share/gamesir-native-steam/session.sh',
            'usr/share/gamesir-native-steam/revisions.py',
            'etc/xdg/plasma-workspace/env/90-gamesir-native-steam.sh',
            'usr/bin/gamesir-native-steam',
            'usr/share/doc/gamesir-native-steam/STEAM_INTEGRATION.md',
            'usr/share/licenses/gamesir-native-steam/COPYING',
        }
        actual = {p.relative_to(dest).as_posix() for p in dest.rglob('*') if p.is_file()}
        self.assertEqual(actual, expected)
        self.assertFalse(any(p.is_symlink() for p in dest.rglob('*')))
        for source, target, mode in package.PAYLOAD:
            self.assertEqual((dest / target).read_bytes(), (ROOT / source).read_bytes())
            self.assertEqual(stat.S_IMODE((dest / target).stat().st_mode), mode)
        # The package creates neither DKMS/runtime-manager state nor Steam profiles.
        for forbidden in ('usr/src', 'usr/lib/systemd', 'usr/share/libalpm',
                          'usr/share/applications', 'usr/bin/steam', 'home', 'var'):
            self.assertFalse((dest / forbidden).exists())

    def test_arch_recipe_has_no_activation_or_kernel_dependency(self):
        recipe = (ROOT / 'packaging/steam/PKGBUILD.in').read_text()
        self.assertIn("pkgname=gamesir-native-steam", recipe)
        self.assertIn("pkgrel=4", recipe)
        self.assertIn("arch=('any')", recipe)
        self.assertIn("depends=('bash' 'python')", recipe)
        self.assertIn("optdepends=('steam:", recipe)
        for forbidden in ('dkms', 'modprobe', 'systemctl', 'post_install', 'post_upgrade',
                          'install=', '.desktop', 'gamesir-native-dkms'):
            self.assertNotIn(forbidden, recipe)

    def test_missing_input_rejected_before_destination_is_created(self):
        tmp = self.temporary()
        root = self.copy_sources(tmp / 'sources')
        (root / 'tools/sdl/gamesir-plasma-env.sh').unlink()
        for method in (package.stage, package.source_archive):
            with self.subTest(method=method.__name__), self.assertRaises(ValueError):
                method(tmp / 'dest', root)
            self.assertFalse((tmp / 'dest').exists())

    def test_file_and_parent_symlinks_rejected(self):
        tmp = self.temporary()
        root = self.copy_sources(tmp / 'sources')
        helper = root / 'tools/sdl/gamesir-plasma-env.sh'
        original = helper.read_bytes()
        helper.unlink()
        helper.symlink_to(ROOT / 'tools/sdl/gamesir-plasma-env.sh')
        with self.assertRaises(ValueError):
            package.source_files(root)
        helper.unlink()
        helper.write_bytes(original)
        (root / 'tools/sdl').rename(root / 'tools/sdl-real')
        (root / 'tools/sdl').symlink_to('sdl-real')
        with self.assertRaises(ValueError):
            package.source_files(root)

    def test_collision_is_not_overwritten(self):
        tmp = self.temporary()
        for target in (tmp / 'file', tmp / 'directory'):
            if target.name == 'file':
                target.write_text('preserve me')
            else:
                target.mkdir()
                (target / 'original').write_text('preserve me')
            for method in (package.stage, package.source_archive):
                with self.subTest(target=target.name, method=method.__name__), \
                        self.assertRaises(ValueError):
                    method(target)
            saved = target if target.is_file() else target / 'original'
            self.assertEqual(saved.read_text(), 'preserve me')

    def test_system_privileged_and_redirected_destinations_rejected(self):
        tmp = self.temporary()
        for target in ('/', '/usr/local/gamesir', '/etc/example', '/var/tmp/example',
                       '/run/example', '/sys/example', '/dev/example'):
            with self.subTest(target=target), self.assertRaises(ValueError):
                package.safe_destination(target)
        for target in (tmp / 'empty-link', tmp / 'system-link'):
            target.symlink_to(tmp / 'missing' if target.name == 'empty-link' else '/usr')
            with self.assertRaises(ValueError):
                package.safe_destination(target)
        with patch.object(package, 'real_effective_uid', return_value=0), \
                self.assertRaises(ValueError):
            package.safe_destination(tmp / 'new')

    def test_invalid_version_and_epoch_do_not_write(self):
        tmp = self.temporary()
        root = self.copy_sources(tmp / 'sources')
        for value in ('../escape', '0.1\nhello', '', '0.1;touch unexpected'):
            (root / 'packaging/steam/VERSION').write_text(value)
            for method in (package.source_archive, package.stage):
                with self.subTest(value=value, method=method.__name__), self.assertRaises(ValueError):
                    method(tmp / 'dest', root)
                self.assertFalse((tmp / 'dest').exists())
        (root / 'packaging/steam/VERSION').write_text('0.1.0.alpha1\n')
        for epoch in ('-1', 'invalid'):
            with patch.dict(os.environ, {'SOURCE_DATE_EPOCH': epoch}), self.assertRaises(ValueError):
                package.source_archive(tmp / 'dest', root)
            self.assertFalse((tmp / 'dest').exists())

    def test_unallowlisted_files_are_not_packaged(self):
        tmp = self.temporary()
        root = self.copy_sources(tmp / 'sources')
        for relative in ('private.txt', 'kernel/driver.ko', 'packaging/steam/evil.hook',
                         'packaging/steam/installer.exe', 'captures/raw.pcapng'):
            file = root / relative
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text('must stay outside')
        archive = package.source_archive(tmp / 'archive', root)
        with tarfile.open(archive['archive']) as handle:
            self.assertEqual(len(handle.getnames()), len(package.SOURCE_FILES))
        package.stage(tmp / 'dest', root)
        self.assertEqual(sum(p.is_file() for p in (tmp / 'dest').rglob('*')), 6)

    def test_shell_syntax(self):
        for relative in ('tools/sdl/gamesir-plasma-env.sh', 'packaging/steam/plasma-env.sh',
                         'packaging/steam/gamesir-native-steam'):
            with self.subTest(path=relative):
                subprocess.run(['/bin/sh', '-n', str(ROOT / relative)], check=True,
                               capture_output=True, timeout=5)

    def shell_fixture(self, *, missing=False):
        """Substitute only installed absolute paths, with a fake Steam executable."""
        tmp = self.temporary()
        helper = tmp / 'session.sh'
        if not missing:
            shutil.copyfile(ROOT / 'tools/sdl/gamesir-plasma-env.sh', helper)
        fake = tmp / 'steam-stub'
        fake.write_text('#!' + sys.executable + '\nimport json,os,sys\n'
                        'print(json.dumps({"argv":sys.argv[1:],"env":dict(os.environ)}))\n')
        fake.chmod(0o755)
        for name in ('gamesir-native-steam', 'plasma-env.sh'):
            text = (ROOT / 'packaging/steam' / name).read_text()
            text = text.replace(INSTALLED_HELPER, shlex.quote(str(helper)))
            text = text.replace('/usr/bin/steam', shlex.quote(str(fake)))
            (tmp / name).write_text(text)
        return tmp

    def revision_fixture(self):
        tmp = self.shell_fixture()
        inputs = tmp / 'gs_native'
        inputs.mkdir()
        (tmp / 'revisions.py').write_text(
            (ROOT / 'tools/sdl/steam_revisions.py').read_text().replace(
                "Path('/sys/bus/usb/drivers/gs_native')", f"Path({str(inputs)!r})"))
        helper = tmp / 'session.sh'
        helper.write_text(helper.read_text().replace(
            '/usr/share/gamesir-native-steam/revisions.py', shlex.quote(str(tmp / 'revisions.py'))))
        self.assertNotIn('/sys/bus/usb/', (tmp / 'revisions.py').read_text())
        self.assertNotIn('/usr/share/gamesir-native-steam/', helper.read_text())

        def session(**hints):
            command = '. "$1"; . "$1"; printf "%s" "${SDL_GAMECONTROLLERCONFIG-}"'
            result = subprocess.run(['/bin/sh', '-eu', '-c', command, 'revision-test',
                                     str(tmp / 'plasma-env.sh')],
                                    env={'PATH': '/usr/bin:/bin', 'HOME': str(tmp), **hints},
                                    text=True, capture_output=True, check=True, timeout=5)
            self.assertEqual(result.stderr, '')
            return result.stdout.splitlines()

        def device(index, pid, version, name='GameSir G7 Pro', vendor='3537', bus='0003'):
            node = inputs / f'1-{index}:1.0/input/input{index}'
            (node / 'id').mkdir(parents=True)
            (node / 'name').write_text(name + '\n')
            for field, value in (('vendor', vendor), ('bustype', bus), ('product', pid),
                                 ('version', version)):
                (node / 'id' / field).write_text(value + '\n')
            return node

        cache = tmp / '.local/share/Steam/config/config.vdf'
        cache.parent.mkdir(parents=True)
        return session, device, cache

    def test_exact_native_revision_for_every_family_and_inherited_table(self):
        session, device, _ = self.revision_fixture()
        defaults = session()
        self.assertEqual(len(defaults), 20)
        pids = ('109c', '105e', '106b', '0924', *EXTRA_PIDS)
        for i, pid in enumerate(pids):
            device(i, pid.upper(), 'A2B3')
        expected = defaults + [row[:24] + 'b3a2' + row[28:] for row in defaults]
        self.assertEqual(session(), expected)
        self.assertEqual(session(SDL_GAMECONTROLLERCONFIG='\n'.join(defaults)), expected)
        own = '03000000373500009C100000FEFF0000,My layout,a:b2,'
        self.assertEqual(session(SDL_GAMECONTROLLERCONFIG=own),
                         [own] + [line for line in expected if line[16:20] != '9c10'])
        self.assertEqual(session(SDL_GAMECONTROLLERCONFIG_FILE='/not-opened'), [])
        self.assertEqual(session(GAMESIR_NATIVE_STEAM_DISABLE='1'), [])

    def test_missing_invalid_or_different_native_devices(self):
        session, device, _ = self.revision_fixture()
        defaults = session()
        device(1, '1004', '0011', 'T4 Kaleid')
        device(2, '109c', '0012', 'GameSir G7 Pro Motion Sensors')
        device(3, '109c', '0013', vendor='0000')
        device(4, '109c', '0014', bus='0005')
        device(5, '109c', '0015').joinpath('id/version').unlink()
        for i, value in enumerate(('0000', '0153', '123', '1 23', 'zzzz', '$(false)'), 6):
            device(i, '109c', value)
        for i, pid in enumerate(('100a', '0928', '10b8', 'ffff'), 12):
            device(i, pid, '1234')
        self.assertEqual(session(), defaults)

    def test_late_receiver_and_saved_generic_mapping_respect_user_binds(self):
        session, device, config = self.revision_fixture()
        defaults = session()
        generic = ('Generic X-Box pad,a:b0,b:b1,x:b2,y:b3,back:b6,guide:b8,start:b7,'
                   'leftstick:b9,rightstick:b10,leftshoulder:b4,rightshoulder:b5,'
                   'dpup:h0.1,dpdown:h0.4,dpleft:h0.8,dpright:h0.2,leftx:a0,lefty:a1,'
                   'rightx:a3,righty:a4,lefttrigger:a2,righttrigger:a5,platform:Linux,')
        red = '03000000373500009c10000057010000,' + generic
        zzz = '03000000373500005e10000015060000,' + generic
        config.write_text('"Unrelated" "' + red + '"\n')
        self.assertEqual(session(), defaults)
        data = ('\t"SDL_GamepadBind"\t\t"' + '\n'.join([
            red, red, zzz, red.replace('57010000', '55010000'),
            red.replace('57010000', '66010000').replace('a:b0', 'a:b1'),
            red.replace('57010000', '77010000').replace('03000000', '0300abcd'),
            red.replace('57010000', '88016800'), 'malformed,$(false),']) + '"\n')
        config.write_text(data)
        expected = defaults + [defaults[0].replace('53010000', rev + '0000')
                               for rev in ('5701', '5501')] + [
                                   defaults[1].replace('07060000', '15060000')]
        self.assertEqual(session(), expected)
        device(1, '109c', '0157')
        device(2, '109c', '0166')
        self.assertEqual(session(), expected)
        self.assertEqual(config.read_text(), data)
        config.write_text(data.replace('a:b0', 'a:b2'))
        self.assertEqual(session(), defaults)

    def test_cache_size_type_and_number_of_versions_are_bounded(self):
        session, device, config = self.revision_fixture()
        defaults = session()
        config.symlink_to(config.with_name('absent'))
        self.assertEqual(session(), defaults)
        config.unlink()
        os.mkfifo(config)
        self.assertEqual(session(), defaults)
        config.unlink()
        with config.open('wb') as f:
            f.truncate(8 * 1024 * 1024 + 1)
        for i in range(25):
            device(i, '109c', f'{0x1234+i:04x}')
        self.assertEqual(len(session()), 20 + 6)

    def test_wrapper_preserves_arguments_and_launches_only_stub(self):
        tmp = self.shell_fixture()
        args = ['steam://rungameid/123', 'spaces and quotes "', '$(touch should-not-exist)', '']
        result = subprocess.run(['/bin/sh', str(tmp / 'gamesir-native-steam'), *args],
                                env={'PATH': '/usr/bin:/bin', 'SENTINEL': 'preserved'},
                                text=True, capture_output=True, check=True, timeout=5)
        data = json.loads(result.stdout)
        self.assertEqual(data['argv'], args)
        self.assertEqual(data['env']['SENTINEL'], 'preserved')
        mapping = data['env']['SDL_GAMECONTROLLERCONFIG']
        self.assertEqual(len(mapping.splitlines()), 20)
        for guid, line in zip((GUID, ZZZ_GUID, DD2_GUID, SUNSET_GUID, *EXTRA_GUIDS),
                              mapping.splitlines(), strict=True):
            self.assertTrue(line.startswith(guid + ',GameSir G7 Pro,'))
            self.assertIn('misc1:b16,', line)
            self.assertEqual('misc2:b15,' in line, guid not in (GUID, ZZZ_GUID))
            self.assertIn('crc:3545,', line)
            for field in ('paddle1:b12,', 'paddle2:b11,', 'paddle3:b14,', 'paddle4:b13,'):
                self.assertIn(field, line)
        self.assertEqual(result.stderr, '')

    def test_wrapper_preserves_explicit_optout(self):
        tmp = self.shell_fixture()
        for hints in ({'GAMESIR_NATIVE_STEAM_DISABLE': '1'},
                      {'SDL_GAMECONTROLLERCONFIG_FILE': '/not-read'}):
            result = subprocess.run(['/bin/sh', str(tmp / 'gamesir-native-steam')],
                                    env={'PATH': '/usr/bin:/bin', **hints}, text=True,
                                    capture_output=True, check=True, timeout=5)
            env = json.loads(result.stdout)['env']
            for key, value in hints.items():
                self.assertEqual(env[key], value)
            if 'SDL_GAMECONTROLLERCONFIG' not in hints:
                self.assertNotIn('SDL_GAMECONTROLLERCONFIG', env)

    def test_wrapper_and_plasma_preserve_each_conflicting_family(self):
        tmp = self.shell_fixture()
        standard = '03000000373500009C10000000000000,My standard,a:b15,'
        zzz = '0300abCd373500005E10000001230000,My ZZZ,a:b7,'
        dd2 = '03000000373500006B10000001230000,My DD2,a:b9,'
        sunset = '03000000373500002409000001230000,My Sunset,a:b7,'
        for prior, missing in ((standard, [ZZZ_GUID, DD2_GUID, SUNSET_GUID]),
                               (zzz, [GUID, DD2_GUID, SUNSET_GUID]),
                               (dd2, [GUID, ZZZ_GUID, SUNSET_GUID]),
                               (sunset, [GUID, ZZZ_GUID, DD2_GUID]),
                               (standard + '\n' + zzz, [DD2_GUID, SUNSET_GUID]),
                               ('\n'.join((dd2, standard, zzz)), [SUNSET_GUID]),
                               ('\n'.join((sunset, dd2, standard, zzz)), [])):
            with self.subTest(prior=prior):
                hints = {'PATH': '/usr/bin:/bin', 'SDL_GAMECONTROLLERCONFIG': prior}
                wrapper = subprocess.run(['/bin/sh', str(tmp / 'gamesir-native-steam')],
                                         env=hints, text=True, capture_output=True,
                                         check=True, timeout=5)
                value = json.loads(wrapper.stdout)['env']['SDL_GAMECONTROLLERCONFIG']
                command = '. "$1"; . "$1"; printf "%s" "$SDL_GAMECONTROLLERCONFIG"'
                plasma = subprocess.run(['/bin/sh', '-c', command, 'adapter-test',
                                         str(tmp / 'plasma-env.sh')],
                                        env=hints, text=True, capture_output=True,
                                        check=True, timeout=5)
                self.assertEqual(plasma.stdout, value)
                before = prior.splitlines()
                self.assertEqual(value.splitlines()[:len(before)], before)
                self.assertEqual([line.split(',')[0] for line in value.splitlines()[len(before):]],
                                 missing + EXTRA_GUIDS)
                self.assertEqual(wrapper.stderr + plasma.stderr, '')

    def test_missing_helper_skips_adapter_but_blocks_explicit_wrapper(self):
        tmp = self.shell_fixture(missing=True)
        command = '. "$1"; printf "%s" "${SDL_GAMECONTROLLERCONFIG-unset}"'
        result = subprocess.run(['/bin/sh', '-c', command, 'adapter-test', str(tmp / 'plasma-env.sh')],
                                env={'PATH': '/usr/bin:/bin'}, text=True,
                                capture_output=True, check=True, timeout=5)
        self.assertEqual(result.stdout, 'unset')
        result = subprocess.run(['/bin/sh', str(tmp / 'gamesir-native-steam')],
                                env={'PATH': '/usr/bin:/bin'}, text=True,
                                capture_output=True, timeout=5)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, '')
        self.assertIn('missing readable session helper', result.stderr)

    def test_plasma_adapter_sources_in_current_child_shell_without_launch(self):
        tmp = self.shell_fixture()
        command = '. "$1"; . "$1"; printf "%s" "$SDL_GAMECONTROLLERCONFIG"'
        result = subprocess.run(['/bin/sh', '-c', command, 'adapter-test', str(tmp / 'plasma-env.sh')],
                                env={'PATH': '/usr/bin:/bin'}, text=True,
                                capture_output=True, check=True, timeout=5)
        self.assertEqual(result.stdout.count(GUID + ','), 1)
        self.assertEqual(result.stdout.count(ZZZ_GUID + ','), 1)
        self.assertEqual(result.stdout.count(DD2_GUID + ','), 1)
        self.assertEqual(result.stdout.count(SUNSET_GUID + ','), 1)
        self.assertEqual(len(result.stdout.splitlines()), 20)
        self.assertEqual(result.stderr, '')


if __name__ == '__main__':
    (ROOT / 'build').mkdir(exist_ok=True)
    unittest.main(verbosity=2)
