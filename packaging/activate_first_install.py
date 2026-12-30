#!/usr/bin/python -I
# SPDX-License-Identifier: GPL-2.0-only
"""ALPM post-install action. The package builder substitutes the DKMS version."""
import os
from pathlib import Path
import stat
import subprocess
import sys
import time

MODULE_VERSION = '@VERSION@'
UNIT = 'gamesir-native.service'
SYSTEMCTL = '/usr/bin/systemctl'


def run(*args, timeout=90):
    return subprocess.run(args, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                          timeout=timeout, env={'PATH': '/usr/bin', 'LC_ALL': 'C'})


def checked(*args):
    result = run(*args)
    if result.returncode:
        raise RuntimeError(f"{' '.join(args)} failed ({result.returncode}): "
                           f"{result.stderr.strip() or result.stdout.strip()}")
    return result.stdout.strip()


def masked(root):
    for base in ('etc/systemd/system', 'run/systemd/system'):
        unit = root / base / UNIT
        try:
            node = unit.stat()
        except FileNotFoundError:
            # A newly populated target root may have no /dev/null yet.
            if unit.is_symlink() and unit.readlink() == Path('/dev/null'):
                return True
            continue
        if ((stat.S_ISREG(node.st_mode) and node.st_size == 0) or
                (stat.S_ISCHR(node.st_mode) and node.st_rdev == os.makedev(1, 3))):
            return True
    return False


def live_system(root):
    offline = os.environ.get('SYSTEMD_OFFLINE', '').lower()
    if offline not in ('', '0', 'no', 'false', 'off') or not (root / 'run/systemd/system').is_dir():
        return False
    try:
        if ((root / 'proc/1/comm').read_text().strip() != 'systemd' or
                not root.samefile(root / 'proc/1/root')):
            return False
    except OSError:
        return False
    # A container with its own PID 1 and root still shares the host kernel.
    return run('/usr/bin/systemd-detect-virt', '--container', '--quiet').returncode == 1


def require_enabled(*options):
    state = checked(SYSTEMCTL, *options, 'is-enabled', UNIT)
    if state != 'enabled':
        raise RuntimeError(f'{UNIT} was not enabled persistently: {state!r}')


def wait_for_manager():
    # Type=simple reports a successful start before the manager socket listens.
    deadline = time.monotonic() + 10
    while (remaining := deadline - time.monotonic()) > 0:
        try:
            response = run('/usr/bin/gamesir-native', 'status', timeout=remaining)
        except subprocess.TimeoutExpired:
            break
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            break
        if response.returncode == 0:
            return
        time.sleep(min(0.2, remaining))
    raise RuntimeError('manager status socket did not become ready within 10 seconds')


def activate(root=Path('/')):
    if masked(root):
        return f'{UNIT} is masked; keeping administrator policy.'
    if not live_system(root):
        checked(SYSTEMCTL, f'--root={root}', '--no-reload', 'enable', UNIT)
        require_enabled(f'--root={root}')
        return f'{UNIT} enabled in the target for its next systemd boot.'

    kernel = os.uname()
    expected = f'gamesir-native/{MODULE_VERSION}, {kernel.release}, {kernel.machine}: installed'
    status = checked('/usr/bin/dkms', 'status', '-m', 'gamesir-native', '-v', MODULE_VERSION,
                     '-k', kernel.release, '-a', kernel.machine)
    if status.splitlines() != [expected]:
        raise RuntimeError(f'DKMS has not verified {expected!r}: {status!r}')
    modinfo = ('/usr/bin/modinfo', '-k', kernel.release, '-F')
    for module in ('gs_native', 'gs8_motion'):
        if checked(*modinfo, 'version', module) != MODULE_VERSION:
            raise RuntimeError(f'{module} version differs from the installed package')
        if checked(*modinfo, 'vermagic', module).split()[:1] != [kernel.release]:
            raise RuntimeError(f'{module} vermagic differs from the running kernel')
        if (root / 'sys/module' / module).exists():
            raise RuntimeError(f'{module} was already loaded before first activation; inspect it manually')

    checked(SYSTEMCTL, 'enable', UNIT)
    checked(SYSTEMCTL, 'start', UNIT)
    wait_for_manager()
    checked(SYSTEMCTL, 'is-active', '--quiet', UNIT)
    require_enabled()
    return f'{UNIT} enabled for boot, active and answering status.'


if __name__ == '__main__':
    try:
        print(activate())
    except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
        sys.exit(f'Package installed; first activation incomplete: {exc}')
