# SPDX-License-Identifier: GPL-2.0-only
"""Shared desktop and privileged planning. No writes or authentication on inspection."""
import hashlib
import json
import os
from pathlib import Path
import re

from artifacts import BackendError, Catalog, Review
from desktop_tmr import ARCHIVES, GAMESCOPE, INTEGRATIONS, STEAM, helper_installed
from package_host import command, DEPENDENCIES, read

CORE = 'gamesir-native-dkms'
LEGACY = '0.1.0.alpha3-23'
PREVIOUS = '0.1.0.alpha3-24'
PUBLIC_25 = '0.1.0.alpha3-25'
PUBLIC_26 = '0.1.0.alpha3-26'
LOCAL_27 = '0.1.0.alpha3-27'
PUBLIC_28 = '0.1.0.alpha3-28'
LOCAL_29 = '0.1.0.alpha3-29'
PUBLIC_30 = '0.1.0.alpha3-30'
PUBLIC_31 = '0.1.0.alpha3-31'
PUBLIC_32 = '0.1.0.alpha3-32'
LOCAL_33 = '0.1.0.alpha3-33'
LOCAL_34 = '0.1.0.alpha3-34'
PUBLIC_35 = '0.1.0.alpha3-35'
PUBLIC_36 = '0.1.0.alpha3-36'
PUBLIC_37 = '0.1.0.alpha3-37'
PUBLIC_38 = '0.1.0.alpha3-38'
LOCAL_39 = '0.1.0.alpha3-39'
LOCAL_40 = '0.1.0.alpha3-40'
LOCAL_41 = '0.1.0.alpha3-41'
LOCAL_42 = '0.1.0.alpha3-42'
LOCAL_43 = '0.1.0.alpha3-43'
BOOT_PREDECESSORS = (LEGACY, PREVIOUS)
HANDOVER_PREDECESSORS = (PUBLIC_25, PUBLIC_26, LOCAL_27, PUBLIC_28, LOCAL_29, PUBLIC_30, PUBLIC_31, PUBLIC_32, LOCAL_33, LOCAL_34, PUBLIC_35, PUBLIC_36, PUBLIC_37, PUBLIC_38, LOCAL_39, LOCAL_40, LOCAL_41, LOCAL_42, LOCAL_43)
PREDECESSORS = (*BOOT_PREDECESSORS, *HANDOVER_PREDECESSORS)
TARGET = '0.1.0.alpha3-44'
HANDOVER_VERSIONS = (*HANDOVER_PREDECESSORS, TARGET)
SOURCE = 'de5bdf7abb1b41aef082005770698f463d8d4fe9'
# Revision 25 introduced in-place handover for managed receivers.
OLD_GUARDS = {
    'usr/lib/gamesir-native/prepare_remove.py': 'e0409e421cea644f1db05947cd16afbdd30bf4e51c2d141c6bc2d3d92f02547f',
    'usr/share/libalpm/hooks/60-gamesir-native-release.hook': '4a478c84c0bc347c0bc76968ac918e1063e374f49b1040381f343adf6769b44b',
    'usr/share/libalpm/hooks/60-gamesir-native-upgrade.hook': '1eaa0750b04e6edced4730e624b858df51387996ddea2f151727f8d3f8eccff9',
}
HANDOVER_GUARDS = {**OLD_GUARDS, 'usr/lib/gamesir-native/prepare_remove.py':
               '00fe61b615a93b8df2ec132d782916aad2d417fefaea0e65c304296c1b195b5c'}
PREVIOUS_GUARD_FILES = {**HANDOVER_GUARDS, 'usr/lib/gamesir-native/prepare_remove.py':
               '198088e0d3eaec00458e01f1b32ab3dce32229ff5fdbd3876119b4fcee515bff'}
ACTIVATION_FILES = {
    'usr/lib/gamesir-native/activate_first_install.py': '8629bfdc89f34fc9c0cd28495703472cfa2b66754ffebb9aae47348f28f0d803',
    'usr/share/libalpm/hooks/99-gamesir-native-first-install.hook': '4302198e402eee7bfeb15f75f2bd0d084bdd25dcae4bacd20141c056f4b08e42',
}
HISTORY = (*(f'0.1.0.alpha3-{n}' for n in ('16', '17', '18', '19', '20', '20.1', '20.2')), *PREDECESSORS)
GUARDS = {version: OLD_GUARDS for version in HISTORY}
for version in BOOT_PREDECESSORS:
    GUARDS[version] = {**OLD_GUARDS, **ACTIVATION_FILES}
for version in HANDOVER_PREDECESSORS:
    guards = PREVIOUS_GUARD_FILES if version in (PUBLIC_35, PUBLIC_36, PUBLIC_37, PUBLIC_38) else HANDOVER_GUARDS
    GUARDS[version] = {**guards, **ACTIVATION_FILES}
LOCAL_39_GUARD_FILES = {**PREVIOUS_GUARD_FILES, 'usr/lib/gamesir-native/prepare_remove.py':
               'bd01be1eca0daf6d719aabf790c86078d6aff75355ea469bcdb39286ace66c52'}
