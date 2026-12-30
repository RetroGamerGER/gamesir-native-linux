# SPDX-License-Identifier: GPL-2.0-only
"""Confirmed local HID access and optional Phantom Blade Zero USB setup.

The pinned installer accepts three fixed actions. It never opens a gamepad,
changes a driver binding, triggers USB events or edits the boot loader.
"""
import fcntl
import hashlib
import os
from pathlib import Path
import stat
import subprocess
import sys

import eight_usb

NAME = '70-gamesir-native-g7-8k.rules'
DIRECTORY = Path('/etc/udev/rules.d')
# Match the interface and USB device on separate lines: different parents.
# Only the vendor HID sibling. Never grant evdev, mouse or keyboard nodes.
PRODUCTS = '0913|0914|0927|0928|1032|1033|1034|1035|10b7|10b9|10c5|10c6|10c7|10c8'
RULE = (
    '# GameSir Native Linux - G7 Pro 8K vendor HID only\n'
    'SUBSYSTEM=="hidraw", KERNELS=="*:1.1", ATTRS{bInterfaceClass}=="03", ENV{.GSN_8K_IF}="1"\n'
    'SUBSYSTEM=="hidraw", ENV{.GSN_8K_IF}=="1", ATTRS{idVendor}=="3537", '
    f'ATTRS{{idProduct}}=="{PRODUCTS}", TAG+="uaccess"\n'
).encode('ascii')


LEGACY = RULE.replace(b'|0927|', b'|')  # exact alpha34–37 rule
SERVICE = 'gamesir-native-8k-usb.service'
SYSTEM = Path('/etc/systemd/system')
SCRIPT = Path('/etc/gamesir-native-8k-usb.py')
UNIT = b"""[Unit]
Description=GameSir Phantom Blade Zero USB compatibility
DefaultDependencies=no
After=systemd-modules-load.service
Before=sysinit.target systemd-udev-trigger.service shutdown.target
Conflicts=shutdown.target
ConditionPathExists=/sys/module/usbcore/parameters/quirks

[Service]
Type=oneshot
TimeoutStartSec=5
NoNewPrivileges=yes
CapabilityBoundingSet=
UMask=0077
ExecStart=/usr/bin/python3 -ISB /etc/gamesir-native-8k-usb.py
"""


def _boot_code():
    # The isolated root interpreter receives both pinned files on stdin.
    if not hasattr(eight_usb, '__file__'):
        return eight_usb.source
    return Path(eight_usb.__file__).read_bytes()


def _check(info, uid, kind):
    if (info.st_uid != uid or info.st_gid != (0 if uid == 0 else os.getegid()) or info.st_mode & 0o022
            or not kind(info.st_mode)):
        raise ValueError('Unsafe access path')


