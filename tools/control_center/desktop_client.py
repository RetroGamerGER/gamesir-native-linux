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
import subprocess
import threading
import zipfile

from artifacts import BackendError
from desktop_plan import (STEPS, TARGET, check_core, fault, inspect_plan, require_action, view)
from desktop_tmr import ARCHIVES, INTEGRATIONS, STEAM, check_archive
from package_host import protected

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


class DesktopController:
    def __init__(self, payload, *, inspect=inspect_plan, uid=None):
        self.payload = payload
        self.uid = os.getuid() if uid is None else uid
        self.inspect_plan = inspect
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
            if result['fingerprint'] == self.pause_token and result['state'] in ('active', 'waiting', 'missing'):
                result = dict(result, state='paused')
            return result
        except BackendError as error:
            return fault(error.code)
        except Exception:
            return fault('unknown_state')

    def inspect(self):
        with self.lock:
            result = self._inspect()
            self.pending = result['fingerprint'] if result['actions'] else None
            return result

    def execute(self, action, fingerprint, progress):
        if not self.lock.acquire(blocking=False):
            return fault('busy')
        try:
            approved, self.pending = self.pending, None
            if not approved or fingerprint != approved:
                return fault('host_changed')
            current = self._inspect()
            try:
                require_action(current, action, fingerprint)
            except BackendError:
                return fault(current['error'] or 'host_changed')
            try:
                state, code, step = self.payload.invoke(action, fingerprint, progress)
            except FileNotFoundError:
                return view('failed', 'authorization_failed')
            except Exception:
                state, code, step = 'uncertain', 'unknown_state', 'checking'
            if state in ('failed', 'cancelled'):
                return view(state, code, step=step)
            # Even a lost result must be followed by a passive fresh inventory.
            if action == 'resume':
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
            if (state not in DONE or (action == 'pause' and state != 'paused')
                    or (action == 'resume' and state == 'paused')
                    or (action in INTEGRATIONS and result.get(flag) is not action.endswith('_on'))
                    or (state == 'removed') != (action == 'remove')
                    or result['installed'] != ('' if action == 'remove' else TARGET)
                    or not result['fingerprint']):
                return dict(result, state='uncertain', error=code or 'verification_failed',
                            actions=[], fingerprint='', step=step)
            self.pause_token = result['fingerprint'] if state == 'paused' else None
            self.pending = result['fingerprint'] if result['actions'] else None
            if state in ('paused', 'restart', 'removed'):
                return dict(result, state=state)
            return result
        finally:
            self.lock.release()
