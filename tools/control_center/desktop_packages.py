# SPDX-License-Identifier: GPL-2.0-only
"""Desktop package adapter. Inspection is passive and needs no ALPM handle.

Only the authenticated one-shot worker calls apply_packages. It supplies the
verified bundled archive as bytes and trusted installed-version guards, never
a caller-selected package path, URL, shell fragment or list of package names.
"""
import fnmatch
import hashlib
import os
from pathlib import Path
import re
import tempfile
from types import SimpleNamespace

from artifacts import BackendError, CORE_GUARDS, HEX, MAX_PACKAGE
from backend import digest
from desktop_plan import (ACTIVATION_FILES, TARGET_ACTIVATION_FILES, HANDOVER_PREDECESSORS, LEGACY, LOCAL_27, LOCAL_29, LOCAL_33, LOCAL_34,
                          PREDECESSORS, PREVIOUS, PUBLIC_25, PUBLIC_26, PUBLIC_28, PUBLIC_30, PUBLIC_31, PUBLIC_32, PUBLIC_35, PUBLIC_36, PUBLIC_37, PUBLIC_38, LOCAL_39, LOCAL_40, LOCAL_41, LOCAL_42, LOCAL_43, TARGET)
from desktop_tmr import (GAMESCOPE, INTEGRATIONS, STEAM, TMR, VERSIONS,
                         archive_bytes, helper_installed, override_enabled)
from package_alpm import Alpm, C, version_compare
from package_host import DEPENDENCIES as DRIVER_DEPENDENCIES
from package_host import SystemEvidence, SystemPackages, command, protected, read


CORE = 'gamesir-native-dkms'
# The standalone 8K trial owns the same DKMS module and higher-priority
# systemd and udev files. Never silently replace, hide or delete those.
MOTION_CONFLICTS = (
    '/var/lib/dkms/gamesir-8k-motion/0.1.0.alpha39',
    '/usr/src/gamesir-8k-motion-0.1.0.alpha39',
    '/etc/systemd/system/gamesir-8k-motion@.service',
    '/etc/systemd/system/multi-user.target.wants/gamesir-8k-motion@boot.service',
    '/etc/udev/rules.d/70-gamesir-8k-motion.rules',
    '/run/systemd/system/gamesir-8k-motion@.service',
    '/run/udev/rules.d/70-gamesir-8k-motion.rules',
)


def _motion_conflict(current):
    return (any(os.path.lexists(p) for p in MOTION_CONFLICTS)
            or current not in (LOCAL_39, LOCAL_40, LOCAL_41, LOCAL_42, LOCAL_43, TARGET) and os.path.lexists('/sys/module/gs8_motion'))


