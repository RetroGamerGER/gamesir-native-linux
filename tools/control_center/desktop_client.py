# SPDX-License-Identifier: GPL-2.0-only
"""Desktop coordinator. Only a fresh approved plan can request system authorization."""
from contextlib import contextmanager
import fcntl
import hashlib
import io
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import threading
import time
import zipfile

from artifacts import BackendError
from desktop_inputs import NATIVE_PIDS
from desktop_plan import (PLATFORMS, PUBLIC_35, PUBLIC_36, PUBLIC_37, PUBLIC_38, LOCAL_39, LOCAL_40, LOCAL_41, LOCAL_42, LOCAL_43, STEPS, TARGET, check_core, fault, inspect_plan, require_action, view)
from desktop_tmr import ARCHIVES, INTEGRATIONS, STEAM, check_archive
from package_host import protected
from package_wire import decode

POLKIT = '/usr/bin/pkexec'
INTERPRETER = '/usr/bin/python3'
DONE = ('ready', 'waiting', 'active', 'missing', 'paused', 'restart', 'removed', 'scheduled')
MAX_BYTES = 8 * 1024 * 1024


def read_checked(path, digest, limit):
    if path.is_symlink() or not path.is_file():
        raise BackendError('invalid_payload')
    with path.open('rb') as f:
        data = f.read(limit + 1)
    if len(data) > limit or hashlib.sha256(data).hexdigest() != digest:
        raise BackendError('invalid_payload')
    return data


class Payload:
    def __init__(self, base, digest, loader_digest):
        self.digest = digest
        self.loader = read_checked(base / 'app/desktop_loader.py', loader_digest, 16384)
        self.loader_digest = loader_digest
        self.data = read_checked(base / 'desktop.zip', digest, MAX_BYTES)
        with zipfile.ZipFile(io.BytesIO(self.data)) as archive:
            # The normal-user planner and the authorized planner must match.
            for path in archive.namelist():
                if path.endswith('.py'):
                    read_checked(base / 'app' / path, hashlib.sha256(archive.read(path)).hexdigest(), 262144)
            check_core(archive.read('core.pkg.tar.gz'))
            for name in ARCHIVES:
                check_archive(name, archive.read(name))

    def argv(self, action, fingerprint):
        protected(Path(INTERPRETER).resolve(strict=True))
        # Keep the system dialog short. Only the exact loader verified above
        # can run, even if the input descriptor is replaced before launch.
        bootstrap = ('import hashlib,sys;'
                     f'code=sys.stdin.buffer.read({len(self.loader)});'
                     f'verified=hashlib.sha256(code).hexdigest()=={self.loader_digest!r};'
                     'exec(code) if verified else sys.exit(2)')
        args = [INTERPRETER, '-I', '-S', '-B', '-c', bootstrap, self.digest, action, fingerprint]
        if action == 'probe':
            return args
        protected(POLKIT)
        return [POLKIT, '--disable-internal-agent', *args]

    @contextmanager
    def sealed_input(self):
        # The host interpreter cannot use a root-inaccessible FUSE mount.
        # Pass one sealed, size-bounded snapshot over stdin. No GUI file paths.
        with os.fdopen(os.memfd_create('gamesir-desktop', os.MFD_CLOEXEC | os.MFD_ALLOW_SEALING),
                       'w+b') as data:
            data.write(self.loader)
            data.write(self.data)
            data.seek(0)
            fcntl.fcntl(data, fcntl.F_ADD_SEALS,
                        fcntl.F_SEAL_WRITE | fcntl.F_SEAL_GROW | fcntl.F_SEAL_SHRINK | fcntl.F_SEAL_SEAL)
            yield data

    def probe(self):
        with self.sealed_input() as data:
            result = subprocess.run(self.argv('probe', ''), stdin=data, capture_output=True,
                                    env={'PATH': '/usr/bin:/bin'}, timeout=30, check=False)
        if result.returncode or result.stdout != b'desktop-payload-ok\n':
            raise BackendError('invalid_payload')

    def invoke(self, action, fingerprint, progress):
        argv = self.argv(action, fingerprint)
        with self.sealed_input() as data:
            with subprocess.Popen(argv, stdin=data, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                  env={'PATH': '/usr/bin:/bin', 'LC_ALL': 'C.UTF-8'}, cwd='/') as child:
                try:
                    return receive(child, progress)
                except (OSError, ValueError, BackendError):
                    # An interrupted channel is not evidence that pkexec failed.
                    return 'uncertain', 'unknown_state', 'checking'


