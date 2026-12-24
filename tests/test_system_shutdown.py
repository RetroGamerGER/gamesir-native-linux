#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Separate system shutdown from service lifecycle, with fake time and USB."""
from dataclasses import replace
import signal
import subprocess
import unittest
from itertools import product
from unittest.mock import Mock, patch

import test_service_manager as fixture
from test_receiver_wait import waiting

s, device = fixture.service, fixture.device
JOBS = (b' 17 gamesir-native.service stop running\n'
        b' 42 shutdown.target start waiting\n'
        b' 13 poweroff.target start waiting\n')


class SystemTransaction(unittest.TestCase):
    def detect(self, state=b'stopping\n', jobs=JOBS, *, service_only=False):
        answers = [v if isinstance(v, Exception) else Mock(stdout=v) for v in (state, jobs)]
        with patch.object(s.subprocess, 'run', side_effect=answers) as run:
            result = s.system_shutdown_target(service_only=service_only)
        for call in run.call_args_list:
            self.assertEqual(call.args[0][:2], ['/usr/bin/systemctl', '--system'])
            self.assertTrue(call.kwargs['check'])
            self.assertEqual(call.kwargs['timeout'], 1)
        return result

    def test_explicit_service_job_is_not_a_system_shutdown(self):
        for action in ('stop', 'restart'):
            job = f'17 gamesir-native.service {action} running\n'.encode()
            self.assertEqual(self.detect(b'running\n', job, service_only=True), action)
            self.assertEqual(self.detect(b'degraded\n', job, service_only=True), action)
            self.assertIsNone(self.detect(b'running\n', job))
            self.assertIsNone(self.detect(b'stopping\n', job, service_only=True))
        for bad in (b'', JOBS, job + job, job.replace(b'running', b'waiting'), job.replace(b'restart', b'start')):
            self.assertIsNone(self.detect(b'running\n', bad, service_only=True))

    def test_only_hardware_shutdown_and_reboot(self):
        for target in ('poweroff', 'reboot'):
            self.assertEqual(self.detect(jobs=JOBS.replace(b'poweroff', target.encode())),
                             target + '.target')
        for state in (b'running\n', b'degraded\n', b'', b'stopping now\n', b'\xff',
                      FileNotFoundError(), subprocess.TimeoutExpired('systemctl', 1)):
            with self.subTest(state=state):
                self.assertIsNone(self.detect(state=state))

    def test_own_stop_and_unambiguous_target_required(self):
        for jobs in (b'', JOBS.replace(b'stop running', b'restart running'),
                     JOBS.replace(b'poweroff', b'soft-reboot'), JOBS.replace(b'shutdown', b'rescue'),
                     JOBS.replace(b'gamesir-native', b'other'), JOBS.replace(b'17 ', b'? '),
                     JOBS + b'18 reboot.target start waiting\n', JOBS + JOBS,
                     JOBS + b'3 soft-reboot.target start waiting\n', JOBS + b'bad row\n',
                     subprocess.CalledProcessError(1, 'systemctl')):
            with self.subTest(jobs=jobs):
                self.assertIsNone(self.detect(jobs=jobs))


