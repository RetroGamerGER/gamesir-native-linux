# SPDX-License-Identifier: GPL-2.0-only
"""One-shot -23 and -24 migration for receivers which cannot return to 100a.

Never touch the USB port, release a live controller, edit ownership records
or disable the normal unit. Run the exact approved transaction on the next
real boot before the old driver can acquire the receiver again.
"""
import atexit
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import sys


ROOT = Path('/var/lib/gamesir-native-update-44')
UNIT = Path('/etc/systemd/system/gamesir-native-update-44.service')
OLDER_JOBS = ('gamesir-native-update-24', 'gamesir-native-update-25',
              'gamesir-native-update-26', 'gamesir-native-update-27',
              'gamesir-native-update-28', 'gamesir-native-update-29',
              'gamesir-native-update-30', 'gamesir-native-update-31',
              'gamesir-native-update-32', 'gamesir-native-update-33',
              'gamesir-native-update-34', 'gamesir-native-update-35',
              'gamesir-native-update-36', 'gamesir-native-update-37',
              'gamesir-native-update-38', 'gamesir-native-update-39',
              'gamesir-native-update-40', 'gamesir-native-update-41', 'gamesir-native-update-42', 'gamesir-native-update-43')
LINK = UNIT.parent / 'multi-user.target.wants' / UNIT.name
FAILED = 'receiver_update_failed'


def _unit(digest):
    return f"""[Unit]
Description=GameSir G7 Pro driver update to revision 44
Before=gamesir-native.service
RefuseManualStart=yes
RequiresMountsFor=/var/lib /usr /boot

[Service]
Type=oneshot
TimeoutStartSec=20min
ExecStart=/usr/bin/python3 -I -S -B {ROOT}/desktop_receiver.py {digest}
"""


