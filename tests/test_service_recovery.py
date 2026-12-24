#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""In-memory USB, service lease and virtual-clock tests. No host actions."""
from dataclasses import replace
from itertools import product
from unittest.mock import patch
import unittest

import test_input_publication as inputs
import test_receiver_wait as standby
import test_service_manager as f

s = f.service


class Recover(unittest.TestCase):
    def prepare(self, pid='109c', owner='xpad', rc=0, publication=False):
        if publication:
            self.h = inputs.FeatureHost()
            self.h.readiness_enabled = False
            self.h.devices.clear()
            d = f.device(pid=pid, driver=owner)
            self.h.devices[d.port] = d
        else:
            self.h = f.Fake([f.device(pid=pid, driver=owner)])
        self.m = s.Manager(self.h, lambda: self.h.now)
        self.m.tick()
        self.d, = self.h.devices.values()
        self.port = self.d.port
        proof = f.proof(self.d).replace('handover=1', 'handover=0').replace('pad=1', 'pad=0')
        self.h.attest[self.port] = (0, proof)
        self.h.complete('bootstrap', output=proof)
        self.m.tick()
        self.m.tick()
        self.assertEqual(self.m.entries[self.port].phase, 'active')
        self.m.command('release')
        self.m.tick()
        self.h.complete('end', rc=rc)
        self.m.tick()
        self.assertIsNone(self.m.recovery_candidate())
        self.h.now += 30.1
        self.m.tick()
        self.assertTrue(self.m.paused)
        self.assertFalse(self.m.returned())
        self.assertEqual(self.m.status()['return_state'], 'failed' if rc else 'recoverable')
        self.before = self.h.calls[:]

    def reconnect(self):
        row = self.m.command('recover')
        self.assertEqual(row['devices'][self.port]['claim_reason'], 'recover')
        self.assertEqual(row['devices'][self.port]['phase'], 'bootstrapping')
        self.assertTrue(self.h.saved['paused'])
        self.assertEqual(self.h.calls[len(self.before):], [
            ('release_upgrade_' + self.d.pid, self.port), ('claim', self.port), ('bootstrap', self.port)])
        for cmd in ('recover', 'release', 'resume', 'release-upgrade'):
            with self.assertRaises(s.Unsafe):
                self.m.command(cmd)

    def complete(self, waiting=False, new=True):
        proof = (standby.waiting if waiting else f.proof)(self.d)
        if new:
            proof = proof.replace('instance_token=1', 'instance_token=1234')
        self.h.attest[self.port] = (0, proof)
        self.h.complete('bootstrap', output=proof)
        self.m.tick()
        self.m.tick()

    def test_explicit_native_reconnect_preserves_failure_and_budget(self):
        for pid, owner, waiting in product(('109c', '106b'), ('xpad', None), (False, True)):
            with self.subTest(pid=pid, owner=owner, waiting=waiting):
                self.prepare(pid, owner)
                original = self.h.load()['recent_failures']
                self.reconnect()
                self.complete(waiting)
                row = self.m.status()
                self.assertEqual(self.d, self.h.devices[self.port])
                self.assertFalse(row['paused'] or row['returned'] or row['return_state'])
                self.assertFalse(self.h.saved['paused'])
                self.assertEqual(self.h.saved['recent_failures'], original)
                self.assertEqual(len(self.h.saved['budgets'][self.port]), 2)
                self.assertEqual(self.h.saved['leases'][self.port]['kernel_tokens'][1], 1234)
                self.assertEqual(row['devices'][self.port]['phase'], 'receiver_wait' if waiting else 'active')
                self.assertEqual(self.h.calls.count(('end', self.port)), 1)
                with self.assertRaises(s.Unsafe):
                    self.m.command('recover')

    def test_bad_preconditions_cannot_authorize_detach(self):
        for fault in ('uncertain_end', 'disk', 'boot', 'budget', 'scan', 'driver', 'parent', 'port',
                      'foreign', 'multiple', 'restart', 'token', 'tmr', 'monitor', 'stopping'):
            with self.subTest(fault=fault):
                self.prepare(rc=int(fault == 'uncertain_end'))
                h, m, p = self.h, self.m, self.port
                if fault == 'disk': h.saved['leases'][p]['end_succeeded'] = False
                if fault == 'boot': h.boot_id = 'unrelated'
                if fault == 'budget': m.budgets[p].extend([1, 2])
                if fault == 'scan': h.scan_failure = True
                if fault == 'driver': h.devices[p] = replace(self.d, driver='xpad')
                if fault == 'parent': h.devices[p] = replace(self.d, parent='changed')
                if fault == 'port': h.devices[p] = replace(self.d, token='other')
                if fault == 'foreign': h.block.add(p)
                if fault == 'multiple': h.devices['8-2'] = f.device(port='8-2')
                if fault == 'restart': m = s.Manager(h, lambda: h.now); m.tick()
                if fault == 'token': m.entries[p].kernel_tokens = [2, 5]
                if fault == 'tmr': m.tmr.runs[p] = object()
                if fault == 'monitor': h.input_error = 'unavailable'
                if fault == 'stopping': m.stopping = True
                with self.assertRaises(s.Unsafe):
                    m.command('recover')
                self.assertEqual(h.calls, self.before)
                self.assertTrue(m.paused and h.saved['paused'] and p in m.leases)

    def test_no_retry_after_failed_or_racing_detach_or_claim(self):
        for step in ('save', 'detach', 'free', 'claim', 'changed', 'lost_reply'):
            with self.subTest(step=step):
                self.prepare()
                h, m, p = self.h, self.m, self.port
                detach = h.detach_quiesced

                def race(d, tokens):
                    detach(d, tokens)
                    if step == 'free':
                        h.devices[p] = replace(d, driver='xpad')
                    elif step == 'lost_reply':
                        raise OSError('unknown completion')

                h.detach_quiesced = race
                if step == 'save': h.save = lambda _: self.fail_write()
                if step == 'detach': h.detach_quiesced = lambda *_: self.fail_write()
                if step == 'claim': h.claim = lambda _: self.fail_write()
                if step == 'changed': h.race = lambda d: h.devices.update({p: replace(d, token='new')})
                with self.assertRaises((s.Unsafe, OSError)):
                    m.command('recover')
                calls = h.calls[:]
                self.assertTrue(m.paused and h.saved['paused'])
                self.assertIn(p, h.saved['leases'])
                self.assertEqual(calls.count(('bootstrap', p)), 1)
                if step == 'save':
                    self.assertEqual(calls, self.before)
                with self.assertRaises(s.Unsafe):
                    m.command('recover')
                self.assertEqual(h.calls, calls)

    @staticmethod
    def fail_write():
        raise OSError('write failed')

    def test_daemon_loss_does_not_repeat_recovery(self):
        self.prepare()
        self.reconnect()
        self.m = s.Manager(self.h, lambda: self.h.now)
        self.m.tick()
        self.assertTrue(self.m.paused)
        self.assertIsNone(self.m.recovery_candidate())
        with self.assertRaises(s.Unsafe):
            self.m.command('recover')
        self.assertEqual(self.h.calls.count(('bootstrap', self.port)), 2)

    def test_cancel_or_restart_never_reuses_previous_binding_for_cleanup(self):
        for restart in (False, True):
            with self.subTest(restart=restart):
                self.prepare()
                self.reconnect()
                self.h.complete('bootstrap', output=f.proof(self.d))
                if restart:
                    self.m = s.Manager(self.h, lambda: self.h.now)
                else:
                    self.h.devices['6-7'] = f.device(port='6-7')
                for _ in range(5):
                    self.m.tick()
                self.assertEqual(self.h.calls.count(('end', self.port)), 1)
                self.assertTrue(self.m.paused and self.h.saved['paused'])
                self.assertEqual(self.m.entries[self.port].phase, 'blocked')
                self.assertFalse(self.m.returned())

    def test_failed_proof_or_replacement_reinstates_pause(self):
        for cause in ('stale', 'missing', 'changed', 'timeout', 'scan', 'attestation', 'foreign'):
            with self.subTest(cause=cause):
                self.prepare()
                self.reconnect()
                h, m, p = self.h, self.m, self.port
                if cause == 'stale': self.complete(new=False)
                if cause == 'missing': h.complete('bootstrap', output='')
                if cause == 'changed': h.devices[p] = replace(self.d, token='new')
                if cause == 'timeout': h.now += 61
                if cause == 'scan': h.scan_failure = True
                if cause == 'attestation':
                    h.complete('bootstrap', output=f.proof(self.d).replace('instance_token=1','instance_token=1234'))
                if cause == 'foreign': h.devices['6-7'] = f.device(port='6-7')
                m.tick()
                m.tick()
                self.assertIsNone(m.recovery)
                self.assertTrue(m.paused and h.saved['paused'])
                self.assertFalse(m.returned())
                self.assertIsNone(m.recovery_candidate())
                self.assertEqual(h.calls.count(('bootstrap', p)), 2)
                self.assertNotIn(('claim', '6-7'), h.calls)

    def test_persistent_pause_until_input_publication(self):
        self.prepare(publication=True)
        self.reconnect()
        self.h.readiness_enabled = True
        proof = f.proof(self.d).replace('instance_token=1', 'instance_token=1234')
        with patch.object(inputs, 'proof', return_value=proof):
            self.complete()
            self.m.tick()
            self.assertEqual(self.m.entries[self.port].phase, 'awaiting_sensor')
            self.assertTrue(self.h.saved['paused'])
            self.h.processed = self.h.readable = True
            for _ in range(2):
                self.m.tick()
            self.assertTrue(self.h.published)
            self.assertIsNone(self.m.recovery)
            self.assertFalse(self.m.paused or self.h.saved['paused'] or self.m.returned())


if __name__ == '__main__':
    unittest.main()
