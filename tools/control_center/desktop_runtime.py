# SPDX-License-Identifier: GPL-2.0-only
"""Desktop driver health and post-transaction activation.

The normal process reads public metadata only. The authorized operation verifies
the service identity and talks to the manager on its private socket. Neither
path opens controller devices or forces a module unload.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import socket
import stat
import struct
import subprocess
import time

from artifacts import BackendError
from desktop_plan import (HISTORY, LOCAL_27, LOCAL_29, LOCAL_33, LOCAL_34, PUBLIC_28, PUBLIC_30,
                          PUBLIC_31, PUBLIC_32, PUBLIC_35, PUBLIC_36, PUBLIC_37, PUBLIC_38, LOCAL_39, LOCAL_40, LOCAL_41, LOCAL_42, LOCAL_43, TARGET)
from desktop_tmr import INTEGRATIONS
from g7_family import EXPERIMENTAL_PIDS, matches_experimental_receiver
from package_host import ENV, MODINFO, checked_executable, command, protected, read


UNIT = 'gamesir-native.service'
VENDOR = Path('/usr/lib/systemd/system') / UNIT
UNIT_SHA256 = '1de964835057dcc5ce8e7b48a9f821f87c90d8ed5fd381df5fcf2a47e593098b'
PREVIOUS_UNIT_SHA256 = '83a9c0f8f6dead298904e338ba5b45cc1bc1865ac1622229d4660c0d7db89238'
SYSTEMCTL = '/usr/bin/systemctl'
DKMS = '/usr/bin/dkms'
MODULE = Path('/sys/module/gs_native')
DRIVER = Path('/sys/bus/usb/drivers/gs_native')
USB = Path('/sys/bus/usb/devices')
STATE = Path('/var/lib/gamesir-native/state.json')
BOOT_ID = Path('/proc/sys/kernel/random/boot_id')
BOOT_FORMAT = re.compile(r'[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}')
SOCKET = Path('/run/gamesir-native/control.sock')
LEGACY_PIDS = ('100a', '109c', '105e')
DD2_PIDS = (*LEGACY_PIDS, '106b')
SUNSET_PIDS = (*DD2_PIDS, '0924')
PIDS = (*SUNSET_PIDS, *sorted(EXPERIMENTAL_PIDS))
HANDOVER_PIDS = ('109c', '106b')
PROPERTIES = ('LoadState', 'ActiveState', 'SubState', 'MainPID', 'ControlPID',
              'UnitFileState', 'FragmentPath', 'DropInPaths', 'NeedDaemonReload')
ERRORS = (OSError, ValueError, RecursionError, subprocess.SubprocessError)


def _require(ok, code='runtime_conflict'):
    if not ok:
        raise BackendError(code)


def _target(kernel, version):
    host = os.uname()
    _require(host.machine == 'x86_64' and host.release == kernel
             and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.+-]{0,159}', kernel)
             and re.fullmatch(r'[0-9][A-Za-z0-9.]{0,80}-[0-9]+(?:\.[0-9]+)?', version),
             'host_changed')
    return version.rsplit('-', 1)[0]


def _service(version=None):
    raw = command([SYSTEMCTL, '--system', '--no-pager', 'show', '--all',
                   '--property=' + ','.join(PROPERTIES), UNIT], acceptable=(0, 4))
    state = {}
    for line in raw.splitlines():
        key, sep, value = line.partition('=')
        _require(sep and key in PROPERTIES and key not in state, 'unknown_state')
        state[key] = value
    _require(state.keys() == set(PROPERTIES), 'unknown_state')
    active = state['ActiveState'] == 'active'
    _require(state['ControlPID'] == '0' and
             (re.fullmatch(r'[1-9][0-9]{0,9}', state['MainPID']) if active else state['MainPID'] == '0'))
    _require(not state['DropInPaths'] and state['NeedDaemonReload'] == 'no')
    if state['LoadState'] == 'not-found':
        _require(not state['UnitFileState'] and not state['FragmentPath'] and
                 not os.path.lexists(VENDOR) and (state['ActiveState'], state['SubState']) == ('inactive', 'dead'))
    else:
        _require(state['LoadState'] == 'loaded' and state['FragmentPath'] == str(VENDOR)
                 and state['UnitFileState'] in ('enabled', 'disabled')
                 and (state['ActiveState'], state['SubState']) in
                 (('active', 'running'), ('inactive', 'dead'), ('failed', 'failed')))
        # Version-neutral readers only inspect public manager status. Every
        # transaction and runtime check pins the unit to its installed release.
        digest = hashlib.sha256(protected(VENDOR).read_bytes()).hexdigest()
        if version is None:
            _require(digest in (UNIT_SHA256, PREVIOUS_UNIT_SHA256))
        else:
            _require((version in (LOCAL_39, LOCAL_40, LOCAL_41, LOCAL_42, LOCAL_43, TARGET) and digest == UNIT_SHA256) or
                     (version not in (LOCAL_39, LOCAL_40, LOCAL_41, LOCAL_42, LOCAL_43) and version in HISTORY and digest == PREVIOUS_UNIT_SHA256))
    return state


def _module(kernel, base, version):
    """Match the running kernel, even when DKMS has other kernels registered."""
    expected = f'gamesir-native/{base}, {kernel}, x86_64: installed'
    status = command([DKMS, 'status', '-m', 'gamesir-native']).splitlines()
    if expected not in status:
        return None
    args = [MODINFO, '-k', kernel, '-F']
    native = command([*args, 'version', 'gs_native'])
    magic = command([*args, 'vermagic', 'gs_native']).split()
    if native != base or magic[:1] != [kernel]:
        return None
    if version in (LOCAL_39, LOCAL_40, LOCAL_41, LOCAL_42, LOCAL_43, TARGET):
        # Both modules must match the specific installed package revision.
        revision = version.rsplit('-', 1)[1]
        _require(command([*args, 'gamesir_package', 'gs_native']) == revision and
                 command([*args, 'version', 'gs8_motion']) == base and
                 command([*args, 'gamesir_package', 'gs8_motion']) == revision and
                 command([*args, 'vermagic', 'gs8_motion']).split()[:1] == [kernel] and
                 not command([*args, 'alias', 'gs8_motion']), 'verification_failed')
    return command([*args, 'srcversion', 'gs_native'])


def _loaded():
    if not MODULE.is_dir():
        return None
    try:
        version = read(MODULE / 'version', 128)
        source = read(MODULE / 'srcversion', 128)
    except FileNotFoundError:
        return ('', '')
    return version, source


def _matches(loaded, base, source, version):
    # The DKMS version alone cannot distinguish the sets of exact claim endpoints.
    required = PIDS
    if version in (PUBLIC_32, LOCAL_33, LOCAL_34, PUBLIC_35, PUBLIC_36):
        required = SUNSET_PIDS
    elif version in HISTORY and version not in (PUBLIC_37, PUBLIC_38, LOCAL_39, LOCAL_40, LOCAL_41, LOCAL_42, LOCAL_43):
        required = DD2_PIDS if version in (LOCAL_27, PUBLIC_28, LOCAL_29, PUBLIC_30, PUBLIC_31) else LEGACY_PIDS
    if version in (PUBLIC_38, LOCAL_39, LOCAL_40, LOCAL_41, LOCAL_42, LOCAL_43, TARGET):
        try:
            if read(MODULE / 'parameters' / 'profile_abi', 10) != '1':
                return False
        except ERRORS:
            return False
    return (bool(source) and loaded == (base, source) and
            all((DRIVER / ('acquire_' + pid)).is_file() for pid in required)
            and (version not in (PUBLIC_35, PUBLIC_36, PUBLIC_37, PUBLIC_38, LOCAL_39, LOCAL_40, LOCAL_41, LOCAL_42, LOCAL_43, TARGET) or all((DRIVER / ('return_xpad_' + pid)).is_file() for pid in required)))


def _receiver(manager=None):
    """A fresh native battery report and published input must share a USB parent."""
    result = 'missing'
    try:
        for device in USB.iterdir():
            if not re.fullmatch(r'[0-9]+-[0-9]+(?:\.[0-9]+)*', device.name):
                continue
            stamp = device.stat()
            if read(device / 'idVendor', 32).lower() != '3537':
                continue
            pid = read(device / 'idProduct', 32).lower()
            if pid not in PIDS or (pid in EXPERIMENTAL_PIDS and not matches_experimental_receiver(device, pid)):
                continue
            result = 'waiting'
            if pid == '100a':
                continue
            if manager is not None:
                entry = manager['devices'].get(device.name, {})
                if (manager.get('scan_error') or device.name in manager.get('port_errors', {})
                        or entry.get('phase') != 'active' or entry.get('present') is not True
                        or entry.get('observed_pid') != pid or entry.get('observed_driver') != 'gs_native'
                        or entry.get('error') or entry.get('status_conflict')):
                    continue
            for interface in device.glob(device.name + ':*.0'):
                if not (interface / 'driver').is_symlink() or (interface / 'driver').resolve() != DRIVER:
                    continue
                gamepad = any(read(p / 'name', 128) == 'GameSir G7 Pro' and
                              any(p.glob('event[0-9]*')) for p in (interface / 'input').glob('input[0-9]*'))
                online = interface / 'power_supply' / ('gsnative-battery-' + interface.name) / 'online'
                if gamepad and online.is_file() and read(online, 16) == '1' and os.path.samestat(stamp, device.stat()):
                    return 'connected'
    except (OSError, ValueError):
        return 'unknown'
    return result


def _result(state, token='', receiver='unknown', error='', *, unit=True):
    return dict(state=state, receiver=receiver, error=error, token=token, unit=unit)


def _health(kernel, version, manager=None):
    base = _target(kernel, version)
    service, loaded = _service(version), _loaded()
    missing = service['LoadState'] == 'not-found'
    source = None
    if not missing:
        try:
            source = _module(kernel, base, version)
        except (FileNotFoundError, BackendError):
            pass  # The explicit repair must check again before starting anything.
    facts = json.dumps([service, loaded, source], sort_keys=True).encode()
    token = hashlib.sha256(facts).hexdigest()
    if missing:
        _require(loaded is None)
        return _result('missing', token, _receiver(), unit=False)
    if loaded is not None and not _matches(loaded, base, source, version):
        return _result('restart', token)
    if (loaded is None or service['ActiveState'] != 'active'
            or service['UnitFileState'] != 'enabled'):
        return _result('repair', token, _receiver())
    if manager and manager['paused']:
        return _result('paused', token)
    receiver = _receiver(manager)
    return _result({'connected': 'ready', 'waiting': 'waiting', 'missing': 'missing'}.get(receiver, 'active'),
                   token, receiver)


def inspect_runtime(kernel, version):
    """No root-only manager requests, activation, or privileged probes here."""
    try:
        return _health(kernel, version)
    except ERRORS as error:
        return _result('blocked', error=error.code if isinstance(error, BackendError) else 'unknown_state')


def _saved():
    try:
        info = STATE.lstat()
    except FileNotFoundError:
        return None
    protected(STATE)
    _require(not info.st_mode & 0o077 and stat.S_ISREG(info.st_mode))
    data = json.loads(read(STATE))
    _require(type(data) is dict and type(data.get('paused')) is bool
             and type(data.get('leases')) is dict)
    return data


def _prior_boot(saved):
    previous = saved.get('boot_id')
    current = read(BOOT_ID, 64)
    return (isinstance(previous, str) and BOOT_FORMAT.fullmatch(previous)
            and BOOT_FORMAT.fullmatch(current) and current != previous)


def _restore_after_release(saved):
    """Undo only the guard's pause after a verified removal of an active session.

    The manager writes a known JSON record in a private directory. Preserve
    its retry budget, tokens and diagnostics. Never touch another format, a
    pending save, old-boot data, leases or ambiguous ownership.
    """
    info = STATE.lstat()
    if (set(saved) != {'paused', 'leases', 'attempted', 'recent_failures', 'budgets', 'boot_id'}
            or not saved['paused'] or saved['leases']
            or not isinstance(saved['boot_id'], str) or not BOOT_FORMAT.fullmatch(saved['boot_id'])
            or saved['boot_id'] != read(BOOT_ID, 64)
            or type(saved['recent_failures']) is not list or type(saved['attempted']) is not list
            or type(saved['budgets']) is not dict or info.st_nlink != 1
            or stat.S_IMODE(info.st_mode) != 0o600 or stat.S_IMODE(STATE.parent.stat().st_mode) != 0o700
            or STATE.read_bytes() != json.dumps(saved).encode()):
        return
    temporary = STATE.with_name('state.new')
    try:
        fd = os.open(temporary, os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_WRONLY, 0o600)
    except FileExistsError:
        return
    try:
        with os.fdopen(fd, 'w') as stream:
            json.dump(dict(saved, paused=False), stream)
            stream.flush()
            os.fsync(stream.fileno())
        current = STATE.lstat()
        if not os.path.samestat(info, current) or current.st_ctime_ns != info.st_ctime_ns:
            return
        os.replace(temporary, STATE)
        directory = os.open(STATE.parent, os.O_DIRECTORY | os.O_NOFOLLOW | os.O_RDONLY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        temporary.unlink(missing_ok=True)


def _manager(pid, request='status'):
    """Only trust a private socket owned by the exact process shown by systemd."""
    _require(pid > 0 and request in ('status', 'release', 'pause', 'resume', 'recover'))
    protected(SOCKET.parent, directory=True)
    info = SOCKET.lstat()
    _require(stat.S_ISSOCK(info.st_mode) and not info.st_uid and not info.st_mode & 0o077)
    deadline = time.monotonic() + 3
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as peer:
        peer.settimeout(3)
        peer.connect(str(SOCKET))
        cred = peer.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12)
        _require(struct.unpack('3i', cred)[:2] == (pid, 0))
        peer.sendall(request.encode('ascii') + b'\n')
        answer = bytearray()
        while not answer.endswith(b'\n'):
            left = deadline - time.monotonic()
            _require(left > 0 and len(answer) < 1024 * 1024, 'activation_failed')
            peer.settimeout(left)
            data = peer.recv(min(65536, 1024 * 1024 - len(answer)))
            _require(data, 'activation_failed')
            answer.extend(data)
    _require(answer.count(b'\n') == 1, 'activation_failed')
    reply = json.loads(answer)
    _require(type(reply) is dict and reply.get('ok') is True and type(reply.get('paused')) is bool
             and type(reply.get('devices')) is dict
             and all(type(entry) is dict for entry in reply['devices'].values()), 'activation_failed')
    return reply


def _live():
    _require(os.geteuid() == 0 and Path('/proc/1/root').samefile('/')
             and read('/proc/1/comm', 64) == 'systemd')
    probe = '/usr/bin/systemd-detect-virt'
    _require(subprocess.run([probe, '--container', '--quiet'], executable=checked_executable(probe),
                            stdin=subprocess.DEVNULL, capture_output=True, timeout=5, env=ENV).returncode == 1)


def pre_change(action, installed):
    """False proves an active, unpaused manager; None grants no resume permission."""
    try:
        _require(action in ('install', 'repair', 'remove', 'pause', 'resume', 'recover', *INTEGRATIONS))
        _live()
        unit, saved = _service(installed), _saved()
        package_change = action in ('install', 'repair', 'remove')
        # A same-ID pause proves ownership by xpad, not return to 100a.
        # Leave the guard's release and release-upgrade barriers intact.
        if package_change and saved and saved.get('paused_xpad') and not _prior_boot(saved):
            raise BackendError('receiver_xpad')
        if not installed:
            _require(unit['LoadState'] == 'not-found' and not MODULE.exists())
        if unit['ActiveState'] == 'active':
            reply = _manager(int(unit['MainPID']))
            _require(not saved or saved['paused'] == reply['paused'])
            _require(type(reply.get('tmr', {})) is dict and not reply.get('tmr', {}).get('busy_ports'))
            if package_change and any(e.get('pid') in HANDOVER_PIDS and e.get('xpad_confirmed') is True
                                      for e in reply['devices'].values()):
                raise BackendError('receiver_xpad')
            if action == 'recover':
                _require(installed == TARGET and reply.get('return_state') == 'recoverable'
                         and _pause_return(reply) == 'blocked', 'receiver_blocked')
            elif reply.get('return_state') == 'recoverable':
                raise BackendError('receiver_blocked')
            if action == 'repair':
                # The installed manager still owns the handover. An older
                # failed END cannot be recovered by replacing its package.
                _require(not any(e.get('phase') == 'blocked' and e.get('pid') in HANDOVER_PIDS
                                 for e in reply['devices'].values()), 'receiver_blocked')
            return reply['paused']
        _require(action in ('install', 'repair', 'remove'))
        _require(not os.path.lexists(SOCKET))
        if saved and saved['leases']:
            _require(not MODULE.exists() and _prior_boot(saved))
        return True if saved and saved['paused'] else None
    except BackendError:
        raise
    except ERRORS:
        raise BackendError('unknown_state') from None


def _pause_return(reply, version=TARGET):
    """Only classify a complete, idle scan from the authenticated manager."""
    if version not in (LOCAL_34, PUBLIC_35, PUBLIC_36, PUBLIC_37, PUBLIC_38, LOCAL_39, LOCAL_40, LOCAL_41, LOCAL_42, LOCAL_43, TARGET):
        return 'returned' if reply.get('returned') is True else None
    if (reply['paused'] is not True or reply.get('scan_error') != '' or reply.get('port_errors') != {}
            or reply.get('upgrade_ready') is not False or type(reply.get('tmr')) is not dict
            or reply['tmr'].get('busy_ports') != []):
        return None
    allowed = PIDS if version in (PUBLIC_38, LOCAL_39, LOCAL_40, LOCAL_41, LOCAL_42, LOCAL_43, TARGET) else SUNSET_PIDS
    blocked = False
    for port, entry in reply['devices'].items():
        product = entry.get('pid')
        if (not re.fullmatch(r'[0-9]+-[0-9]+(?:\.[0-9]+)*', port)
                or entry.get('present') is not True or entry.get('busy') is not False
                or entry.get('status_conflict') != '' or entry.get('observed_pid') != product):
            return None
        if (entry.get('phase') == 'blocked' and product in HANDOVER_PIDS
                and entry.get('observed_driver', '') in ('gs_native', 'xpad', None)):
            blocked = True
        elif (entry.get('phase') != 'released' or product not in allowed
              or entry.get('observed_driver') != 'xpad'):
            return None
        elif product in HANDOVER_PIDS and (
                version not in (PUBLIC_35, PUBLIC_36, PUBLIC_37, PUBLIC_38, LOCAL_39, LOCAL_40, LOCAL_41, LOCAL_42, LOCAL_43, TARGET) or entry.get('xpad_confirmed') is not True
                or entry.get('end_confirmed') is not True or entry.get('error') != ''
                or entry.get('origin_pid') not in (product, '100a')):
            return None
    if blocked:
        return 'blocked' if reply.get('returned') is False else None
    return 'returned' if reply.get('returned') is True else None


def _verify_xpad(reply, saved):
    """Recheck the manager's same-ID receipt against the live USB lifetime."""
    devices = {p: e for p, e in reply['devices'].items() if e.get('pid') in HANDOVER_PIDS}
    receipts = (saved or {}).get('paused_xpad', {})
    _require(type(receipts) is dict and receipts.keys() == devices.keys(), 'verification_failed')
    if not devices:
        return
    _require(saved['paused'] and not saved['leases'] and saved.get('boot_id') == read(BOOT_ID, 64),
             'verification_failed')
    targets = {}
    for port, entry in devices.items():
        receipt = receipts[port]
        _require(type(receipt) is dict and receipt.get('origin_pid') == entry['origin_pid']
                 and type(receipt.get('device')) is dict, 'verification_failed')
        device = receipt['device']
        token = device.get('token')
        _require(device.get('port') == port and device.get('pid') == entry['pid']
                 and device.get('driver') == 'xpad' and isinstance(token, str)
                 and token.endswith(':' + entry['pid']), 'verification_failed')
        targets[port] = token
    _check_receivers(targets, xpad=True)


