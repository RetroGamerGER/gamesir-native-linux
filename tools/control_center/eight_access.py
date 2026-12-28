# SPDX-License-Identifier: GPL-2.0-only
"""Optional local-seat access. The privileged process only owns one exact rule.

No root access to a controller, user modules, paths from the UI, package
manager, broad input permission, USB trigger or kernel parameter change.
"""
import hashlib
import os
from pathlib import Path
import stat
import subprocess
import sys

NAME = '70-gamesir-native-g7-8k.rules'
DIRECTORY = Path('/etc/udev/rules.d')
# Match the interface and USB device on separate lines: different parents.
# Only the vendor HID sibling. Never grant evdev, mouse or keyboard nodes.
PRODUCTS = '0913|0914|0928|1032|1033|1034|1035|10b7|10b9|10c5|10c6|10c7|10c8'
RULE = (
    '# GameSir Native Linux - G7 Pro 8K vendor HID only\n'
    'SUBSYSTEM=="hidraw", KERNELS=="*:1.1", ATTRS{bInterfaceClass}=="03", ENV{.GSN_8K_IF}="1"\n'
    'SUBSYSTEM=="hidraw", ENV{.GSN_8K_IF}=="1", ATTRS{idVendor}=="3537", '
    f'ATTRS{{idProduct}}=="{PRODUCTS}", TAG+="uaccess"\n'
).encode('ascii')


def _check(info, uid, kind):
    if (info.st_uid != uid or info.st_gid != os.getegid() or info.st_mode & 0o022
            or not kind(info.st_mode)):
        raise ValueError('Unsafe access path')


def _matches(directory, uid):
    try:
        info = os.stat(NAME, dir_fd=directory, follow_symlinks=False)
    except FileNotFoundError:
        return False
    _check(info, uid, stat.S_ISREG)
    if info.st_nlink != 1:
        raise ValueError('Unowned rule')
    fd = os.open(NAME, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
    try:
        if not os.path.samestat(info, os.fstat(fd)) or os.read(fd, len(RULE)+1) != RULE:
            raise ValueError('Unowned rule')
    finally:
        os.close(fd)
    return True


def installed():
    try:
        path = DIRECTORY / NAME
        s = path.lstat()
        return (stat.S_ISREG(s.st_mode) and s.st_uid == s.st_gid == 0 and not s.st_mode & 0o022
                and s.st_nlink == 1 and s.st_size == len(RULE) and path.read_bytes() == RULE)
    except OSError:
        return False


def _install(d):
    tmp = '.gamesir-8k-' + os.urandom(8).hex()
    fd = os.open(tmp, os.O_WRONLY | os.O_NOFOLLOW | os.O_CREAT | os.O_EXCL, 0o600, dir_fd=d)
    try:
        if os.write(fd, RULE) != len(RULE):
            raise OSError('short write')
        os.fchmod(fd, 0o644)
        os.fsync(fd)
        os.link(tmp, NAME, src_dir_fd=d, dst_dir_fd=d, follow_symlinks=False)
    finally:
        os.close(fd)
        os.unlink(tmp, dir_fd=d)


def _change(directory, enable, uid):
    import fcntl
    directory = Path(directory)
    for path in (directory, *directory.parents) if uid == 0 else (directory,):
        _check(path.lstat(), uid, stat.S_ISDIR)
    d = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(d, fcntl.LOCK_EX | fcntl.LOCK_NB)
        exists = _matches(d, uid)
        if exists == enable:
            return False
        if enable:
            _install(d)
        else:
            os.unlink(NAME, dir_fd=d)
        try:
            os.fsync(d)
        except OSError:
            # Restore the previous rule while the directory is still locked.
            if enable and _matches(d, uid):
                os.unlink(NAME, dir_fd=d)
            elif not enable:
                _install(d)
            os.fsync(d)
            raise
        return True
    finally:
        os.close(d)


def _root():
    if (os.geteuid() != 0 or os.getuid() != 0 or os.getegid() != 0
            or not os.environ.get('PKEXEC_UID', '').isdigit() or int(os.environ['PKEXEC_UID']) <= 0
            or len(sys.argv) != 2 or sys.argv[1] not in ('add', 'remove')):
        return 2
    enable = sys.argv[1] == 'add'
    changed = _change(DIRECTORY, enable, 0)
    try:
        subprocess.run(['/usr/bin/udevadm', 'control', '--reload'], timeout=12,
                       check=True, env={'PATH': '/usr/bin:/bin'}, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        if changed:
            _change(DIRECTORY, not enable, 0)
        return 3
    return 0


def authorize(enable):
    """The isolated system interpreter verifies the pinned helper before executing it."""
    from desktop_pins import EIGHT_ACCESS
    from package_host import protected
    from eight_hid import EightError
    if type(enable) is not bool or not os.getuid():
        raise EightError('permission')
    code = Path(__file__).read_bytes()
    if not 0 < len(code) < 16384 or hashlib.sha256(code).hexdigest() != EIGHT_ACCESS:
        raise EightError('access_failed')
    protected('/usr/bin/pkexec')
    interpreter = protected(Path('/usr/bin/python3').resolve(strict=True))
    bootstrap = ('import hashlib,sys;'
                 f'code=sys.stdin.buffer.read({len(code)});'
                 f'exec(code) if hashlib.sha256(code).hexdigest()=={EIGHT_ACCESS!r} else sys.exit(2)')
    result = subprocess.run(['/usr/bin/pkexec', '--disable-internal-agent', str(interpreter),
                             '-ISB', '-c', bootstrap, 'add' if enable else 'remove'],
                            cwd='/', env={'PATH': '/usr/bin:/bin'}, input=code,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if result.returncode or installed() != enable:
        raise EightError('cancelled' if result.returncode == 126 else 'access_failed')


if __name__ == '__main__':
    sys.exit(_root())