# Pin the protected local mtree independently of the visible version string.
LEGACY_MTREE = '8391aa7fdb77c711f4786fad1645ee3b88b0bd46c742d7f4ccda9f5b54a2a346'
PREVIOUS_MTREE = '0d074cbb0da2c13807b1d716d97314351ab3973b54cee8d9fec5c01253c1dd4e'
PUBLIC_25_MTREE = '4e548505b96baa32a897f05032fb27ad771dc03f08113711b22c0616dd5b678c'
PUBLIC_26_MTREE = 'e34a29e40c650583f78d562b0f4fc964707a76dc6c612f71d02f5e6cc9adf8fb'
PUBLIC_28_MTREE = 'b1da8918708ce5106bdb24c179141560629295c6e3991f5bb07b9d887403df4b'
PUBLIC_30_MTREE = '2a19e2bf8455bf7964802883d1feb9fc9fe63ff0915875806331708a625219a6'
LOCAL_27_MTREE = 'dee3b8f61ab28a0dedcbc1cea8784a43a6c10fa5355c0b3a3cc19aec4e6c584a'
LOCAL_29_MTREE = 'dc902fbdf7278ea83e9ee655ca1fe5fa7cc81d3c913bfc4e21e54d2d35551624'
PUBLIC_31_MTREE = '479d45c512104224932295519095049ecdba54ac550977d0aa6eb443b89a5416'
PUBLIC_32_MTREE = 'c2b57ad2dd36655bc36dc7783abeea4e0f5699de85e861e80c9ea2bfa319b504'
LOCAL_33_MTREE = '408e96e1a7598297f72aca5f62540cb8737429f1e46ce80c6851bf0f7362e849'
LOCAL_34_MTREE = '30d2e90ed321654682132853eafcba87cd3a399cfd71423d2eca0f1cf9bcfcb6'
PUBLIC_35_MTREE = '75c2422e0a2a75c67793747015c47827c02e5a2c2fea03b16c1d383be99cd554'
PUBLIC_37_MTREE = '1e010cedea802e709784e66059c7d6e5dad85eb12085856a5da61e0910d6ced7'
PUBLIC_36_MTREE = 'd309d47295c7314c2345f808c88220e01d4bcd07750f88ab4b8786b324fd79fd'
PUBLIC_38_MTREE = '3ce924adf0413f750e9618f2840a883114ab6f22673ba369d3ac53f3fd0fe7dd'
TARGET_MTREE = 'e030a99514fa48064cd29a4016434ecdc5041b99ed7dcbac2296800d25eb6532'
LOCAL_43_MTREE = 'bfd4a24178f461f893671cc3d7ebbddbc7e29919f4783d244df41cb15e1e295a'
LOCAL_42_MTREE = '3ce5230df6141049d60168a29b15f14426886a2bba12bd6a45f824cb35735a58'
LOCAL_41_MTREE = '967e346315f652200cde0ba2bb1676113e046ecb2adb9da959881ff1d7f5ed34'
LOCAL_40_MTREE = '338dcc7e01e55b6a7237ab8c8c91b09ef9e227f499fbaa3af88d13261a098530'
LOCAL_39_MTREE = '5f1886d5e746ea5e76034a268ed4c83ceb81e483a2743da0f33a71f039b65fe3'
DEPENDENCIES = (*DRIVER_DEPENDENCIES, 'polkit')
OPTIONAL = {
    GAMESCOPE: (VERSIONS[GAMESCOPE],),
    'gamesir-native-trigger-bridge': ('0.1.0.alpha1-2', '0.1.0.alpha2-1', '0.1.0.alpha2-2', '0.1.0.alpha2-3'),
    TMR: (VERSIONS[TMR], '0.1.0.alpha1-2', '0.1.0.alpha1-3', '0.1.0.alpha1-4', '0.1.0.alpha1-5', '0.1.0.alpha1-6',
          '0.1.0.alpha1-7', '0.1.0.alpha1-8', '0.1.0.alpha1-9'),
    STEAM: (VERSIONS[STEAM], '0.1.0.alpha3-3', '0.1.0.alpha3-2', '0.1.0.alpha3-1',
            '0.1.0.alpha2-1', '0.1.0.alpha1-1'),
}
DATABASE = Path('/var/lib/pacman')
PACMAN = '/usr/bin/pacman'
REPO = re.compile(r'(?:core|extra|garuda|cachyos(?:-core|-extra)?(?:-v[34]|-znver[45])?)')
NAME = re.compile(r'[a-z0-9][a-z0-9@+_.-]{0,127}')
VERSION = re.compile(r'[A-Za-z0-9][A-Za-z0-9_.+:~-]{0,159}')
ARCHES = ('x86_64', 'x86_64_v2', 'x86_64_v3', 'x86_64_v4')
SESSION = 'gamescope-session-cachyos'
LAUNCHER = Path('/usr/lib/steamos/steam-launcher')
LAUNCH_UNIT = Path('/usr/lib/systemd/user/steam-launcher.service')
UNIT_DIRS = tuple(Path(path) for path in ('/etc/systemd/user', '/etc/xdg/systemd/user',
                                         '/run/systemd/user', '/usr/local/lib/systemd/user',
                                         '/usr/local/share/systemd/user', '/usr/share/systemd/user'))


def _conf(option, repo=None):
    target = ['-r', repo] if repo else []
    return command(['/usr/bin/pacman-conf', *target, option]).splitlines()


def _configuration():
    config = SystemEvidence().configuration()
    config['arch'] = _conf('Architecture')
    if (config['RootDir'] != '/' or config['DBPath'].rstrip('/') != str(DATABASE)
            or 'x86_64' not in config['arch'] or set(config['arch']) - set(ARCHES)
            or config['IgnoreGroup'] or config['LogFile'] != '/var/log/pacman.log'):
        raise BackendError('unknown_state')
    protected(DATABASE, directory=True)
    logfile = Path(config['LogFile'])
    if os.path.lexists(logfile):
        protected(logfile)
    else:
        protected(logfile.parent, directory=True)
    hookdirs = ['/usr/share/libalpm/hooks'] + config['HookDir'].splitlines()
    for path in hookdirs:
        folder = Path(path)
        if not folder.is_absolute() or folder.as_posix() != path.rstrip('/') or '..' in folder.parts:
            raise BackendError('unknown_state')
        if os.path.lexists(folder):
            protected(folder, directory=True)
        else:
            protected(folder.parent, directory=True)
    config['hooks'] = hookdirs
    return config