TARGET_ACTIVATION_FILES = {**ACTIVATION_FILES, 'usr/lib/gamesir-native/activate_first_install.py':
                           'f5111632c2a7ff646775d6ba0ca183b30ed6b007e253891ab7fa98a584453297'}
GUARDS[LOCAL_39] = {**LOCAL_39_GUARD_FILES, **TARGET_ACTIVATION_FILES}
GUARD_FILES = {**LOCAL_39_GUARD_FILES, 'usr/lib/gamesir-native/prepare_remove.py':
               '6f886cb9cdc8b454d2ce57a53121411640cb34b0170980075077095eaeceb517'}
for version in (LOCAL_40, LOCAL_41, LOCAL_42, LOCAL_43):
    GUARDS[version] = {**GUARD_FILES, **TARGET_ACTIVATION_FILES}
GUARDS[TARGET] = {**GUARD_FILES, **TARGET_ACTIVATION_FILES}
REVIEW = Review('core', TARGET, 'ad5d25aa791903d3ab8af84b3605a82a7b0ee73ac53bffa80648482b91efd76f',
                2548019, SOURCE, 'vlocal-44', DEPENDENCIES, HISTORY, tuple(GUARD_FILES.items()))
CORE_ACTIONS = ('install', 'repair', 'remove')
MANAGER_ACTIONS = ('pause', 'resume', 'recover')
ACTIONS = (*CORE_ACTIONS, *MANAGER_ACTIONS, *INTEGRATIONS)
STEPS = ('checking', 'receiver_update', 'receiver_handover', 'dependencies', 'installing', 'repairing', 'building', 'activating',
         'verifying', 'removing')
PLATFORMS = ('cachyos', 'garuda')


def check_core(data):
    try:
        Catalog((REVIEW,)).verify('core', data)
    except BackendError:
        raise BackendError('invalid_payload') from None