def _digest(root):
    digest = hashlib.sha256()
    for path in sorted(root.iterdir()):
        info = path.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > 8 * 1024 * 1024:
            raise ValueError('Unexpected update file')
        digest.update(path.name.encode() + b'\0' + hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def _cancel_incomplete_boot(digest):
    """A corrupt snapshot or failed import must not run again every boot."""
    if (LINK.is_symlink() and os.readlink(LINK) == str(UNIT)
            and UNIT.read_text() == _unit(digest)):
        LINK.unlink()
        UNIT.unlink()
        shutil.rmtree(ROOT)


# At boot only a root-private snapshot may supply Python modules. Check the
# complete snapshot against the separate system unit before any local import.
if __name__ == '__main__':
    if (os.getuid() or os.geteuid() or not sys.flags.isolated or not sys.flags.no_site
            or len(sys.argv) != 2 or Path(__file__) != ROOT / 'desktop_receiver.py'
            or ROOT.lstat().st_uid or ROOT.lstat().st_mode != (stat.S_IFDIR | 0o700)
            or not re.fullmatch('[a-f0-9]{64}', sys.argv[1])):
        sys.exit(1)
    if _digest(ROOT) != sys.argv[1]:
        _cancel_incomplete_boot(sys.argv[1])
        sys.exit(1)
    if (json.loads((ROOT / 'approval.json').read_bytes())['boot']
            != Path('/proc/sys/kernel/random/boot_id').read_text().strip()):
        atexit.register(_cancel_incomplete_boot, sys.argv[1])
    sys.path.insert(0, str(ROOT))


from artifacts import BackendError
import desktop_runtime as runtime
from desktop_haptics import ensure_access, local_identity
from desktop_plan import (BOOT_PREDECESSORS, CORE, GUARDS, PREVIOUS, LEGACY, TARGET, check_core, inventory, token)
from desktop_tmr import ARCHIVES, check_archive
from package_alpm import version_compare
from package_host import command, protected, read


def _check(condition):
    if not condition:
        raise BackendError(FAILED)


def needs_restart(prior_paused, installed=PREVIOUS):
    """Read the real manager under the package lock. An unowned 109c/xpad
    does not block the old guard. A stale record can block even during RF loss.
    """
    service = runtime._service(installed)
    _check(service['ActiveState'] == 'active' and service['UnitFileState'] == 'enabled')
    state = runtime._manager(int(service['MainPID']))
    _check(type(prior_paused) is bool and state['paused'] is prior_paused
           and state.get('scan_error') == '' and state.get('port_errors') == {}
           and type(state.get('tmr')) is dict and state['tmr'].get('busy_ports') == [])
    saved = runtime._saved()
    _check(not saved or saved['paused'] is prior_paused)
    for entry in state['devices'].values():
        if entry.get('observed_pid') == '109c':
            return True
    for lease in (saved or {}).get('leases', {}).values():
        _check(type(lease) is dict and type(lease.get('device')) is dict)
        if lease['device'].get('pid') == '109c':
            return True
    return False


def pending():
    """Only recognize this exact root-owned job. Never follow a UI path."""
    # A previous AppImage may already have scheduled an upgrade to an earlier revision.
    # Never overwrite that approval or race it at boot.
    for job in OLDER_JOBS:
        _check(not any(os.path.lexists(path) for path in
                       (ROOT.with_name(job), UNIT.with_name(job + '.service'), LINK.with_name(job + '.service'))))
    if not any(os.path.lexists(p) for p in (UNIT, LINK, ROOT)):
        return False
    protected(LINK.parent, directory=True)
    protected(ROOT, directory=True)
    _check(stat.S_IMODE(ROOT.lstat().st_mode) == 0o700 and LINK.is_symlink()
           and not LINK.lstat().st_uid and os.readlink(LINK) == str(UNIT))
    text = read(protected(UNIT), 4096)
    digest = text.split()[-1] if text else ''
    _check(re.fullmatch('[a-f0-9]{64}', digest) and text == _unit(digest).strip())
    return True


def _approval(host, plan, uid, previous_source):
    from desktop_packages import kernel_package

    _check(host['inventory'].get(CORE) in BOOT_PREDECESSORS and not host['restricted']
           and plan.get('verified_previous') is True and plan['reinstall']
           and not plan['install_error'] and not plan['remove_error']
           and not plan['dependencies'] and not plan['repair_integrations'] and previous_source
           and plan.get('policy') and plan.get('token'))
    name, gid, motor_gid, *_ = local_identity(uid)
    packages = host['inventory']
    owner = kernel_package(host['kernel'], packages)
    _check(packages.get(owner + '-headers') == packages[owner])
    # Keep the original exact approval. Separately bind everything the
    # transaction is allowed to change, independent of the kernel build.
    # _review's policy digest includes the package configuration, signature
    # policy and dependency resolution. Never persist a full package list.
    actions = {key: value for key, value in plan.items() if key != 'token'}
    gamesir = {key: value for key, value in packages.items() if key.startswith('gamesir-')}
    return dict(uid=uid, name=name, gid=gid, motor_gid=motor_gid, source=previous_source,
                kernel=host['kernel'], owner=owner, version=packages[owner],
                scope=token([TARGET, host['distribution'], sorted(packages), gamesir, actions]),
                fingerprint=token([host['kernel'], packages, plan]))


def _verify_approval(approved, current):
    """Permit only a newer build of the same installed kernel package.

    A distribution upgrade may update other packages at the same time.
    On the same kernel the original full inventory must still match.
    """
    expected = dict(approved)
    _check(runtime.BOOT_FORMAT.fullmatch(expected.pop('boot')))
    changed = current['kernel'] != expected['kernel']
    if changed:
        if (current['owner'] != expected['owner']
                or version_compare(current['version'], expected['version']) <= 0):
            print('GameSir requires a newer kernel from the same package. '
                  'Open the AppImage to review the update again.', flush=True)
            raise BackendError(FAILED)
        for key in ('kernel', 'version', 'fingerprint'):
            expected[key] = current[key]
    if expected != current:
        print('The approved account, driver, package set or GameSir update plan changed. '
              'No packages were installed. Open the AppImage to review again.', flush=True)
        raise BackendError(FAILED)
    if changed:
        print('GameSir verified kernel update', approved['kernel'], '->', current['kernel'],
              'with matching headers and unchanged GameSir transaction.', flush=True)


def _sync(directory):
    fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _write(path, data):
    with path.open('xb') as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())


def schedule(host, plan, prior_paused, previous_source, progress):
    """Publish the wants link last. No daemon reload, stop or restart here."""
    if not needs_restart(prior_paused, host['inventory'].get(CORE)):
        return False
    progress('receiver_update')
    _check(os.geteuid() == 0 and not pending() and runtime.BOOT_FORMAT.fullmatch(host['boot']))
    approval = _approval(host, plan, host['uid'], previous_source)
    approval['boot'] = host['boot']
    for parent in (ROOT.parent, UNIT.parent, LINK.parent):
        protected(parent, directory=True)
    # The loader already authenticated and extracted exactly the permitted
    # files. Copy only those bytes from its private temporary directory.
    source = protected(Path(__file__).parent, directory=True)
    _check(source.parent == ROOT.parent and stat.S_IMODE(source.stat().st_mode) == 0o700)
    ROOT.mkdir(mode=0o700)
    created = linked = False
    try:
        for path in source.iterdir():
            _write(ROOT / path.name, protected(path).read_bytes())
        _write(ROOT / 'approval.json', json.dumps(approval, sort_keys=True).encode())
        _sync(ROOT)
        _sync(ROOT.parent)
        unit = _unit(_digest(ROOT)).encode()
        with UNIT.open('xb') as f:
            created = True
            os.fchmod(f.fileno(), 0o644)
            f.write(unit)
            f.flush()
            os.fsync(f.fileno())
        _sync(UNIT.parent)
        LINK.symlink_to(UNIT)
        linked = True
        _sync(LINK.parent)
        _check(pending())
        return True
    except BaseException:
        if linked:
            LINK.unlink()
        if created:
            UNIT.unlink()
        shutil.rmtree(ROOT)
        raise