def _verify_resume(reply, unit, version=TARGET):
    """An explicit resume must never erase the budget during unresolved recovery."""
    status = _pause_return(reply, version)
    _require(status != 'blocked', 'receiver_blocked')
    _require(status == 'returned')
    saved = _saved()
    _verify_xpad(reply, saved)
    boot = read(BOOT_ID, 64)
    # A reboot may leave a deliberate pause with no managed ports. Require
    # this boot's persisted decision and no unexplained native USB binding.
    _require(saved and saved['paused'] and not saved['leases'] and BOOT_FORMAT.fullmatch(boot)
             and saved.get('boot_id') == boot and not any(':' in path.name for path in DRIVER.iterdir())
             and _service(version) == unit)


def _recover(unit, reply, progress):
    """Request one native recovery. No fallback release, rebind or resume on failure."""
    pid = int(unit['MainPID'])
    _require(_pause_return(reply) == 'blocked' and reply.get('return_state') == 'recoverable'
             and len(reply['devices']) == 1, 'receiver_blocked')
    port, entry = next(iter(reply['devices'].items()))
    product = entry['pid']
    saved = _saved()
    _require(entry.get('end_confirmed') is True and entry['observed_driver'] == 'gs_native'
             and saved and saved['paused'] and saved['leases'].keys() == {port}
             and saved.get('boot_id') == read(BOOT_ID, 64), 'receiver_blocked')
    device = saved['leases'][port].get('device', {})
    token = device.get('token')
    _require(device.get('port') == port and device.get('pid') == product
             and device.get('driver') == 'gs_native' and isinstance(token, str)
             and token.endswith(':' + product), 'receiver_blocked')
    _check_receivers({port: token}, native=True)
    _require(_service(TARGET) == unit, 'host_changed')
    progress('activating')
    current = _manager(pid, 'recover')
    progress('verifying')
    deadline = time.monotonic() + 65
    while True:
        _require(not current['paused'] and current.get('return_state') == ''
                 and current.get('returned') is False and current.get('scan_error') == ''
                 and current.get('port_errors') == {} and current['devices'].keys() == {port}
                 and current.get('tmr', {}).get('busy_ports') == [], 'activation_failed')
        entry = current['devices'][port]
        _require(entry.get('origin_pid') == entry.get('pid') == entry.get('observed_pid') == product
                 and entry.get('present') is True and entry.get('observed_driver') == 'gs_native'
                 and entry.get('claim_reason') == 'recover' and entry.get('claim_driver') == 'free'
                 and entry.get('end_confirmed') is False and not entry.get('error')
                 and entry.get('status_conflict') == '', 'activation_failed')
        if entry.get('phase') in ('active', 'receiver_wait'):
            final = _saved()
            _require(final and not final['paused'] and final.get('boot_id') == saved['boot_id']
                     and final['leases'].keys() == {port}
                     and final['leases'][port].get('device') == device
                     and _service(TARGET) == unit, 'verification_failed')
            _check_receivers({port: token}, native=True)
            return current
        _require(entry.get('phase') in ('bootstrapping', 'locating', 'attesting', 'input_check',
                                        'awaiting_sensor', 'publishing_input')
                 and time.monotonic() < deadline, 'activation_failed')
        time.sleep(0.25)
        current = _manager(pid)


