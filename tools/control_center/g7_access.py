# SPDX-License-Identifier: GPL-2.0-only
"""Explicit single-operation access for a wired G7 Pro. No persistent rule."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

import g7_device as device
import g7_fields
from g7_protocol import ProfileError
from desktop_client import read_manager_status
from package_host import protected

SOURCES = ('g7_protocol', 'g7_fields', 'g7_device')
# pkexec cannot import from the user's FUSE mount. The worker verifies the
# bounded input against build-time pins before loading any project module.
# Nothing from the caller is executed as Python or interpreted as a path.
_BOOT = '''
import hashlib,json,sys,types
def take(n):
    v=sys.stdin.buffer.read(n)
    if len(v)!=n: raise SystemExit(2)
    return v
for name,length,digest in pins:
    code=take(length)
    if hashlib.sha256(code).hexdigest()!=digest: raise SystemExit(2)
    module=sys.modules[name]=types.ModuleType(name)
    exec(compile(code,name,'exec'),module.__dict__)
import g7_protocol,g7_device
request=json.loads(sys.stdin.buffer.read(8193))
try:
    result=g7_device.run(request,elevated=True)
except g7_protocol.ProfileError as e:
    result=dict(error=str(e))
print(json.dumps(result))
'''


def sources():
    from desktop_pins import G7_PINS
    parts, rows = [], []
    for name in SOURCES:
        with Path(__file__).with_name(name+'.py').open('rb') as f:
            part = f.read(65537)
        digest = hashlib.sha256(part).hexdigest()
        device.require(0 < len(part) <= 65536 and G7_PINS[name] == digest, 'permission')
        rows.append((name, len(part), digest))
        parts.append(part)
    return 'pins=' + repr(rows) + '\n' + _BOOT, b''.join(parts)


def authorize(request):
    device.require(os.getuid() == os.geteuid() != 0, 'permission')
    interpreter = protected(Path('/usr/bin/python3').resolve(strict=True))
    protected('/usr/bin/pkexec')
    boot, data = sources()
    encoded = json.dumps(request, allow_nan=False).encode()
    device.require(len(encoded) <= 8192, 'invalid')
    child = subprocess.run(['/usr/bin/pkexec', '--disable-internal-agent', str(interpreter), '-ISB', '-c', boot],
                           input=data + encoded, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                           cwd='/', env={'PATH': '/usr/bin:/bin'})
    if child.returncode in (126, 127):
        raise ProfileError('cancelled')
    device.require(child.returncode == 0 and 0 < len(child.stdout) <= 4096, 'uncertain')
    result = json.loads(child.stdout)
    if 'error' in result:
        raise ProfileError(result['error'])
    return result


def decode(snapshot):
    device.require(type(snapshot) is dict and type(snapshot.get('bank')) is int
                   and 1 <= snapshot['bank'] <= 4 and type(snapshot.get('current')) is int
                   and 1 <= snapshot['current'] <= 4 and len(snapshot.get('original', [])) == 2, 'protocol')
    if 'firmware' in snapshot:
        versions = snapshot['firmware']
        device.require(type(versions) is dict and versions.keys() in ({'controller'}, {'controller', 'receiver'})
                       and all(type(v) is str and re.fullmatch(r'(?:0|[1-9][0-9]?)\.[0-9]\.[0-9]', v)
                               and v != '0.0.0' for v in versions.values()), 'protocol')
    return g7_fields.decode(*[bytes.fromhex(x) for x in snapshot['original']])


def backup(info, snapshot):
    root = Path.home()/'.local/state/gamesir-native/g7-pro'
    try:
        root.mkdir(mode=0o700, parents=True, exist_ok=True)
        s = root.stat()
        device.require(not root.is_symlink() and s.st_uid == os.getuid() and not s.st_mode & 0o077, 'backup')
        dst = root / ('last-' + info['pid'] + '-p' + str(snapshot['bank']) + '.json')
        with tempfile.NamedTemporaryFile(mode='w', dir=root, delete=False) as f:
            tmp = Path(f.name)
            try:
                json.dump(dict(snapshot, pid=info['pid'], schema=1), f)
                f.flush()
                os.fsync(f.fileno())
                tmp.replace(dst)
            finally:
                tmp.unlink(missing_ok=True)
        fd = os.open(root, os.O_DIRECTORY | os.O_RDONLY | os.O_NOFOLLOW)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    except OSError:
        raise ProfileError('backup') from None


def execute(info, bank, previous, changes):
    """No fallback/retry on operational errors, including partial completion."""
    device.require(info.get('kind') == 'wired' and info.get('pid') in device.CABLE, 'unsupported')
    device.require(type(bank) is int and bank in range(1,5), 'invalid')
    device.require(info == device.candidate() and device.matches_status(info, read_manager_status('paused')))
    request = dict(instance=info['instance'], daemon=info['daemon'], bank=bank)
    if changes is not None:
        device.require(previous and previous['bank'] == bank)
        g7_fields.plan(bank, *[bytes.fromhex(x) for x in previous['original']], changes)
        backup(info, previous)
        request.update(original=previous['original'], current=previous['current'], changes=changes)
    if os.access(info['node'], os.R_OK | os.W_OK):
        result = device.run(request)
    else:
        result = authorize(request)
    device.require(result['bank'] == bank, 'protocol')
    if changes and 'firmware' in previous:
        result = dict(result, firmware=previous['firmware'])
    settings = decode(result)
    if changes:
        device.require(all(settings.get(k) == v for k,v in changes.items()), 'uncertain')
    return result, settings
