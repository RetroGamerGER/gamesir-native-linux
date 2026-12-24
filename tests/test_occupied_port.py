#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Physical presence at a managed port, using only fake USB metadata and time."""
import unittest

import test_service_manager as fixture


s = fixture.service


class OccupiedPort(unittest.TestCase):
    def setUp(self):
        self.tree = fixture.Adapter()
        self.tree.setUp()
        self.addCleanup(self.tree.tearDown)
        policy = fixture.Policy()
        self.entry = policy.direct_boot('109c')
        self.host, self.manager = policy.host, policy.manager
        self.port = self.entry.device.port
        self.manager.command('release')
        self.tick()
        self.host.complete('end')
        self.tick()
        self.tick(s.RETURN_SECONDS + 1)
        self.assertEqual(self.entry.phase, 'blocked')
        self.assertIsNotNone(self.entry.paused_timeout)
        self.calls = self.host.calls[:]
        self.host.scan = self.tree.host.scan

    def tick(self, elapsed=0):
        self.host.now += elapsed
        self.manager.tick()

    def occupy(self, port, pid='0575', vendor='3537'):
        path = self.tree.sysfs / 'bus/usb/devices' / port
        path.mkdir()
        (path / 'idVendor').write_text(vendor)
        (path / 'idProduct').write_text(pid)
        return path

    def test_unsupported_pid_or_unrelated_replacement_never_means_absent(self):
        path = self.occupy(self.port)
        for vendor, product in [('3537', '0575'), ('3537', '1022'), ('3537', 'ffff'), ('045e', '100a')]:
            with self.subTest(vendor=vendor, product=product):
                (path / 'idVendor').write_text(vendor)
                (path / 'idProduct').write_text(product)
                scan = self.host.scan()
                self.assertFalse(scan)
                self.assertFalse(scan.errors)
                self.assertEqual(scan.unmanaged, {self.port})
                self.tick()
                self.tick(12)
                self.tick(2)
                status = self.manager.status()
                self.assertIn(self.port, status['port_errors'])
                self.assertFalse(status['returned'])
                self.assertIsNone(status['devices'][self.port]['present'])
                self.assertEqual(s.desktop_status(self.manager)['phase'], 'unknown')
                self.assertIn(self.port, self.host.saved['leases'])
                self.assertIsNone(self.entry.absent_since)
                self.assertIsNone(self.entry.paused_timeout)
                with self.assertRaises(s.Unsafe):
                    self.manager.command('resume')
                self.assertEqual(self.host.calls, self.calls)

    def test_occupied_interval_restarts_absence_guard_other_ports_are_ignored(self):
        self.occupy('1-1', '1022')
        self.tick()
        self.tick(9)
        self.assertFalse(self.manager.port_errors)
        path = self.occupy(self.port)
        self.tick(2)
        self.assertIsNone(self.entry.absent_since)
        path.rename(path.with_name('1-2'))
        self.tick(20)
        self.assertFalse(self.manager.port_errors)
        self.tick(9)
        self.assertIn(self.port, self.manager.leases)
        self.tick(1)
        self.tick()
        self.tick(1.1)
        self.assertTrue(self.manager.returned())
        self.assertEqual(s.desktop_status(self.manager)['return_state'], 'absent')
        self.assertEqual(self.host.calls, self.calls)

    def test_unsupported_replug_invalidates_removed_hint_only_on_the_same_port(self):
        self.tick()
        self.tick(10)
        self.tick()
        self.tick(1.1)
        self.assertEqual(s.desktop_status(self.manager)['return_state'], 'absent')
        path = self.occupy('1-1')
        self.tick()
        self.assertEqual(s.desktop_status(self.manager)['return_state'], 'absent')
        path.rename(path.with_name(self.port))
        self.tick()
        row = s.desktop_status(self.manager)
        self.assertEqual(row['phase'], 'paused')
        self.assertNotIn('return_state', row)
        self.assertEqual(self.host.calls, self.calls)

    def test_late_stock_requires_original_parent(self):
        path = self.occupy(self.port)
        self.tick()
        path.rename(path.with_name('1-2'))
        self.tree.fixture(self.port, '100a')
        # A complete 100a device under a different hub is still a replacement.
        self.tick()
        self.tick(2)
        self.assertFalse(self.manager.returned())
        self.assertIn(self.port, self.manager.leases)
        self.assertEqual(self.host.calls, self.calls)

    def test_blocked_return_allows_later_stock_observation_without_new_end(self):
        path = self.occupy(self.port, '1022')
        self.tick()
        self.tick(12)
        self.assertIn(self.port, self.manager.port_errors)
        path.rename(path.with_name('1-2'))
        self.host.scan = lambda: {self.port: fixture.device(self.port, '100a', 3, 'xpad')}
        self.tick()
        self.tick()
        self.tick(1.1)
        self.assertFalse(self.manager.port_errors)
        self.assertTrue(self.manager.returned())
        self.assertEqual(s.desktop_status(self.manager)['return_state'], 'stock')
        self.assertEqual(self.host.calls, self.calls)

    def test_later_scan_in_same_tick_invalidates_old_confirmation(self):
        self.occupy(self.port)
        self.manager.merge_scan_errors(self.host.scan())
        self.assertIn(self.port, self.manager.port_errors)
        self.assertIsNone(self.entry.paused_timeout)
        self.assertFalse(self.manager.returned())
        self.assertEqual(self.host.calls, self.calls)


if __name__ == '__main__':
    unittest.main()