def _check_guards(config, guards, current):
    # Reuse the executor's protected-file, package-owner and override checks.
    expected = guards[current] if current else {}
    if current:
        extra = (TARGET_ACTIVATION_FILES if current in (LOCAL_39, LOCAL_40, LOCAL_41, LOCAL_42, LOCAL_43, TARGET) else
                 ACTIVATION_FILES if current in PREDECESSORS else {})
        if set(expected) != set(CORE_GUARDS) | set(extra) or not extra.items() <= expected.items():
            raise BackendError('package_changed')
        host = SimpleNamespace(hookdirs=config['hooks'])
        SystemPackages.attest_core_guard(host, SimpleNamespace(guards=expected.items()))
    for folder in config['hooks']:
        for path in Path(folder).glob('*gamesir*.hook'):
            if path.as_posix().lstrip('/') not in expected:
                # A legacy first-install hook could bypass activation checks.
                raise BackendError('runtime_conflict')
    if any(os.path.lexists('/' + relative) for relative in (*CORE_GUARDS, *ACTIVATION_FILES)
           if relative not in expected):
        raise BackendError('runtime_conflict')


def _intact(current, name=CORE):
    # -Qkk compares contents to the local package's mtree. Missing mtree
    # metadata cannot be interpreted as a successful integrity check.
    protected(DATABASE / 'local' / (name + '-' + current) / 'mtree')
    report = command([PACMAN, '-Qkk', '--', name], acceptable=(0, 1))
    match = re.fullmatch(re.escape(name) + r': ([1-9][0-9]*) total files, ([0-9]+) altered files?', report)
    if not match:
        raise BackendError('package_changed')
    return match[2] == '0'


def _matches_mtree(current, expected):
    mtree = protected(DATABASE / 'local' / (CORE + '-' + current) / 'mtree')
    return (mtree.stat().st_size <= 1024 * 1024
            and hashlib.sha256(mtree.read_bytes()).hexdigest() == expected)


def _verified_previous(current=PREVIOUS):
    pins = {LEGACY: LEGACY_MTREE, PREVIOUS: PREVIOUS_MTREE,
            PUBLIC_25: PUBLIC_25_MTREE, PUBLIC_26: PUBLIC_26_MTREE, LOCAL_27: LOCAL_27_MTREE,
            PUBLIC_28: PUBLIC_28_MTREE, LOCAL_29: LOCAL_29_MTREE, PUBLIC_30: PUBLIC_30_MTREE,
            PUBLIC_31: PUBLIC_31_MTREE, PUBLIC_32: PUBLIC_32_MTREE, LOCAL_33: LOCAL_33_MTREE,
            LOCAL_34: LOCAL_34_MTREE, PUBLIC_35: PUBLIC_35_MTREE, PUBLIC_36: PUBLIC_36_MTREE,
            PUBLIC_37: PUBLIC_37_MTREE, PUBLIC_38: PUBLIC_38_MTREE, LOCAL_39: LOCAL_39_MTREE,
            LOCAL_40: LOCAL_40_MTREE, LOCAL_41: LOCAL_41_MTREE, LOCAL_42: LOCAL_42_MTREE, LOCAL_43: LOCAL_43_MTREE}
    return current in pins and _matches_mtree(current, pins[current]) and _intact(current)


def kernel_package(kernel, inventory):
    """Identify the owner of the running kernel, including its exact flavour."""
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.+-]{0,159}', kernel):
        raise BackendError('missing_headers')
    folder = Path('/usr/lib/modules') / kernel
    try:
        base = protected(folder / 'pkgbase')
        name = read(base, 128)
        if (not re.fullmatch(r'linux(?:-[a-z0-9][a-z0-9._+-]{0,80})?', name)
                or name not in inventory or command([PACMAN, '-Qoq', '--', str(base)]) != name):
            raise BackendError('missing_headers')
    except (FileNotFoundError, NotADirectoryError):
        raise BackendError('missing_headers') from None
    return name


