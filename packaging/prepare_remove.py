#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Installed ALPM guard: stop safely BEFORE DKMS/package files are removed.

Importing this module performs no host actions. Tests inject a fake backend.
There is intentionally no --force, fallback rebind, or automatic repair.
"""
import argparse
import fcntl
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys

SERVICE_PROPERTIES = ('LoadState', 'ActiveState', 'SubState', 'MainPID', 'ControlPID',
                      'Result', 'ExecMainCode', 'ExecMainStatus',
                      'ExecMainStartTimestampMonotonic', 'ExecMainExitTimestampMonotonic')
SERVICE_NUMBERS = ('MainPID', 'ControlPID', 'ExecMainCode', 'ExecMainStatus',
                   'ExecMainStartTimestampMonotonic', 'ExecMainExitTimestampMonotonic')
EXIT_RECORD = ('Result', 'ExecMainCode', 'ExecMainStatus',
               'ExecMainStartTimestampMonotonic', 'ExecMainExitTimestampMonotonic')
BOOT_ID = re.compile(r'[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}')
MOTION = Path('/sys/module/gs8_motion')
MOTION_DRIVER = Path('/sys/bus/usb/drivers/gs8_motion')
MOTION_LOCK = Path('/run/gamesir-8k-motion.lock')
MOTION_HELPER = Path('/usr/lib/gamesir-native/gs8_manage.py')


class RemovalBlocked(RuntimeError):
    pass


class Host:
    def run(self, argv, timeout=90, allow_failure=False):
        result = subprocess.run(argv, text=True, capture_output=True, timeout=timeout)
        if result.returncode and not allow_failure:
            raise RemovalBlocked(f"{' '.join(argv)}: {result.stderr.strip() or result.stdout.strip()}")
        return result

    def service_state(self):
        result = self.run(['/usr/bin/systemctl', 'show',
                           '--property=' + ','.join(SERVICE_PROPERTIES),
                           'gamesir-native.service'])
        state = {}
        for line in result.stdout.splitlines():
            key, separator, value = line.partition('=')
            if not separator or key not in SERVICE_PROPERTIES or key in state:
                raise RemovalBlocked('Malformed service status; no removal')
            state[key] = value
        if set(state) != set(SERVICE_PROPERTIES):
            raise RemovalBlocked('Incomplete service status; no removal')
        for key in SERVICE_NUMBERS:
            if not state[key].isascii() or not state[key].isdecimal():
                raise RemovalBlocked('Invalid service process/exit status; no removal')
            state[key] = int(state[key])
        return state

    def unresolved_ownership(self, *, allow_prior_boot=False):
        path = Path('/var/lib/gamesir-native/state.json')
        try:
            metadata = path.lstat()
        except FileNotFoundError:
            return False  # Installed but never started is a valid removal case.
        if (not stat.S_ISREG(metadata.st_mode) or metadata.st_uid != 0 or
                metadata.st_mode & 0o077 or metadata.st_size > 1024 * 1024):
            raise RemovalBlocked('Unsafe manager recovery state; no removal')
        state = json.loads(path.read_text())
        if not isinstance(state, dict) or not isinstance(state.get('leases'), dict):
            raise RemovalBlocked('Invalid manager recovery state; no removal')
        # A same-ID receiver pause ends ownership but does not prove stock.
        # An inactive manager must not bypass the live release guard either.
        if not isinstance(state.get('paused_xpad', {}), dict):
            raise RemovalBlocked('Invalid xpad handoff state; no removal')
        if not state['leases'] and not state.get('paused_xpad'):
            return False
        saved_boot = state.get('boot_id')
        if (allow_prior_boot and isinstance(saved_boot, str) and
                BOOT_ID.fullmatch(saved_boot) and not self.module_loaded()):
            current_boot = Path('/proc/sys/kernel/random/boot_id').read_text().strip()
            if BOOT_ID.fullmatch(current_boot) and current_boot != saved_boot:
                # A previous kernel's instance tokens cannot retain ownership
                # across host boots. This exemption requires an inactive
                # supervisor and absent module; never alter/start recovery.
                return False
        return True

    def module_loaded(self):
        return Path('/sys/module/gs_native').is_dir()

    def motion_loaded(self):
        return MOTION.is_dir()

    def check_direct_input(self):
        # The 10b8 streaming format survives driver close. Its verified
        # return path is controller power-off. Fail before stopping services.
        for interface in MOTION_DRIVER.glob('*:1.0'):
            if not interface.is_symlink():
                raise RemovalBlocked('Unknown 8K binding')
            if (interface.resolve(strict=True).parent/'idProduct').read_text().strip() == '10b8':
                raise RemovalBlocked('Power off the G7 Pro 8K controller before changing the driver')

    def release_motion(self):
        """Only release the packaged 8K module via its checked instance protocol."""
        if (MOTION / 'version').read_text().strip() != '0.1.0.alpha3':
            raise RemovalBlocked('Unknown 8K module; refusing to alter it')
        metadata = MOTION_HELPER.lstat()
        if (not stat.S_ISREG(metadata.st_mode) or metadata.st_uid or metadata.st_mode & 0o022):
            raise RemovalBlocked('Untrusted 8K manager; no removal')
        self.run(['/usr/bin/python3', '-ISB', str(MOTION_HELPER), 'release-all'], timeout=20)

    def motion_busy(self):
        # A concurrent handoff or a module user is a hard stop, never a force-unbind.
        return (any(':' in p.name for p in MOTION_DRIVER.iterdir() if p.is_symlink())
                or int((MOTION / 'refcnt').read_text().strip()) != 0)

    def native_bindings(self):
        driver = Path('/sys/bus/usb/drivers/gs_native')
        return sorted(p.name for p in driver.glob('*:*') if p.is_symlink())

    def module_references(self):
        return int(Path('/sys/module/gs_native/refcnt').read_text().strip())

    def manager_present(self):
        # The socket alone is not proof of a working server; release must reply.
        return Path('/run/gamesir-native/control.sock').exists()


def prepare_removal(host, *, disable=False):
    """Return controllers, stop service, unload only the verified unused module."""
    host.check_direct_input()
    before = host.service_state()
    phase = (before['ActiveState'], before['SubState'])
    if (before['LoadState'] != 'loaded' or phase not in
            (('active', 'running'), ('inactive', 'dead'), ('failed', 'failed')) or
            before['ControlPID'] or (bool(before['MainPID']) != (phase[0] == 'active'))):
        raise RemovalBlocked(f"Unexpected service state: {phase!r}; no removal")
    if phase[0] == 'active' or host.manager_present():
        # Only a replacement may leave the exact quiesced 109c interface
        # available to the next driver. Removal still requires stock return.
        host.run(['/usr/bin/gamesir-native', 'release' if disable else 'release-upgrade'])
    if host.unresolved_ownership(allow_prior_boot=phase[0] in ('inactive', 'failed')):
        raise RemovalBlocked('Unresolved manager ownership/return; verify release before removal')
    if host.native_bindings():
        raise RemovalBlocked('Native interfaces remain bound; package files retained')
    host.run(['/usr/bin/systemctl', 'stop', 'gamesir-native.service'])
    after = host.service_state()
    if (after['LoadState'] != 'loaded' or after['ActiveState'] != 'inactive' or
            after['SubState'] != 'dead' or after['MainPID'] or after['ControlPID']):
        raise RemovalBlocked('Service stop is not complete; package files retained')
    clean_exit = (after['Result'] == 'success' and after['ExecMainCode'] in (0, 1) and
                  after['ExecMainStatus'] == 0)
    unchanged_old_failure = (phase[0] in ('inactive', 'failed') and
                             all(before[key] == after[key] for key in EXIT_RECORD))
    if not clean_exit and not unchanged_old_failure:
        raise RemovalBlocked('New service exit/stop failure; verify return before removal')
    if host.unresolved_ownership(allow_prior_boot=True):
        raise RemovalBlocked('Unresolved manager ownership after shutdown; package files retained')
    if host.native_bindings():
        raise RemovalBlocked('Native binding appeared during shutdown; removal blocked')
    if host.module_loaded():
        if host.module_references() != 0:
            raise RemovalBlocked('gs_native has live references; refusing to unload')
        # Unlike modprobe -r, this does not remove unrelated unused dependencies.
        host.run(['/usr/bin/rmmod', 'gs_native'], timeout=15)
        if host.module_loaded():
            raise RemovalBlocked('gs_native still loaded after unload request')
    # The pairing service requires gs_native. After its removal no new
    # systemd activation should start. release-all serializes exact-instance
    # returns. Reacquire its lock and recheck all bindings before unload.
    if host.motion_loaded():
        host.release_motion()
        with MOTION_LOCK.open('a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            if host.motion_busy():
                raise RemovalBlocked('8K bindings or users remain; removal blocked')
            host.run(['/usr/bin/rmmod', 'gs8_motion'], timeout=15)
            if host.motion_loaded():
                raise RemovalBlocked('gs8_motion still loaded after unload request')
    if disable:
        host.run(['/usr/bin/systemctl', 'disable', 'gamesir-native.service'])
    return {'safe_to_remove': True, 'native_bindings': [], 'module_loaded': False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--remove', action='store_true')
    mode.add_argument('--upgrade', action='store_true')
    args = parser.parse_args()
    if os.geteuid() != 0:
        raise SystemExit('This installed package-removal guard requires root')
    try:
        prepare_removal(Host(), disable=args.remove)
    except (RemovalBlocked, OSError, ValueError, subprocess.TimeoutExpired) as exc:
        print(f'GameSir removal BLOCKED: {exc}', file=sys.stderr)
        return 1
    print('GameSir release verified; module absent. Package removal may proceed.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
