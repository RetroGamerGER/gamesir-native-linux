# SPDX-License-Identifier: GPL-2.0-only
"""Derive exact native SDL mappings without opening input devices or editing Steam."""
import os
from pathlib import Path
import re
import stat
import sys

INPUTS = Path('/sys/bus/usb/drivers/gs_native')
CONFIGS = ('.local/share/Steam/config/config.vdf', '.steam/steam/config/config.vdf')
MAX_CONFIG = 8 * 1024 * 1024
MAX_PER_PID = 6
# USB evdev only, 3537, zero padding, no HIDAPI/virtual backend.
GUID = re.compile(r'0300([0-9a-f]{4})37350000([0-9a-f]{4})0000([0-9a-f]{4})0000', re.I)
BINDINGS = re.compile(rb'(?m)^[ \t]*"SDL_GamepadBind"[ \t]+"([^"]*)"')


def little_endian(text):
    if re.fullmatch('[0-9A-Fa-f]{4}', text):
        return bytes.fromhex(text)[::-1].hex()
    return None


def connected(inputs):
    # The input version is the field SDL uses. A USB PID or a sensor alone
    # cannot identify the native gamepad (1004 also occurs on T4 Kaleid).
    for node in inputs.glob('*:*/input/input*'):
        try:
            if ((node / 'name').read_bytes().strip() != b'GameSir G7 Pro' or
                    (node / 'id/bustype').read_bytes().strip() != b'0003' or
                    (node / 'id/vendor').read_bytes().strip() != b'3537'):
                continue
            yield tuple(little_endian((node / 'id' / key).read_text('ascii').strip())
                        for key in ('product', 'version'))
        except (OSError, UnicodeError):
            continue  # Receiver disappeared mid-scan.


def cached_bindings(home):
    # Steam often uses a symlink for the installation directory. Never follow
    # a redirected config file, wait for a pipe, or copy its contents to logs.
    seen = set()
    for relative in CONFIGS:
        path = home / relative
        try:
            if not stat.S_ISREG(path.lstat().st_mode):
                continue
            with os.fdopen(os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW), 'rb') as f:
                info = os.fstat(f.fileno())
                identity = (info.st_dev, info.st_ino)
                if (not stat.S_ISREG(info.st_mode) or info.st_size > MAX_CONFIG or
                        identity in seen):
                    continue
                seen.add(identity)
                data = f.read(MAX_CONFIG + 1)
        except OSError:
            continue
        if len(data) <= MAX_CONFIG:
            for match in BINDINGS.finditer(data):
                yield from match[1].decode('ascii', 'replace').splitlines()


def at_version(base, version):
    return base[:24] + version + base[28:]


def additions(defaults, prior, inputs, home):
    # Only the packaged table supplies product IDs, button fields and CRC.
    # An inherited copy of our own table may be refreshed at launcher time.
    rows = {line[16:20]: line for line in defaults}
    generic = {pid: ','.join(field for field in base.split(',')[2:]
                             if not field.startswith(('paddle', 'misc', 'crc:')))
               for pid, base in rows.items()}
    existing = set()
    for line in prior.split('\n'):
        guid, sep, _ = line.partition(',')
        match = GUID.fullmatch(guid)
        if sep and match and (pid := match[2].lower()) in rows:
            if line != at_version(rows[pid], match[3].lower()):
                del rows[pid]  # Respect user mappings for the entire PID.
            else:
                existing.add((pid, match[3].lower()))
    versions = {pid: [] for pid in rows}
    blocked = set()

    def remember(pid, version):
        if pid in rows and version and version != '0000':
            values = versions[pid]
            if version not in values and len(values) < MAX_PER_PID:
                values.append(version)

    for pid, version in connected(inputs):
        remember(pid, version)
    for line in cached_bindings(home):
        guid, sep, fields = line.partition(',')
        match = GUID.fullmatch(guid)
        if not (sep and match and match[1] in ('0000', '4535')):
            continue
        pid, version = match[2].lower(), match[3].lower()
        if pid not in rows:
            continue
        if fields == 'Generic X-Box pad,' + generic[pid]:
            remember(pid, version)
        elif fields != at_version(rows[pid], version)[33:]:
            blocked.add((pid, version))  # No guessing at custom Steam binds.
    for pid, values in versions.items():
        for version in values:
            if (version != rows[pid][24:28] and (pid, version) not in existing
                    and (pid, version) not in blocked):
                yield at_version(rows[pid], version)


if __name__ == '__main__':
    for mapping in additions(sys.stdin.read().splitlines(),
                             os.environ.get('SDL_GAMECONTROLLERCONFIG', ''),
                             INPUTS, Path.home()):
        print(mapping)