def manager_change(action, kernel, version, progress, *, prior_paused):
    """Verify an integration or explicitly change ownership via the private manager.

    An already-running manager must not receive a redundant resume. That would
    clear its retry budget. A pause is complete only after verified return.
    """
    try:
        _require(os.geteuid() == 0 and type(prior_paused) is bool
                 and action in ('pause', 'resume', 'recover', 'steam_update', *INTEGRATIONS))
        _target(kernel, version)
        unit = _service(version)
        _require(unit['ActiveState'] == 'active' and unit['UnitFileState'] == 'enabled')
        pid = int(unit['MainPID'])
        reply = _manager(pid)
        _require(reply['paused'] is prior_paused and type(reply.get('tmr', {})) is dict
                 and not reply.get('tmr', {}).get('busy_ports'))
        if action == 'recover':
            _require(version == TARGET and prior_paused, 'receiver_blocked')
            reply = _recover(unit, reply, progress)
            result = _health(kernel, version, reply)
            _require(result['state'] in ('ready', 'waiting'), 'verification_failed')
            return result
        desired = action == 'pause' if action in ('pause', 'resume') else prior_paused
        if action == 'resume' and version in (PUBLIC_35, PUBLIC_36, PUBLIC_37, PUBLIC_38, LOCAL_39, LOCAL_40, LOCAL_41, LOCAL_42, LOCAL_43):
            _require(prior_paused and any(e.get('pid') in HANDOVER_PIDS and e.get('xpad_confirmed') is True
                                          for e in reply['devices'].values()), 'receiver_blocked')
        if desired != prior_paused:
            if action == 'resume' and version in (LOCAL_34, PUBLIC_35, PUBLIC_36, PUBLIC_37, PUBLIC_38, LOCAL_39, LOCAL_40, LOCAL_41, LOCAL_42, LOCAL_43, TARGET):
                _verify_resume(reply, unit, version)
            progress('activating')
            pause = 'pause' if version in (PUBLIC_35, PUBLIC_36, PUBLIC_37, PUBLIC_38, LOCAL_39, LOCAL_40, LOCAL_41, LOCAL_42, LOCAL_43, TARGET) else 'release'
            reply = _manager(pid, pause if desired else 'resume')
            _require(reply['paused'] is desired, 'activation_failed')
        progress('verifying')
        if action == 'pause':
            deadline = time.monotonic() + 60
            while (status := _pause_return(reply, version)) != 'returned':
                if status == 'blocked':
                    _require(_service(version) == unit, 'activation_failed')
                    raise BackendError('receiver_blocked')
                _require(reply['paused'] and time.monotonic() < deadline, 'activation_failed')
                time.sleep(0.25)
                reply = _manager(pid)
        reply = _manager(pid)
        _require(reply['paused'] is desired and _service(version)['MainPID'] == str(pid)
                 and (action != 'pause' or _pause_return(reply, version) == 'returned'), 'verification_failed')
        if action == 'pause' and version in (PUBLIC_35, PUBLIC_36, PUBLIC_37, PUBLIC_38, LOCAL_39, LOCAL_40, LOCAL_41, LOCAL_42, LOCAL_43, TARGET):
            _verify_xpad(reply, _saved())
        result = _health(kernel, version, reply)
        _require(result['state'] in ('ready', 'waiting', 'missing', 'active', 'paused'), 'verification_failed')
        return result
    except BackendError:
        raise
    except ERRORS:
        raise BackendError('activation_failed') from None


