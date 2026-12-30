# SPDX-License-Identifier: GPL-2.0-only
"""Standalone boot helper for the two Phantom Blade Zero XInput identities.

The same code runs at setup and boot. It never resets a device. The /run
receipt is valid only on this boot. Never undo somebody else's setting.
"""
from contextlib import contextmanager
import fcntl
import os
from pathlib import Path
import re
import stat
import sys

PARAMETER = Path('/sys/module/usbcore/parameters/quirks')
RECEIPT = Path('/run/gamesir-native-8k-usb.before')
TARGETS = (b'3537:0927', b'3537:0928')


def merged(value):
    # The kernel stops parsing at malformed entries, uses the first match,
    # and stores the entire string in a 128-byte buffer including the NUL.
    # A previous echo may have stored one LF after the final flag.
    # Preserve it there, never inside a field or between devices.
    body = value.removesuffix(b'\n')
    parts = body.split(b',') if body else []
    missing = set(TARGETS)
    for item in parts:
        if not re.fullmatch(rb'[0-9a-fA-F]{4}:[0-9a-fA-F]{4}:[a-r]+', item):
            raise ValueError('Unrecognized USB configuration')
        pair, flags = item.rsplit(b':', 1)
        if pair in TARGETS:
            if pair not in missing or b'r' not in flags:
                raise ValueError('Existing per-device override')
            missing.remove(pair)
    new = b','.join(parts + [p + b':r' for p in TARGETS if p in missing])
    if body != value:
        new += b'\n'
    if len(new) > 127:
        raise ValueError('USB configuration too long')
    return new


@contextmanager
def _regular(path, *, write=False):
    mode = os.O_WRONLY if write else os.O_RDONLY
    fd = os.open(path, mode | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'wb' if write else 'rb', buffering=0) as stream:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError('Unsafe USB path')
        yield stream


def current():
    # sysfs adds a line ending. Some tools also *store* a final newline.
    with _regular(PARAMETER) as stream:
        raw = stream.read(129)
    if not raw.endswith(b'\n'):
        raise ValueError('Unexpected parameter')
    return raw[:-1]


def active():
    try:
        value = current()
        return value == merged(value)
    except (OSError, ValueError):
        return False


class _ChangedBeforeWrite(ValueError):
    """No write took place. Even a matching target belongs to another writer."""


def _write(old, new):
    # A zero-length write does nothing. A single NUL clears the kernel list.
    data = new or bytes(1)
    with _regular(PARAMETER, write=True) as stream:
        if current() != old:
            raise _ChangedBeforeWrite('Concurrent USB change')
        written = os.write(stream.fileno(), data)
    if written != len(data) or current() != new:
        raise OSError('USB parameter not confirmed')


def _receipt():
    try:
        info = RECEIPT.lstat()
    except FileNotFoundError:
        return None
    if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid()
            or info.st_nlink != 1 or info.st_mode & 0o077 or info.st_size > 128):
        raise ValueError('Unsafe USB receipt')
    with _regular(RECEIPT) as stream:
        if not os.path.samestat(info, os.fstat(stream.fileno())):
            raise ValueError('Replaced USB receipt')
        old = stream.read(129)
    if merged(old) == old:
        raise ValueError('Invalid USB receipt')
    return old


def apply(enable):
    # Serialize the boot unit and interactive changes. Re-read before writing.
    with _regular(PARAMETER) as guard:
        fcntl.flock(guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
        value, old = current(), _receipt()
        if not enable:
            if old is not None:
                if value == merged(old):
                    _write(value, old)
                elif value != old:
                    raise ValueError('USB list changed externally')
                RECEIPT.unlink()
            return
        new = merged(value)
        if value == new:
            if old is not None and value != merged(old):
                raise ValueError('USB list changed externally')
            return
        if old is not None and value != old:
            raise ValueError('USB list changed externally')
        if old is None:
            fd = os.open(RECEIPT, os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_WRONLY, 0o600)
            try:
                if os.write(fd, value) != len(value):
                    raise OSError('Short receipt write')
                os.fsync(fd)
            except OSError:
                RECEIPT.unlink()
                raise
            finally:
                os.close(fd)
        try:
            _write(value, new)
        except _ChangedBeforeWrite:
            if _receipt() == value:
                RECEIPT.unlink()
            raise
        except (OSError, ValueError):
            if current() == new:
                _write(new, value)
            if old is None and current() == value:
                RECEIPT.unlink()
            raise


if __name__ == '__main__':
    if len(sys.argv) != 1 or os.getuid() or os.geteuid() or not sys.flags.isolated or not sys.flags.no_site:
        raise SystemExit(2)
    apply(True)
