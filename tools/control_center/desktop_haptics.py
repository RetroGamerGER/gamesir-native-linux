# SPDX-License-Identifier: GPL-2.0-only
"""Enroll only the verified desktop caller in the driver's local motor and profile groups."""
import grp
import os
import pwd
import re
import subprocess

from artifacts import BackendError
from package_host import ENV, checked_executable, protected, read

GROUP = 'gamesir-native-haptics'
PROFILES = 'gamesir-native-profiles'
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


def local_identity(uid, group_name=GROUP):
    """Cross-check a local desktop account, its primary group and exact local membership."""
    _require(type(uid) is int and 1000 <= uid <= 60000)
    # NSS alone can resolve a directory account or hide a duplicate local ID.
    user = pwd.getpwuid(uid)
    name = user.pw_name
    _require(user.pw_uid == uid and user.pw_gid > 0 and name != 'root'
             and re.fullmatch(r'[A-Za-z_][A-Za-z0-9._-]{0,31}', name)
             and pwd.getpwnam(name) == user)
    _require(group_name in (GROUP, PROFILES))
    group = grp.getgrnam(group_name)
    gid = group.gr_gid
    # The package creates a dedicated system group via systemd-sysusers.
    _require(group.gr_name == group_name and 100 <= gid < 1000 and grp.getgrgid(gid) == group)
    users = list(_records('/etc/passwd', 7))
    _require(all(int(row[3]) != gid for row in users))
    account, = (row for row in users if row[0] == name or int(row[2]) == uid)
    _require(account[0] == name and account[2:4] == [str(uid), str(user.pw_gid)]
             and account[6] == user.pw_shell and account[6].startswith('/')
             and account[6].rsplit('/', 1)[-1] not in ('false', 'nologin'))
    local, = (row for row in _records('/etc/group', 4) if row[0] == group_name or int(row[2]) == gid)
    members = frozenset(group.gr_mem)
    groups = frozenset(os.getgrouplist(name, user.pw_gid))
    _require(local[0] == group_name and local[2] == str(gid) and local[3] == ','.join(group.gr_mem)
             and '' not in members and len(members) == len(group.gr_mem)
             and (name in members) == (gid in groups))
    return name, user.pw_gid, gid, members, groups


def ensure_access(uid):
    """Authorize only the authenticated caller after setup. Never remove unrelated groups."""
    try:
        _require(os.getuid() == os.geteuid() == 0)
        before = {key: local_identity(uid, key) for key in (GROUP, PROFILES)}
        name, primary, motor_gid, _, groups = before[GROUP]
        profile = before[PROFILES]
        _require(profile[:2] == (name, primary) and profile[2] != motor_gid and profile[4] == groups)
        missing = [key for key, row in before.items() if name not in row[3]]
        if not missing:
            return
        subprocess.run([USERMOD, '--append', '--groups', ','.join(missing), name],
                       executable=checked_executable(USERMOD), env=ENV, timeout=30, check=True,
                       stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        expected = groups | {before[key][2] for key in missing}
        for key, (_, _, gid, members, _) in before.items():
            _require(local_identity(uid, key) == (name, primary, gid, members | {name}, expected))
    except (OSError, KeyError, ValueError, OverflowError, subprocess.SubprocessError):
        raise BackendError('haptics_setup_failed') from None
