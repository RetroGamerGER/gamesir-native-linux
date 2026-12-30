# SPDX-License-Identifier: GPL-2.0-only
"""Isolated daemon policy and socket tests. No host identities or device access."""
from dataclasses import replace
import hashlib
import json
import os
from pathlib import Path
import selectors
import signal
import socket
import stat
import struct
import tempfile
import threading
import time
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import test_service_pause as pause
from test_profile_native import sample_blobs
import profile_service as api
from g7_protocol import ProfileError
import haptics_broker

service = pause.s


def wire(value):
    return json.dumps(value, separators=(',', ':')).encode() + b'\n'


def sample():
    return dict(bank=2, current=2, original=[p.hex() for p in sample_blobs()])


def request(device):
    return dict(version=1, daemon=os.getpid(), bank=0, pid=device.pid,
                instance=hashlib.sha256(device.token.encode()).hexdigest())


class Records(unittest.TestCase):
    def test_require_root_regular_local_files_of_bounded_size(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/'passwd'
            row = 'alice:x:1111:1000::/home/alice:/bin/bash'
            path.write_text(row + '\n')
            info = SimpleNamespace(st_mode=stat.S_IFREG | 0o644, st_uid=0, st_gid=0, st_size=path.stat().st_size)
            with patch.object(os, 'fstat', return_value=info):
                self.assertEqual(list(api.records(path,7)),[row.split(':')])
                for field, value in (('st_uid',1),('st_gid',1),('st_size',1048577),
                                     ('st_mode',stat.S_IFREG | 0o664),('st_mode',stat.S_IFIFO)):
                    with patch.object(info,field,value), self.assertRaises(ProfileError):
                        list(api.records(path,7))
                link = Path(d)/'link'
                link.symlink_to(path)
                with self.assertRaises(OSError):
                    list(api.records(link,7))

    def test_cancel_during_ownership_scan_before_any_transfer(self):
        with tempfile.TemporaryDirectory() as d:
            target = pause.f.device(pid='109c')
            proc = Path(d)/'proc'
            fds = proc/str(os.getpid()+1)/'fd'
            fds.mkdir(parents=True)
            (fds/'123').touch()
            host = service.Host('client',Path(d),sysfs=Path(d),proc=proc)
            result = service.Scan()
            result[target.port] = target
            with patch.object(host,'scan',return_value=result):
                for cancel in (Mock(return_value=True),Mock(side_effect=[False, True])):
                    with self.assertRaisesRegex(service.Unsafe,'interrupted'):
                        host.profile_guard(target,cancel)


class Access(unittest.TestCase):
    def setUp(self):
        self.users = [['alice','x','1234','1100','','/home/alice','/bin/bash']]
        self.groups = [[api.GROUP,'x','908','alice']]
        self.enterContext(patch.object(api, 'records', side_effect=lambda path, _: {
            '/etc/passwd':self.users,'/etc/group':self.groups}[path]))

    def test_explicit_member_without_fresh_login(self):
        self.assertTrue(api.authorized(1234))
        for value in (0,-1,999,1235,60001,True,'1234',None):
            self.assertFalse(api.authorized(value))
        self.groups[0][-1] = 'malice'
        self.assertFalse(api.authorized(1234))

    def test_haptic_group_never_allows_changes(self):
        self.groups[0][0] = 'gamesir-native-haptics'
        self.assertFalse(api.authorized(1234))

    def test_ambiguous_wrong_or_locked_accounts(self):
        for rows, index, invalid in ((self.users,2,'1235'),(self.users,0,'root'),(self.users,3,'908'),
                                     (self.users,6,'/usr/bin/nologin'), (self.groups,2,'1001'),
                                     (self.groups,3,'alice,alice')):
            old = rows[0][index]
            rows[0][index] = invalid
            self.assertFalse(api.authorized(1234))
            rows[0][index] = old
        for rows in (self.users,self.groups):
            rows.append(rows[0][:])
            self.assertFalse(api.authorized(1234))
            rows.pop()


class Request(unittest.TestCase):
    def setUp(self):
        self.q = request(pause.f.device(pid='109c'))
        self.save = dict(self.q, **sample(), generation='a'*64, changes=dict(vib_left=55))

    def test_six_profile_ids_with_explicit_bank_or_current(self):
        self.assertEqual(api.PIDS, set('109c 106b 105e 10bb 10a8 1004'.split()))
        for pid in api.PIDS:
            for bank in range(5):
                value = dict(self.q,pid=pid,bank=bank)
                self.assertEqual(api.parse(wire(value)),value)
                self.assertEqual(api.parse(wire(dict(value, firmware=True))), dict(value, firmware=True))
        self.assertEqual(api.parse(wire(self.save)), self.save)

    def test_reject_arbitrary_commands_and_invalid_edits(self):
        for req in (dict(self.q,daemon=os.getpid()+1),dict(self.q,pid='100a'),dict(self.q,pid='0924'),
                    dict(self.q,firmware=1),dict(self.q,firmware=False),dict(self.save,firmware=True),
                    dict(self.q,version=True),dict(self.q,bank=5),dict(self.q,bank=True),
                    dict(self.q,instance='abc'),dict(self.q,op='release'),dict(self.q,uid=1000),
                    dict(self.q,changes={}),dict(self.save,bank=0),dict(self.save,current=True),
                    dict(self.save,original=['a','b']),dict(self.save,generation='unknown'),
                    *(dict(self.save,changes=c) for c in ({'rate':8000},{'rate':500,'vib_left':1},
                       {'raw':1},{'vib_left':True},{'vib_left':1.5},{'vib_left':101},{'vib_left':None},{}))):
            with self.subTest(req=list(req)), self.assertRaises(ProfileError):
                api.parse(wire(req))

    def test_frames_duplicates_and_deep_json(self):
        data = wire(self.q)
        for raw in (data+data, data[:-1], data.replace(b'{',b'{"bank":1,'), b'['*2000+b']'*2000+b'\n',
                    b'\xfe\n', b' '*8192+data, b'null\n',b'{}\n',b'bad\n'):
            with self.assertRaises(ProfileError):
                api.parse(raw)


class Broker(unittest.TestCase):
    def setUp(self):
        self.p = pause.Pause()
        self.p.boot()
        self.m = self.p.m
        self.q = request(self.p.d)
        self.clock = 0.
        self.selector = Mock()
        self.haptics = haptics_broker.Broker(service.HapticBackend(self.m))
        self.authorized = self.enterContext(patch.object(api, 'authorized', return_value=True))
        self.listen = self.enterContext(patch.object(api,'listen'))
        self.server = api.ProfileServer(self.m,self.selector,self.haptics,Mock(),lambda:self.clock)
        self.addCleanup(self.server.close)
        self.io = self.enterContext(patch.object(api,'transfer',return_value=(sample(),123)))
        self.release = threading.Event()
        self.addCleanup(self.release.set)

    def connect(self, uid=1234):
        sock = Mock()
        sock.getsockopt.return_value = struct.pack('=iII', 42, uid, 1010)
        self.server.listener.accept.return_value = (sock,None)
        self.server.accept()
        return sock

    def send(self, sock, data):
        sock.recv.return_value = data
        self.server.handle(SimpleNamespace(fileobj=sock),selectors.EVENT_READ)

    def finish(self):
        job = self.m.profile_job
        if job is not None:
            job.join(2)
            self.assertFalse(job.is_alive())
        self.server.tick()
        self.assertIsNone(self.m.profile_job)

    def request(self,q,uid=1234):
        self.clock += 1
        sock = self.connect(uid)
        self.send(sock,wire(q))
        self.finish()
        sock.send.return_value = 8192
        self.server.handle(SimpleNamespace(fileobj=sock),selectors.EVENT_WRITE)
        self.assertNotIn(sock,self.server.clients)
        return json.loads(sock.send.call_args.args[0])

    def hold(self):
        def blocked(host,device,tokens,q,cancel,epoch):
            self.release.wait(2)
            return sample(),123
        self.io.side_effect = blocked
        sock = self.connect()
        self.send(sock,wire(self.q))
        self.assertIsNotNone(self.m.profile_job)
        return sock

    def test_unauthorized_peer_closed_before_reading_anything(self):
        self.authorized.return_value = False
        sock = self.connect()
        self.authorized.assert_called_once_with(1234)
        sock.close.assert_called_once()
        sock.recv.assert_not_called()
        self.io.assert_not_called()

    def test_revocation_before_decode(self):
        sock = self.connect()
        self.authorized.return_value = False
        self.send(sock, wire(self.q))
        sock.recv.assert_not_called()
        self.io.assert_not_called()

    def test_read_and_single_use_write(self):
        result = self.request(self.q)
        self.assertEqual(result.keys(), {'original','bank','current','generation'})
        self.assertEqual(self.io.call_args.args[1:3], (self.p.d, tuple(self.m.entries[self.p.p].kernel_tokens)))
        write = self.q | result | dict(changes={'vib_left':55})
        self.assertNotIn('error',self.request(write))
        self.assertEqual(self.io.call_args.args[-1],123)
        self.assertEqual(self.request(write),{'error':'changed'})
        self.assertEqual(self.io.call_count,2)

    def test_cross_uid_or_modified_snapshot_never_writes(self):
        result = self.request(self.q)
        write = self.q | result | dict(changes={'vib_left':55})
        self.assertEqual(self.request(write,uid=4567),{'error':'changed'})
        for change in (dict(current=1),dict(bank=1),dict(generation='b'*64),dict(instance='c'*64),
                       dict(original=[result['original'][0], 'ab'+result['original'][1][2:]])):
            self.assertIn('error',self.request(write | change))
        self.io.assert_called_once()

    def test_failed_refresh_invalidates_previous_snapshot(self):
        baseline = self.request(self.q)
        self.io.side_effect = ProfileError('offline')
        self.assertEqual(self.request(self.q), {'error':'offline'})
        self.io.side_effect = None
        save = self.q | baseline | dict(changes={'vib_left':55})
        self.assertEqual(self.request(save),{'error':'changed'})
        self.assertEqual(self.io.call_count,2)

    def test_busy_or_unattested_blocks_request(self):
        for field,value in (('stopping',True),('paused',True),('scan_error','unknown'),('recovery',{}),
                            ('port_errors',{'2-3.4':'bad'}),('budget_boot','old'),('upgrade_targets',{})):
            with patch.object(self.m,field,value):
                self.assertIn('error',self.request(self.q))
        entry = self.m.entries[self.p.p]
        for field,value in (('phase','receiver_wait'),('error','bad'),('kernel_tokens',[1,3]),
                            ('job',object()),('status_conflict','busy'),('end_attempted',True)):
            with patch.object(entry,field,value):
                self.assertIn('error',self.request(self.q))
        with patch.dict(self.haptics.effects,{'test':object()}):
            self.assertEqual(self.request(self.q),{'error':'busy'})
        with patch.dict(self.m.tmr.runs,{'test':object()}):
            self.assertEqual(self.request(self.q),{'error':'busy'})
        self.io.assert_not_called()

    def test_worker_excludes_other_commands_and_motor_traffic(self):
        self.hold()
        before = list(self.p.h.calls)
        self.p.tick(3)
        self.assertEqual(self.p.h.calls,before)
        self.assertEqual(service.desktop_status(self.m)['phase'],'active')
        for cmd in ('release','release-upgrade','resume','pause','recover',dict(tmr='list',version=1)):
            with self.assertRaises(service.Unsafe):
                self.m.command(cmd)
        status = self.m.command('status')['devices'][self.p.p]
        self.assertEqual(status['phase'],'active')
        self.assertTrue(status['busy'])
        with self.assertRaises(haptics_broker.Busy):
            service.HapticBackend(self.m).apply(self.q['instance'], [])
        second = self.connect()
        self.send(second,wire(self.q))
        self.assertEqual(json.loads(self.server.clients[second].outgoing),{'error':'busy'})
        self.release.set()
        self.finish()
        self.assertFalse(self.m.paused)

    def test_shutdown_cancels_worker_then_allows_exact_end(self):
        self.hold()
        with patch.object(service,'system_shutdown_target',return_value='reboot.target'):
            self.m.begin_stop(signal.SIGTERM)
        self.assertTrue(self.m.profile_job.cancel.is_set())
        self.p.tick()
        self.assertNotIn(('end',self.p.p),self.p.h.calls)
        self.release.set()
        self.finish()
        self.p.tick()
        self.assertEqual(self.p.h.calls[-1],('shutdown-end',self.p.p))
        self.assertFalse(self.m.paused)

    def test_replacement_during_transfer_invalidates_result(self):
        sock = self.hold()
        self.p.h.devices[self.p.p]=replace(self.p.d, token='other')
        self.p.tick()
        self.server.tick()
        self.assertTrue(self.m.profile_job.cancel.is_set())
        self.release.set()
        self.finish()
        self.assertEqual(json.loads(self.server.clients[sock].outgoing),{'error':'changed'})
        self.assertIsNone(self.server.snapshot)

    def test_disconnect_cancels_job_without_replay(self):
        sock = self.hold()
        self.send(sock,b'')
        self.assertTrue(self.m.profile_job.cancel.is_set())
        self.release.set()
        self.finish()
        self.assertIsNone(self.server.snapshot)
        self.io.assert_called_once()

    def test_bounded_connections_and_timeout(self):
        socks = [self.connect() for i in range(api.MAX_CLIENTS)]
        self.connect().close.assert_called_once()
        self.clock += 3
        self.server.tick()
        for sock in socks:
            sock.close.assert_called_once()
        self.assertFalse(self.server.clients)

    def test_failure_after_save_never_replayed_or_logged_to_peer(self):
        result = self.request(self.q)
        write = self.q | result | dict(changes={'vib_left':55})
        self.io.side_effect = RuntimeError('/private/path')
        self.assertEqual(self.request(write),{'error':'uncertain'})
        self.assertEqual(self.request(write),{'error':'changed'})
        self.assertEqual(self.io.call_count,2)

    def test_real_unix_socket_in_tempdir_with_synthetic_authority(self):
        with tempfile.TemporaryDirectory() as d, selectors.DefaultSelector() as selector:
            path = Path(d)/'profile.sock'
            listener = socket.socket(socket.AF_UNIX,socket.SOCK_STREAM)
            listener.bind(str(path))
            listener.listen(1)
            listener.setblocking(False)
            self.listen.return_value = listener
            server = api.ProfileServer(self.m,selector,path=path)
            try:
                with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as peer:
                    peer.settimeout(1)
                    peer.connect(str(path))
                    peer.sendall(wire(self.q))
                    deadline = time.monotonic()+2
                    while True:
                        for key,mask in selector.select(.01):
                            key.data.handle(key,mask)
                        server.tick()
                        if not server.clients:
                            break
                        self.assertLess(time.monotonic(),deadline)
                    result = json.loads(peer.recv(8096))
                    self.assertEqual(result['bank'],2)
                    self.assertEqual(result['original'],sample()['original'])
                    self.authorized.assert_called_with(os.geteuid())
            finally:
                server.close()


if __name__ == '__main__':
    unittest.main()
