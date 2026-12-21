# SPDX-License-Identifier: GPL-2.0-only
"""Enroll only the verified desktop caller in the driver's local motor group."""
import grp
import os
import pwd
import re
import subprocess

from artifacts import BackendError
from package_host import ENV, checked_executable, protected, read

GROUP = 'gamesir-native-haptics'
USERMOD = '/usr/bin/usermod'


def _require(ok):
    if not ok:
        raise BackendError('haptics_setup_failed')


def _records(path, count):
    for line in read(protected(path)).splitlines():
        if not line or line.startswith('#'):
            continue
        fields = line.split(':')
        _require(len(fields) == count and fields[2].isascii() and fields[2].isdecimal())
        yield fields


def local_identity(uid):
    """Cross-check a local desktop account, its primary group and motor access."""
    _require(type(uid) is int and 1000 <= uid <= 60000)
    # NSS alone can resolve a directory account or hide a duplicate local ID.
    user = pwd.getpwuid(uid)
    name = user.pw_name
    _require(user.pw_uid == uid and user.pw_gid > 0 and name != 'root'
             and re.fullmatch(r'[A-Za-z_][A-Za-z0-9._-]{0,31}', name)
             and pwd.getpwnam(name) == user)
    group = grp.getgrnam(GROUP)
    gid = group.gr_gid
    # The package creates a dedicated system group via systemd-sysusers.
    _require(group.gr_name == GROUP and 100 <= gid < 1000 and grp.getgrgid(gid) == group)
    users = list(_records('/etc/passwd', 7))
    _require(all(int(row[3]) != gid for row in users))
    account, = (row for row in users if row[0] == name or int(row[2]) == uid)
    _require(account[0] == name and account[2:4] == [str(uid), str(user.pw_gid)]
             and account[6] == user.pw_shell and account[6].startswith('/')
             and account[6].rsplit('/', 1)[-1] not in ('false', 'nologin'))
    local, = (row for row in _records('/etc/group', 4) if row[0] == GROUP or int(row[2]) == gid)
    members = frozenset(group.gr_mem)
    groups = frozenset(os.getgrouplist(name, user.pw_gid))
    _require(local[0] == GROUP and local[2] == str(gid) and local[3] == ','.join(group.gr_mem)
             and '' not in members and len(members) == len(group.gr_mem)
             and (name in members) == (gid in groups))
    return name, user.pw_gid, gid, members, groups


def ensure_haptics(uid):
    """Run after successful setup, using only the UID authenticated by pkexec."""
    try:
        _require(os.getuid() == os.geteuid() == 0)
        name, primary, gid, members, groups = local_identity(uid)
        if name in members:
            return
        subprocess.run([USERMOD, '--append', '--groups', GROUP, name],
                       executable=checked_executable(USERMOD), env=ENV, timeout=30, check=True,
                       stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        _require(local_identity(uid) == (name, primary, gid, members | {name}, groups | {gid}))
    except (OSError, KeyError, ValueError, OverflowError, subprocess.SubprocessError):
        raise BackendError('haptics_setup_failed') from None
