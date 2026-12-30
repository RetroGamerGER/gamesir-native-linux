# SPDX-License-Identifier: GPL-2.0-only
"""One authenticated settings request per connection. Never rebind or pause.

The selector is the only owner of Manager and its entries. A single worker
receives an immutable device and kernel tokens, no manager command channel.
A successful read supplies the one-use baseline for a subsequent write.
"""
from dataclasses import dataclass, field
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import selectors
import socket
import stat
import struct
import threading
import time

from g7_protocol import ProfileError, require
import g7_fields
from profile_native import MAX_SECONDS, PIDS, transfer

GROUP = 'gamesir-native-profiles'
SOCKET = Path('/run/gamesir-native-profiles/control.sock')
MAX_REQUEST = 8192
MAX_CLIENTS = 8
INPUT_SECONDS = 2
HEX = re.compile('[0-9a-f]{64}')
COMMON = {'version', 'daemon', 'pid', 'instance', 'bank'}
SAVE = COMMON | {'generation', 'current', 'changes', 'original'}


def records(path, count):
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW), 'rb') as f:
        info = os.fstat(f.fileno())
        require(stat.S_ISREG(info.st_mode) and not info.st_mode & 0o022 and
                info.st_uid == info.st_gid == 0 and info.st_size <= 1048576)
        data = f.read(1048577)
    require(0 < len(data) <= 1048576)
    for line in data.decode().splitlines():
        if line and not line.startswith('#'):
            fields = line.split(':')
            require(len(fields) == count and fields[2].isascii() and fields[2].isdecimal())
            yield fields


def authorized(uid):
    """Only unambiguous local users explicitly enrolled in the profile group.

    Do not use the haptics group or the client's login-time supplementary
    groups. Membership changes take effect in the running desktop session.
    """
    if type(uid) is not int or not 1000 <= uid <= 60000:
        return False
    try:
        users = list(records('/etc/passwd', 7))
        groups = list(records('/etc/group', 4))
        user, = (u for u in users if int(u[2]) == uid)
        group, = (g for g in groups if g[0] == GROUP)
        gid = int(group[2])
        name = user[0]
        return bool(100 <= gid < 1000 and name != 'root' and
                    re.fullmatch('[A-Za-z_][A-Za-z0-9._-]{0,31}', name) and
                    sum(u[0] == name for u in users) == sum(int(g[2]) == gid for g in groups) == 1 and
                    int(user[3]) > 0 and all(int(u[3]) != gid for u in users) and
                    user[6].startswith('/') and user[6].rsplit('/', 1)[-1] not in ('false', 'nologin') and
                    group[3].split(',').count(name) == 1)
    except (OSError, ValueError, ProfileError):
        return False


def unique(pairs):
    require(len(pairs) == len(dict(pairs)), 'invalid')
    return dict(pairs)


def parse(data):
    require(0 < len(data) <= MAX_REQUEST and data.endswith(b'\n') and data.count(b'\n') == 1, 'invalid')
    try:
        q = json.loads(data.decode('ascii'), object_pairs_hook=unique)
    except (RecursionError, ValueError):
        raise ProfileError('invalid') from None
    require(type(q) is dict and q.keys() in (COMMON, COMMON | {'firmware'}, SAVE) and
            ('firmware' not in q or q['firmware'] is True) and
            type(q['version']) is int and q['version'] == 1 and type(q['daemon']) is int and
            type(q['pid']) is str and type(q['instance']) is str and HEX.fullmatch(q['instance']) and
            type(q['bank']) is int and 0 <= q['bank'] <= 4, 'invalid')
    require(q['daemon'] == os.getpid())
    require(q['pid'] in PIDS, 'unsupported')
    if 'changes' in q:
        raw = q['original']
        changes = q['changes']
        require(q['bank'] and type(q['current']) is int and 1 <= q['current'] <= 4 and
                type(q['generation']) is str and HEX.fullmatch(q['generation']) and
                type(raw) is list and len(raw) == 2 and
                all(type(s) is str and len(s) == n and re.fullmatch('[0-9a-f]+', s)
                    for s, n in zip(raw, (960, 1022))) and
                type(changes) is dict and 1 <= len(changes) <= 20 and
                all(type(v) is int and 0 <= v <= 1000 for v in changes.values()), 'invalid')
        # Reject malformed logical edits before opening any FD. The worker
        # plans again against the controller's actual complete bank images.
        g7_fields.plan(q['bank'], *map(bytes.fromhex, raw), changes)
    return q