def _header(kernel, inventory):
    name = kernel_package(kernel, inventory)
    folder = Path('/usr/lib/modules') / kernel
    headers = name + '-headers'
    if headers in inventory:
        if inventory[headers] != inventory[name]:
            raise BackendError('system_update_required')
        try:
            build = protected((folder / 'build').resolve(strict=True), directory=True)
            for relative in ('Module.symvers', 'Makefile', 'include/config/auto.conf',
                             'include/generated/compile.h', 'include/generated/utsrelease.h'):
                if not protected(build / relative).stat().st_size:
                    return headers, inventory[name]
            uts = build / 'include/generated/utsrelease.h'
            if (read(uts, 512) == '#define UTS_RELEASE "' + kernel + '"'
                    and command([PACMAN, '-Qoq', '--', str(uts)]) == headers):
                return None, None
        except (FileNotFoundError, NotADirectoryError):
            pass
    return headers, inventory[name]


def _dependency_rows(requested, inventory, header, header_version, arches):
    """Include transitive packages, but no replacement of installed software."""
    try:
        text = command([PACMAN, '-Sp', '--print-format', '%r %n %v %h %a', '--', *requested])
    except BackendError:
        raise BackendError('system_update_required' if header else 'missing_dependencies') from None
    rows = {}
    for line in text.splitlines():
        fields = line.split()
        if len(fields) != 5:
            raise BackendError('missing_dependencies')
        repo, name, ver, sha, arch = fields
        if (not REPO.fullmatch(repo) or not NAME.fullmatch(name) or name in rows or len(rows) >= 128
                or name.startswith('gamesir-') or not VERSION.fullmatch(ver) or not HEX.fullmatch(sha)
                or arch not in (*arches, 'any')):
            raise BackendError('missing_dependencies')
        if (name in inventory and name != header) or (name == header and ver != header_version):
            raise BackendError('system_update_required')
        rows[name] = (repo, ver, sha)
    if not set(requested) <= set(rows):
        raise BackendError('missing_dependencies')
    return rows


def _repositories(rows):
    if not rows:
        return {}
    if (_conf('CacheDir') != ['/var/cache/pacman/pkg/'] or _conf('GPGDir') != ['/etc/pacman.d/gnupg/']
            or _conf('DownloadUser') not in ([], ['alpm'])):
        raise BackendError('missing_dependencies')
    # Even an older configuration omitting DownloadUser must use the
    # unprivileged pacman account. ALPM must fail if that is unavailable.
    protected('/etc/pacman.d/gnupg', directory=True)
    protected('/var/cache/pacman/pkg', directory=True)
    default = _conf('SigLevel')
    required = {'PackageRequired', 'PackageTrustedOnly', 'DatabaseTrustedOnly'}
    repos = {}
    for repo in sorted({record[0] for record in rows.values()}):
        protected(DATABASE / 'sync' / (repo + '.db'))
        levels = set(_conf('SigLevel', repo) or default)
        # pacman-conf expands $repo and $arch. Use no custom transfer command,
        # no local files and no HTTP fallback. Never weaken a required DB signature.
        servers = [url for url in _conf('Server', repo) if re.fullmatch(
            r'https://[A-Za-z0-9.-]+(?::[0-9]{1,5})?/[A-Za-z0-9._~+%/-]{1,1024}', url)]
        if (levels not in (required | {'DatabaseOptional'}, required | {'DatabaseRequired'})
                or not {'Install', 'All'}.intersection(_conf('Usage', repo)) or not servers):
            raise BackendError('missing_dependencies')
        repos[repo] = (servers, 'DatabaseRequired' not in levels)
    return repos


def _gamescope_supported(*, repairing=False):
    """The Gamescope drop-in replaces ExecStart. Never discard vendor arguments."""
    try:
        for path in (LAUNCHER, LAUNCH_UNIT):
            protected(path)
            if command([PACMAN, '-Qoq', '--', str(path)]) != SESSION:
                return False
        if not LAUNCHER.stat().st_mode & 0o111:
            return False
        for directory in (*UNIT_DIRS, LAUNCH_UNIT.parent):
            unit = directory / LAUNCH_UNIT.name
            if unit != LAUNCH_UNIT and os.path.lexists(unit):
                return False
            for path in unit.with_suffix('.service.d').glob('*.conf'):
                if (not repairing or unit != LAUNCH_UNIT or path.name != '50-gamesir-native.conf'
                        or command([PACMAN, '-Qoq', '--', str(path)]) != GAMESCOPE):
                    return False
        section = ''
        settings = []
        for line in read(LAUNCH_UNIT, 16384).splitlines():
            line = line.strip()
            if line.endswith('\\'):
                return False
            if line.startswith('['):
                section = line
            key, _, value = line.partition('=')
            if section == '[Service]' and key.strip() in ('ExecStart', 'Type'):
                settings.append((key.strip(), value.strip()))
        return sorted(settings) == [('ExecStart', '/usr/lib/steamos/steam-launcher'), ('Type', 'exec')]
    except (OSError, ValueError):
        return False