def receive(child, progress):
    outcome = None
    changed = False
    last = 'checking'
    for i, line in enumerate(child.stdout):
        if i >= 32 or len(line) > 256 or outcome is not None:
            raise BackendError('unknown_state')
        pair = json.loads(line)
        if (type(pair) is not list or len(pair) != 2 or not all(type(v) is str for v in pair)):
            raise BackendError('unknown_state')
        kind, value = pair
        if kind == 'step' and value == 'committing':
            changed = True
        elif kind == 'step' and value in STEPS:
            last = value
            progress(value)
        elif kind == 'finished' and value in DONE and changed:
            outcome = (value, '', last)
        elif kind == 'error' and re.fullmatch('[a-z_]{1,72}', value):
            outcome = ('uncertain' if changed else 'failed', value, last)
        else:
            raise BackendError('unknown_state')
    status = child.wait()
    if outcome is None and not changed and status in (126, 127):
        return ('cancelled' if status == 126 else 'failed', 'authorization_failed', last)
    if outcome is None or status != (1 if outcome[1] else 0):
        return 'uncertain', 'unknown_state', last
    return outcome


STATUS_PATH = Path('/run/gamesir-native-status.json')
STATUS_KEYS = {'schema', 'daemon', 'stamp', 'phase', 'paused', 'pid', 'driver', 'remaining'}
MANAGED = ('ready', 'waiting', 'active', 'missing', 'paused')
MUTABLE = ('active', 'receiver_wait', 'paused', 'idle')


def valid_return_status(data):
    """Keep a verified pause distinct from a native receiver still held after END."""
    if data.get('paused') is not True or type(data.get('remaining')) is not int or data['remaining']:
        return False
    phase, result = data.get('phase'), data.get('return_state')
    pid, driver = data.get('pid'), data.get('driver')
    if phase == 'paused':
        if result == 'stock':
            return pid == '100a' and driver == 'xpad'
        if result == 'xpad':
            return pid in NATIVE_PIDS and driver == 'xpad'
        if result == 'absent':
            return pid == driver == ''
        return result == 'native' and pid in ('106b', '109c') and driver in ('free', 'xpad')
    if phase == 'blocked':
        if result in ('native', 'recoverable'):
            return pid in ('106b', '109c') and driver == 'gs_native'
        return result == 'failed' and pid in NATIVE_PIDS and driver in ('gs_native', 'xpad')
    return False


def _validate_status(data, unit, now):
    if (type(data) is not dict or data.get('schema') not in (1, 2)
            or data.keys() != (STATUS_KEYS if data['schema'] == 1 else STATUS_KEYS | {'return_state'})
            or any(type(data[k]) is not int for k in ('schema', 'daemon', 'stamp', 'remaining'))
            or type(data['paused']) is not bool
            or data['daemon'] <= 0 or str(data['daemon']) != unit['MainPID']
            or data['stamp'] < 0 or not 0 <= now - data['stamp'] <= 3_000_000_000):
        raise ValueError('Invalid or expired status')
    phase, paused = data['phase'], data['paused']
    pid, driver, remaining = data['pid'], data['driver'], data['remaining']
    if data['schema'] == 2:
        if not valid_return_status(data):
            raise ValueError('Inconsistent return status')
        return dict(phase=phase, paused=paused, pid=pid, driver=driver, remaining=remaining,
                    return_state=data['return_state'])
    if (phase not in (*MUTABLE, 'returning', 'blocked', 'unknown', 'cooldown')
            or pid not in ('', '100a', *NATIVE_PIDS) or driver not in ('', 'gs_native', 'xpad', 'free', 'other')
            or bool(pid) != bool(driver) or not 0 <= remaining <= 600
            or (remaining and phase not in ('returning', 'cooldown'))
            or (phase in ('paused', 'returning') and not paused)
            or (phase in ('active', 'receiver_wait', 'idle', 'cooldown') and paused)
            or (phase in ('idle', 'paused', 'unknown') and pid)
            or (phase in ('active', 'receiver_wait') and pid and
                (pid not in NATIVE_PIDS or driver != 'gs_native'))):
        raise ValueError('Inconsistent status')
    return dict(phase=phase, paused=paused, pid=pid, driver=driver, remaining=remaining)


