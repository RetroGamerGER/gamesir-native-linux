#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Isolated manual pause, distinct from stock release or upgrade."""
from dataclasses import replace
from itertools import product
import shutil
import unittest
from unittest.mock import Mock, patch

import test_receiver_wait as standby
import test_service_manager as f

s = f.service


class Host(f.Fake):
    def check_xpad_support(self, device, tokens):
        self.check_upgrade_support(device, tokens)

    def handoff_xpad(self, device, tokens):
        self.guard(device)
        self.check_xpad_support(device, tokens)
        record = self.saved['leases'][device.port]
        assert self.saved['paused'] and record['cleanup_attempted']
        assert record['end_attempted'] and record['end_succeeded']
        self.calls.append(('xpad', device.port))
        self.devices[device.port] = replace(device, driver='xpad')


class Pause(unittest.TestCase):
    def tick(self, dt=0):
        self.h.now += dt
        self.m.tick()

    def boot(self, pid='109c', stock=False, waiting=False, owner='xpad'):
        self.h = Host([f.device(pid='100a' if stock else pid, driver=owner)])
        self.m = s.Manager(self.h, lambda: self.h.now)
        self.tick()
        if stock:
            self.tick()
        self.d = f.device(pid=pid, driver='gs_native', generation=2 if stock else 1)
        self.p = self.d.port
        self.h.devices[self.p] = self.d
        proof = (standby.waiting if waiting else f.proof)(self.d)
        self.h.attest[self.p] = (0, proof)
        self.h.complete('bootstrap', output=proof)
        self.tick()
        self.tick()
        self.assertEqual(self.m.entries[self.p].phase, 'receiver_wait' if waiting else 'active')

    def end(self, command='pause', rc=0):
        self.assertFalse(self.m.command(command)['returned'])
        self.assertTrue(self.h.saved['paused'])
        self.tick()
        self.h.complete('end', rc=rc)
        self.tick()

    def finish(self):
        self.tick(1.1)
        self.assertFalse(self.m.returned())
        self.tick()
        self.tick(1.1)

    def test_controller_family_active_and_standby(self):
        for pid, stock, waiting, owner in product(sorted(s.NATIVE_PIDS), (False, True),
                                                   (False, True), (None, 'xpad')):
            if stock and pid not in s.RECEIVER_PIDS:
                continue
            with self.subTest(pid=pid, stock=stock, waiting=waiting, owner=owner):
                self.boot(pid, stock, waiting, owner)
                self.end()
                self.finish()
                row = self.m.status()
                self.assertTrue(row['returned'] and row['paused'] and not row['upgrade_ready'])
                self.assertEqual(s.desktop_status(self.m), dict(phase='paused', paused=True,
                    pid=pid, driver='xpad', remaining=0, return_state='xpad'))
                self.assertTrue(row['devices'][self.p]['xpad_confirmed'])
                self.assertEqual(self.h.devices[self.p], replace(self.d, driver='xpad'))
                self.assertFalse(self.h.saved['leases'])
                self.assertEqual(self.h.calls.count(('end', self.p)), 1)
                self.assertEqual(self.h.calls[-1], ('xpad' if pid in s.RECEIVER_PIDS else 'restore', self.p))
                if pid in s.RECEIVER_PIDS:
                    for command in ('release', 'pause', 'recover', 'release-upgrade'):
                        with self.assertRaises(s.Unsafe):
                            self.m.command(command)
                self.m.command('resume')
                self.tick()
                self.assertEqual(self.h.calls[-2:], [('claim', self.p), ('bootstrap', self.p)])
                self.assertFalse(self.h.saved.get('paused_xpad'))
                self.h.complete('bootstrap', output=f.proof(self.d))
                self.h.attest[self.p] = (0, f.proof(self.d))
                self.tick()
                self.tick()
                self.assertEqual(self.m.entries[self.p].phase, 'active')

    def test_twenty_ports_are_verified_independently(self):
        devices = [f.device(port=f'2-{i}', pid=pid) for i, pid in enumerate(sorted(s.NATIVE_PIDS), 1)]
        self.h = Host(devices)
        self.m = s.Manager(self.h, lambda: self.h.now)
        self.tick()
        for port, device in self.h.devices.items():
            self.h.complete('bootstrap', port, output=f.proof(device))
        self.tick()
        self.tick()
        self.m.command('pause')
        self.tick()
        for port in self.h.devices:
            self.h.complete('end', port)
        self.tick()
        self.finish()
        row = self.m.status()
        self.assertTrue(row['returned'])
        self.assertEqual(row['return_state'], '')
        self.assertTrue(all(d['xpad_confirmed'] for d in row['devices'].values()))
        self.assertEqual(set(self.h.saved['paused_xpad']), {d.port for d in devices if d.pid in s.RECEIVER_PIDS})
        self.m.command('resume')
        self.tick()
        self.assertEqual(sum(op == 'claim' for op, _ in self.h.calls), 2 * len(devices))

    def test_stop_during_an_explicit_pause_drains_only_the_accepted_handoff(self):
        self.boot()
        self.end()
        self.m.begin_stop(s.signal.SIGTERM)
        with self.assertRaises(s.Unsafe):
            self.m.command('pause')
        self.finish()
        self.assertEqual(self.m.stop_result(75), 0)
        self.assertTrue(self.h.saved['paused_xpad'])
        self.assertEqual(self.h.calls.count(('xpad', self.p)), 1)
        self.assertEqual(self.h.calls.count(('end', self.p)), 1)

    def test_restart_after_handoff_restores_pause_without_commands(self):
        self.boot('106b')
        self.end()
        self.finish()
        before = self.h.calls[:]
        self.m = s.Manager(self.h, lambda: self.h.now)
        self.tick()
        self.tick(1.1)
        self.assertEqual(self.m.status()['return_state'], 'xpad')
        self.assertEqual(self.h.calls, before)
        self.m.begin_stop(s.signal.SIGTERM)
        self.assertEqual(self.m.stop_result(100), 0)
        self.assertTrue(self.h.saved['paused'])
        self.assertIn(self.p, self.h.saved['paused_xpad'])

    def test_failed_resume_save_cannot_enable_takeover(self):
        self.boot()
        self.end()
        self.finish()
        before = self.h.calls[:]
        with patch.object(self.h, 'save', side_effect=OSError('full')):
            with self.assertRaises(OSError):
                self.m.command('resume')
        self.tick(3)
        self.assertTrue(self.m.paused and self.h.saved['paused'])
        self.assertEqual(self.h.calls, before)
        self.assertEqual(self.m.status()['return_state'], 'xpad')

    def test_resume_rechecks_binding_and_refuses_a_replacement(self):
        for change in (dict(driver=None), dict(token='other'), dict(pid='106b'), dict(parent='hub-2')):
            with self.subTest(change=change):
                self.boot()
                self.end()
                self.finish()
                self.h.devices[self.p] = replace(self.h.devices[self.p], **change)
                with self.assertRaises(s.Unsafe):
                    self.m.command('resume')
                self.tick()
                self.tick(5)
                self.assertFalse(self.m.returned())
                self.assertNotEqual(self.m.status()['return_state'], 'xpad')
                self.assertTrue(self.h.saved['paused_xpad'])

    def test_stock_transition_during_grace_and_after_handoff(self):
        for pid, late in product(s.RECEIVER_PIDS, (False, True)):
            with self.subTest(pid=pid, late=late):
                self.boot(pid, stock=True)
                self.end()
                self.tick(.5)
                if late:
                    self.finish()
                self.h.devices[self.p] = f.device(generation=3)
                self.tick()
                self.tick()
                self.tick(1.1)
                self.assertEqual(self.m.status()['return_state'], 'stock')
                self.assertEqual(self.h.calls.count(('xpad', self.p)), int(late))
                self.assertFalse(self.h.saved.get('paused_xpad'))
                self.m.command('release')
                self.tick()
                self.tick(1.1)
                self.assertTrue(self.m.returned())

    def test_physical_absence_after_pause_needs_ten_seconds(self):
        self.boot()
        self.end()
        self.finish()
        self.h.devices.clear()
        self.tick()
        self.tick(9.9)
        self.assertFalse(self.m.returned())
        self.tick(1)
        self.tick()
        self.tick(1.1)
        self.assertFalse(self.h.saved.get('paused_xpad'))
        self.assertEqual(self.m.status()['return_state'], 'absent')

    def test_strict_release_never_uses_direct_pause(self):
        for pid in s.RECEIVER_PIDS:
            self.boot(pid)
            self.end('release')
            self.tick(31)
            self.assertFalse(self.m.returned())
            self.assertEqual(self.m.status()['return_state'], 'recoverable')
            self.assertNotIn(('xpad', self.p), self.h.calls)

    def test_waking_during_pause_cannot_start_sensor_publication(self):
        self.boot(waiting=True)
        self.h.readiness_enabled = True
        self.h.attest[self.p] = (0, f.proof(self.d))
        self.tick(2)
        self.assertEqual(self.m.entries[self.p].operation, 'boot-info')
        self.m.command('pause')
        self.tick()
        self.tick()
        self.h.complete('end')
        self.tick()
        self.finish()
        self.assertNotIn(('input-info', self.p), self.h.calls)
        self.assertTrue(self.m.returned())

    def test_preflight_leaves_session_intact(self):
        for cause in ('kernel', 'monitor', 'tokens', 'scan', 'tmr', 'boot', 'write', 'owner', 'busy', 'health'):
            with self.subTest(cause=cause):
                self.boot()
                if cause == 'kernel': self.h.check_xpad_support = Mock(side_effect=s.Unsafe('missing'))
                if cause == 'monitor': self.h.input_error = 'broken'
                if cause == 'tokens': self.m.entries[self.p].kernel_tokens = [0, 5]
                if cause == 'scan': self.h.scan_failure = True
                if cause == 'tmr': self.m.tmr.runs[self.p] = object()
                if cause == 'boot': self.h.boot_id = 'another'
                if cause == 'write': self.h.save = Mock(side_effect=OSError('full'))
                if cause == 'owner': self.h.devices[self.p] = replace(self.d, driver=None)
                if cause == 'busy': self.h.block.add(self.p)
                if cause == 'health': self.m.entries[self.p].error = 'old error'
                with self.assertRaises((s.Unsafe, OSError)):
                    self.m.command('pause')
                self.assertFalse(self.m.paused or self.h.saved['paused'])
                self.assertNotIn(('end', self.p), self.h.calls)

    def test_failed_end_or_ambiguous_handoff_never_retries(self):
        for cause in ('end', 'owner', 'hub', 'token', 'lease', 'unknown', 'busy', 'short',
                      'postscan', 'timeout', 'restart', 'receipt'):
            with self.subTest(cause=cause):
                self.boot()
                self.end(rc=int(cause == 'end'))
                if cause == 'owner': self.h.devices[self.p] = replace(self.d, driver='xpad')
                if cause == 'hub': self.h.devices[self.p] = replace(self.d, parent='other')
                if cause == 'token': self.m.entries[self.p].kernel_tokens = [1, 42]
                if cause == 'lease': self.h.saved['leases'][self.p]['end_succeeded'] = False
                if cause == 'busy': self.h.block.add(self.p)
                if cause == 'short': self.h.handoff_xpad = Mock(side_effect=OSError('short'))
                if cause == 'timeout': self.h.now += 31
                if cause == 'restart': self.m = s.Manager(self.h, lambda: self.h.now)
                original = self.h.handoff_xpad

                def uncertain(device, tokens):
                    original(device, tokens)
                    if cause == 'unknown': raise OSError('lost acknowledgement')
                    if cause == 'postscan': self.h.devices[self.p] = replace(device, driver=None)
                    if cause == 'receipt':
                        saved = self.h.save
                        def save(state):
                            if state.get('paused_xpad'):
                                raise OSError('full')
                            saved(state)
                        self.h.save = save

                self.h.handoff_xpad = uncertain
                self.tick(1.1)
                self.tick(1.1)
                self.tick(31)
                self.tick(31)
                self.assertFalse(self.m.returned())
                self.assertIn(self.p, self.h.saved['leases'])
                self.assertFalse(self.h.saved.get('paused_xpad'))
                self.assertEqual(self.h.calls.count(('xpad', self.p)), int(cause in ('unknown', 'postscan', 'receipt')))
                self.assertEqual(self.h.calls.count(('end', self.p)), 1)
                with self.assertRaises(s.Unsafe):
                    self.m.command('resume')

    def test_socket_requires_one_complete_command(self):
        for fragments in ((b'pause', b'\n'), (b'pa', b'use\n'), (b'pause', b''), (b'pause\nresume\n',)):
            self.boot()
            connection = Mock()
            connection.getsockopt.return_value = s.struct.pack('3i', 123, 0, 0)
            connection.recv.side_effect = fragments
            f.exchange_control(connection, self.m, reads=len(fragments))
            self.assertEqual(self.m.paused, b''.join(fragments) == b'pause\n')