def _integrations(inventory, config, allow_local):
    """Toggle one reviewed integration at a time. Never fetch a desktop session."""
    offered = []
    for action, name in INTEGRATIONS.items():
        if action.endswith('_off'):
            if (inventory.get(name) in OPTIONAL[name] and not (name == STEAM and GAMESCOPE in inventory)
                    and not any(fnmatch.fnmatchcase(name, pat) for pat in config['HoldPkg'].splitlines())):
                offered.append(action)
        elif (name not in inventory and allow_local and
              not any(fnmatch.fnmatchcase(name, pat) for pat in config['IgnorePkg'].splitlines())):
            if name == STEAM and 'bash' in inventory and GAMESCOPE not in inventory:
                offered.append(action)
            if (name == GAMESCOPE and inventory.get(STEAM) == VERSIONS[STEAM]
                    and SESSION in inventory and _gamescope_supported()):
                offered.append(action)
    return offered


def _repair_integrations(inventory, config):
    """Upgrade an enabled Steam mapping. Damaged integrations require manual repair."""
    damaged = []
    upgrade_steam = False
    for name in (STEAM, GAMESCOPE):
        installed = inventory.get(name)
        if (installed not in OPTIONAL[name] or any(fnmatch.fnmatchcase(name, pat)
                for key in ('IgnorePkg', 'HoldPkg') for pat in config[key].splitlines())):
            continue
        if name == STEAM and ('bash' not in inventory or
                installed != VERSIONS[STEAM] and version_compare(installed, VERSIONS[STEAM]) >= 0):
            continue
        if name == GAMESCOPE and (SESSION not in inventory or
                (inventory.get(STEAM) != VERSIONS[STEAM] and not upgrade_steam and STEAM not in damaged)):
            continue
        if _intact(installed, name):
            if name == STEAM and installed != VERSIONS[STEAM]:
                upgrade_steam = True
        elif name == STEAM or _gamescope_supported(repairing=True):
            damaged.append(name)
    return damaged, upgrade_steam


def _review(kernel, version, inventory, guards, *, locked=False):
    current = inventory.get(CORE)
    remove = [p for p in (*OPTIONAL, CORE) if p in inventory] if current else []
    config, rows, repos = {}, {}, {}
    local_levels = []
    install_error = remove_error = ''
    reinstall = current != version
    helper = helper_installed(inventory)
    add_helper = inventory.get(TMR) != VERSIONS[TMR] or not helper
    verified_previous = False
    integrations = []
    repair_integrations = []
    upgrade_steam = False
    if not locked and os.path.lexists(DATABASE / 'db.lck'):
        install_error = remove_error = 'package_database_locked'
    elif (version not in guards or current is not None and
          (current not in guards or current != version and version_compare(current, version) >= 0)):
        install_error = remove_error = 'unsupported_version'
    else:
        try:
            config = _configuration()
            _check_guards(config, guards, current)
        except (BackendError, OSError, ValueError):
            install_error = remove_error = 'package_changed'
    if not install_error:
        if (any(p != CORE and inventory[p] not in OPTIONAL[p] for p in remove) or
                any(fnmatch.fnmatchcase(p, pat) for p in remove for pat in config['HoldPkg'].splitlines())):
            remove_error = 'unsupported_version'
        try:
            if TMR in inventory and inventory[TMR] not in OPTIONAL[TMR]:
                raise BackendError('unsupported_version')
            if _motion_conflict(current) or override_enabled() is False:
                raise BackendError('runtime_conflict')
            if current in PREDECESSORS:
                verified_previous = _verified_previous(current)
            reinstall = reinstall or not _intact(current)
            # LocalFileSigLevel inherits SigLevel when unspecified.
            local_levels = _conf('LocalFileSigLevel') or _conf('SigLevel')
            allow_local = 'PackageRequired' not in local_levels
            if not allow_local and (reinstall or add_helper):
                raise BackendError('verification_failed')
            missing = [p for p in DEPENDENCIES if p not in inventory]
            header, header_version = _header(kernel, inventory)
            if header:
                missing.append(header)
            if missing:
                rows = _dependency_rows(missing, inventory, header, header_version, config['arch'])
                repos = _repositories(rows)
            targets = [*rows, CORE]
            if add_helper:
                targets.append(TMR)
            if any(fnmatch.fnmatchcase(p, pat) for p in targets
                   for pat in config['IgnorePkg'].splitlines()):
                raise BackendError('missing_dependencies')
            if current and allow_local:
                repair_integrations, upgrade_steam = _repair_integrations(inventory, config)
            if not reinstall and not rows and not add_helper:
                integrations = _integrations(inventory, config, allow_local)
        except BackendError as error:
            install_error = error.code if error.code in (
                'system_update_required', 'missing_headers', 'missing_dependencies',
                'unsupported_version', 'runtime_conflict', 'verification_failed', 'package_changed') else 'package_changed'
        except (OSError, ValueError):
            install_error = 'package_changed'
    plan = dict(dependencies=sorted(rows), remove=remove, reinstall=reinstall,
                verified_previous=verified_previous, helper=helper, add_helper=add_helper,
                integrations=integrations, repair_integrations=repair_integrations, upgrade_steam=upgrade_steam,
                install_error=install_error, remove_error=remove_error,
                policy=digest([config, local_levels, rows, repos]),
                token=digest([kernel, version, inventory, config, local_levels, rows, repos]))
    return plan, config, rows, repos


