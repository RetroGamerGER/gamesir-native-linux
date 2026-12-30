# SPDX-License-Identifier: GPL-2.0-only
"""App → Unix socket → real manager/adapter → simulated kernel. No USB or privilege."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager, ExitStack
import errno
import hashlib
import json
import os
from pathlib import Path
import selectors
import socket
import stat
import struct
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch, Mock

import test_service_pause as pause
from test_profile_native import Controller
import g7_client
from g7_protocol import ProfileError
import profile_native
import profile_service


class Bridge(unittest.TestCase):
    @contextmanager
    def connection(self, pid='109c'):
        with ExitStack() as stack:
            root = Path(stack.enter_context(tempfile.TemporaryDirectory(dir='/tmp')))
            path = root / 'control.sock'
            p = pause.Pause()
            p.boot(pid)
            self.p, self.hw, self.root = p, Controller(), root
            self.hw.tokens = tuple(p.m.entries[p.p].kernel_tokens)
            self.info = dict(kind='native', pid=pid, instance=hashlib.sha256(p.d.token.encode()).hexdigest())
            p.h.sysfs = root
            p.h.profile_guard = lambda device, cancelled: p.h.guard(device)
            marker = root / 'module/gs_native/parameters/profile_abi'
            marker.parent.mkdir(parents=True)
            marker.write_text('1\n')

            def peer(fmt, raw):
                peer_pid, uid, gid = struct.unpack(fmt, raw)
                self.assertEqual((peer_pid, uid), (os.getpid(), os.getuid()))
                return (peer_pid, 0, gid)

            def listen(dst):
                sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                sock.bind(str(dst))
                sock.setblocking(False)
                sock.listen(4)
                return sock

            real = profile_native.NativeProfile
            def backend(fd, tokens, guard):
                return real(fd, tokens, guard, self.hw.ioctl)

            def mock(obj, name, value):
                return stack.enter_context(patch.object(obj, name, value))

            # Replace only the boundary with the kernel. A test can never open a real node.
            node = Mock(O_RDWR=os.O_RDWR, O_CLOEXEC=os.O_CLOEXEC, O_NOFOLLOW=os.O_NOFOLLOW)
            node.open.return_value = 55
            node.fstat.return_value = SimpleNamespace(st_mode=stat.S_IFCHR)
            mock(profile_native, 'os', node)
            mock(profile_native, 'NativeProfile', backend)
            mock(profile_service, 'listen', listen)
            mock(profile_service, 'authorized', lambda uid: uid == os.getuid())
            mock(g7_client, 'SOCKET', path)
            mock(g7_client, '_check_path', lambda: self.assertTrue(path.is_socket()))
            mock(g7_client, 'struct', SimpleNamespace(unpack=peer))
            mock(g7_client, 'os', SimpleNamespace(getuid=lambda: 1200, geteuid=lambda: 1200))
            mock(g7_client.g7_device, '_status', lambda: dict(phase='active', paused=False,
                 remaining=0, pid=pid, driver='gs_native', daemon=os.getpid()))
            stack.enter_context(patch.object(Path, 'home', return_value=root))
            self.loop = stack.enter_context(selectors.DefaultSelector())
            self.clock = 0.
            self.server = profile_service.ProfileServer(p.m, self.loop, path=path, clock=lambda: self.clock)
            stack.callback(self.server.close)
            self.pool = stack.enter_context(ThreadPoolExecutor(max_workers=1))
            yield
            self.assertEqual(node.open.call_count, node.close.call_count)
            self.assertIsNone(p.m.profile_job)
            self.assertEqual(p.m.entries[p.p].phase, 'active')
            self.assertFalse(p.m.inhibited)
            self.assertEqual(tuple(p.m.entries[p.p].kernel_tokens), self.hw.tokens)

    def call(self, bank=0, baseline=None, edits=None):
        self.clock += .3
        future = self.pool.submit(g7_client.execute, self.info, bank, baseline, edits)
        end = time.monotonic() + 4
        while not future.done():
            self.assertLess(time.monotonic(), end)
            for key, mask in self.loop.select(.005):
                key.data.handle(key, mask)
            self.server.tick()
        return future.result()

    def test_six_receivers_read_save_verify_and_reject_replay(self):
        for pid in sorted(g7_client.PIDS):
            with self.subTest(pid=pid), self.connection(pid):
                before, old = self.call()
                self.assertEqual((before['bank'], before['current']), (3, 3))
                self.assertEqual(before['firmware'], dict(controller='6.3.9', receiver='6.1.5'))
                self.assertFalse(self.hw.writes)
                edits = dict(vib_left=55, right_min=8, rt_curve=2)
                after, new = self.call(3, before, edits)
                self.assertNotEqual(before['generation'], after['generation'])
                self.assertEqual(before['firmware'], after['firmware'])
                self.assertEqual([c[0] for c in self.hw.calls].count(profile_native.FIRMWARE), 1)
                self.assertNotEqual(old['vib_left'], new['vib_left'])
                self.assertEqual({k:new[k] for k in edits}, edits)
                backup, = self.root.rglob(f'last-{pid}-p3.json')
                self.assertEqual(json.loads(backup.read_text())['original'], before['original'])
                count = len(self.hw.writes)
                self.assertGreater(count, 0)
                with self.assertRaisesRegex(ProfileError, 'changed'):
                    self.call(3, before, edits)
                other, unchanged = self.call(2)
                self.assertEqual((other['bank'], other['current']), (2, 3))
                self.assertEqual(unchanged, old)
                self.assertEqual(len(self.hw.writes), count)

    def test_changed_stream_and_physical_bank_require_a_fresh_read(self):
        with self.connection():
            before, _ = self.call()
            self.hw.epoch += 1
            with self.assertRaisesRegex(ProfileError, 'changed'):
                self.call(3, before, dict(vib_left=55))
            before, _ = self.call()
            self.hw.current = 1
            with self.assertRaisesRegex(ProfileError, 'changed'):
                self.call(3, before, dict(vib_left=55))
            self.assertFalse(self.hw.writes)

    def test_shift_and_missing_version_are_independent(self):
        with self.connection('105e'):
            self.hw.current = 5
            with self.assertRaisesRegex(ProfileError, 'shift'):
                self.call()
            self.assertIsNone(self.server.snapshot)
            self.hw.current = 3
            self.hw.firmware_error = errno.ETIMEDOUT
            before, _ = self.call()
            self.assertNotIn('firmware', before)
            self.assertFalse(self.hw.writes)
            _, new = self.call(3, before, dict(vib_lt_mode=1))
            self.assertEqual(new['vib_lt_mode'], 1)
            self.assertEqual(len(self.hw.writes), 1)

    def test_lost_reply_after_write_stops_and_never_resends(self):
        with self.connection():
            before, _ = self.call()
            self.hw.write_error = errno.ENODEV
            with self.assertRaisesRegex(ProfileError, 'uncertain'):
                self.call(3, before, dict(vib_left=55, right_min=8))
            with self.assertRaisesRegex(ProfileError, 'changed'):
                self.call(3, before, dict(vib_left=55, right_min=8))
            self.assertEqual(len(self.hw.writes), 1)
            self.assertNotEqual(self.call()[0]['original'], before['original'])


if __name__ == '__main__':
    unittest.main()
