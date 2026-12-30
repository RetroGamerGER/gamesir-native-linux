# SPDX-License-Identifier: GPL-2.0-only
"""Regular G7 Pro through the active GameSir driver. No USB or privilege fallback."""
import json
import os
from pathlib import Path
import re
import socket
import stat
import struct
import time

import g7_access
import g7_device
import g7_fields
from g7_protocol import ProfileError

PIDS = frozenset(('109c', '106b', '105e', '10bb', '10a8', '1004'))
SOCKET = Path('/run/gamesir-native-profiles/control.sock')
LIMIT = 8192
TIMEOUT = 25.
TOKEN = re.compile('[a-f0-9]{64}')


def _require(ok, reason='protocol'):
    if not ok:
        raise ProfileError(reason)


def _check_path():
    for path, kind, mode in ((SOCKET.parent, stat.S_ISDIR, 0o711), (SOCKET, stat.S_ISSOCK, 0o666)):
        s = path.lstat()
        _require(kind(s.st_mode) and s.st_uid == s.st_gid == 0 and stat.S_IMODE(s.st_mode) == mode,
                 'service')


def _status(info):
    status = g7_device._status()
    _require(status['phase'] == 'active' and not status['paused'] and status['remaining'] == 0
             and status['pid'] == info['pid'] and status['driver'] == 'gs_native', 'changed')
    return status['daemon']


def _object(pairs):
    value = dict(pairs)
    _require(len(value) == len(pairs))
    return value


def _call(request):
    data = json.dumps(request, allow_nan=False, separators=(',', ':')).encode('ascii') + b'\n'
    _require(len(data) <= LIMIT, 'invalid')
    sent = False
    try:
        _check_path()
        end = time.monotonic() + TIMEOUT
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
            sock.settimeout(2.)
            sock.connect(str(SOCKET))
            pid, uid, _ = struct.unpack('=iII', sock.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))
            _require(uid == 0 and pid == request['daemon'], 'service')
            sock.sendall(data)
            sent = True
            response = bytearray()
            while b'\n' not in response:
                remaining = end - time.monotonic()
                if remaining <= 0:
                    raise TimeoutError
                sock.settimeout(remaining)
                chunk = sock.recv(LIMIT + 1 - len(response))
                if not chunk and not response:
                    raise PermissionError
                _require(chunk)
                response.extend(chunk)
                _require(len(response) <= LIMIT)
            _require(response.count(b'\n') == 1 and response.endswith(b'\n'))
            value = json.loads(response.decode('ascii'), object_pairs_hook=_object)
            _require(type(value) is dict)
    except (OSError, ValueError, RecursionError, ProfileError) as error:
        if sent and 'changes' in request:
            raise ProfileError('uncertain') from None
        if isinstance(error, ProfileError):
            raise
        if isinstance(error, TimeoutError):
            raise ProfileError('timeout') from None
        if isinstance(error, (PermissionError, ConnectionResetError, BrokenPipeError)):
            raise ProfileError('permission') from None
        raise ProfileError('service' if isinstance(error, OSError) else 'protocol') from None
    if set(value) == {'error'}:
        code = value['error']
        if code not in ('busy', 'timeout', 'invalid', 'offline', 'changed', 'uncertain', 'permission',
                        'multiple', 'unsupported', 'protocol', 'service', 'shift'):
            code = 'uncertain' if 'changes' in request else 'protocol'
        raise ProfileError(code)
    return value


def _snapshot(result, bank):
    keys = {'bank', 'current', 'generation', 'original'}
    _require(type(result) is dict and result.keys() in (keys, keys | {'firmware'}))
    _require(type(result['generation']) is str and TOKEN.fullmatch(result['generation']))
    blobs = result['original']
    _require(type(blobs) is list and len(blobs) == 2 and
             all(type(b) is str and len(b) == n and re.fullmatch('[a-f0-9]+', b)
                 for b, n in zip(blobs, (960, 1022))))
    _require(result['bank'] == (bank or result['current']))
    return g7_access.decode(result)


def execute(info, bank, previous, changes):
    """Bank 0 reads the physically active bank. Each edit is a single explicit request."""
    _require(os.getuid() == os.geteuid() != 0, 'permission')
    _require(type(bank) is int and 0 <= bank <= 4 and info['pid'] in PIDS and info['kind'] == 'native'
             and type(info['instance']) is str and TOKEN.fullmatch(info['instance']), 'invalid')
    try:
        daemon = _status(info)
    except (OSError, ValueError):
        raise ProfileError('service') from None
    request = dict(version=1, daemon=daemon, instance=info['instance'], pid=info['pid'], bank=bank)
    if changes is not None:
        _require(bank and previous and previous.get('daemon') == daemon and bank == previous.get('bank'), 'changed')
        source = {k: v for k, v in previous.items() if k != 'daemon'}
        _snapshot(source, bank)
        g7_fields.plan(bank, *[bytes.fromhex(x) for x in source['original']], changes)
        g7_access.backup(info, previous)
        request.update(original=source['original'], current=source['current'], generation=source['generation'],
                       changes={k: int(v) for k, v in changes.items()})
        result = _call(request)
    else:
        # Older daemons reject this optional key at parse time, before
        # opening a device. Negotiate only on reads, never on a save.
        try:
            result = _call(dict(request, firmware=True))
        except ProfileError as exc:
            if str(exc) != 'invalid':
                raise
            _require(_status(info) == daemon, 'changed')
            result = _call(request)
    try:
        _require(_status(info) == daemon, 'changed')
        settings = _snapshot(result, bank)
        if changes:
            _require(result['current'] == previous['current'] and
                     all(settings.get(k) == v for k, v in changes.items()), 'uncertain')
            if 'firmware' in previous:
                result.setdefault('firmware', previous['firmware'])
        return dict(result, daemon=daemon), settings
    except (OSError, ValueError, ProfileError):
        raise ProfileError('uncertain' if changes else 'changed') from None