def _rule(directory, uid):
    try:
        info = os.stat(NAME, dir_fd=directory, follow_symlinks=False)
    except FileNotFoundError:
        return None
    _check(info, uid, stat.S_ISREG)
    if info.st_nlink != 1:
        raise ValueError('Unowned rule')
    fd = os.open(NAME, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
    try:
        data = os.read(fd, len(RULE)+1)
        if not os.path.samestat(info, os.fstat(fd)) or data not in (RULE, LEGACY):
            raise ValueError('Unowned rule')
    finally:
        os.close(fd)
    return data


def installed():
    try:
        path = DIRECTORY / NAME
        s = path.lstat()
        return (stat.S_ISREG(s.st_mode) and s.st_uid == s.st_gid == 0 and not s.st_mode & 0o022
                and s.st_nlink == 1 and s.st_size in (len(RULE), len(LEGACY))
                and path.read_bytes() in (RULE, LEGACY))
    except OSError:
        return False


def _install(d, data=RULE):
    tmp = '.gamesir-8k-' + os.urandom(8).hex()
    fd = os.open(tmp, os.O_WRONLY | os.O_NOFOLLOW | os.O_CREAT | os.O_EXCL, 0o600, dir_fd=d)
    try:
        if os.write(fd, data) != len(data):
            raise OSError('short write')
        os.fchmod(fd, 0o644)
        os.fsync(fd)
        os.link(tmp, NAME, src_dir_fd=d, dst_dir_fd=d, follow_symlinks=False)
    finally:
        os.close(fd)
        os.unlink(tmp, dir_fd=d)


def _trusted(directory, uid):
    for path in (directory, *directory.parents) if uid == 0 else (directory,):
        _check(path.lstat(), uid, stat.S_ISDIR)


def _paths():
    return ((SCRIPT, _boot_code()), (SYSTEM / SERVICE, UNIT),
            (SYSTEM / 'sysinit.target.wants' / SERVICE, '../' + SERVICE))


def _owned(path, expected, uid):
    try:
        info = path.lstat()
    except FileNotFoundError:
        return False
    if isinstance(expected, str):
        if not (info.st_uid == uid and stat.S_ISLNK(info.st_mode) and info.st_nlink == 1
                and os.readlink(path) == expected):
            raise ValueError('Foreign service link')
    else:
        _check(info, uid, stat.S_ISREG)
        if info.st_nlink != 1 or info.st_size != len(expected) or path.read_bytes() != expected:
            raise ValueError('Foreign boot file')
    return True


def usb_status():
    """Unprivileged read, at USB scan cadence, never during a live frame."""
    try:
        paths = _paths()
        owned = [_owned(path, data, 0) for path, data in paths]
        if not all(owned):
            return 'repair' if any(owned) else 'missing'
        if not eight_usb.active() or not installed() or (DIRECTORY / NAME).read_bytes() != RULE:
            return 'repair'
        return 'ready'
    except (OSError, ValueError):
        return 'conflict'


def _create(path, expected):
    if isinstance(expected, str):
        os.symlink(expected, path)
        return
    tmp = path.with_name('.gamesir-8k-' + os.urandom(8).hex())
    fd = os.open(tmp, os.O_WRONLY | os.O_NOFOLLOW | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        if os.write(fd, expected) != len(expected):
            raise OSError('Short boot file write')
        os.fchmod(fd, 0o644)
        os.fsync(fd)
        os.link(tmp, path, follow_symlinks=False)
    finally:
        os.close(fd)
        tmp.unlink()


def _boot_files(enable, uid, undo):
    paths = _paths()
    for path, data in paths:
        if path.parent.name == 'sysinit.target.wants' and not path.parent.exists():
            if not enable:
                continue
            _trusted(SYSTEM, uid)
            path.parent.mkdir(mode=0o755)
            path.parent.chmod(0o755)  # pkexec may have inherited a restrictive umask
        _trusted(path.parent, uid)
        _owned(path, data, uid)
    for path, data in (paths if enable else reversed(paths)):
        if _owned(path, data, uid) == enable:
            continue
        if enable:
            _create(path, data)
        else:
            path.unlink()
        undo.append((path, data))


def _reload():
    subprocess.run(['/usr/bin/udevadm', 'control', '--reload'], timeout=12,
                   check=True, env={'PATH': '/usr/bin:/bin'}, stdin=subprocess.DEVNULL)


def _change(directory, enable, uid, *, system=False, setup=False):
    """Serialize migration, udev reload and USB setup, restoring exact prior files."""
    directory = Path(directory)
    _trusted(directory, uid)
    d = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(d, fcntl.LOCK_EX | fcntl.LOCK_NB)
        before = _rule(d, uid)
        wanted = RULE if enable else None
        undo, touched, reloaded = [], False, False
        try:
            if system and (setup or not enable):
                _boot_files(enable, uid, undo)
            if before != wanted:
                if before:
                    os.unlink(NAME, dir_fd=d)
                    touched = True
                if wanted:
                    _install(d)
                    touched = True
                os.fsync(d)
            if system:
                reloaded = True
                _reload()
                # Run last so a failed reload cannot disturb the live parameter.
                if setup or (not enable and (undo or eight_usb.RECEIPT.exists())):
                    eight_usb.apply(enable)
        except (ValueError, OSError, subprocess.SubprocessError):
            for path, data in reversed(undo):
                if enable:
                    if _owned(path, data, uid):
                        path.unlink()
                else:
                    _create(path, data)
            if touched:
                if _rule(d, uid) == RULE:
                    os.unlink(NAME, dir_fd=d)
                if before:
                    _install(d, before)
                os.fsync(d)
                if reloaded:
                    _reload()
            raise
        return bool(touched or undo)
    finally:
        os.close(d)


def _root():
    if (os.geteuid() != 0 or os.getuid() != 0 or os.getegid() != 0
            or not os.environ.get('PKEXEC_UID', '').isdigit() or int(os.environ['PKEXEC_UID']) <= 0
            or len(sys.argv) != 2 or sys.argv[1] not in ('add', 'remove', 'phantom')):
        return 2
    action = sys.argv[1]
    try:
        _change(DIRECTORY, action != 'remove', 0, system=True, setup=action == 'phantom')
    except ValueError:
        return 4
    except (OSError, subprocess.SubprocessError):
        return 3
    return 0


def sources():
    code = Path(__file__).read_bytes()
    boot = _boot_code()
    return code, boot


def authorize(enable, *, setup=False):
    """The isolated system interpreter verifies both pinned files before execution."""
    from desktop_pins import EIGHT_ACCESS, EIGHT_USB
    from package_host import protected
    from eight_hid import EightError
    if (type(enable) is not bool or type(setup) is not bool or setup and not enable
            or not os.getuid() or os.getuid() != os.geteuid()):
        raise EightError('permission')
    code, boot = sources()
    if any(not 0 < len(data) < 16384 or hashlib.sha256(data).hexdigest() != pin
           for data, pin in ((code, EIGHT_ACCESS), (boot, EIGHT_USB))):
        raise EightError('access_failed')
    protected('/usr/bin/pkexec')
    interpreter = protected(Path('/usr/bin/python3').resolve(strict=True))
    bootstrap = f"""import hashlib,sys,types
code=sys.stdin.buffer.read({len(code)})
boot=sys.stdin.buffer.read({len(boot)})
if hashlib.sha256(code).hexdigest()!={EIGHT_ACCESS!r} or hashlib.sha256(boot).hexdigest()!={EIGHT_USB!r}:
    sys.exit(2)
usb=sys.modules['eight_usb']=types.ModuleType('eight_usb')
usb.source=boot
exec(boot,usb.__dict__)
exec(code)
"""
    action = 'phantom' if setup else 'add' if enable else 'remove'
    result = subprocess.run(['/usr/bin/pkexec', '--disable-internal-agent', str(interpreter),
                             '-ISB', '-c', bootstrap, action],
                            cwd='/', env={'PATH': '/usr/bin:/bin'}, input=code + boot,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if result.returncode or installed() != enable or setup and usb_status() != 'ready':
        raise EightError({126: 'cancelled', 4: 'usb_conflict'}.get(result.returncode, 'access_failed'))


if __name__ == '__main__':
    sys.exit(_root())