def read_manager_status(state):
    """Read only the daemon's public summary. This is never proof for a privileged action."""
    from desktop_runtime import _service
    try:
        unit = _service()
        if unit['ActiveState'] != 'active' or unit['UnitFileState'] != 'enabled':
            if state == 'repair' and unit['ActiveState'] != 'active':
                return None  # Offline repair has its own authenticated checks.
            raise ValueError('Service unavailable')
        path = protected(STATUS_PATH)
        with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), 'rb') as stream:
            info = os.fstat(stream.fileno())
            if (not stat.S_ISREG(info.st_mode) or stat.S_IMODE(info.st_mode) != 0o644
                    or info.st_uid != 0 or info.st_gid != 0 or info.st_nlink != 1):
                raise ValueError('Unsafe status')
            raw = stream.read(513)
        if len(raw) > 512:
            raise ValueError('Oversized status')
        return _validate_status(decode(raw), unit, time.clock_gettime_ns(time.CLOCK_BOOTTIME))
    except (OSError, ValueError, BackendError, subprocess.SubprocessError):
        return dict(phase='unknown', paused=False, pid='', driver='', remaining=0)


def recoverable(result, manager):
    """Offer one explicit action, only on the current reviewed driver and a fresh block."""
    return (result.get('installed') == TARGET and result['state'] in MANAGED
            and 'recover' in result.get('actions', ()) and manager.get('phase') == 'blocked'
            and manager.get('return_state') == 'recoverable' and valid_return_status(manager))


def direct_pause(manager):
    """These receivers need a separate stock return or absence for package work."""
    return manager.get('return_state') == 'xpad' and manager.get('pid') in ('109c', '106b')


def with_manager(result, manager):
    # Only narrow the plan. Keep its original fingerprint for the root worker,
    # which independently rechecks the host, private socket, and device leases.
    phase = manager['phase']
    if phase not in MUTABLE:
        actions = ['recover'] if recoverable(result, manager) else []
        return dict(result, manager=manager, actions=actions, auto_update=False)
    hidden = {'pause' if phase == 'paused' else 'resume', 'recover'}
    if direct_pause(manager):
        hidden.update(('remove', 'repair'))
        result = dict(result, auto_update=False)
    state = 'paused' if phase == 'paused' and result['state'] in MANAGED else result['state']
    return dict(result, state=state, manager=manager,
                actions=[a for a in result['actions'] if a not in hidden])