def _offline_unit(version):
    unit = runtime._service(version)
    _check(unit['LoadState'] == 'loaded' and unit['UnitFileState'] == 'enabled'
           and unit['ActiveState'] == 'inactive' and unit['SubState'] == 'dead'
           and not os.path.lexists(runtime.MODULE) and not os.path.lexists(runtime.DRIVER)
           and not os.path.lexists(runtime.SOCKET))


def _apply(approved):
    """No login or GUI at boot. Only replay this exact local upgrade plan."""
    from desktop_packages import _verified_previous, apply_packages, inspect_packages
    from desktop_plan import platform_facts

    host = platform_facts()
    installed = host['inventory'].get(CORE)
    _check(installed in BOOT_PREDECESSORS)
    kernel, uid = host['kernel'], approved['uid']
    _check(runtime.BOOT_FORMAT.fullmatch(host['boot']) and host['boot'] != approved['boot'])
    _offline_unit(installed)
    runtime.pre_change('repair', installed)
    data = (ROOT / 'core.pkg.tar.gz').read_bytes()
    check_core(data)
    for name in ARCHIVES:
        check_archive(name, (ROOT / name).read_bytes())
    plan = inspect_packages(kernel, TARGET, host['inventory'], GUARDS)
    if plan['install_error'] or plan['dependencies']:
        print('GameSir cannot prepare the offline update for', kernel,
              'due to', plan['install_error'] or 'missing dependencies',
              '– check the installed kernel headers and open the AppImage again.', flush=True)
        raise BackendError(FAILED)
    old = runtime._module(kernel, runtime._target(kernel, installed), installed)
    current = _approval(host, plan, uid, old)
    _verify_approval(approved, current)

    def verify_offline():
        # _commit has compared the complete freshly observed inventory and
        # prepared the exact package delta while holding the ALPM lock.
        _offline_unit(installed)
        source = runtime._module(kernel, runtime._target(kernel, installed), installed)
        _check(_approval(host, plan, uid, source) == current)
        return False

    # The original hook includes "systemctl stop", which can cancel the
    # pending start job even for an inactive service. Queue the original
    # enabled service again without waiting on this unit's Before= ordering.
    start = None
    try:
        apply_packages('repair', kernel, TARGET, host['inventory'], GUARDS, plan, data,
                       lambda step: print('GameSir:', step, flush=True), handover=verify_offline)
        _check(inventory().get(CORE) == TARGET)
        source = runtime._module(kernel, runtime._target(kernel, TARGET), TARGET)
        _check(source and source != old)
        start = TARGET
        ensure_access(uid)
    except Exception:
        if not start and inventory().get(CORE) == installed:
            if _verified_previous(installed) and runtime._module(
                    kernel, runtime._target(kernel, installed), installed) == old:
                start = installed
        raise
    finally:
        if start:
            _offline_unit(start)
            command([runtime.SYSTEMCTL, '--system', '--no-block', 'start', runtime.UNIT])


def run_boot(digest):
    from desktop_worker import _lock
    _check(os.getuid() == os.geteuid() == 0 and pending() and digest == _digest(ROOT)
           and read(UNIT, 4096) == _unit(digest).strip())
    approved = json.loads(read(ROOT / 'approval.json', 4096))
    current = read(runtime.BOOT_ID, 64)
    _check(runtime.BOOT_FORMAT.fullmatch(approved['boot']) and runtime.BOOT_FORMAT.fullmatch(current)
           and approved['boot'] != current)
    # Consume this authorization before committing. A crash or refused
    # transaction must not trigger another attempt on subsequent boots.
    LINK.unlink()
    _sync(LINK.parent)
    try:
        lock = _lock()
        try:
            _apply(approved)
        finally:
            os.close(lock)
    finally:
        UNIT.unlink()
        shutil.rmtree(ROOT)


if __name__ == '__main__':
    run_boot(sys.argv[1])