def inspect_packages(kernel, version, inventory, guards):
    return _review(kernel, version, inventory, guards)[0]


class DesktopAlpm(Alpm):
    def __init__(self, library, root, database, config, repos):
        super().__init__(library, root, database, config['hooks'])
        try:
            ptr, string = C.c_void_p, C.c_char_p
            for name, args in (('repo', [ptr, string, C.c_int]), ('server', [ptr, string, string]),
                               ('download_failed', [ptr]), ('as_dependency', [ptr, string, string]),
                               ('dependency', [ptr, string, string, string, string])):
                fn = getattr(self.lib, 'gs_alpm_' + name)
                fn.argtypes, fn.restype = args, C.c_int
            for arch in config['arch']:
                self.call('option', b'Architecture', arch.encode('ascii'))
            for key in ('LogFile', 'NoUpgrade', 'NoExtract', 'IgnorePkg'):
                for value in config[key].splitlines():
                    self.call('option', key.encode('ascii'), os.fsencode(value))
            self.call('option', b'CheckSpace', b'1')
            if repos:
                self.call('option', b'GPGDir', b'/etc/pacman.d/gnupg/')
                self.call('option', b'CacheDir', b'/var/cache/pacman/pkg/')
                self.call('option', b'DownloadUser', b'alpm')
                for name, (servers, optional) in repos.items():
                    self.call('repo', name.encode('ascii'), int(optional))
                    for server in servers:
                        self.call('server', name.encode('ascii'), server.encode('ascii'))
        except Exception:
            self.close()
            raise

    def commit(self):
        try:
            super().commit()
        except BackendError as error:
            if self.ctx and self.lib.gs_alpm_download_failed(self.ctx):
                raise BackendError('offline') from error
            raise


def _commit(db, inventory, additions, remove, rows, core, progress, *, extra=(), handover=None):
    """Commit only the confirmed exact delta while holding ALPM's own lock."""
    if db.rows() != tuple(sorted(inventory.items())):
        raise BackendError('host_changed')
    for name in set((*remove, *additions)).intersection(inventory):
        if db.lib.gs_alpm_scriptlet(db.ctx, name.encode('ascii')) != 0:
            raise BackendError('package_changed')
    for name in remove:
        db.call('remove', name.encode('ascii'))
    for name, (repo, ver, sha) in rows.items():
        db.call('dependency', repo.encode('ascii'), name.encode('ascii'), ver.encode('ascii'), sha.encode('ascii'))
    if core is not None:
        db.call('add', os.fsencode(core))
    for path in extra:
        db.call('add', os.fsencode(path))
    db.call('prepare')
    if (db.rows(1) != tuple(sorted(additions.items()))
            or db.rows(2) != tuple(sorted((p, inventory[p]) for p in remove))):
        raise BackendError('host_changed')
    # Defer only a fully prepared, verified delta. On the next boot we
    # prepare it again under lock and execute the original removal guard.
    if handover is not None and handover():
        return 'scheduled'
    if CORE in additions or rows:
        progress('building')
    db.commit()
    after = {**inventory, **additions}
    for name in remove:
        del after[name]
    if db.rows() != tuple(sorted(after.items())):
        raise BackendError('verification_failed')
    for name in sorted(rows.keys() - inventory.keys()):
        db.call('as_dependency', name.encode('ascii'), additions[name].encode('ascii'))