def upgrade_source(kernel, version):
    """The DKMS name omits pkgrel. Pin the pre-update module build separately."""
    try:
        base = _target(kernel, version)
        source = _module(kernel, base, version)
        _require(_matches(_loaded(), base, source, version), 'host_changed')
        return source
    except ERRORS:
        raise BackendError('host_changed') from None


def _change(argv, timeout, failure):
    try:
        proc = subprocess.run(argv, executable=checked_executable(argv[0]), stdin=subprocess.DEVNULL,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                              timeout=timeout, env=ENV)
    except ERRORS:
        raise BackendError(failure) from None
    _require(proc.returncode == 0, failure)


def _check_removal(prior_paused):
    unit = _service()
    _require(unit['LoadState'] == 'not-found' and not MODULE.exists()
             and not any(DRIVER.glob('*:*')) and not os.path.lexists(SOCKET)
             and not command([DKMS, 'status', '-m', 'gamesir-native']), 'removal_failed')
    saved = _saved()
    if saved and saved['leases']:
        _require(_prior_boot(saved), 'removal_failed')
    elif saved and prior_paused is False:
        _restore_after_release(saved)
    return _result('missing', unit=False)


def _wait_manager(pid):
    deadline = time.monotonic() + 10
    while True:
        try:
            return _manager(pid)
        except (FileNotFoundError, ConnectionRefusedError):
            if time.monotonic() >= deadline:
                raise BackendError('activation_failed') from None
            time.sleep(0.2)