class Shutdown(unittest.TestCase):
    def setUp(self):
        target = patch.object(s, 'system_shutdown_target', return_value='poweroff.target')
        self.query = target.start()
        self.addCleanup(target.stop)

    def boot(self, via_stock=False, standby=False, count=1, pid='109c', host=None, *, pad=1, handover=1,
             native=None):
        self.h = host or fixture.Fake([device(port=f'2-{i+1}', pid='100a' if via_stock else pid)
                                       for i in range(count)])
        self.m = s.Manager(self.h, lambda: self.h.now)
        self.m.tick()
        if via_stock:
            self.m.tick()
        for port, old in self.h.devices.items():
            current = native or (device(port, pid, 2, 'gs_native') if via_stock else old)
            self.h.devices[port] = current
            proof = waiting(current) if standby else fixture.proof(current)
            proof = proof.replace('pad=1', f'pad={pad}').replace('handover=1', f'handover={handover}')
            self.h.attest[port] = (0, proof)
            self.h.complete('bootstrap', port, output=proof)
        self.m.tick()
        self.m.tick()
        self.entry = self.m.entries['2-1']
        self.assertEqual(self.entry.phase, 'receiver_wait' if standby else 'active')
        self.h.calls.clear()

    def receipt(self, port='2-1'):
        pt, it = self.m.entries[port].kernel_tokens
        return f'shutdown-quiesced pid={self.m.entries[port].device.pid} port_token={pt} instance_token={it}\n'

    def stop(self, sig=signal.SIGTERM):
        self.m.begin_stop(sig)
        self.m.tick()

    def result(self, elapsed=0):
        self.h.now += elapsed
        self.m.tick()
        return self.m.stop_result(75)

    def complete(self):
        self.stop()
        self.h.complete('shutdown-end', output=self.receipt())
        self.assertIsNone(self.result(.1))

    def test_active_and_standby_exit_once_without_claiming_stock(self):
        for target in ('reboot.target', 'poweroff.target'):
            for stock in (True, False):
                for standby in (True, False):
                    with self.subTest(target=target, stock=stock, standby=standby):
                        self.query.return_value = target
                        self.boot(stock, standby)
                        self.complete()
                        self.assertEqual(self.result(1.1), 0)
                        self.assertFalse(self.m.status()['returned'])
                        self.assertFalse(self.m.upgrade_ready())
                        self.assertFalse(self.h.saved['paused'])
                        lease = self.h.saved['leases']['2-1']
                        self.assertTrue(lease['end_attempted'] and lease['end_succeeded'])
                        self.assertEqual(lease['phase'], 'returning')
                        self.assertEqual(self.h.calls, [('shutdown-end', '2-1')])
                        self.assertEqual(self.h.logs[-1][0], ('shutdown_quiesced',))
                        self.assertIn('unconfirmed', self.h.logs[-1][1]['message'])

    def test_same_boot_daemon_restart_never_replays_or_inherits_shutdown(self):
        self.boot(True, True)
        self.complete()
        self.assertEqual(self.result(1.1), 0)
        self.m = s.Manager(self.h, lambda: self.h.now)
        self.stop()
        self.assertIsNone(self.result(.1))
        self.assertIsNone(self.result(31))
        self.assertEqual(self.m.entries['2-1'].phase, 'blocked')
        self.assertEqual(self.h.calls, [('shutdown-end', '2-1'), ('boot-info', '2-1')])
        self.assertIn('2-1', self.h.saved['leases'])
        self.assertFalse(self.m.returned())

    def test_new_kernel_expires_only_old_ownership_and_respects_pause(self):
        for pause in (False, True):
            self.boot()
            self.complete()
            self.assertEqual(self.result(1.1), 0)
            self.h.saved['paused'] = pause
            self.h.devices['2-1'] = device('2-1', generation=3, parent='new-boot-hub')
            self.h.boot_id = 'next-boot'
            self.h.calls.clear()
            self.m = s.Manager(self.h, lambda: self.h.now)
            self.m.tick()
            self.assertEqual(self.m.paused, pause)
            self.assertEqual(self.h.calls, [] if pause else [('claim', '2-1'), ('info', '2-1')])
            if not pause:
                self.assertEqual(self.m.entries['2-1'].claim_reason, 'new_boot')
            self.assertFalse(self.m.shutdown_proofs)
            self.assertNotIn(self.entry.device.token, self.m.attempted)

    def test_real_stock_return_wins_over_shutdown(self):
        self.boot()
        self.complete()
        self.h.devices['2-1'] = device('2-1', generation=3)
        self.assertIsNone(self.result(.1))
        self.assertEqual(self.result(1.1), 0)
        self.assertTrue(self.m.returned())
        self.assertFalse(self.h.saved['leases'])

    def test_manual_stop_sigint_release_and_upgrade_are_separate(self):
        for mode in ('stop', 'interrupt', 'release', 'upgrade'):
            with self.subTest(mode=mode):
                self.boot()
                self.query.return_value = None if mode == 'stop' else 'poweroff.target'
                if mode == 'release':
                    self.m.command('release')
                if mode == 'upgrade':
                    self.m.command('release-upgrade')
                self.stop(signal.SIGINT if mode == 'interrupt' else signal.SIGTERM)
                self.h.complete('end')
                self.assertIsNone(self.result())
                self.assertIsNone(self.result(.1))
                if mode == 'upgrade':
                    self.assertEqual(self.h.calls[-1][0], 'release_upgrade_109c')
                    self.assertFalse(self.m.returned())
                    continue
                self.assertIsNone(self.result(30))
                self.assertEqual(self.entry.phase, 'blocked')
                self.assertEqual(self.h.saved['paused'], mode == 'release')
                self.assertEqual(self.result(46), 1)
                self.assertEqual(self.h.calls, [('end', '2-1')])
                self.h.devices['2-1'] = device('2-1', generation=3)
                self.m.tick()
                self.h.now += 1.1
                self.m.tick()
                self.assertTrue(self.m.returned())

    def test_failed_late_wrong_or_ambiguous_receipt_does_not_authorize_exit(self):
        for mode in ('error', 'timeout', 'late', 'wrong', 'missing', 'duplicate'):
            with self.subTest(mode=mode):
                self.boot()
                self.stop()
                text = self.receipt()
                if mode == 'timeout':
                    self.assertIsNone(self.result(6))
                if mode == 'late':
                    self.h.now = 6
                self.h.complete('shutdown-end', rc=int(mode == 'error'), output={
                    'wrong': text.replace('instance_token=1', 'instance_token=99'),
                    'duplicate': text * 2, 'missing': ''}.get(mode, text))
                self.assertIsNone(self.result())
                self.assertIsNone(self.result(2))
                self.assertFalse(self.entry.end_succeeded)
                self.assertEqual(self.result(76), 1)
                self.assertIn('2-1', self.h.saved['leases'])
                self.assertEqual(self.h.calls.count(('shutdown-end', '2-1')), 1)

    def test_incomplete_or_changed_shutdown_never_counts_as_success(self):
        for mode in ('scan', 'replacement', 'owner', 'guard', 'tokens', 'cancel', 'restart',
                     'post-guard-change', 'same-pid-xpad'):
            with self.subTest(mode=mode):
                self.query.return_value = 'poweroff.target'
                self.boot()
                self.complete()
                before = self.entry.device
                if mode == 'scan':
                    self.h.scan_failure = True
                elif mode == 'replacement':
                    self.h.devices['2-1'] = replace(before, token='different')
                elif mode == 'owner':
                    self.h.block.add('2-1')
                elif mode == 'guard':
                    self.h.control_busy.add('2-1')
                elif mode == 'tokens':
                    self.entry.kernel_tokens[1] += 1
                elif mode == 'post-guard-change':
                    self.h.guard = lambda d: self.h.devices.clear()
                elif mode == 'same-pid-xpad':
                    self.h.devices['2-1'] = replace(before, driver='xpad')
                else:
                    self.query.return_value = None if mode == 'cancel' else 'reboot.target'
                self.assertIsNone(self.result(1.2))
                self.assertFalse(self.m.returned())
                self.assertIn('2-1', self.h.saved['leases'])
                self.assertEqual(self.h.calls, [('shutdown-end', '2-1')])

    def test_all_managed_ports_must_finish(self):
        self.boot(count=2)
        self.stop()
        self.h.complete('shutdown-end', '2-1', output=self.receipt())
        self.assertIsNone(self.result(.2))
        self.assertIsNone(self.result(1.1))
        self.h.complete('shutdown-end', '2-2', output=self.receipt('2-2'))
        self.assertIsNone(self.result(.1))
        self.assertEqual(self.result(1.1), 0)
        self.assertEqual(len(self.h.saved['leases']), 2)

    def test_passive_poll_finishes_before_end_and_rejects_new_commands(self):
        self.boot()
        self.m.tick()
        self.stop()
        self.assertEqual(self.h.calls, [('info', '2-1')])
        for command in ('release', 'resume', 'release-upgrade'):
            with self.assertRaises(s.Unsafe):
                self.m.command(command)
        self.h.complete('info', output='pid=109c state=1 error=0 OUT=1 session=1 pad=1 imu=2')
        self.assertIsNone(self.result(.1))
        self.assertIsNone(self.result(.1))
        self.h.complete('shutdown-end', output=self.receipt())
        self.assertIsNone(self.result(.1))
        self.assertEqual(self.result(1.1), 0)

    def service_stop(self, action='stop', receipt=None):
        self.query.side_effect = lambda *, service_only=False: action if service_only else None
        self.stop()
        self.h.complete('shutdown-end', output=self.receipt() if receipt is None else receipt)
        self.assertIsNone(self.result(.1))

    def direct_return(self, pid='0924', standby=False, action='restart'):
        self.query.side_effect = lambda *, service_only=False: (
            action if service_only == (not action.endswith('.target')) else None)
        self.boot(standby=standby, pid=pid)
        self.m.attempted.add('other-instance')
        original = self.entry.device
        self.stop()
        self.assertEqual(self.h.calls, [('end', '2-1')])
        self.h.complete('end')
        # Finish END, restore the binding, then observe xpad in a fresh scan.
        for _ in range(3):
            self.assertIsNone(self.result(.1))
        self.assertNotIn('restart_xpad', self.h.saved)
        self.assertEqual(self.h.devices['2-1'], replace(original, driver='xpad'))

    def test_same_pid_only_verified_service_restart_can_reclaim_exact_xpad(self):
        for pid, action, standby in product(('0924', '105e'),
                ('poweroff.target', 'reboot.target', 'stop', 'restart'), (True, False)):
            with self.subTest(pid=pid, action=action, standby=standby):
                self.direct_return(pid, standby, action)
                self.assertEqual(self.result(1.1), 0)
                self.assertTrue(self.m.returned())
                self.assertFalse(self.h.saved['leases'])
                self.assertEqual(self.h.calls, [('end', '2-1'), ('restore', '2-1')])
                self.assertEqual(set(self.h.saved['attempted']), {self.entry.device.token, 'other-instance'})
                self.assertEqual(self.h.saved['budgets'], {'2-1': [0]})
                self.assertEqual('restart_xpad' in self.h.saved, action == 'restart')
                manager = s.Manager(self.h, lambda: self.h.now)
                manager.tick()
                self.assertNotIn('restart_xpad', self.h.saved)
                if action != 'restart':
                    self.assertEqual(len(self.h.calls), 2)
                    continue
                self.assertEqual(self.h.calls[-2:], [('claim', '2-1'), ('bootstrap', '2-1')])
                self.assertEqual(self.h.saved['budgets'], {'2-1': [0, self.h.now]})
                self.assertEqual(manager.entries['2-1'].claim_reason, 'service_restart')
                self.assertEqual(manager.entries['2-1'].claim_driver, 'xpad')
                self.h.complete('bootstrap', output=self.h.attest['2-1'][1])
                manager.tick()
                manager.tick()
                self.assertEqual(manager.entries['2-1'].phase, 'receiver_wait' if standby else 'active')

    def test_same_pid_service_restart_requires_healthy_session_and_verified_return(self):
        self.query.side_effect = lambda *, service_only=False: 'restart' if service_only else None
        for reason in ('paused', 'error', 'signal', 'late_end', 'failed_end', 'observed_only',
                       'replacement', 'restore_failed', 'budget', 'scan_gap', 'cancelled', 'busy'):
            with self.subTest(reason=reason):
                self.boot(pid='0924')
                original = self.entry.device
                if reason == 'paused':
                    self.m.paused = True
                elif reason == 'error':
                    self.entry.error = 'input unavailable'
                elif reason == 'budget':
                    self.m.budgets[original.port].extend([0, 0])
                self.stop(signal.SIGINT if reason == 'signal' else signal.SIGTERM)
                self.h.complete('end', rc=1 if reason == 'failed_end' else 0)
                self.assertIsNone(self.result(s.JOB_SECONDS['end'] if reason == 'late_end' else .1))
                if reason == 'observed_only':
                    self.h.devices['2-1'] = replace(original, driver='xpad')
                elif reason == 'replacement':
                    self.h.devices['2-1'] = device('2-1', '0924', 2, 'xpad')
                elif reason == 'restore_failed':
                    self.h.block.add('2-1')
                self.assertIsNone(self.result(.1))
                if reason in ('failed_end', 'restore_failed'):
                    self.assertEqual(self.result(76), 1)
                    self.assertIn('2-1', self.h.saved['leases'])
                else:
                    if reason == 'scan_gap':
                        self.h.scan_failure = True
                        self.assertIsNone(self.result(.1))
                        self.h.scan_failure = False
                    self.assertIsNone(self.result(.1))
                    if reason == 'busy':
                        self.h.block.add('2-1')
                    with patch.object(s, 'system_shutdown_target',
                                      return_value=None if reason == 'cancelled' else 'restart'):
                        self.assertEqual(self.result(1.1), 0)
                self.assertNotIn('restart_xpad', self.h.saved)
                self.assertIn(original.token, self.h.saved['attempted'])
                self.assertNotIn(('claim', '2-1'), self.h.calls)

    def test_same_pid_restart_first_scan_is_one_shot_and_still_requires_exact_xpad(self):
        for case in ('unbound', 'foreign', 'changed_pid', 'changed_parent', 'changed_inode',
                     'scan_gap', 'pause', 'elapsed', 'future', 'boot_missing', 'another_port', 'budget'):
            with self.subTest(case=case):
                self.direct_return()
                self.assertEqual(self.result(1.1), 0)
                self.assertIn('restart_xpad', self.h.saved)
                exact = self.h.devices['2-1']
                changes = {'unbound': {'driver': None}, 'foreign': {'driver': 'foreign'},
                           'changed_pid': {'pid': '105e'}, 'changed_parent': {'parent': 'other'},
                           'changed_inode': {'sysfs_inode': 99}}
                if case in changes:
                    self.h.devices['2-1'] = replace(exact, **changes[case])
                elif case == 'scan_gap':
                    self.h.scan_failure = True
                elif case == 'pause':
                    self.h.saved['paused'] = True
                elif case == 'elapsed':
                    self.h.now += s.RETURN_SECONDS + 1
                elif case == 'future':
                    self.h.saved['restart_xpad']['at'] += 1
                elif case == 'boot_missing':
                    self.h.saved.pop('boot_id')
                elif case == 'another_port':
                    self.h.devices['2-2'] = device('2-2', '109c', 2, 'gs_native')
                elif case == 'budget':
                    self.h.saved['budgets']['2-1'].extend([0, 0])
                manager = s.Manager(self.h, lambda: self.h.now)
                manager.tick()
                self.assertNotIn('restart_xpad', self.h.saved)
                self.h.scan_failure = False
                self.h.devices = {'2-1': exact}
                manager.tick()
                s.Manager(self.h, lambda: self.h.now).tick()
                self.assertEqual(self.h.calls, [('end', '2-1'), ('restore', '2-1')])

    def test_106b_system_shutdown_direct_and_stock_transition(self):
        for target in ('poweroff.target', 'reboot.target'):
            self.query.return_value = target
            for via_stock in (True, False):
                for standby in (True, False):
                    self.boot(via_stock, standby, pid='106b')
                    self.complete()
                    self.assertEqual(self.result(1.1), 0)
                    self.assertFalse(self.m.returned())
                    self.assertEqual(self.h.calls, [('shutdown-end', '2-1')])
                    self.assertIn('2-1', self.h.saved['leases'])
                    self.h.boot_id = 'next-boot'
                    self.h.devices['2-1'] = device('2-1', '106b', 4, None)
                    manager = s.Manager(self.h, lambda: self.h.now)
                    manager.tick()
                    self.assertEqual(self.h.calls[-1], ('bootstrap', '2-1'))

    def test_receiver_manual_stop_then_restart_reclaims_only_verified_free_receiver(self):
        for pid, action, standby, via_stock in product(('109c', '106b'), ('stop', 'restart'),
                                                        (True, False), (True, False)):
            with self.subTest(pid=pid, action=action, standby=standby, via_stock=via_stock):
                self.boot(via_stock, standby, pid=pid)
                self.service_stop(action)
                self.assertEqual(self.result(1.1), 0)
                self.assertFalse(self.m.returned())
                self.assertFalse(self.m.upgrade_ready())
                self.assertEqual(self.h.calls, [('shutdown-end', '2-1'), (f'release_upgrade_{pid}', '2-1')])
                self.assertEqual(self.h.saved['leases']['2-1']['phase'], 'restart_detached')
                self.assertIsNone(self.h.devices['2-1'].driver)
                manager = s.Manager(self.h, lambda: self.h.now)
                manager.tick()
                self.assertEqual(len(self.h.calls), 2)
                manager.tick()
                self.assertEqual(self.h.calls[-2:], [('claim', '2-1'), ('bootstrap', '2-1')])
                self.h.attest['2-1'] = (0, fixture.proof(self.h.devices['2-1']))
                self.h.complete('bootstrap', output=self.h.attest['2-1'][1])
                manager.tick()
                manager.tick()
                self.assertEqual(manager.entries['2-1'].phase, 'active')
                self.assertEqual(manager.entries['2-1'].claim_reason, 'service_restart')
                self.assertEqual(manager.entries['2-1'].claim_driver, 'free')
                self.assertEqual(len(manager.budgets['2-1']), 2)

    def detached_host(self, pid='109c'):
        # Feed the first daemon real descriptors from the temporary USB tree.
        # A second process must not inherit its populated Host.boot_id cache.
        usb = fixture.Adapter()
        usb.setUp()
        self.addCleanup(usb.tearDown)
        path = usb.fixture('2-1', pid)
        link = path / '2-1:1.0/driver'
        original = fixture.Fake(usb.host.scan().values())
        original.boot_id = usb.host.boot_id
        self.boot(host=original)
        self.service_stop('restart')
        self.assertEqual(self.result(1.1), 0)
        self.assertEqual(original.saved['leases']['2-1']['phase'], 'restart_detached')
        link.unlink()
        usb.host.state.mkdir(mode=0o700)
        usb.host.save(original.saved)

        host = s.Host('/never/executed', usb.host.state, usb.sysfs, usb.proc)
        # Keep the real parser and permission checks. Simulate root ownership
        # only while opening the state file inside this unprivileged fixture.
        def load():
            mode = (host.state / 'state.json').lstat().st_mode
            with patch.object(s.Path, 'lstat', return_value=Mock(st_uid=0, st_mode=mode)):
                return s.Host.load(host)

        host.load = load
        host.log = Mock()
        host.start = Mock(side_effect=lambda operation, d, tokens: operation)
        host.poll = lambda job: (0, fixture.proof(host.scan()['2-1']))

        def claim(d):
            s.Host.claim(host, d)
            link.symlink_to(usb.sysfs / 'bus/usb/drivers/gs_native')

        host.claim = claim
        return host, usb.proc / 'sys/kernel/random/boot_id'

    def test_fresh_host_reclaims_after_first_complete_same_boot_scan(self):
        for pid, fault in product(('109c', '106b'), ('none', 'missing', 'invalid', 'metadata')):
            with self.subTest(pid=pid, fault=fault):
                host, boot = self.detached_host(pid)
                config = host.sysfs / 'bus/usb/devices/2-1/bConfigurationValue'
                if fault == 'missing':
                    boot.unlink()
                elif fault == 'invalid':
                    boot.write_text('broken')
                elif fault == 'metadata':
                    config.write_text('')
                self.assertIsNone(host.boot_id)
                manager = s.Manager(host, lambda: self.h.now)
                if fault != 'none':
                    manager.tick()
                    self.assertTrue(manager.scan_error or manager.port_errors)
                    self.assertEqual(host.load(), self.h.saved)
                    host.start.assert_not_called()
                    boot.write_text(self.h.boot_id)
                    config.write_text('1')
                manager.tick()
                self.assertEqual(host.boot_id, self.h.boot_id)
                self.assertNotIn('2-1', host.load()['leases'])
                host.start.assert_not_called()
                manager.tick()
                self.assertEqual(host.start.call_args.args[0], 'bootstrap')
                manager.tick()
                manager.tick()
                self.assertEqual(manager.entries['2-1'].phase, 'active')
                self.assertEqual(len(manager.budgets['2-1']), 2)

    def test_complete_scan_without_live_boot_keeps_restart_record(self):
        self.boot()
        self.service_stop('restart')
        self.assertEqual(self.result(1.1), 0)
        saved = self.h.load()
        self.h.boot_id = None
        self.h.calls.clear()
        manager = s.Manager(self.h, lambda: self.h.now)
        manager.tick()
        manager.tick()
        self.assertTrue(manager.scan_error)
        self.assertEqual(self.h.saved, saved)
        self.assertEqual(self.h.calls, [])

    def test_fresh_host_never_uses_detach_without_saved_boot(self):
        host, _ = self.detached_host()
        saved = host.load()
        del saved['boot_id']
        host.save(saved)
        # A first failed start must never backfill the missing boot ID and
        # accidentally authorize the detach on the second daemon start.
        original = (host.state / 'state.json').read_bytes()
        for _ in range(2):
            with self.assertRaises(s.Unsafe):
                s.Manager(host, lambda: self.h.now)
            self.assertEqual((host.state / 'state.json').read_bytes(), original)
        host.start.assert_not_called()
        host.save({'leases': {}})
        self.assertFalse(s.Manager(host, lambda: self.h.now).entries)

    def test_invalid_saved_boot_id_cannot_be_mistaken_for_a_reboot(self):
        host, _ = self.detached_host()
        saved = host.load()
        saved['boot_id'] = 'corrupt'
        host.save(saved)
        with self.assertRaises(s.Unsafe):
            s.Manager(host, lambda: self.h.now)
        host.start.assert_not_called()

    def test_fresh_host_new_boot_discards_detach_before_normal_discovery(self):
        host, boot = self.detached_host()
        boot.write_text('00000000-0000-0000-0000-000000000002')
        manager = s.Manager(host, lambda: self.h.now)
        manager.tick()
        self.assertEqual(host.start.call_args.args[0], 'bootstrap')
        self.assertNotEqual(manager.entries['2-1'].device.token, self.entry.device.token)
        self.assertEqual(len(manager.budgets['2-1']), 1)
        self.assertEqual(host.load()['boot_id'], boot.read_text())

    def test_109c_restart_while_waiting_then_unplug_and_reconnect(self):
        self.boot(via_stock=True, standby=True)
        self.service_stop('restart')
        self.assertIsNone(self.result(.5))
        self.assertEqual(self.result(.6), 0)
        self.assertEqual(self.h.logs[-1][0], ('service_detached',))
        self.assertIn('109c', self.h.logs[-1][1]['message'])
        self.assertFalse(self.m.status()['returned'])
        manager = s.Manager(self.h, lambda: self.h.now)
        manager.tick()
        manager.tick()
        receiver = self.h.devices['2-1']
        self.h.complete('bootstrap', output=waiting(receiver))
        manager.tick()
        manager.tick()
        self.assertEqual(manager.entries['2-1'].phase, 'receiver_wait')
        # A genuinely empty port, unlike a 0575 HID replacement, allows
        # retirement after continuous absence. Rediscovery is budgeted.
        self.h.devices.clear()
        manager.tick()
        self.h.now += 12
        manager.tick()
        self.assertNotIn('2-1', self.h.saved['leases'])
        self.h.devices['2-1'] = device('2-1', '109c', 5)
        manager.tick()
        live = self.h.devices['2-1']
        self.h.attest['2-1'] = (0, fixture.proof(live))
        self.h.complete('bootstrap', output=fixture.proof(live))
        manager.tick()
        manager.tick()
        self.assertEqual(manager.entries['2-1'].phase, 'active')
        self.assertEqual(manager.entries['2-1'].device, live)
        discovery = [('claim', '2-1'), ('bootstrap', '2-1'), ('boot-info', '2-1')]
        self.assertEqual(self.h.calls, [('shutdown-end', '2-1'), ('release_upgrade_109c', '2-1')]
                         + discovery * 2)

    def replace_by_hid(self, *, standby=True, before_stop=True, via_stock=False, read=False):
        """Real scanner on synthetic sysfs, including the brief USB disconnect."""
        tree = fixture.Adapter()
        tree.setUp()
        self.addCleanup(tree.tearDown)
        path = tree.fixture('2-1', '109c')
        (path / 'busnum').write_text('2')
        old = tree.host.scan()['2-1']
        source = device('2-1', '100a', parent=old.parent) if via_stock else old
        host = fixture.Fake([source])
        host.boot_id = tree.host.boot_id
        self.boot(via_stock, standby, host=host, native=replace(old, driver='gs_native'))
        if read:
            host.now += 3
            self.m.tick()
            if not standby:
                host.complete('info', output='pid=109c state=1 error=0 OUT=1 session=1 pad=1')
            self.assertEqual(self.entry.operation, 'boot-info' if standby else 'info')
            host.calls.clear()
        host.devices.clear()
        host.scan = tree.host.scan
        host.hid_replacement = tree.host.hid_replacement
        path.rename(tree.root / 'disconnected')
        if before_stop:
            self.m.tick()
            host.now += .7
        path.mkdir()
        (tree.sysfs / 'class/misc').mkdir(parents=True)
        driver = tree.sysfs / 'bus/usb/drivers/usbhid'
        driver.mkdir()
        interface = path / '2-1:1.0'
        interface.mkdir()
        (interface / 'driver').symlink_to(driver)
        for field, value in dict(idVendor='3537', idProduct='0575', busnum='2', devnum='10',
                                 bConfigurationValue='1', bNumInterfaces=' 1').items():
            (path / field).write_text(value)
        for field, value in dict(bInterfaceNumber='00', bAlternateSetting=' 0', bInterfaceClass='03',
                                 bInterfaceSubClass='00', bInterfaceProtocol='00').items():
            (interface / field).write_text(value)
        if before_stop:
            self.m.tick()
            host.now += 12
            self.m.tick()
            self.assertIn('2-1', self.m.port_errors)
        return tree, path

    def test_hid_replacement_during_poweroff_or_reboot_retains_lease(self):
        for target, standby, early in product(('poweroff.target', 'reboot.target'), (True, False), (True, False)):
            with self.subTest(target=target, standby=standby, early=early):
                self.query.return_value = target
                self.replace_by_hid(standby=standby, before_stop=early)
                saved = self.h.load()
                self.stop()
                self.assertIsNone(self.result())
                self.assertIsNone(self.result(.9))
                self.assertEqual(self.result(.2), 0)
                self.assertEqual(self.h.logs[-1][0], ('shutdown_hid_replaced',))
                self.assertIn('unconfirmed', self.h.logs[-1][1]['message'])
                self.assertFalse(self.m.returned() or self.m.upgrade_ready())
                self.assertIn('2-1', self.m.port_errors)
                self.assertIn('2-1', saved['leases'])
                self.assertEqual(self.h.saved, saved)
                self.assertFalse(self.h.calls)

    def assert_hid_refused(self):
        self.assertIsNone(self.result(1.1))
        self.assertEqual(self.result(76), 1)
        self.assertEqual(self.h.logs[-1][0], ('stop_timeout',))
        self.assertEqual(self.h.logs[-1][1]['uncertain_ports'], ['2-1'])
        self.assertIn('2-1', self.h.saved['leases'])
        self.assertFalse(self.m.returned() or self.m.upgrade_ready() or self.h.calls)

    def test_hid_never_grants_pause_service_stop_or_restart(self):
        for action in ('stop', 'restart', 'interrupt', 'cancel', 'change'):
            with self.subTest(action=action):
                self.replace_by_hid()
                for request in ('pause', 'recover', 'release-upgrade'):
                    with self.assertRaises(s.Unsafe):
                        self.m.command(request)
                self.query.side_effect = lambda *, service_only=False: (
                    (action if service_only else None) if action in ('stop', 'restart') else 'poweroff.target')
                self.stop(signal.SIGINT if action == 'interrupt' else signal.SIGTERM)
                self.query.side_effect = None
                self.query.return_value = 'reboot.target' if action == 'change' else None
                self.assert_hid_refused()

    def test_explicit_stock_release_on_hid_is_still_unresolved(self):
        self.replace_by_hid()
        self.m.command('release')
        self.m.tick()
        self.assertTrue(self.h.saved['paused'])
        self.stop()
        self.assert_hid_refused()

    def test_hid_arrives_after_stop_in_the_enumeration_gap(self):
        tree, path = self.replace_by_hid(before_stop=False, via_stock=True)
        path.rename(tree.root / 'not-yet-visible')
        self.stop()
        self.assertIsNone(self.result(.5))
        (tree.root / 'not-yet-visible').rename(path)
        self.assertIsNone(self.result(.2))
        self.assertIsNone(self.result(.9))
        self.assertEqual(self.result(.2), 0)
        self.assertFalse(self.h.calls or self.m.returned())

    def test_hid_can_overlap_a_successful_passive_read_only(self):
        for standby, gap in product((False, True), repeat=2):
            with self.subTest(standby=standby, gap=gap):
                self.replace_by_hid(standby=standby, before_stop=gap, read=True)
                self.m.tick()
                if gap:
                    self.assertTrue(self.entry.absent_after_read)
                else:
                    self.assertIsNotNone(self.entry.pending_status)
                self.stop()
                self.assertEqual(self.result(1.1), 0)
                self.assertIn('2-1', self.h.saved['leases'])
                self.assertFalse(self.h.calls or self.m.returned())

    def test_hid_never_ignores_invalid_busy_or_failed_passive_read(self):
        for rc, output in ((s.STATUS_BUSY_EXIT, 'busy'), (0, 'bad'),
                           (0, waiting(device())), (1, 'failure')):
            with self.subTest(rc=rc, output=output):
                self.replace_by_hid(before_stop=False, read=True)
                self.entry.job['result'] = (rc, output)
                self.m.tick()
                self.stop()
                self.assert_hid_refused()

    def test_hid_unrecognized_or_ambiguous_metadata_is_not_a_shutdown_proof(self):
        for field, value in (('idProduct', '1022'), ('idVendor', '045e'), ('busnum', '5'),
                             ('devnum', '9'), ('devnum', '0'), ('bNumInterfaces', '2'),
                             ('2-1:1.0/bInterfaceClass', 'ff'), ('2-1:1.0/bInterfaceNumber', ''),
                             ('2-1:1.0/driver', None), ('bConfigurationValue', None)):
            with self.subTest(field=field, value=value):
                _, path = self.replace_by_hid()
                if value is None:
                    (path / field).unlink()
                else:
                    (path / field).write_text(value)
                self.stop()
                self.assert_hid_refused()

    def test_hid_requires_a_different_instance_and_the_same_parent(self):
        tree, path = self.replace_by_hid()
        old = self.entry.device
        for other in (replace(old, parent='another hub'), replace(old, sysfs_inode=path.stat().st_ino),
                      replace(old, pid='106b'), replace(old, parent_inode=0)):
            self.assertIsNone(tree.host.hid_replacement(other))
        (tree.sysfs / 'class/misc/gsnative-2-1:1.0').touch()
        self.stop()
        self.assert_hid_refused()

    def test_hid_does_not_hide_unresolved_work_or_untrusted_lease(self):
        for mode in ('blocked', 'paused', 'prior_end', 'attempt', 'conflict', 'second', 'monitor',
                     'bad_proof', 'restarted', 'scan', 'job', 'maintenance', 'upgrade'):
            with self.subTest(mode=mode):
                self.replace_by_hid()
                if mode == 'blocked':
                    self.entry.phase = 'blocked'
                    self.entry.error = 'prior failure'
                    self.m.remember(self.entry)
                elif mode == 'paused':
                    self.m.paused = True
                elif mode == 'prior_end':
                    self.entry.end_attempted = True
                elif mode == 'attempt':
                    self.m.attempted.clear()
                elif mode == 'conflict':
                    self.entry.status_conflict = 'busy'
                elif mode == 'second':
                    self.m.leases['2-2'] = {}
                elif mode == 'monitor':
                    self.h.input_error = 'monitor lost'
                elif mode == 'bad_proof':
                    self.m.leases['2-1']['kernel_tokens'] = [1, 2]
                elif mode == 'restarted':
                    self.m = s.Manager(self.h, lambda: self.h.now)
                    self.m.tick()
                elif mode == 'scan':
                    self.m.scan_error = 'unknown'
                elif mode == 'job':
                    self.entry.job = object()
                elif mode == 'maintenance':
                    self.m.tmr.runs['2-1'] = object()
                elif mode == 'upgrade':
                    self.m.upgrade_targets = {}
                self.m.begin_stop(signal.SIGTERM)
                self.assertIsNone(self.m.hid_at_stop)
                self.assertFalse(self.h.calls)

    def test_hid_recheck_rejects_changes_during_and_after_final_target_query(self):
        for change in ('instance', 'owner', 'other', 'scan_error', 'transient'):
            with self.subTest(change=change):
                tree, path = self.replace_by_hid()
                self.query.side_effect = None
                self.stop()
                self.assertIsNone(self.result(.5))
                def race():
                    if change == 'instance':
                        (path / 'devnum').write_text('11')
                    elif change == 'owner':
                        driver = path / '2-1:1.0/driver'
                        driver.unlink()
                        driver.symlink_to(tree.sysfs / 'bus/usb/drivers/xpad')
                    elif change == 'other':
                        tree.fixture('2-2')
                    elif change == 'scan_error':
                        self.h.scan = Mock(side_effect=s.Unsafe('incomplete scan'))
                    return 'poweroff.target'
                if change == 'transient':
                    (path / 'devnum').write_text('11')
                    self.assertIsNone(self.result(.1))
                    (path / 'devnum').write_text('10')
                self.query.side_effect = race
                self.assertIsNone(self.result(.6))
                self.assertIsNone(self.m.hid_at_stop)
                self.assertFalse(self.h.calls)
                self.assertIn('2-1', self.h.saved['leases'])

    def test_hid_does_not_change_live_rediscovery_or_cross_a_boot(self):
        for reboot in (False, True):
            tree, path = self.replace_by_hid()
            if reboot:
                self.stop()
                self.assertEqual(self.result(1.1), 0)
                self.h.boot_id = tree.host.boot_id = 'next-boot'
                self.m = s.Manager(self.h, lambda: self.h.now)
                self.m.tick()
                self.assertFalse(self.m.leases)
            path.rename(tree.root / 'old-hid')
            new = tree.fixture('2-1', '109c')
            (new / 'busnum').write_text('2')
            (new / 'devnum').write_text('11')
            self.h.devices = dict(tree.host.scan())
            self.h.scan = fixture.Fake.scan.__get__(self.h)
            self.m.tick()
            self.assertEqual(self.h.calls, [('claim', '2-1'), ('bootstrap', '2-1')])
            self.assertNotEqual(self.m.entries['2-1'].device.token, self.entry.device.token)

    def old_timeout(self):
        self.boot(standby=True)
        self.query.return_value = None
        self.stop()
        self.h.complete('end')
        self.assertIsNone(self.result(.1))
        self.assertIsNone(self.result(31))
        self.assertEqual(self.result(45), 1)
        self.assertEqual(self.h.saved['leases']['2-1']['phase'], 'blocked')
        manager = s.Manager(self.h, lambda: self.h.now)
        self.h.devices.clear()
        manager.tick()
        self.h.now += 12
        manager.tick()
        self.h.devices['2-1'] = device('2-1', '109c', 5)
        manager.tick()
        self.assertEqual(manager.entries['2-1'].phase, 'blocked')
        self.assertFalse(manager.returned())
        self.assertEqual(self.h.calls, [('end', '2-1')])
        self.m = manager

    def test_old_109c_timeout_is_not_a_detach_receipt(self):
        for target in ('reboot.target', 'poweroff.target'):
            self.old_timeout()
            self.query.return_value = target
            earlier = self.h.load()
            deadline = self.h.now + 75
            self.stop()
            self.assertIsNone(self.m.stop_result(deadline))
            self.h.now += 1.1
            self.m.tick()
            self.assertEqual(self.m.stop_result(deadline), 1)
            self.assertEqual(self.h.logs[-1][0], ('shutdown_blocked',))
            self.assertFalse(self.m.returned())
            self.assertEqual(self.h.load(), earlier)
            self.assertEqual(self.h.calls, [('end', '2-1')])

    def test_no_early_failure_with_uncertain_replacement_or_real_return(self):
        for mode in ('service', 'lost-job', 'scan', 'different', 'free', 'stock', 'absent', 'same-token'):
            with self.subTest(mode=mode):
                self.old_timeout()
                self.query.return_value = None if mode == 'service' else 'reboot.target'
                deadline = self.h.now + 75
                self.stop()
                if mode == 'lost-job':
                    self.query.return_value = None
                elif mode == 'scan':
                    self.h.scan_failure = True
                elif mode == 'absent':
                    self.h.devices.clear()
                elif mode == 'stock':
                    self.h.devices['2-1'] = device('2-1', '100a', 6)
                elif mode == 'free':
                    self.h.devices['2-1'] = device('2-1', '109c', 5, None)
                elif mode in ('different', 'same-token'):
                    self.h.devices['2-1'] = device('2-1', '109c', 6 if mode == 'different' else 1)
                self.h.now += 1.1
                self.m.tick()
                self.assertIsNone(self.m.stop_result(deadline))
                if mode == 'stock':
                    self.m.tick()
                    self.h.now += 1.1
                    self.m.tick()
                    self.assertEqual(self.m.stop_result(deadline), 0)
                    self.assertTrue(self.m.returned())
                self.assertEqual(self.h.calls, [('end', '2-1')])

    def test_receiver_detach_does_not_authorize_replacement_or_foreign_binding(self):
        for pid, other in (('109c', '106b'), ('106b', '109c')):
            for change in (dict(driver='gs_native'), dict(driver='xpad'), dict(token='other'),
                           dict(pid=other), dict(parent='new-hub')):
                self.boot(pid=pid)
                self.service_stop()
                self.assertEqual(self.result(1.1), 0)
                self.h.devices['2-1'] = replace(self.h.devices['2-1'], **change)
                manager = s.Manager(self.h, lambda: self.h.now)
                manager.tick()
                manager.tick()
                self.assertEqual(manager.entries['2-1'].phase, 'blocked')
                self.assertEqual(len(self.h.calls), 2)
                with self.assertRaises(s.Unsafe):
                    manager.command('resume')

    def test_receiver_stop_never_retries_uncertain_detach(self):
        for pid, other in (('109c', '106b'), ('106b', '109c')):
            for mode in ('receipt', 'owner', 'job', 'write', 'race'):
                self.boot(pid=pid)
                self.service_stop(receipt=self.receipt().replace(pid, other) if mode == 'receipt' else None)
                old = self.h.detach_quiesced
                def race(d, tokens):
                    old(d, tokens)
                    self.h.devices[d.port] = replace(d, driver=None, token='other')
                detach = self.h.detach_quiesced = Mock(side_effect={'write': OSError('lost'), 'race': race}.get(mode, old))
                if mode == 'owner':
                    self.h.block.add('2-1')
                if mode == 'job':
                    self.query.side_effect = None
                    self.query.return_value = None
                self.assertIsNone(self.result(1.1))
                self.assertEqual(self.result(76), 1)
                self.assertEqual(detach.call_count, int(mode in ('write', 'race')))
                self.assertIn('2-1', self.h.saved['leases'])
                self.assertEqual(self.entry.phase, 'blocked')

    def paused_timeout(self, pid='106b', *, standby=True, via_stock=False, rc=0):
        self.boot(via_stock, standby, pid=pid)
        self.assertTrue(self.m.command('release')['paused'])
        self.m.tick()
        self.h.complete('end', rc=rc)
        self.m.tick()
        self.h.now += s.RETURN_SECONDS - .1
        self.m.tick()
        self.assertEqual(self.entry.phase, 'returning')
        self.h.now += .2
        self.m.tick()
        self.assertEqual(self.entry.phase, 'blocked')
        self.assertFalse(self.m.returned())
        self.assertEqual(self.h.calls, [('end', '2-1')])

    def test_expired_paused_return_exits_failed_only_for_stable_scoped_stop(self):
        for pid, action, standby, via_stock in product(('109c', '106b'),
                ('poweroff.target', 'reboot.target', 'stop', 'restart'), (True, False), (True, False)):
            with self.subTest(pid=pid, action=action, standby=standby, via_stock=via_stock):
                self.paused_timeout(pid, standby=standby, via_stock=via_stock)
                service = action in ('stop', 'restart')
                self.query.reset_mock()
                self.query.side_effect = lambda *, service_only=False: action if service_only == service else None
                saved = self.h.load()
                self.stop()
                self.assertIsNone(self.result(.9))
                self.assertEqual(self.result(.2), 1)
                self.assertEqual(self.query.call_count, 3 if service else 2)
                self.assertEqual(self.h.logs[-1][0], ('stop_blocked',))
                self.assertEqual(self.h.saved, saved)
                self.assertEqual(self.h.calls, [('end', '2-1')])
                self.assertFalse(self.m.returned())
                self.assertFalse(self.m.upgrade_ready())
                self.assertTrue(self.m.paused)
                self.assertEqual(self.entry.phase, 'blocked')
                self.assertFalse(self.m.shutdown_proofs)

    def test_106b_return_depends_on_actual_binding_not_historical_flags(self):
        for stock, pad, handover, outcome in product((False, True), (0, 1), (0, 1),
                                                     ('deadline', 'failed_end', 'returned')):
            with self.subTest(stock=stock, pad=pad, handover=handover, outcome=outcome):
                self.boot(stock, pid='106b', pad=pad, handover=handover)
                self.m.command('release')
                self.m.tick()
                self.h.complete('end', rc=int(outcome == 'failed_end'))
                self.m.tick()
                if outcome == 'returned':
                    self.h.devices['2-1'] = device('2-1', '100a', 8, 'xpad')
                    self.m.tick()
                    self.h.now += 1.1
                else:
                    self.h.now += s.RETURN_SECONDS + .1
                self.m.tick()
                row = self.m.command('status')
                claim = row['devices']['2-1']
                self.assertEqual(claim['origin_pid'], '100a' if stock else '106b')
                self.assertEqual(claim['end_confirmed'], outcome != 'failed_end')
                self.assertEqual(row['returned'], outcome == 'returned')
                self.assertEqual(row['return_state'], 'stock' if outcome == 'returned' else
                                 'recoverable' if outcome == 'deadline' else 'failed')
                self.assertTrue(row['paused'])
                if outcome != 'returned':
                    with self.assertRaises(s.Unsafe):
                        self.m.command('resume')
                    self.assertIn('2-1', self.h.saved['leases'])
                self.assertEqual(self.h.calls, [('end', '2-1')])

    def test_paused_deadline_reports_current_interface_and_end_separately_from_bootstrap(self):
        for standby, rc in product((True, False), (0, 1)):
            with self.subTest(standby=standby, rc=rc):
                self.paused_timeout(standby=standby, via_stock=True, rc=rc)
                phase = 'receiver_wait' if standby else 'active'
                logs = {args[0]: data for args, data in self.h.logs}
                self.assertEqual(logs['bootstrap_result']['origin_pid'], '100a')
                self.assertEqual(self.m.status()['return_state'], 'failed' if rc else 'recoverable')
                self.assertEqual(self.m.status()['devices']['2-1']['end_confirmed'], not rc)
                self.assertEqual(logs['return_end'], dict(port='2-1', origin_pid='100a',
                                 observed_driver='gs_native', observed_pid='106b', operation='end',
                                 end_succeeded=not rc, return_phase=phase))
                for detail in ('still 106b', 'IF0=gs_native', 'origin=100a', 'from=' + phase,
                               'END=unconfirmed' if rc else 'END=confirmed', '100a/xpad unconfirmed',
                               'Check USB ID'):
                    self.assertIn(detail, self.entry.error)
                if rc:
                    self.stop()
                    self.assertIsNone(self.result(1.1))
                    self.assertEqual(self.result(45), 1)

    def test_paused_failure_is_not_inherited_as_stop_proof_or_automatic_resume(self):
        self.paused_timeout()
        self.m = s.Manager(self.h, lambda: self.h.now)
        self.m.tick()
        self.assertEqual(self.h.logs[-1][0], ('pause_restored',))
        self.assertIn('Resume explicitly', self.h.logs[-1][1]['message'])
        with self.assertRaises(s.Unsafe):
            self.m.command('resume')
        self.stop()
        self.assertIsNone(self.result(1.1))
        self.assertEqual(self.m.entries['2-1'].phase, 'blocked')
        self.h.boot_id = 'next-boot'
        self.h.devices['2-1'] = device('2-1', '106b', 5)
        self.m = s.Manager(self.h, lambda: self.h.now)
        self.m.tick()
        self.assertTrue(self.m.paused)
        self.assertFalse(self.m.entries)
        self.assertFalse(self.m.leases)
        self.assertEqual(self.h.calls, [('end', '2-1')])
        self.assertEqual(sum(event == ('pause_restored',) for event, _ in self.h.logs), 2)
        self.m.command('resume')
        self.m.tick()
        self.assertEqual(self.h.calls[-2:], [('claim', '2-1'), ('bootstrap', '2-1')])

    def test_106b_on_xpad_at_deadline_is_neither_stock_nor_an_ended_native_binding(self):
        self.boot(standby=True, pid='106b')
        self.m.command('release')
        self.m.tick()
        self.h.complete('end')
        self.m.tick()
        self.h.devices['2-1'] = device('2-1', '106b', 8, 'xpad')
        self.h.now += 31
        self.m.tick()
        self.assertIn('still 106b, IF0=xpad', self.entry.error)
        self.assertIn('owner changed', self.entry.error)
        self.assertFalse(self.m.returned())
        self.stop()
        self.assertIsNone(self.result(1.1))
        self.assertEqual(self.result(45), 1)
        self.assertEqual(self.h.calls, [('end', '2-1')])

    def test_conflict_at_stop_or_interrupted_observation_before_stop_forfeits_short_path(self):
        for mode in ('guard', 'scan', 'binding'):
            with self.subTest(mode=mode):
                self.paused_timeout()
                if mode == 'guard':
                    self.h.control_busy.add('2-1')
                else:
                    self.h.scan_failure = mode == 'scan'
                    self.h.devices['2-1'] = replace(self.entry.device, driver='xpad')
                    self.m.tick()
                    self.h.scan_failure = False
                    self.h.devices['2-1'] = self.entry.device
                    self.m.tick()
                self.stop()
                self.h.control_busy.clear()
                self.assertIsNone(self.result(1.1))
                self.assertEqual(self.result(45), 1)
                self.assertEqual(self.entry.phase, 'blocked')
                self.assertEqual(self.h.calls, [('end', '2-1')])

    def test_paused_timeout_cannot_shorten_stop_after_conflict_or_change(self):
        for mode in ('sigint', 'no-job', 'changed-job', 'changed-service-job', 'scan', 'port-error',
                     'binding', 'instance', 'other', 'absent', 'new-port', 'unsafe', 'busy', 'guard-race',
                     'tokens', 'saved-proof', 'cleanup', 'unconfirmed-end', 'pending', 'retry', 'tmr'):
            with self.subTest(mode=mode):
                self.paused_timeout()
                if mode == 'changed-service-job':
                    self.query.side_effect = [None, 'restart', 'stop']
                else:
                    self.query.side_effect = None
                    self.query.return_value = None if mode == 'no-job' else 'reboot.target'
                self.stop(signal.SIGINT if mode == 'sigint' else signal.SIGTERM)
                self.assertIsNone(self.result(.2))
                if mode == 'changed-job':
                    self.query.return_value = 'poweroff.target'
                elif mode == 'scan':
                    self.h.scan_failure = True
                elif mode == 'port-error':
                    scan = s.Scan()
                    scan.update(self.h.devices)
                    scan.errors['2-1'] = 'incomplete'
                    self.h.scan = lambda: scan
                elif mode == 'binding':
                    self.h.devices['2-1'] = replace(self.entry.device, driver='xpad')
                elif mode == 'instance':
                    self.h.devices['2-1'] = replace(self.entry.device, token='other')
                elif mode == 'other':
                    self.h.devices['2-1'] = device('2-1', '109c', 5)
                elif mode == 'absent':
                    self.h.devices.clear()
                elif mode == 'new-port':
                    self.h.devices['2-2'] = device('2-2', '106b')
                elif mode == 'unsafe':
                    self.h.block.add('2-1')
                elif mode == 'busy':
                    self.h.control_busy.add('2-1')
                elif mode == 'guard-race':
                    self.h.guard = lambda d: self.h.devices.clear()
                elif mode == 'tokens':
                    self.entry.kernel_tokens[0] += 1
                elif mode == 'saved-proof':
                    self.m.leases['2-1']['end_succeeded'] = False
                elif mode == 'cleanup':
                    self.entry.cleanup_attempted = True
                elif mode == 'unconfirmed-end':
                    self.entry.end_succeeded = False
                elif mode == 'retry':
                    self.entry.status_conflict = 'busy'
                elif mode == 'pending':
                    self.entry.job = {'result': None}
                    self.entry.deadline = 100
                elif mode == 'tmr':
                    self.m.tmr = Mock(runs={'2-1': object()})
                self.assertIsNone(self.result(1.1))
                self.assertFalse(self.m.returned())
                self.assertTrue(self.m.paused)
                self.assertIn('2-1', self.m.leases)
                self.assertEqual(self.h.calls, [('end', '2-1')])
                self.assertIsNone(self.m.blocked_at_stop)

    def test_106b_late_stock_return_or_stable_absence_wins_before_early_failure(self):
        for stock in (False, True):
            self.paused_timeout()
            self.stop()
            self.assertIsNone(self.result(.2))
            if stock:
                self.h.devices['2-1'] = device('2-1', '100a', 8)
            else:
                self.h.devices.clear()
            self.assertIsNone(self.result(1.1))
            if not stock:
                self.assertIsNone(self.result(9.9))
                self.assertIsNone(self.result(.2))
            self.assertIsNone(self.result(.1))
            self.assertEqual(self.result(1.1), 0)
            self.assertTrue(self.m.paused)
            self.assertTrue(self.m.returned())
            self.assertFalse(self.m.leases)
            self.assertEqual(self.h.calls, [('end', '2-1')])
            self.assertEqual(self.m.recent_failures[-1]['resolution'],
                             'observed_100a_xpad' if stock else 'physically_absent')

    def test_receiver_service_stop_prefers_observed_stock_return(self):
        for pid in ('109c', '106b'):
            self.boot(pid=pid)
            self.service_stop()
            self.h.devices['2-1'] = device('2-1', '100a', 3)
            self.assertIsNone(self.result(.5))
            self.assertEqual(self.result(1.1), 0)
            self.assertTrue(self.m.returned())
            self.assertEqual(self.h.calls, [('shutdown-end', '2-1')])

    def test_receiver_pause_remove_and_unverified_sigterm_require_real_stock(self):
        for pid in ('109c', '106b'):
            for pause in (True, False):
                self.boot(pid=pid)
                self.query.return_value = None
                if pause:
                    self.m.command('release')
                self.stop()
                self.h.complete('end')
                self.assertIsNone(self.result(.1))
                self.assertEqual(self.result(76), 1)
                self.assertIn(f'still {pid}', self.entry.error)
                self.assertFalse(self.m.returned())
                self.assertEqual(self.h.calls, [('end', '2-1')])

    def test_106b_host_pins_product_for_shutdown(self):
        host = s.Host('/offline/client', '/unused')
        d = device(pid='106b', driver='gs_native')
        with (patch.object(host, 'guard'), patch.object(subprocess, 'Popen') as popen,
              patch.object(s.os, 'set_blocking')):
            host.start('shutdown-end', d, [12, 34])
            self.assertEqual(popen.call_args.args[0][-6:], [
                '--expect-port', '12', '--expect-instance', '34', '--expect-pid', '106b'])

    def test_host_passes_both_exact_tokens_without_shell(self):
        host = s.Host('/offline/client', '/unused')
        d = device(pid='109c', driver='gs_native')
        with patch.object(host, 'guard'), patch.object(subprocess, 'Popen') as popen, \
                patch.object(s.os, 'set_blocking'):
            host.start('shutdown-end', d, [12, 34])
            self.assertEqual(popen.call_args.args[0], [
                '/offline/client', 'shutdown-end', d.node, '--expect-port', '12',
                '--expect-instance', '34'])
            with self.assertRaises(s.Unsafe):
                host.start('shutdown-end', d, None)
            popen.assert_called_once()


if __name__ == '__main__':
    unittest.main()