def selection(manager, q):
    require(not manager.inhibited and not manager.scan_error and not manager.port_errors and
            manager.upgrade_targets is None and manager.recovery is None and
            manager.budget_boot and manager.budget_boot == manager.host.boot_id and
            not getattr(manager.host, 'input_error', ''))
    require(len(manager.entries) == 1 and
            manager.entries.keys() == manager.leases.keys() == manager.observed.keys(), 'multiple')
    port, entry = next(iter(manager.entries.items()))
    device = entry.device
    require(device == manager.observed[port] and device.port == port and device.pid == q['pid'] and
            hashlib.sha256(device.token.encode()).hexdigest() == q['instance'] and
            entry.phase == 'active' and not entry.status_conflict and manager.healthy_lease(entry) and
            not entry.publication_failure and not entry.acquisition_failure and
            manager.leases[port].get('origin_pid') == entry.origin_pid)
    require(not manager.tmr.runs and entry.job is None, 'busy')
    return device, tuple(entry.kernel_tokens)


@dataclass
class Connection:
    socket: object
    uid: int
    deadline: float
    incoming: bytearray = field(default_factory=bytearray)
    outgoing: bytes = b''


class Job(threading.Thread):
    def __init__(self, client, host, target, request, epoch):
        super().__init__(daemon=True, name='profile')
        self.client, self.host, self.request = client, host, request
        self.device, self.tokens = target
        self.cancel = threading.Event()
        self.result = None
        self.epoch = epoch
        self.error = 'uncertain' if 'changes' in request else 'changed'

    def run(self):
        try:
            self.result, self.epoch = transfer(self.host, self.device, self.tokens, self.request,
                                               self.cancel.is_set, self.epoch)
        except ProfileError as exc:
            self.error = str(exc)
        except Exception:
            pass  # Fail closed. Never expose paths or arbitrary diagnostics.


def listen(path):
    path.parent.mkdir(mode=0o711, exist_ok=True)
    st = path.parent.lstat()
    if not stat.S_ISDIR(st.st_mode) or st.st_uid or st.st_gid or st.st_mode & 0o022:
        raise PermissionError('Unsafe profile directory')
    os.chmod(path.parent, 0o711)
    try:
        st = path.lstat()
        if not stat.S_ISSOCK(st.st_mode) or st.st_uid or st.st_gid:
            raise PermissionError('Unexpected profile path')
        path.unlink()
    except FileNotFoundError:
        pass
    listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    try:
        listener.bind(str(path))
        # Admission uses SO_PEERCRED before reading even one byte. Older
        # desktop sessions may have no group token yet after installation.
        os.chmod(path, 0o666)
        listener.listen(MAX_CLIENTS)
        listener.setblocking(False)
        return listener
    except Exception:
        listener.close()
        raise