def _stage(cache, filename, data):
    path = Path(cache) / filename
    with path.open('xb') as stream:
        os.fchmod(stream.fileno(), 0o600)
        stream.write(data)
    return path


def apply_packages(action, kernel, version, inventory, guards, plan, package_bytes, progress, *, handover=None):
    if os.geteuid() != 0:
        raise BackendError('unknown_state')
    if (action not in ('install', 'repair', 'remove', *INTEGRATIONS)
            or (action == 'install') != (CORE not in inventory)):
        raise BackendError('host_changed')
    review, config, rows, repos = _review(kernel, version, inventory, guards)
    if review != plan or action in INTEGRATIONS and action not in review['integrations']:
        raise BackendError('host_changed')
    removing = action == 'remove'
    error = review['remove_error' if removing else 'install_error']
    if error:
        raise BackendError(error)
    if removing or action in INTEGRATIONS:
        rows, repos = {}, {}
    primary = action in ('install', 'repair')
    reinstall = primary and review['reinstall']
    companions = [TMR] if primary and review['add_helper'] else []
    if action == 'repair':
        if review['upgrade_steam']:
            companions.append(STEAM)
        companions.extend(review['repair_integrations'])
    if primary and not reinstall and not rows and not companions:
        return
    if rows:
        progress('dependencies')
    additions = {name: record[1] for name, record in rows.items()}
    remove = review['remove'] if removing else []
    if action in INTEGRATIONS:
        if action.endswith('_on'):
            companions.append(INTEGRATIONS[action])
        else:
            remove = [INTEGRATIONS[action]]
    progress('removing' if remove else 'repairing' if action == 'repair' else 'installing')
    with tempfile.TemporaryDirectory(prefix='gamesir-', dir=protected('/var/cache', directory=True)) as cache:
        core = None
        extra = []
        if reinstall:
            if type(package_bytes) is not bytes or not 0 < len(package_bytes) <= MAX_PACKAGE:
                raise BackendError('verification_failed')
            # Authenticated internally by the worker before calling us. Never
            # extract or re-open an archive from a user-controlled location.
            core = _stage(cache, hashlib.sha256(package_bytes).hexdigest() + '.pkg.tar.gz', package_bytes)
            additions[CORE] = version
        for name in companions:
            extra.append(_stage(cache, *archive_bytes(name)))
            additions[name] = VERSIONS[name]
        db = None
        try:
            db = DesktopAlpm(Path(__file__).with_name('alpm_bridge.so'), '/', DATABASE, config, repos)
            db.acquire()
            if _review(kernel, version, inventory, guards, locked=True)[0] != review:
                raise BackendError('host_changed')
            if _commit(db, inventory, additions, remove, rows, core, progress,
                       extra=extra, handover=handover) == 'scheduled':
                return 'scheduled'
        except BackendError as exc:
            if exc.code in ('host_changed', 'package_changed', 'verification_failed', 'offline',
                            'receiver_update_failed'):
                raise
            if exc.code == 'alpm_lock_failed':
                raise BackendError('package_database_locked') from exc
            raise BackendError('removal_failed' if remove else 'package_failed') from exc
        finally:
            if db is not None:
                db.close()
    for name in companions:
        if not _intact(VERSIONS[name], name):
            raise BackendError('verification_failed')
    if primary:
        after = {**inventory, **additions}
        # Every handover from a previous build requires an attested replacement.
        if (reinstall and inventory.get(CORE) in HANDOVER_PREDECESSORS
                and not _matches_mtree(version, TARGET_MTREE)):
            raise BackendError('verification_failed')
        if not _intact(version) or _header(kernel, after)[0] is not None or not helper_installed(after):
            raise BackendError('verification_failed')
        _check_guards(config, guards, version)