def token(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def desktop_session(uid):
    """Match the calling user's active local graphical logind session on both sides."""
    if type(uid) is not int or uid <= 0:
        raise BackendError('unsupported_desktop')
    sid = command(['/usr/bin/loginctl', 'show-user', str(uid), '-p', 'Display', '--value'])
    if not re.fullmatch('[a-zA-Z0-9_]{1,32}', sid):
        raise BackendError('unsupported_desktop')
    raw = command(['/usr/bin/loginctl', 'show-session', sid, '-p', 'User', '-p', 'Type',
                   '-p', 'Class', '-p', 'Remote', '-p', 'Active', '-p', 'Desktop'])
    settings = dict(line.split('=', 1) for line in raw.splitlines())
    if (settings.get('User') != str(uid) or settings.get('Active') != 'yes'
            or settings.get('Remote') != 'no' or settings.get('Class') != 'user'
            or settings.get('Type') not in ('wayland', 'x11')
            or 'gamescope' in settings.get('Desktop', '').lower()):
        raise BackendError('unsupported_desktop')
    return sid


def inventory():
    if Path('/var/lib/pacman/db.lck').exists():
        raise BackendError('package_database_locked')
    items = {}
    for line in command(['/usr/bin/pacman', '-Q']).splitlines():
        fields = line.split()
        if len(fields) != 2 or fields[0] in items or len(items) >= 50000:
            raise BackendError('unknown_state')
        items[fields[0]] = fields[1]
    if 'pacman' not in items:
        raise BackendError('unknown_state')
    return items


def platform_facts():
    release = os.uname()
    ids = re.findall(r"""^ID=["']?([a-z0-9_-]+)["']?$""", read('/etc/os-release', 32768), re.M)
    if (len(ids) != 1 or ids[0] not in PLATFORMS or release.machine != 'x86_64'
            or not re.fullmatch(r'[A-Za-z0-9_.+\-]{1,160}', release.release)):
        raise BackendError('unsupported_platform')
    if (command(['/usr/bin/pacman-conf', 'RootDir']) != '/'
            or command(['/usr/bin/pacman-conf', 'DBPath']).rstrip('/') != '/var/lib/pacman'):
        raise BackendError('unsupported_platform')
    lockdown = Path('/sys/kernel/security/lockdown')
    enforce = Path('/sys/module/module/parameters/sig_enforce')
    restricted = ((lockdown.exists() and '[none]' not in read(lockdown, 1024))
                  or (enforce.exists() and read(enforce, 16) in ('Y', '1')))
    return dict(distribution=ids[0], kernel=release.release,
                boot=read('/proc/sys/kernel/random/boot_id', 80), restricted=restricted,
                inventory=inventory())


def observe(uid):
    session = desktop_session(uid)
    return dict(platform_facts(), uid=uid, session=session)


def view(state, error='', **kw):
    return dict({'state': state, 'error': error, 'distribution': '', 'kernel': '', 'installed': '',
                 'version': TARGET, 'actions': [], 'dependencies': [], 'remove': [],
                 'fingerprint': '', 'receiver': 'unknown', 'step': '',
                 'tmr': False, 'steam': False, 'gamescope': False, 'upgrade_steam': False,
                 'auto_update': False, 'steam_only': False}, **kw)


def fault(code):
    return view('busy' if code == 'package_database_locked' else 'blocked', code)


def plan(host, runtime, packages):
    kernel, rows = host['kernel'], host['inventory']
    version = rows.get(CORE, '')
    public = view('available', distribution=host['distribution'], kernel=kernel, installed=version,
                  receiver=runtime.get('receiver', 'unknown'), tmr=packages.get('helper', False),
                  steam=STEAM in rows, gamescope=GAMESCOPE in rows,
                  upgrade_steam=packages.get('upgrade_steam', False))
    if host['distribution'] not in PLATFORMS:
        raise BackendError('unsupported_platform')
    if version and version not in GUARDS:
        from package_alpm import version_compare
        try:
            newer = version_compare(version, TARGET) > 0
        except BackendError:
            newer = False
        public.update(state='newer' if newer else 'blocked', error='unsupported_version')
        return public
    error = packages['install_error']
    if host['restricted']:
        error = 'secure_boot'
    if not version and runtime.get('unit'):
        error = 'runtime_conflict'
    if runtime['state'] == 'blocked':
        error = runtime.get('error') or 'runtime_conflict'
    if version:
        public.update(state=runtime['state'], error=runtime.get('error', ''))
        # A reviewed Steam update alone leaves a working driver usable, including
        # the explicit Resume action after a direct xpad pause.
        healthy = (runtime.get('unit') is True and not runtime.get('error')
                   and runtime['state'] in ('ready', 'active', 'waiting', 'missing', 'paused'))
        public['steam_only'] = bool(
            not error and healthy and version == TARGET and public['steam'] and public['upgrade_steam']
            and public['tmr'] and not packages['reinstall'] and not packages['dependencies']
            and not packages.get('add_helper') and not packages.get('repair_integrations'))
        if (runtime['state'] != 'restart' and (packages['reinstall'] or packages['dependencies']
                                              or packages.get('add_helper') or packages.get('repair_integrations')
                                              or public['upgrade_steam'] and not public['steam_only']
                                              or version != TARGET or runtime.get('unit') is False)):
            public.update(state='repair', error='')
        if not error and public['state'] != 'restart':
            public['actions'].append('repair')
            # Never include unrelated repairs in an automatic update.
            driver_update = (
                version in PREDECESSORS and packages.get('verified_previous') is True
                and packages['reinstall'] and not packages.get('repair_integrations'))
            public['auto_update'] = bool(
                healthy and not packages['remove_error'] and (driver_update or public['steam_only']))
        if not packages['remove_error'] and CORE in packages['remove']:
            public['remove'] = list(packages['remove'])
            public['actions'].append('remove')
        # A private manager pause cannot be inferred from absent public input.
        # Offer explicit requests, then recheck the authenticated service.
        if (not error and version == TARGET and runtime.get('unit') and
                public['state'] in ('missing', 'waiting', 'active', 'ready', 'paused')):
            public['actions'].extend(MANAGER_ACTIONS)
            public['actions'].extend(packages.get('integrations', ()))
        elif version in (PUBLIC_35, PUBLIC_36, PUBLIC_37, PUBLIC_38, LOCAL_39, LOCAL_40, LOCAL_41, LOCAL_42, LOCAL_43) and public['auto_update']:
            # Only an explicit resume can clear a direct xpad pause before
            # updating. The UI and worker both check the existing receipt.
            public['actions'].append('resume')
    elif not error:
        public['actions'].append('install')
    if error or not public['actions'] and public['state'] != 'restart':
        reason = error or packages['remove_error'] or 'unknown_state'
        public.update(state=fault(reason)['state'], error=reason)
    public['dependencies'] = list(packages['dependencies'])
    # Never bind volatile controller telemetry or the displayed charge level.
    public['fingerprint'] = token([host, runtime['token'], packages, public['actions'],
                                   public['auto_update'], public['steam_only'], REVIEW.digest, ARCHIVES])
    return public


def inspect_plan(uid):
    from desktop_packages import inspect_packages
    from desktop_receiver import pending
    from desktop_runtime import inspect_runtime
    host = observe(uid)
    installed = host['inventory'].get(CORE, '')
    # Check the currently installed module against its own interface contract.
    runtime = inspect_runtime(host['kernel'], installed if installed in GUARDS else TARGET)
    if installed and installed not in GUARDS:
        packages = dict(helper=helper_installed(host['inventory']))
    else:
        packages = inspect_packages(host['kernel'], TARGET, host['inventory'], GUARDS)
    if Path('/var/lib/pacman/db.lck').exists():
        raise BackendError('package_database_locked')
    result = plan(host, runtime, packages)
    if installed in PREDECESSORS and pending():
        result.update(state='scheduled', error='', actions=[], auto_update=False, fingerprint='')
    return result, host, packages


def require_action(public, action, fingerprint):
    if (action not in ACTIONS or action not in public['actions']
            or not isinstance(fingerprint, str) or not re.fullmatch('[0-9a-f]{64}', fingerprint)
            or fingerprint != public['fingerprint']):
        raise BackendError('host_changed')