def _signature_enforced():
    try:
        setting = read('/sys/kernel/security/lockdown', 128)
        if '[integrity]' in setting or '[confidentiality]' in setting:
            return True
    except FileNotFoundError:
        pass
    try:
        return read('/sys/module/module/parameters/sig_enforce', 16) in ('Y', '1')
    except FileNotFoundError:
        return False


def handover_snapshot(prior_paused, version=TARGET):
    """Remember the USB instances under the package lock. The old manager
    and its installed guard alone have authority to release the interfaces.
    """
    if prior_paused is not False:
        return None
    pid = int(_service(version)['MainPID'])
    reply = _manager(pid)
    _require(not reply['paused'] and not reply.get('scan_error') and not reply.get('port_errors')
             and not reply.get('tmr', {}).get('busy_ports'))
    saved = _saved()
    targets = {}
    for port, entry in reply['devices'].items():
        product = entry.get('observed_pid')
        if product not in HANDOVER_PIDS or entry.get('observed_driver') != 'gs_native':
            continue
        _require(entry.get('phase') in ('active', 'receiver_wait') and entry.get('present') is True
                 and not entry.get('status_conflict')
                 and not entry.get('error') and saved and not saved['paused']
                 and (DRIVER / ('release_upgrade_' + product)).is_file())
        device = saved['leases'].get(port, {}).get('device', {})
        token = device.get('token')
        _require(device.get('port') == port and device.get('pid') == product
                 and device.get('driver') == 'gs_native' and isinstance(token, str)
                 and token.endswith(':' + product))
        targets[port] = device['token']
    return (pid, targets) if targets else None


