#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Offline authorization boundary, immutable plan and transaction tests."""
import hashlib
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools/control_center'))
import desktop_client as client
import desktop_plan as d
import desktop_worker as worker
from desktop_tmr import INTEGRATIONS, TMR, VERSIONS
from artifacts import BackendError


def snapshot(version='', *, distro='cachyos', state='missing', restricted=False, steam='', **extra):
    host = dict(distribution=distro, inventory={d.CORE: version} if version else {},
                kernel='6.18-test', restricted=restricted, boot='first', uid=1000, session='1')
    if steam:
        host['inventory'].update({d.STEAM: steam, TMR: VERSIONS[TMR]})
    runtime = dict(state=state, unit=bool(version), token='driver-health')
    packages = dict(dependencies=[], reinstall=version != d.TARGET, remove=[d.CORE] if version else [],
                    token='local', install_error='', remove_error='')
    packages.update(extra)
    return d.plan(host, runtime, packages), host, packages


class Planning(unittest.TestCase):
    def test_exact_profiles_and_empty_first_install(self):
        for distro in ('cachyos', 'garuda'):
            self.assertEqual(snapshot(distro=distro)[0]['actions'], ['install'])
        for distro in ('arch', 'cachyos-handheld', 'garuda-linux', ''):
            with self.assertRaisesRegex(BackendError, 'unsupported_platform'):
                snapshot(distro=distro)

    def test_local_session_only(self):
        info = 'User=1000\nActive=yes\nRemote=no\nClass=user\nType=wayland\nDesktop=KDE'
        for var in ['User=1001', 'Active=no', 'Remote=yes', 'Class=greeter', 'Type=tty', 'Desktop=gamescope']:
            with patch.object(d, 'command', side_effect=['2', info + '\n' + var]):
                with self.assertRaisesRegex(BackendError, 'unsupported_desktop'):
                    d.desktop_session(1000)
        for display in ('wayland', 'x11'):
            with patch.object(d, 'command', side_effect=['2', info.replace('wayland', display)]):
                self.assertEqual(d.desktop_session(1000), '2')
        for uid in (0, -1, True):
            with self.assertRaises(BackendError):
                d.desktop_session(uid)

    def test_inventory_busy_and_incomplete(self):
        with patch.object(Path, 'exists', return_value=True), patch.object(d, 'command') as cmd:
            with self.assertRaisesRegex(BackendError, 'package_database_locked'):
                d.inventory()
            cmd.assert_not_called()
        for bad in ('', 'dkms 1-1', 'pacman 1-1\npacman 2-1', 'pacman 1-1 extra'):
            with patch.object(Path, 'exists', return_value=False), patch.object(d, 'command', return_value=bad):
                with self.assertRaisesRegex(BackendError, 'unknown_state'):
                    d.inventory()

    def test_reviewed_history_and_no_downgrade(self):
        for version in d.HISTORY:
            item = snapshot(version, state='ready')[0]
            self.assertEqual((item['state'], item['actions']), ('repair', ['repair', 'remove']))
        for order, expected in ((1, 'newer'), (-1, 'blocked'), (0, 'blocked')):
            with patch('package_alpm.version_compare', return_value=order):
                item = snapshot('0.1.0.alpha3-45')[0]
                self.assertEqual((item['state'], item['actions']), (expected, []))

    def test_only_healthy_attested_previous_build_is_auto_update_eligible(self):
        for distro in d.PLATFORMS:
            for installed in ('0.1.0.alpha3-23', '0.1.0.alpha3-24', '0.1.0.alpha3-25', '0.1.0.alpha3-26',
                              d.LOCAL_27, d.PUBLIC_28, d.LOCAL_29, '0.1.0.alpha3-30', d.PUBLIC_31, d.PUBLIC_32,
                              d.LOCAL_33, d.LOCAL_34, d.PUBLIC_35, d.PUBLIC_36, d.PUBLIC_37, d.PUBLIC_38, d.LOCAL_39, d.LOCAL_40, d.LOCAL_41, d.LOCAL_42, d.LOCAL_43):
                for state in ('ready', 'waiting', 'active', 'missing', 'paused'):
                    result = snapshot(installed, state=state, distro=distro, verified_previous=True)[0]
                    self.assertTrue(result['auto_update'])
                    self.assertEqual((result['installed'], result['version']), (installed, '0.1.0.alpha3-44'))
                    self.assertEqual(result['actions'], ['repair', 'remove', 'resume'] if installed in (d.PUBLIC_35, d.PUBLIC_36, d.PUBLIC_37, d.PUBLIC_38, d.LOCAL_39, d.LOCAL_40, d.LOCAL_41, d.LOCAL_42, d.LOCAL_43)
                                     else ['repair', 'remove'])
                self.assertFalse(snapshot(installed, distro=distro)[0]['auto_update'])
            for version in ('', '0.1.0.alpha3-20.2', d.TARGET):
                self.assertFalse(snapshot(version, distro=distro, verified_previous=True)[0]['auto_update'])
            for condition in (dict(state='restart'), dict(state='blocked'), dict(state='repair'),
                              dict(restricted=True), dict(install_error='verification_failed'),
                              dict(remove_error='unsupported_version'), dict(repair_integrations=['steam'])):
                self.assertFalse(snapshot(d.PREVIOUS, distro=distro, verified_previous=True,
                                          **condition)[0]['auto_update'])
            unverified = snapshot(d.PREVIOUS, distro=distro)[0]
            self.assertFalse(unverified['auto_update'])
            self.assertIn('repair', unverified['actions'])

    def test_update_confirmation_bound_to_verified_previous_build(self):
        previous = snapshot(d.PREVIOUS, verified_previous=True)[0]
        legacy = snapshot(d.LEGACY, verified_previous=True)[0]
        self.assertTrue(legacy['auto_update'])
        self.assertNotEqual(legacy['fingerprint'], previous['fingerprint'])
        with self.assertRaisesRegex(BackendError, 'host_changed'):
            d.require_action(legacy, 'repair', previous['fingerprint'])
        changed = snapshot(d.PREVIOUS, verified_previous=False)[0]
        self.assertNotEqual(previous['fingerprint'], changed['fingerprint'])
        with self.assertRaisesRegex(BackendError, 'host_changed'):
            d.require_action(changed, 'repair', previous['fingerprint'])

    def test_isolated_steam_update_keeps_driver_usable_and_excludes_other_repairs(self):
        eligible = dict(steam='0.1.0.alpha3-3', helper=True, upgrade_steam=True)
        for distro in d.PLATFORMS:
            for state in ('ready', 'waiting', 'active', 'missing', 'paused'):
                plan = snapshot(d.TARGET, distro=distro, state=state, **eligible)[0]
                self.assertTrue(plan['steam_only'] and plan['auto_update'])
                self.assertEqual(plan['state'], state)
                self.assertIn('repair', plan['actions'])
                self.assertIn('resume', plan['actions'])
            for change in (dict(steam=''), dict(helper=False), dict(upgrade_steam=False),
                           dict(reinstall=True), dict(add_helper=True), dict(dependencies=['dkms']),
                           dict(repair_integrations=[d.GAMESCOPE]), dict(restricted=True),
                           dict(state='blocked'), dict(state='restart'), dict(state='repair'),
                           dict(install_error='verification_failed'), dict(remove_error='unsupported_version')):
                with self.subTest(distro=distro, change=change):
                    result = snapshot(d.TARGET, distro=distro, **(eligible | change))[0]
                    self.assertFalse(result['auto_update'])
                    with self.assertRaisesRegex(BackendError, 'host_changed'):
                        d.require_action(result, 'repair', plan['fingerprint'])

    def test_pending_steam_update_preserves_direct_pause_barrier_and_resume(self):
        plan = snapshot(d.TARGET, steam='0.1.0.alpha3-3', helper=True, upgrade_steam=True)[0]
        result = client.with_manager(plan, dict(phase='paused', paused=True, pid='109c', return_state='xpad'))
        self.assertEqual(result['state'], 'paused')
        self.assertIn('resume', result['actions'])
        self.assertNotIn('repair', result['actions'])
        self.assertFalse(result['auto_update'])

    def test_installed_26_is_inspected_before_asking_for_replacement(self):
        _, host, pkgs = snapshot(d.PUBLIC_26, verified_previous=True)
        with (patch.object(d, 'observe', return_value=host),
              patch('desktop_packages.inspect_packages', return_value=pkgs),
              patch('desktop_runtime.inspect_runtime', return_value=dict(unit=True, state='active', token='old')) as inspect,
              patch('desktop_receiver.pending', return_value=False), patch.object(Path, 'exists', return_value=False)):
            self.assertTrue(d.inspect_plan(1000)[0]['auto_update'])
            inspect.assert_called_once_with(host['kernel'], d.PUBLIC_26)

    def test_no_orphan_takeover_and_no_automatic_restart(self):
        _, host, pkgs = snapshot()
        self.assertEqual(d.plan(host, dict(unit=True, state='missing', token='orphan'), pkgs)['actions'], [])
        item = snapshot(d.TARGET, state='restart', reinstall=True)[0]
        self.assertEqual((item['state'], item['actions']), ('restart', ['remove']))

    def test_kernel_policy_and_missing_build_files_preserve_safe_removal(self):
        self.assertEqual(snapshot(restricted=True)[0]['actions'], [])
        self.assertEqual(snapshot(d.TARGET, restricted=True)[0]['actions'], ['remove'])
        item = snapshot(d.TARGET, install_error='missing_headers')[0]
        self.assertEqual((item['error'], item['actions']), ('missing_headers', ['remove']))
        item = snapshot(d.TARGET, remove_error='unsupported_version')[0]
        self.assertNotIn('remove', item['actions'])

    def test_incomplete_calibration_setup_needs_repair_and_newer_stays_read_only(self):
        for distro in d.PLATFORMS:
            item, host, pkgs = snapshot(d.TARGET, distro=distro, state='ready', add_helper=True)
            self.assertEqual((item['state'], item['actions']), ('repair', ['repair', 'remove']))
            self.assertFalse(item['tmr'])
            host['inventory'].update(VERSIONS)
            host['inventory'][d.CORE] = '0.1.0.alpha3-45'
            with patch('package_alpm.version_compare', return_value=1):
                item = d.plan(host, dict(state='ready', unit=True), dict(helper=True))
            self.assertTrue(item['tmr'] and item['steam'] and item['gamescope'])
            self.assertEqual((item['state'], item['actions'], item['fingerprint']), ('newer', [], ''))

    def test_confirmation_tracks_boot_dependencies_and_kernel_but_not_telemetry(self):
        item, host, pkgs = snapshot()
        rt = dict(state='missing', token='driver-health', receiver='connected', unit=False)
        self.assertEqual(item['fingerprint'], d.plan(host, rt, pkgs)['fingerprint'])
        for key in ('boot', 'kernel', 'session', 'uid'):
            self.assertNotEqual(item['fingerprint'], d.plan(dict(host, **{key: 'new'}), rt, pkgs)['fingerprint'])
        self.assertNotEqual(item['fingerprint'], snapshot(dependencies=['dkms'])[0]['fingerprint'])
        for action, proof in [('remove', item['fingerprint']), ('install', '0' * 64), ('install', None)]:
            with self.assertRaisesRegex(BackendError, 'host_changed'):
                d.require_action(item, action, proof)


