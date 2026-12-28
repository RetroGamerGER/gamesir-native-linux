#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Exercise the configuration window against the real manager on a fake host."""
from dataclasses import replace
from itertools import product
from pathlib import Path
import sys
import unittest

import test_service_pause as pause

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools/control_center'))
import g7_device as usb

s = pause.s


class ConfigurationHandoff(unittest.TestCase):
    def paused(self, pid, stock=False):
        p = pause.Pause()
        p.boot(pid, stock=stock)
        p.end()
        p.finish()
        self.assertTrue(p.m.returned() and p.m.confirmed_xpad(p.p))
        self.assertEqual(p.h.devices[p.p], replace(p.d, driver='xpad'))
        return p

    def test_only_stable_original_xpad_permits_explicit_resume(self):
        self.assertEqual(usb.RECEIVER, {'109c', '106b'})
        for pid, stock in product(sorted(usb.RECEIVER), (False, True)):
            with self.subTest(pid=pid, stock=stock):
                p = self.paused(pid, stock)
                h, m, port = p.h, p.m, p.p
                device = h.devices[port]
                info = dict(kind='receiver', pid=pid)
                self.assertTrue(usb.matches_status(info, s.desktop_status(m)))
                before, saved = h.calls[:], h.load()
                self.assertIn(port, saved['paused_xpad'])

                h.block.add(port)  # External configuration handle is open.
                h.devices[port] = replace(device, driver='usbfs')
                with self.assertRaises(s.Unsafe):
                    m.command('resume')  # Even before the next manager tick.
                for elapsed in (0, 5):
                    p.tick(elapsed)
                    status = s.desktop_status(m)
                    self.assertEqual(status, dict(phase='unknown', paused=True,
                                                 pid='', driver='', remaining=0))
                    self.assertFalse(usb.matches_status(info, status))
                    self.assertTrue(usb.matches_status(info, status, claimed=True))
                    self.assertFalse(m.returned() or m.confirmed_xpad(port))
                    with self.assertRaises(s.Unsafe):
                        m.command('resume')

                # RELEASEINTERFACE and CONNECT are separate operations.
                h.devices[port] = replace(device, driver=None)
                p.tick()
                with self.assertRaises(s.Unsafe):
                    m.command('resume')
                h.devices[port] = device
                h.block.remove(port)
                p.tick()
                self.assertFalse(m.returned())
                with self.assertRaises(s.Unsafe):
                    m.command('resume')
                p.tick(1.1)
                self.assertTrue(m.returned() and m.confirmed_xpad(port))
                self.assertTrue(usb.matches_status(info, s.desktop_status(m)))
                self.assertEqual(h.load(), saved)
                self.assertEqual(h.calls, before)

                self.assertFalse(m.command('resume')['paused'])
                p.tick()
                self.assertEqual(h.calls[len(before):], [('claim', port), ('bootstrap', port)])
                h.complete('bootstrap', output=pause.f.proof(p.d))
                p.tick()
                p.tick()
                self.assertEqual(m.entries[port].phase, 'active')

    def test_replacement_does_not_inherit_return_proof(self):
        for pid in sorted(usb.RECEIVER):
            with self.subTest(pid=pid):
                p = self.paused(pid)
                h, m, port = p.h, p.m, p.p
                before, saved = h.calls[:], h.load()
                h.devices[port] = replace(h.devices[port], driver='usbfs')
                p.tick()
                h.devices[port] = pause.f.device(pid=pid, generation=2)
                p.tick()
                p.tick(1.1)
                self.assertFalse(m.returned() or m.confirmed_xpad(port))
                with self.assertRaises(s.Unsafe):
                    m.command('resume')
                self.assertEqual(h.load(), saved)
                self.assertEqual(h.calls, before)

    def test_other_receivers_lack_resume_interlock_so_require_a_cable(self):
        for pid, handle_open in product(('105e', '10bb', '10a8', '1004'), (False, True)):
            with self.subTest(pid=pid, handle_open=handle_open):
                self.assertIn(pid, usb.CABLE_ONLY)
                self.assertNotIn(pid, usb.RECEIVER)
                p = self.paused(pid)
                h, m, port = p.h, p.m, p.p
                self.assertFalse(h.saved.get('paused_xpad'))
                device, before = h.devices[port], h.calls[:]
                h.block.add(port)
                h.devices[port] = replace(device, driver='usbfs')
                p.tick()
                self.assertFalse(m.returned() or m.confirmed_xpad(port))
                self.assertEqual(s.desktop_status(m)['phase'], 'unknown')
                self.assertFalse(m.command('resume')['paused'])
                p.tick()
                self.assertEqual(h.calls, before)

                # A concurrent resume can race the application's xpad rebind.
                h.devices[port] = replace(device, driver=None)
                if not handle_open:
                    h.block.remove(port)
                p.tick()
                if handle_open:
                    self.assertEqual(m.entries[port].phase, 'failed')
                    self.assertTrue(m.entries[port].acquisition_failure)
                    self.assertEqual(h.calls, before)
                else:
                    self.assertEqual(h.calls[len(before):], [('claim', port), ('bootstrap', port)])


if __name__ == '__main__':
    unittest.main()