def _check_receivers(targets, *, native=False, xpad=False):
    """Verify the exact USB lifetime and owner for an upgrade, pause or recovery."""
    _require(not (native and xpad), 'activation_failed')
    boot = read(BOOT_ID, 64)
    _require(BOOT_FORMAT.fullmatch(boot), 'activation_failed')
    for port, token in targets.items():
        _require(re.fullmatch(r'[0-9]+-[0-9]+(?:\.[0-9]+)*', port), 'activation_failed')
        product = token.rpartition(':')[2]
        endpoint = 'return_xpad_' if xpad else 'release_upgrade_'
        _require(product in HANDOVER_PIDS and (DRIVER / (endpoint + product)).is_file(),
                 'activation_failed')
        path = USB / port
        stamp = path.stat()
        bus, address = int(read(path / 'busnum', 16)), int(read(path / 'devnum', 16))
        observed = f'{boot}:{path.resolve()}:{stamp.st_dev}:{stamp.st_ino}:{bus}:{address}:{product}'
        driver = path / (port + ':1.0') / 'driver'
        expected = DRIVER.with_name('xpad') if xpad else DRIVER
        _require(observed == token and read(path / 'idVendor', 32).lower() == '3537'
                 and read(path / 'idProduct', 32).lower() == product
                 and ((driver.is_symlink() and driver.resolve(strict=True) == expected)
                      if native or xpad else not os.path.lexists(driver))
                 and os.path.samestat(stamp, path.stat()), 'activation_failed')