class Controller(unittest.TestCase):
    def test_scheduled_is_not_an_installed_update_or_a_second_prompt(self):
        old = snapshot(d.PREVIOUS, verified_previous=True, helper=True)
        planned = dict(old[0], state='scheduled', actions=[], auto_update=False, fingerprint='')
        for seen in (planned, old[0]):
            with self.subTest(state=seen['state']):
                inspect = Mock(side_effect=[old, old, (seen, *old[1:])])
                payload = Mock()
                payload.invoke.return_value = ('scheduled', '', 'receiver_update')
                controller = client.DesktopController(payload, inspect=inspect, uid=1000)
                ticket = controller.inspect()['fingerprint']
                result = controller.execute('repair', ticket, Mock())
                self.assertEqual(result['state'], 'scheduled' if seen is planned else 'uncertain')
                self.assertEqual(result['installed'], d.PREVIOUS)
                self.assertEqual(result['actions'], [])
                self.assertEqual(controller.execute('repair', ticket, Mock())['error'], 'host_changed')
                payload.invoke.assert_called_once()

    def test_inspection_recognizes_pending_without_privilege(self):
        _, host, pkgs = snapshot(d.PREVIOUS, verified_previous=True)
        with (patch.object(d, 'observe', return_value=host),
              patch('desktop_packages.inspect_packages', return_value=pkgs),
              patch('desktop_runtime.inspect_runtime', return_value=dict(unit=True, state='active', token='old')),
              patch('desktop_receiver.pending', return_value=True),
              patch.object(Path, 'exists', return_value=False)):
            result = d.inspect_plan(1000)[0]
            self.assertEqual(result['state'], 'scheduled')
            self.assertEqual(result['actions'], [])
            self.assertFalse(result['auto_update'])

    def setUp(self):
        self.payload = Mock()
        self.inspect = Mock(return_value=snapshot())
        self.controller = client.DesktopController(self.payload, inspect=self.inspect, uid=1000)
        self.token = self.controller.inspect()['fingerprint']

    def execute(self):
        return self.controller.execute('install', self.token, Mock())

    def test_read_only_and_double_click(self):
        self.payload.invoke.assert_not_called()
        with self.controller.lock:
            self.assertEqual(self.execute()['error'], 'busy')
        self.payload.invoke.return_value = ('cancelled', 'authorization_failed', 'checking')
        self.assertEqual(self.execute()['state'], 'cancelled')
        self.assertEqual(self.execute()['error'], 'host_changed')
        self.payload.invoke.assert_called_once()

    def test_changed_plan_not_authorized(self):
        self.inspect.return_value = snapshot(dependencies=['dkms'])
        self.assertEqual(self.execute()['error'], 'host_changed')
        self.payload.invoke.assert_not_called()

    def test_explicit_pause_resume_cache_and_no_unsupported_helper_action(self):
        self.inspect.return_value = snapshot(d.TARGET, helper=True)
        ticket = self.controller.inspect()['fingerprint']
        self.payload.invoke.return_value = ('paused', '', 'verifying')
        self.assertEqual(self.controller.execute('pause', ticket, Mock())['state'], 'paused')
        self.assertEqual(self.controller.inspect()['state'], 'paused')
        self.payload.invoke.return_value = ('missing', '', 'verifying')
        self.assertEqual(self.controller.execute('resume', ticket, Mock())['state'], 'missing')
        self.assertEqual(self.controller.inspect()['state'], 'missing')
        self.inspect.return_value = snapshot(d.TARGET, install_error='unsupported_version',
                                            remove_error='unsupported_version')
        self.assertEqual(self.controller.inspect()['actions'], [])
        self.assertEqual(self.controller.execute('repair', ticket, Mock())['error'], 'host_changed')
        self.assertEqual(self.payload.invoke.call_count, 2)

    def test_damaged_payload_and_passive_errors(self):
        self.assertEqual(client.DesktopController(None).inspect()['error'], 'invalid_payload')
        self.inspect.side_effect = BackendError('package_database_locked')
        self.assertEqual(self.controller.inspect()['state'], 'busy')
        self.inspect.side_effect = ValueError()
        self.assertEqual(self.controller.inspect()['actions'], [])

    def test_missing_result_rechecks_and_requires_refresh(self):
        self.inspect.side_effect = [snapshot(), snapshot(d.TARGET)]
        self.payload.invoke.side_effect = ValueError('bad reply')
        item = self.execute()
        self.assertEqual((item['state'], item['installed'], item['actions']), ('uncertain', d.TARGET, []))
        self.assertEqual(self.inspect.call_count, 3)
        self.assertEqual(self.execute()['error'], 'host_changed')

    def test_success_without_installation_is_uncertain(self):
        self.payload.invoke.return_value = ('ready', '', 'verifying')
        self.assertEqual(self.execute()['state'], 'uncertain')

    def test_paused_result_survives_refresh_for_same_installation(self):
        self.inspect.side_effect = [snapshot(), snapshot(d.TARGET), snapshot(d.TARGET), snapshot()]
        self.payload.invoke.return_value = ('paused', '', 'verifying')
        self.assertEqual(self.execute()['state'], 'paused')
        self.assertEqual(self.controller.inspect()['state'], 'paused')
        self.assertEqual(self.controller.inspect()['state'], 'available')

    def test_protocol_cancel_failure_disconnect_and_success(self):
        def read(data, code):
            proc = Mock(stdout=io.BytesIO(data))
            proc.wait.return_value = code
            return client.receive(proc, Mock())[0]
        marker = b'["step","committing"]\n'
        self.assertEqual(read(b'', 126), 'cancelled')
        self.assertEqual(read(b'', 127), 'failed')
        self.assertEqual(read(marker, 126), 'uncertain')
        self.assertEqual(read(marker + b'["error","package_failed"]\n', 1), 'uncertain')
        self.assertEqual(read(marker + b'["finished","ready"]\n', 0), 'ready')
        with self.assertRaises(BackendError):
            read(b'["finished","ready"]\n', 0)

    def test_hash_mismatch_symlink_and_corrupt_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'sample'
            path.write_bytes(b'local')
            sha = hashlib.sha256(path.read_bytes()).hexdigest()
            link = path.with_suffix('.lnk')
            link.symlink_to(path)
            for name, digest, size in ((path, 'a' * 64, 5), (path, sha, 4), (link, sha, 5)):
                with self.assertRaisesRegex(BackendError, 'invalid_payload'):
                    client.read_checked(name, digest, size)
            with self.assertRaisesRegex(BackendError, 'invalid_payload'):
                d.check_core(path.read_bytes())

    def test_sealed_input_cannot_be_modified_and_modified_loader_never_runs(self):
        payload = object.__new__(client.Payload)
        payload.loader = b'raise SystemExit(43)'
        payload.loader_digest = 'f' * 64
        payload.data, payload.digest = b'data', 'a' * 64
        with payload.sealed_input() as stream:
            with self.assertRaises(PermissionError):
                os.write(stream.fileno(), b'x')
            with patch.object(client, 'protected'):
                argv = payload.argv('probe', '')
            self.assertNotIn(client.POLKIT, argv)
            result = subprocess.run(argv, stdin=stream, capture_output=True, timeout=10)
        self.assertEqual((result.returncode, result.stdout), (2, b''))

    def test_missing_host_abi_disables_all_changes_without_authorization(self):
        payload = Mock(spec=client.Payload)
        payload.probe.side_effect = BackendError('invalid_payload')
        controller = client.DesktopController(payload, inspect=self.inspect)
        result = controller.inspect()
        self.assertEqual((result['actions'], result['error']), ([], 'unsupported_runtime'))
        payload.invoke.assert_not_called()

    def test_isolated_loader_refuses_wrong_digest_and_non_admin_action(self):
        loader = ROOT / 'tools/control_center/desktop_loader.py'
        for action in ('probe', 'repair', 'recover'):
            result = subprocess.run([sys.executable, '-I', '-B', '-S', str(loader), '0' * 64, action, 'a' * 64],
                                    input=b'corrupt', env={}, capture_output=True, timeout=10)
            self.assertEqual((result.returncode, result.stdout), (2, b''))


