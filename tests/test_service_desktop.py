#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Read-only public display, with a fake receiver, virtual clock and private tmpdir."""
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import test_receiver_wait as standby
import test_service_manager as fixture

s = fixture.service


class ServiceDesktop(unittest.TestCase):
    def setUp(self):
        self.wait = standby.ReceiverWait()
        self.device = self.wait.boot('106b')
        self.host = self.wait.h
        self.manager = self.wait.m

    def phase(self, phase):
        before = self.host.load()
        calls = self.host.calls[:]
        result = s.desktop_status(self.manager)
        self.assertEqual(result['phase'], phase)
        self.assertEqual(self.host.saved, before)
        self.assertEqual(calls, self.host.calls)
        return result

    def expire(self):
        self.manager.command('release')
        self.wait.tick()
        self.host.complete('end')
        self.wait.tick()
        self.assertEqual(self.phase('returning')['remaining'], 30)
        self.host.now += 30.1
        self.wait.tick()
        self.assertTrue(self.phase('blocked')['paused'])

    def test_sunset_standby_wake_release_and_pause(self):
        self.device = self.wait.boot('0924')
        self.host, self.manager = self.wait.h, self.wait.m
        self.assertEqual(self.phase('receiver_wait')['pid'], '0924')
        self.host.attest[self.device.port] = (0, fixture.proof(self.device))
        self.wait.poll()
        self.assertEqual(self.phase('active')['pid'], '0924')
        self.manager.command('release')
        self.wait.tick()
        self.host.complete('end')
        self.wait.tick(3)
        self.host.now += 1.1
        self.wait.tick()
        self.assertTrue(self.phase('paused')['paused'])
        self.assertEqual(self.host.devices[self.device.port].driver, 'xpad')
        self.assertEqual(self.host.devices[self.device.port].pid, '0924')

    def test_wait_becomes_active_even_with_historical_wait_record(self):
        self.assertEqual(self.phase('receiver_wait')['pid'], '106b')
        self.host.attest[self.device.port] = (0, fixture.proof(self.device).replace('pad=1', 'pad=0'))
        self.wait.poll()
        self.phase('active')
        entry = self.manager.entries[self.device.port]
        self.assertEqual(entry.bootstrap_diagnostic['reported_kernel_status']['state'], 9)
        entry.status_conflict = 'unknown reader'
        self.phase('unknown')

    def test_block_wins_over_pause_and_xpad_on_native_id(self):
        self.expire()
        d = self.device
        self.host.devices[d.port] = fixture.device(d.port, '106b', 8, 'xpad')
        self.wait.tick()
        self.assertEqual(self.phase('blocked')['driver'], 'xpad')
        self.assertFalse(self.manager.returned())
        self.host.devices[d.port] = fixture.device(d.port, '100a', 9, 'xpad')
        self.wait.tick()
        self.host.now += 1.1
        self.wait.tick()
        self.phase('paused')

    def test_direct_timeout_survives_restart_as_advice_only(self):
        self.expire()
        port = self.device.port
        self.assertIn('Already native at claim', self.manager.entries[port].error)
        calls = self.host.calls[:]
        self.manager = s.Manager(self.host, lambda: self.host.now)
        self.manager.tick()
        row = self.manager.command('status')
        self.assertEqual(row['return_state'], 'native')
        self.assertFalse(row['returned'])
        device = row['devices'][port]
        self.assertEqual((device['origin_pid'], device['claim_reason'], device['claim_driver']),
                         ('106b', 'service_start', 'free'))
        self.assertTrue(device['end_confirmed'])
        self.assertIsNone(self.manager.entries[port].paused_timeout)
        with self.assertRaises(s.Unsafe):
            self.manager.command('resume')
        self.assertEqual(self.host.calls, calls)
        self.assertIn(port, self.host.saved['leases'])
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'status'
            with patch.object(s.time, 'clock_gettime_ns', return_value=100):
                s.DesktopStatus(path).publish(self.manager)
            self.assertEqual(json.loads(path.read_bytes()),
                             dict(schema=2, daemon=os.getpid(), stamp=100, phase='blocked',
                                  paused=True, pid='106b', driver='gs_native', remaining=0,
                                  return_state='native'))

    def test_absence_and_later_xbox_observation_do_not_rewrite_the_same_failure(self):
        self.expire()
        calls = self.host.calls[:]
        self.host.devices.clear()
        self.wait.tick()
        self.host.now += 9
        self.wait.tick()
        self.assertNotIn('return_state', self.phase('blocked'))
        self.host.scan_failure = True
        self.host.now += 2
        self.wait.tick()
        self.phase('unknown')
        self.host.scan_failure = False
        self.wait.tick()
        self.host.now += 9
        self.wait.tick()
        self.phase('blocked')
        self.host.now += 1.1
        self.wait.tick(2)  # Absence released the lease. Start the normal return guard.
        self.phase('returning')
        self.host.now += 1.1
        self.wait.tick(2)
        self.assertEqual(self.phase('paused')['return_state'], 'absent')
        self.assertTrue(self.manager.returned())
        port = self.device.port
        self.assertFalse(self.manager.entries or self.manager.leases)
        for n, (pid, driver, state) in enumerate((('106b', None, 'native'),
                                                  ('106b', 'xpad', 'native'),
                                                  ('100a', 'xpad', 'stock')), 7):
            self.host.devices[port] = fixture.device(port, pid, n, driver)
            self.wait.tick()
            self.assertEqual(self.phase('paused')['return_state'], state)
            self.assertEqual(self.manager.recent_failures[-1]['resolution'], 'physically_absent')
            self.assertEqual(self.host.calls, calls)
        self.manager.command('resume')
        self.wait.tick()
        claim = self.manager.status()['devices'][port]
        self.assertEqual((claim['origin_pid'], claim['claim_driver'], claim['claim_reason']),
                         ('100a', 'xpad', 'resume'))

    def test_unrelated_or_ambiguous_evidence_never_reports_stock(self):
        self.expire()
        self.host.devices[self.device.port] = fixture.device(self.device.port, '106b', 8, 'xpad')
        self.wait.tick()
        self.assertEqual(self.phase('blocked')['return_state'], 'failed')
        self.host.devices['2-1'] = fixture.device('2-1', '100a', 9)
        self.wait.tick()
        self.assertNotIn('return_state', self.phase('unknown'))
        self.host.devices[self.device.port] = fixture.device(self.device.port, '100a', 10)
        self.wait.tick()
        self.host.now += 2
        self.wait.tick(2)
        self.assertNotIn('return_state', self.phase('paused'))

    def test_legacy_or_corrupt_hints_do_not_invent_direct_return_proof(self):
        self.expire()
        record = self.host.saved['leases'][self.device.port]
        del record['direct_timeout']
        del record['claim_driver']
        record['claim_reason'] = 'untrusted text'
        self.manager = s.Manager(self.host, lambda: self.host.now)
        self.manager.tick()
        self.assertEqual(self.phase('blocked')['return_state'], 'failed')
        device = self.manager.status()['devices'][self.device.port]
        self.assertEqual((device['claim_reason'], device['claim_driver']), ('unknown', 'unknown'))
        with self.assertRaises(s.Unsafe):
            self.manager.command('resume')

    def test_replacement_is_never_named_as_a_receiver_to_unplug(self):
        for pid, driver in (('109c', 'xpad'), ('105e', 'gs_native'), ('106b', 'gs_native'), ('0924', 'xpad')):
            with self.subTest(pid=pid, driver=driver):
                self.setUp()
                self.expire()
                d = self.device
                self.host.devices[d.port] = fixture.device(d.port, pid, 88, driver)
                self.wait.tick()
                self.assertEqual(self.phase('unknown')['pid'], '')

    def test_returned_device_removed_briefly_is_not_ready_for_resume(self):
        self.expire()
        d = self.device
        self.host.devices[d.port] = fixture.device(d.port, '100a', 9, 'xpad')
        self.wait.tick()
        self.host.now += 1.1
        self.wait.tick()
        self.phase('paused')
        self.host.devices.clear()
        self.wait.tick()
        self.assertIn(d.port, self.manager.entries)
        self.phase('returning')
        self.host.now += 10.1
        self.wait.tick()
        self.assertFalse(self.manager.entries)
        self.phase('paused')

    def test_pause_survives_reboot_and_history_does_not_authorize_resume(self):
        self.expire()
        self.host.boot_id = 'next-boot'
        self.host.devices.clear()
        self.manager = s.Manager(self.host, lambda: self.host.now)
        self.manager.tick()
        self.phase('unknown')
        self.host.now += 2
        self.manager.tick()
        self.assertTrue(self.manager.recent_failures)
        self.assertFalse(self.manager.entries)
        self.phase('paused')
        self.host.devices[self.device.port] = self.device
        self.manager.tick()
        self.phase('unknown')

    def test_incomplete_scan_and_maintenance_never_report_ready(self):
        self.manager.scan_error = 'scan failed'
        self.phase('unknown')
        self.manager.scan_error = ''
        self.manager.port_errors[self.device.port] = 'unavailable'
        self.phase('unknown')
        self.manager.port_errors.clear()
        self.manager.upgrade_targets = {}
        self.phase('unknown')

    def test_heartbeat_redaction_and_cleanup(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(s.time, 'clock_gettime_ns', return_value=100) as now:
            path = Path(tmp) / 'status'
            status = s.DesktopStatus(path)
            status.publish(self.manager)
            row = json.loads(path.read_bytes())
            self.assertEqual(row, dict(schema=1, daemon=os.getpid(), stamp=100, phase='receiver_wait',
                                       paused=False, pid='106b', driver='gs_native', remaining=0))
            self.assertEqual(path.stat().st_mode & 0o777, 0o644)
            now.return_value += 300000000
            status.publish(self.manager)
            self.assertEqual(json.loads(path.read_bytes()), row)
            now.return_value += 1000000000
            status.publish(self.manager)
            self.assertEqual(json.loads(path.read_bytes())['stamp'], now.return_value)
            self.manager.scan_error = 'private text'
            status.publish(self.manager)
            self.assertEqual(json.loads(path.read_bytes())['phase'], 'unknown')
            self.assertNotIn('private', path.read_text())
            status.close()
            self.assertEqual(list(path.parent.iterdir()), [])

    def test_display_write_failure_does_not_abort_usb_management(self):
        with tempfile.TemporaryDirectory() as tmp:
            status = s.DesktopStatus(Path(tmp) / 'status')
            with patch.object(s.os, 'replace', side_effect=PermissionError):
                status.publish(self.manager)
                status.publish(self.manager)
            self.assertEqual(list(Path(tmp).iterdir()), [])
            self.assertEqual(sum(log == ('desktop_status_unavailable',) for log, _ in self.host.logs), 1)
            self.phase('receiver_wait')


if __name__ == '__main__':
    unittest.main()