def _wait_handover(pid, targets, version=TARGET):
    """A running service alone is insufficient. Verify fresh acquisition of
    every released USB lifetime, including receivers waiting for radio.
    """
    deadline = time.monotonic() + 35
    while True:
        state = _manager(pid)
        _require(not state['paused'] and not state.get('scan_error') and not state.get('port_errors'),
                 'activation_failed')
        complete = True
        for port, token in targets.items():
            entry = state['devices'].get(port, {})
            product = token.rpartition(':')[2]
            _require(not entry.get('error') and not entry.get('status_conflict')
                     and entry.get('observed_pid') in (None, product)
                     and entry.get('phase') not in ('failed', 'blocked', 'cooldown'),
                     'activation_failed')
            if not (entry.get('phase') in ('active', 'receiver_wait') and entry.get('present') is True
                    and entry.get('observed_pid') == product and entry.get('observed_driver') == 'gs_native'):
                complete = False
        if complete:
            saved = _saved()
            _require(saved and not saved['paused'] and _service(version)['MainPID'] == str(pid), 'activation_failed')
            for port, token in targets.items():
                device = saved['leases'].get(port, {}).get('device', {})
                _require(device.get('token') == token and device.get('port') == port
                         and device.get('pid') == token.rpartition(':')[2]
                         and device.get('driver') == 'gs_native', 'activation_failed')
            return state
        _require(time.monotonic() < deadline, 'activation_failed')
        time.sleep(0.2)