class Worker(unittest.TestCase):
    def test_verified_upgrade_and_current_repair_hand_over_without_scheduling(self):
        for version in d.HANDOVER_VERSIONS:
            for state in ('active', 'waiting'):
                for distro in d.PLATFORMS:
                    with self.subTest(version=version, state=state, distro=distro):
                        self.handover(version, state, distro)

    def handover(self, version, phase, distro):
        review = snapshot(version, state=phase, distro=distro, reinstall=True, verified_previous=version != d.TARGET)
        witness = (71, {'1-3': 'original'})
        events = []

        def commit(*args, handover):
            events.append('locked')
            self.assertFalse(handover())
            events.append('committed')

        with (patch.object(worker, 'check_core'), patch.object(worker, 'inspect_plan', return_value=review),
              patch.object(worker, 'inventory', return_value={d.CORE: d.TARGET, TMR: VERSIONS[TMR]}),
              patch.object(worker, 'schedule') as schedule,
              patch('desktop_packages.apply_packages', side_effect=commit),
              patch('desktop_runtime.pre_change', return_value=False),
              patch('desktop_runtime.handover_snapshot', return_value=witness),
              patch('desktop_runtime.upgrade_source', return_value='SOURCE25'),
              patch('desktop_runtime.finish_change', return_value={'state': 'ready'}) as finish):
            state = worker.transaction('repair', review[0]['fingerprint'], 1000, b'data', events.append)
            self.assertEqual(state, 'ready')
            self.assertEqual(events, ['checking', 'committing', 'locked', 'receiver_handover', 'committed'])
            self.assertEqual(finish.call_args.kwargs['warm'], witness)
            self.assertEqual(finish.call_args.kwargs['previous_source'], 'SOURCE25' if version != d.TARGET else None)
            self.assertEqual(finish.call_args.kwargs['verified_from'], version if version != d.TARGET else None)
            schedule.assert_not_called()

    def test_upgrade_rechecks_attested_module_under_lock_even_without_receiver(self):
        review = snapshot(d.PUBLIC_25, state='missing', verified_previous=True)
        with (patch.object(worker, 'check_core'), patch.object(worker, 'inspect_plan', return_value=review),
              patch('desktop_packages.apply_packages', side_effect=lambda *a, handover: handover()),
              patch('desktop_runtime.pre_change', return_value=False),
              patch('desktop_runtime.handover_snapshot', return_value=None),
              patch('desktop_runtime.upgrade_source', side_effect=['original', 'changed']),
              patch('desktop_runtime.finish_change') as finish):
            with self.assertRaisesRegex(BackendError, 'host_changed'):
                worker.transaction('repair', review[0]['fingerprint'], 1000, b'data', Mock())
            finish.assert_not_called()
            self.enroll.assert_not_called()

    def test_failed_upgrade_only_restores_an_intact_stopped_original(self):
        _, host, _ = snapshot(d.TARGET)
        witness = (71, {'1-3': 'original'})
        service = dict(ActiveState='inactive', SubState='dead', UnitFileState='enabled')
        saved = dict(paused=True, leases={})
        with (patch.object(worker, 'inventory', return_value=host['inventory']) as installed,
              patch('desktop_packages._intact', return_value=True) as intact,
              patch('desktop_packages._configuration'), patch('desktop_packages._check_guards'),
              patch('desktop_runtime._service', return_value=service),
              patch('desktop_runtime._saved', return_value=saved), patch('os.path.lexists', return_value=False),
              patch('desktop_runtime._loaded', return_value=None) as loaded,
              patch('desktop_runtime._target'), patch('desktop_runtime._module', return_value='SOURCE25') as disk,
              patch('desktop_runtime.finish_change') as finish):
            worker._recover_original(host, witness, 'SOURCE25', Mock())
            finish.assert_called_once()
            self.assertEqual(finish.call_args.kwargs['warm'], witness)
            finish.reset_mock()
            for fn, changed in ((installed, {}), (intact, False), (loaded, ('old', 'old')), (disk, 'mixed')):
                original = fn.return_value
                fn.return_value = changed
                worker._recover_original(host, witness, 'SOURCE25', Mock())
                fn.return_value = original
                finish.assert_not_called()
            saved['leases'] = {'1-3': {}}
            worker._recover_original(host, witness, 'SOURCE25', Mock())
            finish.assert_not_called()

    def test_deferred_upgrade_does_not_activate_or_enroll_early(self):
        review = snapshot(d.PREVIOUS, verified_previous=True)
        with (patch.object(worker, 'check_core'), patch.object(worker, 'inspect_plan', return_value=review),
              patch('desktop_runtime.pre_change', return_value=False),
              patch('desktop_runtime.upgrade_source', return_value='SOURCE23'),
              patch('desktop_packages.apply_packages', return_value='scheduled'),
              patch('desktop_runtime.finish_change') as finish, patch.object(worker, 'inventory') as after):
            self.assertEqual(worker.transaction('repair', review[0]['fingerprint'], 1000, b'data', Mock()),
                             'scheduled')
            finish.assert_not_called()
            after.assert_not_called()
            self.enroll.assert_not_called()

    def setUp(self):
        stub = patch.object(worker, 'ensure_access')
        self.enroll = stub.start()
        self.addCleanup(stub.stop)

    def test_verify_each_authorized_operation_on_both_platforms(self):
        for distro in d.PLATFORMS:
            for action in d.CORE_ACTIONS:
                self.enroll.reset_mock()
                review = snapshot('' if action == 'install' else d.TARGET, distro=distro)
                expected = {} if action == 'remove' else {d.CORE: d.TARGET, TMR: VERSIONS[TMR]}
                events = []
                with (patch.object(worker, 'check_core') as verify,
                      patch.object(worker, 'inspect_plan', return_value=review),
                      patch.object(worker, 'inventory', return_value=expected),
                      patch('desktop_packages.apply_packages') as apply,
                      patch('desktop_runtime.pre_change', return_value=False),
                      patch('desktop_runtime.finish_change', return_value={'state': 'missing'}) as finish):
                    state = worker.transaction(action, review[0]['fingerprint'], 1000, b'data', events.append)
                    verify.assert_called_once_with(b'data')
                    self.assertEqual(events, ['checking', 'committing'])
                    apply.assert_called_once()
                    self.assertIsNone(apply.call_args.kwargs['handover'])
                    finish.assert_called_once()
                    self.assertEqual(state, 'removed' if action == 'remove' else 'missing')
                    if action == 'remove':
                        self.enroll.assert_not_called()
                    else:
                        self.enroll.assert_called_once_with(1000)

    def test_group_only_after_verified_setup_and_not_silently_skipped(self):
        review = snapshot()
        expected = {d.CORE: d.TARGET, TMR: VERSIONS[TMR]}
        with (patch.object(worker, 'check_core'), patch.object(worker, 'inspect_plan', return_value=review),
              patch.object(worker, 'inventory', return_value=expected),
              patch('desktop_packages.apply_packages'), patch('desktop_runtime.pre_change', return_value=None),
              patch('desktop_runtime.finish_change', side_effect=BackendError('activation_failed')) as finish):
            with self.assertRaisesRegex(BackendError, 'activation_failed'):
                worker.transaction('install', review[0]['fingerprint'], 1000, b'data', Mock())
            self.enroll.assert_not_called()
            finish.side_effect = None
            finish.return_value = {'state': 'missing'}
            self.enroll.side_effect = BackendError('haptics_setup_failed')
            with self.assertRaisesRegex(BackendError, 'haptics_setup_failed'):
                worker.transaction('install', review[0]['fingerprint'], 1000, b'data', Mock())
            self.enroll.assert_called_once_with(1000)

    def test_authorized_update_verifies_module_and_preserves_existing_pause(self):
        for distro in d.PLATFORMS:
            self.enroll.reset_mock()
            review = snapshot(d.PREVIOUS, distro=distro, state='active', verified_previous=True)
            after = {d.CORE: d.TARGET, TMR: VERSIONS[TMR]}
            with (patch.object(worker, 'check_core'), patch.object(worker, 'inspect_plan', return_value=review),
                  patch.object(worker, 'inventory', return_value=after),
                  patch('desktop_packages.apply_packages') as apply,
                  patch('desktop_runtime.pre_change', return_value=True),
                  patch.object(worker, 'schedule', return_value=False) as prepare,
                  patch('desktop_runtime.upgrade_source', return_value='SOURCE23') as old,
                  patch('desktop_runtime.finish_change', return_value={'state': 'paused'}) as finish):
                state = worker.transaction('repair', review[0]['fingerprint'], 1000, b'data', Mock())
                self.assertEqual(state, 'paused')
                old.assert_called_once_with('6.18-test', d.PREVIOUS)
                self.assertFalse(apply.call_args.kwargs['handover']())
                prepare.assert_called_once_with(review[1], review[2], True, 'SOURCE23', apply.call_args.args[-1])
                self.enroll.assert_called_once_with(1000)
                apply.assert_called_once()
                self.assertEqual(finish.call_args.kwargs,
                                 dict(prior_paused=True, replaced=True, previous_source='SOURCE23',
                                      verified_from=d.PREVIOUS, warm=None))

    def test_changed_module_before_update_never_mutates(self):
        review = snapshot(d.PREVIOUS, verified_previous=True)
        with (patch.object(worker, 'check_core'), patch.object(worker, 'inspect_plan', return_value=review),
              patch('desktop_packages.apply_packages') as apply, patch('desktop_runtime.pre_change'),
              patch('desktop_runtime.upgrade_source', side_effect=BackendError('host_changed'))):
            with self.assertRaisesRegex(BackendError, 'host_changed'):
                worker.transaction('repair', review[0]['fingerprint'], 1000, b'data', Mock())
            apply.assert_not_called()

    def test_explicit_resume_before_upgrade_uses_installed_manager_and_no_package_writer(self):
        for distro in d.PLATFORMS:
            for version in (d.PUBLIC_35, d.PUBLIC_36, d.PUBLIC_37, d.PUBLIC_38, d.LOCAL_39, d.LOCAL_40, d.LOCAL_41, d.LOCAL_42, d.LOCAL_43):
                review = snapshot(version, distro=distro, verified_previous=True)
                self.assertNotIn('resume', snapshot(version, distro=distro)[0]['actions'])
                with (patch.object(worker, 'check_core'), patch.object(worker, 'inspect_plan', return_value=review),
                      patch('desktop_packages.apply_packages') as apply,
                      patch('desktop_runtime.pre_change', return_value=True),
                      patch('desktop_runtime.manager_change', return_value={'state': 'waiting'}) as manager):
                    progress = Mock()
                    state = worker.transaction('resume', review[0]['fingerprint'], 1000, b'data', progress)
                    self.assertEqual(state, 'waiting')
                    manager.assert_called_once_with('resume', '6.18-test', version, progress, prior_paused=True)
                    apply.assert_not_called()
                    self.enroll.assert_not_called()

    def test_explicit_integrations_and_pause_do_not_reactivate_or_reinstall(self):
        for distro in d.PLATFORMS:
            for action in (*d.MANAGER_ACTIONS, *INTEGRATIONS):
                review = snapshot(d.TARGET, distro=distro, helper=True, integrations=list(INTEGRATIONS))
                expected = {d.CORE: d.TARGET, TMR: VERSIONS[TMR]}
                if action.endswith('_on'):
                    name = INTEGRATIONS[action]
                    expected[name] = VERSIONS[name]
                result = 'paused' if action == 'pause' else 'missing'
                with (patch.object(worker, 'check_core'), patch.object(worker, 'inspect_plan', return_value=review),
                      patch.object(worker, 'inventory', return_value=expected),
                      patch('desktop_packages.apply_packages') as apply,
                      patch('desktop_runtime.pre_change', return_value=False),
                      patch('desktop_runtime.manager_change', return_value={'state': result}) as manager,
                      patch('desktop_runtime.finish_change') as finish):
                    state = worker.transaction(action, review[0]['fingerprint'], 1000, b'data', Mock())
                    self.assertEqual(state, result)
                    self.assertEqual(apply.called, action in INTEGRATIONS)
                    manager.assert_called_once()
                    finish.assert_not_called()
                    self.enroll.assert_not_called()

    def test_stale_worker_refuses_before_mutation(self):
        with (patch.object(worker, 'check_core'), patch.object(worker, 'inspect_plan', return_value=snapshot()),
              patch('desktop_packages.apply_packages') as apply, patch('desktop_runtime.pre_change') as runtime):
            with self.assertRaisesRegex(BackendError, 'host_changed'):
                worker.transaction('install', 'f' * 64, 1000, b'data', Mock())
            apply.assert_not_called()
            runtime.assert_not_called()

    def test_legacy_helper_is_not_a_successful_repair_result(self):
        review = snapshot(d.TARGET, helper=True, add_helper=True)
        expected = {d.CORE: d.TARGET, TMR: '0.1.0.alpha1-2'}
        with (patch.object(worker, 'check_core'), patch.object(worker, 'inspect_plan', return_value=review),
              patch.object(worker, 'inventory', return_value=expected),
              patch('desktop_packages.apply_packages'), patch('desktop_runtime.pre_change', return_value=False),
              patch('desktop_runtime.finish_change') as finish):
            with self.assertRaisesRegex(BackendError, 'verification_failed'):
                worker.transaction('repair', review[0]['fingerprint'], 1000, b'data', Mock())
            finish.assert_not_called()

    def test_existing_mapping_must_be_updated_before_success(self):
        review = snapshot(d.PUBLIC_26, verified_previous=True, helper=True, upgrade_steam=True)
        expected = {d.CORE: d.TARGET, TMR: VERSIONS[TMR], d.STEAM: '0.1.0.alpha2-1'}
        with (patch.object(worker, 'check_core'), patch.object(worker, 'inspect_plan', return_value=review),
              patch.object(worker, 'inventory', return_value=expected),
              patch('desktop_packages.apply_packages'), patch('desktop_runtime.pre_change', return_value=False),
              patch('desktop_runtime.upgrade_source', return_value='SOURCE26'),
              patch('desktop_runtime.finish_change') as finish):
            with self.assertRaisesRegex(BackendError, 'verification_failed'):
                worker.transaction('repair', review[0]['fingerprint'], 1000, b'data', Mock())
            finish.assert_not_called()
            self.enroll.assert_not_called()

    def test_steam_only_skips_driver_handover_reactivation_and_enrollment(self):
        review = snapshot(d.TARGET, steam='0.1.0.alpha3-3', helper=True, upgrade_steam=True)
        updated = {**review[1]['inventory'], d.STEAM: VERSIONS[d.STEAM]}
        progress = Mock()
        with (patch.object(worker, 'check_core'), patch.object(worker, 'inspect_plan', return_value=review),
              patch.object(worker, 'inventory', return_value=updated) as inventory,
              patch('desktop_packages.apply_packages') as apply, patch('desktop_runtime.pre_change', return_value=True),
              patch('desktop_runtime.upgrade_source') as source, patch('desktop_runtime.finish_change') as finish,
              patch('desktop_runtime.manager_change', return_value={'state': 'paused'}) as manager):
            state = worker.transaction('repair', review[0]['fingerprint'], 1000, b'data', progress)
            self.assertEqual(state, 'paused')
            self.assertIsNone(apply.call_args.kwargs['handover'])
            manager.assert_called_once_with('steam_update', '6.18-test', d.TARGET, progress, prior_paused=True)
            inventory.return_value = review[1]['inventory']
            with self.assertRaisesRegex(BackendError, 'verification_failed'):
                worker.transaction('repair', review[0]['fingerprint'], 1000, b'data', progress)
            self.assertEqual(manager.call_count, 1)
            source.assert_not_called()
            finish.assert_not_called()
            self.enroll.assert_not_called()


if __name__ == '__main__':
    unittest.main()
