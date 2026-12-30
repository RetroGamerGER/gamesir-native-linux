#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Unprivileged read-only status, using real serialized data and a synthetic system."""
import json
import os
from pathlib import Path
import stat
import tempfile
import unittest
from unittest.mock import Mock, patch

import test_desktop_plan as plan
import test_receiver_wait as standby

client, d, service = plan.client, plan.d, standby.s


class DesktopStatus(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / 'status'
        self.wait = standby.ReceiverWait()
        self.device = self.wait.boot('106b')
        self.host, self.manager = self.wait.h, self.wait.m
        self.writer = service.DesktopStatus(self.path)
        self.unit = dict(ActiveState='active', UnitFileState='enabled', MainPID=str(os.getpid()))
        self.info = Mock(st_mode=stat.S_IFREG | 0o644, st_uid=0, st_gid=0, st_nlink=1)
        self.now = 10_000_000_000
        self.clock = self.enterContext(patch.object(client.time, 'clock_gettime_ns', return_value=self.now))
        self.enterContext(patch('desktop_runtime._service', return_value=self.unit))
        self.protected = self.enterContext(patch.object(client, 'protected', return_value=self.path))
        self.writer.publish(self.manager)
        self.row = json.loads(self.path.read_bytes())
        self.public = plan.snapshot(d.TARGET, state='waiting')
        self.payload = Mock(spec=['invoke'])
        self.app = client.DesktopController(self.payload, inspect=lambda uid: self.public,
                                            status_reader=self.read, uid=1000)

    def read(self, state='waiting'):
        with patch.object(client.os, 'fstat', return_value=self.info):
            return client.read_manager_status(state)

    def show(self, phase, result=None):
        self.writer.publish(self.manager)
        data = self.app.inspect()
        self.assertEqual(data['manager']['phase'], phase)
        keys = {'phase', 'paused', 'pid', 'driver', 'remaining'}
        if result is not None:
            keys.add('return_state')
            self.assertEqual(data['manager']['return_state'], result)
        self.assertEqual(set(data['manager']), keys)
        self.assertEqual(data['fingerprint'], self.public[0]['fingerprint'])
        return data

    def test_sunset_identity_survives_status_serialization_while_waiting(self):
        self.device = self.wait.boot('0924')
        self.host, self.manager = self.wait.h, self.wait.m
        data = self.show('receiver_wait')
        self.assertEqual(data['manager']['pid'], '0924')
        self.assertEqual(data['manager']['driver'], 'gs_native')
        self.assertIn('pause', data['actions'])
        self.assertNotIn('resume', data['actions'])

    def test_writer_to_desktop_wait_return_failure_then_absence_and_saved_pause(self):
        state = self.show('receiver_wait')
        self.protected.assert_called_with(Path('/run/gamesir-native-status.json'))
        self.assertIn('pause', state['actions'])
        self.assertNotIn('resume', state['actions'])
        self.manager.command('release')
        self.wait.tick()
        self.host.complete('end')
        self.wait.tick()
        state = self.show('returning')
        self.assertFalse(state['actions'])
        self.assertEqual(state['manager']['remaining'], 30)
        self.host.now += 30.1
        self.wait.tick()
        self.assertEqual(self.show('blocked', 'recoverable')['actions'], ['recover'])
        self.host.devices[self.device.port] = standby.device(self.device.port, '106b', 8, 'xpad')
        self.wait.tick()
        state = self.show('blocked', 'failed')
        self.assertFalse(state['actions'])
        self.assertEqual(state['manager']['driver'], 'xpad')
        self.assertNotEqual(state['state'], 'paused')
        self.host.devices.clear()
        self.wait.tick()
        self.assertFalse(self.show('blocked')['actions'])
        self.host.now += 10.1
        self.wait.tick(2)  # Removal, then first clean observation.
        self.assertFalse(self.show('returning')['actions'])
        self.host.now += 1.1
        self.wait.tick()
        state = self.show('paused', 'absent')
        self.assertEqual(state['state'], 'paused')
        self.assertIn('resume', state['actions'])
        self.assertNotIn('pause', state['actions'])
        for pid, result in (('106b', 'native'), ('100a', 'stock')):
            self.host.devices[self.device.port] = standby.device(self.device.port, pid, 9, 'xpad')
            self.wait.tick()
            self.assertIn('resume', self.show('paused', result)['actions'])
        self.assertTrue(self.manager.paused)
        self.payload.invoke.assert_not_called()

    def test_saved_pause_read_by_new_app_without_pause_token_or_devices(self):
        self.manager.command('release')
        self.host.devices.clear()
        self.host.boot_id = 'next-boot'
        self.manager = service.Manager(self.host, lambda: self.host.now)
        self.manager.tick()
        self.host.now += 2
        self.manager.tick()
        self.assertFalse(self.manager.entries)
        self.assertIsNone(self.app.pause_token)
        # A new boot without a receiver is not a verified removal.
        self.assertEqual(self.show('paused')['state'], 'paused')
        self.payload.invoke.assert_not_called()

    def test_recoverable_is_exclusive_ephemeral_and_distinct_from_resume(self):
        state = self.show('receiver_wait')
        self.assertNotIn('recover', state['actions'])
        row = dict(self.row, schema=2, phase='blocked', paused=True, remaining=0,
                   return_state='recoverable', pid='106b', driver='gs_native')
        self.path.write_text(json.dumps(row))
        # A stale preview must never acquire a newly visible capability.
        self.app.execute('recover', state['fingerprint'], Mock())
        self.payload.invoke.assert_not_called()
        state = self.show('blocked', 'recoverable')
        self.assertEqual(state['actions'], ['recover'])
        self.assertFalse(state['auto_update'])
        self.path.write_text(json.dumps(dict(row, pid='109c')))
        self.app.execute('recover', state['fingerprint'], Mock())
        self.payload.invoke.assert_not_called()
        for change in (dict(phase='paused'), dict(phase='active'), dict(paused=False),
                       dict(driver='xpad'), dict(pid='0924'), dict(pid='105e'),
                       dict(pid='100a'), dict(remaining=1), dict(stamp=1)):
            self.path.write_text(json.dumps(dict(row, **change)))
            self.assertFalse(self.show('unknown')['actions'])

    def test_recovery_button_after_failed_pause_and_fresh_native_status(self):
        state = self.show('receiver_wait')
        row = dict(self.row, schema=2, phase='blocked', paused=True, remaining=0,
                   return_state='recoverable', pid='106b', driver='gs_native')
        def invoke(action, *_):
            if action == 'pause':
                self.path.write_text(json.dumps(row))
                return 'uncertain', 'receiver_blocked', 'verifying'
            self.assertEqual(action, 'recover')
            self.path.write_text(json.dumps(self.row))
            return 'waiting', '', 'verifying'
        self.payload.invoke.side_effect = invoke
        after = self.app.execute('pause', state['fingerprint'], Mock())
        self.assertEqual(after['actions'], ['recover'])
        after = self.app.execute('recover', after['fingerprint'], Mock())
        self.assertEqual(after['manager']['phase'], 'receiver_wait')
        self.assertIn('pause', after['actions'])
        self.assertNotIn('recover', after['actions'])
        self.assertEqual(self.payload.invoke.call_count, 2)

    def test_expired_pause_still_polls_while_public_block_is_pending(self):
        state = self.show('receiver_wait')
        def invoke(*args):
            self.path.write_text(json.dumps(dict(self.row, phase='returning', paused=True)))
            return 'uncertain', 'receiver_blocked', 'verifying'
        self.payload.invoke.side_effect = invoke
        result = self.app.execute('pause', state['fingerprint'], Mock())
        self.assertEqual(result['manager']['phase'], 'returning')
        self.assertFalse(result['actions'])
        self.assertIsNone(self.app.pending)

    def test_recovery_lost_reply_and_lagging_snapshot_never_enable_second_attempt(self):
        row = dict(self.row, schema=2, phase='blocked', paused=True, remaining=0,
                   return_state='recoverable', pid='106b', driver='gs_native')
        self.path.write_text(json.dumps(row))
        for reply in [('waiting', '', 'verifying'), ('uncertain', 'activation_failed', 'verifying')]:
            state = self.show('blocked', 'recoverable')
            self.payload.invoke.return_value = reply
            result = self.app.execute('recover', state['fingerprint'], Mock())
            self.assertFalse(result['actions'])
            self.assertIsNone(self.app.pending)
            self.assertIn(result.get('manager', {}).get('phase'), ('unknown', 'blocked'))
        self.assertEqual(self.payload.invoke.call_count, 2)

    def test_return_status_requires_exact_identity_owner_phase_and_pause(self):
        row = dict(self.row, schema=2, paused=True, remaining=0)
        for phase, result, pid, driver in (
                ('paused', 'stock', '100a', 'xpad'), ('paused', 'absent', '', ''),
                ('paused', 'native', '109c', 'xpad'), ('paused', 'native', '106b', 'free'),
                ('blocked', 'native', '106b', 'gs_native'), ('blocked', 'native', '109c', 'gs_native'),
                ('blocked', 'failed', '0924', 'gs_native'), ('blocked', 'failed', '105e', 'xpad')):
            with self.subTest(phase=phase, result=result, pid=pid, driver=driver):
                self.path.write_text(json.dumps(dict(row, phase=phase, return_state=result, pid=pid, driver=driver)))
                data = self.show(phase, result)
                self.assertEqual('resume' in data['actions'], phase == 'paused')
                self.assertNotIn('pause', data['actions'])
                if phase == 'blocked':
                    self.assertFalse(data['actions'] or data['auto_update'])
        self.payload.invoke.assert_not_called()

    def test_confirmed_xpad_distinguishes_direct_pause_from_stock_and_preserves_package_barrier(self):
        row = dict(self.row, schema=2, phase='paused', paused=True, remaining=0,
                   return_state='xpad', driver='xpad')
        for pid in sorted(service.NATIVE_PIDS):
            with self.subTest(pid=pid):
                self.path.write_text(json.dumps(dict(row, pid=pid)))
                state = self.show('paused', 'xpad')
                self.assertEqual(state['state'], 'paused')
                self.assertIn('resume', state['actions'])
                self.assertNotIn('pause', state['actions'])
                self.assertNotIn('recover', state['actions'])
                for action in ('repair', 'remove'):
                    self.assertEqual(action in state['actions'], pid in service.SAME_INSTANCE_PIDS)
        self.payload.invoke.assert_not_called()

    def test_35_direct_pause_prevents_automatic_update_until_verified_resume(self):
        self.check_direct_pause_prevents_automatic_update_until_verified_resume(d.PUBLIC_35)

    def test_37_direct_pause_prevents_automatic_update_until_verified_resume(self):
        self.check_direct_pause_prevents_automatic_update_until_verified_resume(d.PUBLIC_37)

    def test_38_direct_pause_prevents_automatic_update_until_verified_resume(self):
        self.check_direct_pause_prevents_automatic_update_until_verified_resume(d.PUBLIC_38)

    def test_36_direct_pause_prevents_automatic_update_until_verified_resume(self):
        self.check_direct_pause_prevents_automatic_update_until_verified_resume(d.PUBLIC_36)

    def check_direct_pause_prevents_automatic_update_until_verified_resume(self, version):
        self.public = plan.snapshot(version, state='waiting', verified_previous=True)
        self.assertTrue(self.app.inspect()['auto_update'])
        self.path.write_text(json.dumps(dict(self.row, schema=2, phase='paused', paused=True,
                                             return_state='xpad', pid='106b', driver='xpad')))
        result = self.show('paused', 'xpad')
        self.assertEqual((result['state'], result['actions'], result['auto_update']), ('paused', ['resume'], False))
        self.payload.invoke.assert_not_called()
        def resume(*args):
            self.path.write_text(json.dumps(self.row))
            return 'waiting', '', 'verifying'
        self.payload.invoke.side_effect = resume
        after = self.app.execute('resume', result['fingerprint'], Mock())
        self.assertEqual((after['installed'], after['state']), (version, 'repair'))
        self.assertTrue(after['auto_update'])
        self.assertNotIn('resume', after['actions'])
        self.payload.invoke.assert_called_once()

    def test_new_direct_pause_cancels_a_previous_removal_preview(self):
        before = self.show('receiver_wait')
        self.path.write_text(json.dumps(dict(self.row, schema=2, phase='paused', paused=True, remaining=0,
                                             return_state='xpad', pid='106b', driver='xpad')))
        self.app.execute('remove', before['fingerprint'], Mock())
        self.payload.invoke.assert_not_called()

    def test_malformed_return_status_cannot_open_an_action_or_expose_private_fields(self):
        row = dict(self.row, schema=2, phase='paused', paused=True, return_state='stock', pid='100a', driver='xpad')
        for delta in (dict(schema=1), dict(schema=3), dict(paused=False), dict(paused=1), dict(phase='active'),
                      dict(return_state='absent'), dict(return_state=['stock']), dict(return_state='failed'),
                      dict(return_state='native'), dict(return_state='private value'), dict(origin_pid='106b'),
                      dict(return_state='xpad'), dict(return_state='xpad', pid='1022'),
                      dict(return_state='xpad', pid='109c', driver='gs_native'),
                      dict(return_state='xpad', pid='106b', driver='free'),
                      dict(return_state='xpad', pid='105e', phase='blocked'),
                      dict(return_state='xpad', pid='0924', remaining=1),
                      dict(stamp=self.now - 3_000_000_001), dict(remaining=False), dict(remaining=1),
                      dict(pid='106b'), dict(driver='free'), dict(driver='gs_native'), dict(pid=[]),
                      dict(return_state='native', pid='105e'), dict(return_state='native', driver='gs_native', pid='106b'),
                      dict(phase='blocked'), dict(phase='blocked', return_state='failed'),
                      dict(phase='blocked', return_state='failed', pid='106b', driver='other'),
                      dict(phase='blocked', return_state='native', pid='106b'),
                      dict(phase='blocked', return_state='native', pid='0924', driver='gs_native')):
            with self.subTest(delta=delta):
                self.path.write_text(json.dumps(dict(row, **delta)))
                self.assertFalse(self.show('unknown')['actions'])
        self.payload.invoke.assert_not_called()

    def test_new_native_block_between_preview_and_resume_stops_authorization(self):
        row = dict(self.row, schema=2, paused=True, return_state='native', pid='106b')
        self.path.write_text(json.dumps(dict(row, phase='paused', driver='free')))
        state = self.show('paused', 'native')
        self.path.write_text(json.dumps(dict(row, phase='blocked', driver='gs_native')))
        after = self.app.execute('resume', state['fingerprint'], Mock())
        self.assertEqual(after['manager']['return_state'], 'native')
        self.assertFalse(after['actions'])
        self.payload.invoke.assert_not_called()

    def test_denies_invalid_schema_types_ages_driver_and_private_fields(self):
        for delta in (dict(daemon=True), dict(daemon=0), dict(schema=True), dict(schema=2),
                      dict(stamp=self.now + 1), dict(stamp=self.now - 3_000_000_001),
                      dict(phase='paused'), dict(phase='active', driver='xpad'), dict(phase=[]),
                      dict(phase='returning', remaining=1), dict(pid='100a'), dict(pid='zzzz'),
                      dict(paused=0), dict(driver=''), dict(driver='other'), dict(remaining=False),
                      dict(remaining=1), dict(remaining=-1), dict(secret='never display')):
            with self.subTest(delta=delta):
                self.path.write_text(json.dumps(dict(self.row, **delta)))
                self.assertFalse(self.show('unknown')['actions'])
        for raw in (b'{', b'{}', b'\xff', b'[]', b'{"pid":"106b",' + json.dumps(self.row).encode()[1:],
                    json.dumps(self.row).encode().ljust(513)):
            self.path.write_bytes(raw)
            self.assertFalse(self.show('unknown')['actions'])

    def test_metadata_safety_absent_or_inactive_service(self):
        for field, value in (('st_uid', 1000), ('st_gid', 1000), ('st_nlink', 2),
                             ('st_mode', stat.S_IFREG | 0o666), ('st_mode', stat.S_IFDIR | 0o644)):
            with patch.object(self.info, field, value):
                self.assertFalse(self.show('unknown')['actions'])
        self.unit['MainPID'] = '99999999'
        self.assertFalse(self.show('unknown')['actions'])
        self.unit['MainPID'] = str(os.getpid())
        self.unit['ActiveState'] = 'inactive'
        self.assertIsNone(self.read('repair'))
        self.assertFalse(self.show('unknown')['actions'])
        self.unit['ActiveState'] = 'active'
        self.path.unlink()
        self.assertFalse(self.show('unknown')['actions'])
        self.protected.side_effect = client.BackendError('unsafe_package_helper_installation')
        self.assertFalse(self.show('unknown')['actions'])

    def test_expired_after_preview_prevents_authorization_even_with_same_plan(self):
        state = self.show('receiver_wait')
        self.clock.return_value += 3_000_000_001
        fresh = self.app.execute('pause', state['fingerprint'], Mock())
        self.assertEqual(fresh['manager']['phase'], 'unknown')
        self.assertFalse(fresh['actions'])
        self.payload.invoke.assert_not_called()

    def test_failed_pause_returns_live_block_without_generic_repair(self):
        state = self.show('receiver_wait')
        def invoke(*args):
            self.path.write_text(json.dumps(dict(self.row, phase='blocked', paused=True)))
            return 'uncertain', 'receiver_blocked', 'verifying'
        self.payload.invoke.side_effect = invoke
        after = self.app.execute('pause', state['fingerprint'], Mock())
        self.assertEqual(after['manager']['phase'], 'blocked')
        self.assertFalse(after['actions'])
        self.assertIsNone(self.app.pending)
        self.app.execute('resume', state['fingerprint'], Mock())
        self.payload.invoke.assert_called_once()

    def test_lagging_snapshot_does_not_invent_pause_or_offer_resume(self):
        state = self.show('receiver_wait')
        self.payload.invoke.return_value = ('paused', '', 'verifying')
        after = self.app.execute('pause', state['fingerprint'], Mock())
        self.assertEqual(after['manager']['phase'], 'unknown')
        self.assertFalse(after['actions'])
        self.assertIsNone(self.app.pending)

    def test_public_predecessor_cannot_be_blocked_by_absent_new_status(self):
        self.path.unlink()
        self.public = plan.snapshot(d.PUBLIC_30, state='waiting', verified_previous=True)
        data = self.app.inspect()
        self.assertNotIn('manager', data)
        self.assertTrue(data['auto_update'])
        self.assertIn('repair', data['actions'])
        self.protected.assert_not_called()


if __name__ == '__main__':
    unittest.main()