def finish_change(action, kernel, version, progress, *, prior_paused, replaced,
                  previous_source=None, verified_from=None, warm=None):
    """Verify the confirmed operation independently of the package exit status."""
    def verified_build(source):
        # Only these reviewed pairs have byte-identical DKMS inputs.
        # Both packages' mtree pins and integrity were checked by the worker.
        # Keep each destination literal so a later TARGET cannot inherit it.
        if (verified_from, version) in (('0.1.0.alpha3-25', '0.1.0.alpha3-26'),
                                        ('0.1.0.alpha3-28', '0.1.0.alpha3-29'),
                                        ('0.1.0.alpha3-28', '0.1.0.alpha3-30'),
                                        ('0.1.0.alpha3-29', '0.1.0.alpha3-30'),
                                        ('0.1.0.alpha3-28', '0.1.0.alpha3-31'),
                                        ('0.1.0.alpha3-29', '0.1.0.alpha3-31'),
                                        ('0.1.0.alpha3-30', '0.1.0.alpha3-31'),
                                        ('0.1.0.alpha3-32', '0.1.0.alpha3-33'),
                                        ('0.1.0.alpha3-32', '0.1.0.alpha3-34'),
                                        ('0.1.0.alpha3-33', '0.1.0.alpha3-34'),
                                        ('0.1.0.alpha3-35', '0.1.0.alpha3-36')):
            return action == 'repair' and replaced and bool(source) and source == previous_source
        return bool(source) and source != previous_source

    failure = 'removal_failed' if action == 'remove' else 'verification_failed'
    try:
        _require(action in ('install', 'repair', 'remove') and os.geteuid() == 0)
        base = _target(kernel, version)
        if action == 'remove':
            progress('verifying')
            return _check_removal(prior_paused)
        unit, loaded = _service(version), _loaded()
        _require(unit['LoadState'] == 'loaded', 'verification_failed')
        # On a first installation the post-transaction hook may have already
        # started the new service. Preflight ruled out a pre-existing module.
        # An upgrade or reinstall must have released the previous module.
        if action == 'repair' and replaced and loaded is not None:
            if previous_source is not None:
                # A reboot cannot repair a stale on-disk build.
                disk = _module(kernel, base, version)
                _require(verified_build(disk), 'verification_failed')
            return _result('restart')
        source = _module(kernel, base, version)
        if source is None and loaded is None:
            # When DKMS itself was just installed the package hook can be absent.
            # Only fill this exact missing build. No --force or autoinstall.
            progress('building')
            protected(Path('/usr/src') / ('gamesir-native-' + base) / 'dkms.conf')
            _change([DKMS, 'install', '-m', 'gamesir-native', '-v', base, '-k', kernel, '-a', 'x86_64'],
                    600, 'verification_failed')
            source = _module(kernel, base, version)
        if loaded is not None and not _matches(loaded, base, source, version):
            return _result('restart')
        # A stale DKMS build can still report the same module version and
        # vermagic after a failed package hook. Never activate that build.
        _require(verified_build(source), 'verification_failed')
        progress('activating')
        failure = 'activation_failed'
        unit = _service(version)
        _require(unit['LoadState'] == 'loaded')
        if unit['ActiveState'] != 'active':
            _require(not (unit['ActiveState'] == 'failed' and loaded is not None), 'runtime_conflict')
            _change([SYSTEMCTL, '--system', 'start', UNIT], 120,
                    'secure_boot' if _signature_enforced() else 'activation_failed')
            unit = _service(version)
        _require(unit['ActiveState'] == 'active', 'activation_failed')
        pid = int(unit['MainPID'])
        reply = _wait_manager(pid)
        _require(_matches(_loaded(), base, source, version) and
                 all(read(MODULE / 'parameters' / param, 10) == 'Y'
                     for param in ('bootstrap_mode', 'persistent_mode', 'enable_output')), 'activation_failed')
        _require(prior_paused is not True or reply['paused'], 'activation_failed')
        if warm:
            _require(action == 'repair' and replaced and prior_paused is False and reply['paused']
                     and warm[0] != pid and warm[1], 'activation_failed')
            _check_receivers(warm[1])
        if action == 'repair' and replaced and prior_paused is False and reply['paused']:
            # The verified pre-upgrade hook pauses an existing active session.
            # A fresh install, inactive service or pre-existing pause never qualifies.
            saved = _saved()
            _require(saved and saved['paused'] and not saved['leases'])
            reply = _manager(pid, 'resume')
            _require(not reply['paused'], 'activation_failed')
        if unit['UnitFileState'] != 'enabled':
            _change([SYSTEMCTL, '--system', 'enable', UNIT], 90, 'activation_failed')
        progress('verifying')
        _require(_service(version)['MainPID'] == str(pid), 'activation_failed')
        # A previously loaded module cannot adopt a new read-only option.
        # Never force an unload or reboot. Fresh loads must honor the option.
        if read(MODULE / 'parameters' / 'experimental_tmr', 10) != 'Y':
            _require(action != 'install' and loaded is not None, 'runtime_conflict')
            return _result('restart')
        observed = _wait_handover(pid, warm[1], version) if warm else _manager(pid)
        result = _health(kernel, version, observed)
        _require(result['state'] in ('ready', 'waiting', 'missing', 'active', 'paused'), 'verification_failed')
        return result
    except BackendError as error:
        if error.code in ('host_changed', 'runtime_conflict', 'secure_boot', 'activation_failed',
                          'removal_failed', 'verification_failed'):
            raise
        raise BackendError(failure) from None
    except ERRORS:
        raise BackendError(failure) from None