class DesktopController:
    def __init__(self, payload, *, inspect=inspect_plan, uid=None, status_reader=None, usb_reader=None,
                 eight_reader=None):
        self.payload = payload
        self.uid = os.getuid() if uid is None else uid
        self.inspect_plan = inspect
        self.status_reader = status_reader
        self.usb_reader = usb_reader
        self.eight_reader = eight_reader
        self.lock = threading.Lock()
        self.pending = None
        self.pause_token = None
        self.probed = False

    def _inspect(self):
        if self.payload is None:
            return fault('invalid_payload')
        try:
            result = self.inspect_plan(self.uid)[0]
            if result['actions'] and not self.probed and isinstance(self.payload, Payload):
                try:
                    self.payload.probe()
                    protected(POLKIT)
                except (BackendError, OSError, subprocess.SubprocessError):
                    return dict(result, state='blocked', error='unsupported_runtime', actions=[], fingerprint='')
                self.probed = True
            if result.get('installed') in (PUBLIC_35, PUBLIC_36, PUBLIC_37, PUBLIC_38, LOCAL_39, LOCAL_40, LOCAL_41, LOCAL_42, LOCAL_43) and 'resume' in result['actions']:
                manager = self.status_reader(result['state']) if self.status_reader else None
                if manager and direct_pause(manager) and valid_return_status(manager):
                    return dict(result, manager=manager, state='paused', actions=['resume'], auto_update=False)
                result = dict(result, actions=[a for a in result['actions'] if a != 'resume'])
                if manager and manager.get('phase') not in MUTABLE:
                    return with_manager(result, manager)
            if (self.status_reader and result.get('installed') == TARGET
                    and result['state'] in (*MANAGED, 'repair')):
                manager = self.status_reader(result['state'])
                if manager is not None:
                    return with_manager(result, manager)
            if result['fingerprint'] == self.pause_token and result['state'] in ('active', 'waiting', 'missing'):
                result = dict(result, state='paused')
            if 'recover' in result['actions']:
                result = dict(result, actions=[a for a in result['actions'] if a != 'recover'])
            return result
        except BackendError as error:
            return fault(error.code)
        except Exception:
            return fault('unknown_state')

    def _remember(self, result):
        # A receiver becoming eligible after a different preview must not
        # silently grant that preview a recovery action.
        actions = frozenset(result['actions'])
        self.pending = (result['fingerprint'], actions, result.get('manager', {}).get('pid')) if actions else None
        return result

    def inspect(self):
        with self.lock:
            # A receiver may re-enumerate during the package preflight. Never
            # replace an observed 8K with an automatic DKMS install.
            before = self.eight_reader() if self.eight_reader else None
            result = self._remember(self._inspect())
            if self.eight_reader and result.get('distribution') in PLATFORMS:
                from eight_access import installed
                result = dict(result, eight=self.eight_reader() or before, eight_rule=installed())
            # Display-only data. Keep it outside the approved transaction
            # fingerprint, privileged planner and manager decision paths.
            if self.usb_reader and result['state'] in ('missing', 'active', 'ready', 'waiting'):
                return dict(result, unknown_usb=self.usb_reader())
            return result

    def execute(self, action, fingerprint, progress):
        if not self.lock.acquire(blocking=False):
            return fault('busy')
        try:
            approved, self.pending = self.pending, None
            if not approved or fingerprint != approved[0] or type(action) is not str or action not in approved[1]:
                return fault('host_changed')
            current = self._inspect()
            try:
                require_action(current, action, fingerprint)
                if action == 'recover' and current.get('manager', {}).get('pid') != approved[2]:
                    raise BackendError('host_changed')
            except BackendError:
                if current.get('manager', {}).get('phase') in ('blocked', 'returning', 'unknown', 'cooldown'):
                    return self._remember(current)
                return fault(current['error'] or 'host_changed')
            try:
                state, code, step = self.payload.invoke(action, fingerprint, progress)
            except FileNotFoundError:
                return view('failed', 'authorization_failed')
            except Exception:
                state, code, step = 'uncertain', 'unknown_state', 'checking'
            if action == 'pause' and code == 'receiver_blocked':
                fresh = self._inspect()
                if fresh.get('manager', {}).get('phase') in ('blocked', 'returning', 'unknown'):
                    return self._remember(fresh)
            if action == 'recover' and code:
                fresh = self._inspect()
                if fresh.get('manager', {}).get('phase') in ('blocked', 'unknown') and not fresh['actions']:
                    return fresh
            if state in ('failed', 'cancelled'):
                return view(state, code, step=step)
            # Even a lost result must be followed by a passive fresh inventory.
            if action in ('resume', 'recover'):
                self.pause_token = None
            result = self._inspect()
            flag = 'steam' if INTEGRATIONS.get(action) == STEAM else 'gamescope'
            upgrading = action == 'repair' and current.get('auto_update') is True
            if state == 'scheduled' or result['state'] == 'scheduled':
                if (upgrading and state == result['state'] == 'scheduled' and not result['actions']
                        and result['installed'] == current['installed'] and result['version'] == TARGET):
                    return result
                return dict(result, state='uncertain', error=code or 'verification_failed',
                            actions=[], fingerprint='', step=step)
            if upgrading and (not result.get('tmr') or result['state'] not in DONE
                              or any(result.get(key) != current.get(key) for key in ('steam', 'gamescope'))):
                state = 'uncertain'
            if (action == 'repair' and current.get('upgrade_steam')
                    and (not result.get('steam') or result.get('upgrade_steam'))):
                state = 'uncertain'
            if action == 'recover' and state in ('ready', 'waiting') and result.get('installed') == TARGET:
                # The root helper verifies the private acquisition before returning.
                # A lagging public record must not advertise another attempt.
                manager = result.get('manager', {})
                if (manager.get('phase') not in ('active', 'receiver_wait')
                        or manager.get('pid') != approved[2] or manager.get('driver') != 'gs_native'):
                    return with_manager(result, dict(phase='unknown', paused=False, pid='', driver='', remaining=0))
            if (state not in DONE or (action == 'pause' and state != 'paused')
                    or (action == 'recover' and state not in ('ready', 'waiting'))
                    or (action == 'resume' and state == 'paused')
                    or (action in INTEGRATIONS and result.get(flag) is not action.endswith('_on'))
                    or (state == 'removed') != (action == 'remove')
                    or result['installed'] != ('' if action == 'remove' else
                                               current['installed'] if action == 'resume' else TARGET)
                    or not result['fingerprint']):
                return dict(result, state='uncertain', error=code or 'verification_failed',
                            actions=[], fingerprint='', step=step)
            self.pause_token = result['fingerprint'] if state == 'paused' else None
            self._remember(result)
            if state == 'paused' and 'manager' in result:
                # A transition can still be visible on the public side.
                # Never turn an old snapshot into permission to resume.
                if result['manager']['phase'] in ('active', 'receiver_wait', 'idle'):
                    self.pending = None
                    return with_manager(result, dict(phase='unknown', paused=False, pid='', driver='', remaining=0))
                return result
            if state in ('paused', 'restart', 'removed'):
                return dict(result, state=state)
            return result
        finally:
            self.lock.release()
