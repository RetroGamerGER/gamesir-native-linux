#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Separate system shutdown from service lifecycle, with fake time and USB."""
from dataclasses import replace
import signal
import subprocess
import unittest
from unittest.mock import Mock, patch

import test_service_manager as fixture
from test_receiver_wait import waiting

s, device = fixture.service, fixture.device
JOBS = (b' 17 gamesir-native.service stop running\n'
        b' 42 shutdown.target start waiting\n'
        b' 13 poweroff.target start waiting\n')


class SystemTransaction(unittest.TestCase):
    def detect(self, state=b'stopping\n', jobs=JOBS):
        answers = [v if isinstance(v, Exception) else Mock(stdout=v) for v in (state, jobs)]
        with patch.object(s.subprocess, 'run', side_effect=answers) as run:
            result = s.system_shutdown_target()
        for call in run.call_args_list:
            self.assertEqual(call.args[0][:2], ['/usr/bin/systemctl', '--system'])
            self.assertTrue(call.kwargs['check'])
            self.assertEqual(call.kwargs['timeout'], 1)
        return result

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

    def boot(self, via_stock=False, standby=False, count=1):
        self.h = fixture.Fake([device(port=f'2-{i+1}', pid='100a' if via_stock else '109c')
                               for i in range(count)])
        self.m = s.Manager(self.h, lambda: self.h.now)
        self.m.tick()
        if via_stock:
            self.m.tick()
        for port, old in self.h.devices.items():
            current = device(port, '109c', 2, 'gs_native') if via_stock else old
            self.h.devices[port] = current
            proof = waiting(current) if standby else fixture.proof(current)
            self.h.attest[port] = (0, proof)
            self.h.complete('bootstrap', port, output=proof)
        self.m.tick()
        self.m.tick()
        self.entry = self.m.entries['2-1']
        self.assertEqual(self.entry.phase, 'receiver_wait' if standby else 'active')
        self.h.calls.clear()

    def receipt(self, port='2-1'):
        pt, it = self.m.entries[port].kernel_tokens
        return f'shutdown-quiesced pid=109c port_token={pt} instance_token={it}\n'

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
