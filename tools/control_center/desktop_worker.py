# SPDX-License-Identifier: GPL-2.0-only
"""Single authorized transaction. Never install this as a persistent helper."""
import fcntl
import json
import os
from pathlib import Path
import stat

from artifacts import BackendError
from desktop_haptics import ensure_access
from desktop_plan import (CORE, GUARDS, HANDOVER_VERSIONS, MANAGER_ACTIONS, TARGET, check_core,
                          inspect_plan, inventory, require_action)
from desktop_receiver import schedule
from desktop_tmr import INTEGRATIONS, STEAM, TMR, VERSIONS


def _recover_original(host, warm, source, progress):
    """Only restore an intact, fully stopped original after a failed commit.
    Never roll files back, replace a live module or retry the transaction.
    """
    from desktop_packages import _check_guards, _configuration, _intact
    import desktop_runtime as runtime

    version = host['inventory'][CORE]
    kernel = host['kernel']
    if inventory() != host['inventory'] or not _intact(version):
        return
    _check_guards(_configuration(), GUARDS, version)
    service, saved = runtime._service(version), runtime._saved()
    if (service['ActiveState'] == 'inactive' and service['SubState'] == 'dead'
            and service['UnitFileState'] == 'enabled' and saved and saved['paused']
            and not saved['leases'] and not os.path.lexists(runtime.SOCKET)
            and runtime._loaded() is None and source
            and runtime._module(kernel, runtime._target(kernel, version), version) == source):
        runtime.finish_change('repair', kernel, version, progress,
                              prior_paused=False, replaced=True, warm=warm)


def transaction(action, fingerprint, uid, package, progress):
    from desktop_packages import apply_packages
    from desktop_runtime import finish_change, handover_snapshot, manager_change, pre_change, upgrade_source

    progress('checking')
    check_core(package)
    public, host, plan = inspect_plan(uid)
    require_action(public, action, fingerprint)
    steam_only = action == 'repair' and public['steam_only']
    prior = pre_change(action, public['installed'])
    if steam_only and type(prior) is not bool:
        raise BackendError('host_changed')
    previous_source = None
    warm = original = None
    handover = None
    if action == 'repair' and public['auto_update'] and plan['reinstall']:
        previous_source = upgrade_source(host['kernel'], public['installed'])

    if action == 'repair' and plan['reinstall'] and public['installed'] in HANDOVER_VERSIONS:
        def handover():
            nonlocal warm, original
            snapshot = handover_snapshot(prior, public['installed'])
            if snapshot or previous_source:
                original = upgrade_source(host['kernel'], public['installed'])
                if previous_source and previous_source != original:
                    raise BackendError('host_changed')
            if snapshot:
                progress('receiver_handover')
                warm = snapshot
            return False
    elif previous_source:
        def handover():
            return schedule(host, plan, prior, previous_source, progress)
    # From here, losing the result must never lead to a blind second attempt.
    progress('committing')
    if action in MANAGER_ACTIONS:
        return manager_change(action, host['kernel'], public['installed'], progress, prior_paused=prior)['state']
    try:
        outcome = apply_packages(action, host['kernel'], TARGET, host['inventory'], GUARDS, plan,
                                 package, progress, handover=handover)
    except BackendError as error:
        if warm and error.code == 'package_failed':
            _recover_original(host, warm, original, progress)
        raise
    if outcome == 'scheduled':
        return 'scheduled'
    changed = inventory()
    if action == 'remove':
        if any(name in changed for name in plan['remove']):
            raise BackendError('removal_failed')
    elif changed.get(CORE) != TARGET or changed.get(TMR) != VERSIONS[TMR]:
        raise BackendError('verification_failed')
    elif action == 'repair' and plan.get('upgrade_steam') and changed.get(STEAM) != VERSIONS[STEAM]:
        raise BackendError('verification_failed')
    if steam_only:
        # A mapping update has no authority to rebuild DKMS, enroll an
        # account or change the service / receiver state.
        return manager_change('steam_update', host['kernel'], TARGET, progress, prior_paused=prior)['state']
    if action in INTEGRATIONS:
        name = INTEGRATIONS[action]
        if changed.get(name) != (VERSIONS[name] if action.endswith('_on') else None):
            raise BackendError('verification_failed')
        return manager_change(action, host['kernel'], TARGET, progress, prior_paused=prior)['state']
    result = finish_change(action, host['kernel'], TARGET, progress,
                           prior_paused=prior, replaced=plan['reinstall'], previous_source=previous_source,
                           verified_from=public['installed'] if previous_source else None,
                           warm=warm)
    if action in ('install', 'repair'):
        # Use the verified Polkit caller, never an account supplied by the UI.
        # The package hook has created both dedicated groups by this point.
        ensure_access(uid)
    return 'removed' if action == 'remove' else result['state']


def _lock():
    # Keep one inode for all invocations until reboot. Never delete another
    # transaction's lock or attempt to break a package-manager lock.
    fd = os.open('/run/gamesir-desktop.lock',
                 os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK, 0o600)
    try:
        info = os.fstat(fd)
        if (not stat.S_ISREG(info.st_mode) or info.st_uid or info.st_gid or info.st_nlink != 1
                or stat.S_IMODE(info.st_mode) != 0o600):
            raise BackendError('runtime_conflict')
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return fd
    except Exception:
        os.close(fd)
        raise


def run(action, fingerprint, uid):
    if os.getuid() != 0 or os.geteuid() != 0 or uid <= 0:
        return 2
    # Do not let output from native package hooks impersonate progress or
    # completion. If the GUI goes away still finish verification and cleanup.
    channel = os.dup(1)
    with open(os.devnull, 'wb') as sink:
        os.dup2(sink.fileno(), 1)
        os.dup2(sink.fileno(), 2)

    def send(kind, value):
        try:
            os.write(channel, json.dumps([kind, value]).encode('ascii') + b'\n')
        except OSError:
            pass

    try:
        lock = _lock()
        try:
            state = transaction(action, fingerprint, uid,
                                Path(__file__).with_name('core.pkg.tar.gz').read_bytes(),
                                lambda stage: send('step', stage))
        finally:
            os.close(lock)
    except BlockingIOError:
        send('error', 'package_database_locked')
    except BackendError as e:
        send('error', e.code)
    except Exception:
        send('error', 'unknown_state')
    else:
        send('finished', state)
        return 0
    return 1