class ProfileServer:
    def __init__(self, manager, selector, haptics=None, path=SOCKET, clock=time.monotonic):
        self.manager, self.selector, self.haptics = manager, selector, haptics
        self.path, self.clock = path, clock
        self.clients = {}
        self.snapshot = None
        self.earliest = 0
        self.listener = listen(path)
        selector.register(self.listener, selectors.EVENT_READ, self)

    def accept(self):
        sock, _ = self.listener.accept()
        try:
            sock.setblocking(False)
            pid, uid, _ = struct.unpack('=iII', sock.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))
            if pid <= 0 or len(self.clients) >= MAX_CLIENTS or not authorized(uid):
                return
            self.selector.register(sock, selectors.EVENT_READ, self)
            self.clients[sock] = Connection(sock, uid, self.clock() + INPUT_SECONDS)
        finally:
            if sock not in self.clients:
                sock.close()

    def drop(self, client):
        job = self.manager.profile_job
        if job and job.client is client:
            job.cancel.set()
        if self.clients.pop(client.socket, None) is not None:
            self.selector.unregister(client.socket)
            client.socket.close()

    def reply(self, client, result):
        client.outgoing = json.dumps(result, separators=(',', ':')).encode() + b'\n'
        client.deadline = self.clock() + INPUT_SECONDS
        self.selector.modify(client.socket, selectors.EVENT_WRITE, self)

    def submit(self, client):
        manager = self.manager
        require(authorized(client.uid), 'permission')
        require(not manager.profile_job and self.clock() >= self.earliest and
                not (self.haptics and self.haptics.effects), 'busy')
        q = parse(client.incoming)
        target = selection(manager, q)
        epoch = None
        if 'changes' in q:
            require(self.snapshot is not None)
            uid, device, tokens, epoch, result = self.snapshot
            require(uid == client.uid and (device, tokens) == target and
                    all(q[key] == result[key] for key in ('bank', 'current', 'generation', 'original')))
        # A new read supersedes the last baseline even if it fails. A write
        # always consumes its receipt before the first possible side effect.
        self.snapshot = None
        self.earliest = self.clock() + .25
        job = Job(client, manager.host, target, q, epoch)
        client.deadline = self.clock() + MAX_SECONDS + 1
        manager.profile_job = job
        try:
            job.start()
        except RuntimeError:
            manager.profile_job = None
            raise ProfileError('busy') from None

    def handle(self, key, mask):
        if key.fileobj is self.listener:
            try:
                self.accept()
            except OSError:
                pass
            return
        c = self.clients.get(key.fileobj)
        if c is None:
            return
        try:
            if self.clock() >= c.deadline or not authorized(c.uid):
                self.drop(c)
            elif mask & selectors.EVENT_WRITE:
                sent = c.socket.send(c.outgoing)
                c.outgoing = c.outgoing[sent:]
                if not sent or not c.outgoing:
                    self.drop(c)
            else:
                chunk = c.socket.recv(MAX_REQUEST + 1 - len(c.incoming))
                if not chunk or b'\n' in c.incoming:
                    self.drop(c)  # Disconnect or pipelined data cancels a running transaction.
                    return
                c.incoming.extend(chunk)
                if b'\n' in c.incoming:
                    self.submit(c)
                elif len(c.incoming) >= MAX_REQUEST:
                    self.drop(c)
        except BlockingIOError:
            pass
        except ProfileError as exc:
            self.reply(c, {'error': str(exc)})
        except (OSError, ValueError, RecursionError):
            self.drop(c)

    def tick(self):
        for c in list(self.clients.values()):
            if self.clock() >= c.deadline:
                self.drop(c)
        m = self.manager
        job = m.profile_job
        if job is None:
            return
        client = job.client
        try:
            good = (not job.cancel.is_set() and authorized(client.uid) and
                    selection(m, job.request) == (job.device, job.tokens))
        except ProfileError:
            good = False
        if not good:
            job.cancel.set()
        if job.is_alive():
            return  # Keep excluding control operations until the FD is closed.
        m.profile_job = None
        if client.socket not in self.clients:
            return
        if not good:
            self.reply(client, {'error': 'uncertain' if 'changes' in job.request else 'changed'})
        elif job.result is None:
            self.reply(client, {'error': job.error})
        else:
            result = dict(job.result, generation=secrets.token_hex(32))
            self.snapshot = client.uid, job.device, job.tokens, job.epoch, result
            self.reply(client, result)

    def close(self):
        for c in list(self.clients.values()):
            self.drop(c)
        self.selector.unregister(self.listener)
        self.listener.close()
        self.path.unlink(missing_ok=True)