class Adapter(unittest.TestCase):
    def test_real_request_uses_exact_abi_and_postcondition(self):
        for pid, mode in product(s.RECEIVER_PIDS, ('ok', 'missing', 'short', 'bad', 'owner', 'replaced')):
            with self.subTest(pid=pid, mode=mode):
                fixture = f.Adapter()
                fixture.setUp()
                try:
                    host = fixture.host
                    target = fixture.fixture(pid=pid)
                    interface = target / '6-2.3:1.0'
                    link = interface / 'driver'
                    drivers = fixture.sysfs / 'bus/usb/drivers'
                    link.unlink()
                    link.symlink_to(drivers / 'gs_native')
                    d = host.scan()[target.name]
                    attr = drivers / 'gs_native' / ('return_xpad_' + pid)
                    if mode != 'missing':
                        attr.touch()
                    inode = interface.stat().st_ino

                    def write(fd, data):
                        self.assertEqual(data, (host.claim_request(d).strip() + f' {inode} 12 34\n').encode())
                        self.assertTrue(attr.samefile(f'/proc/self/fd/{fd}'))
                        if mode == 'short': return 2
                        if mode != 'owner':
                            link.unlink()
                            link.symlink_to(drivers / 'xpad')
                        if mode == 'replaced':
                            interface.rename(fixture.root / 'old')
                            shutil.copytree(fixture.root / 'old', interface, symlinks=True)
                        return len(data)

                    with patch.object(s.os, 'write', side_effect=write):
                        if mode == 'ok':
                            host.handoff_xpad(d, [12, 34])
                        else:
                            with self.assertRaises(s.Unsafe):
                                host.handoff_xpad(d, [12, True] if mode == 'bad' else [12, 34])
                finally:
                    fixture.tearDown()


if __name__ == '__main__':
    unittest.main()
