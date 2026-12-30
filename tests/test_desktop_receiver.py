# SPDX-License-Identifier: GPL-2.0-only
"""Receiver migration uses only a temporary file hierarchy and fake OS facts."""
from contextlib import ExitStack
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch, Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools/control_center'))
import desktop_packages as packages
import desktop_plan as plan
import desktop_receiver as r
import desktop_runtime as rt
import desktop_worker as worker
from artifacts import BackendError


BOOT = 'a0b1c2d3-0123-4567-89ab-0123456789ab'
NEXT = 'd3a0b1c2-1234-5678-abcd-000000000001'
PORT = '8-6'


class Decision(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.service = dict(MainPID='23', ActiveState='active', UnitFileState='enabled')
        self.state = dict(paused=False, devices={}, scan_error='', port_errors={}, tmr={'busy_ports': []})
        self.saved = dict(paused=False, leases={})
        self.manager = Mock(return_value=self.state)
        stack.enter_context(patch.multiple(rt, _service=lambda version: self.service, _manager=self.manager,
                                           _saved=lambda: self.saved))

    def test_boot_job_matches_bundled_revision(self):
        revision = r.TARGET.rsplit('-', 1)[1]
        job = 'gamesir-native-update-' + revision
        self.assertEqual(r.ROOT.name, job)
        self.assertEqual(r.UNIT.name, job + '.service')
        self.assertEqual(r.LINK.name, r.UNIT.name)
        self.assertIn('update to revision ' + revision + '\n', r._unit('a' * 64))

    def test_only_affected_managed_receiver_is_deferred(self):
        for pid in (None, '105e', '100a', '109c'):
            self.state['devices'] = {PORT: dict(observed_pid=pid)} if pid else {}
            self.assertEqual(r.needs_restart(False), pid == '109c')
        self.assertEqual([call.args for call in self.manager.call_args_list], [(23,)] * 4)

    def test_blocked_radio_loss_and_waiting_receiver(self):
        for phase in ('blocked', 'receiver_wait', 'active', 'returning'):
            self.state['devices'] = {PORT: dict(observed_pid='109c', phase=phase)}
            self.assertTrue(r.needs_restart(False))
        self.state['devices'] = {}
        self.saved['leases'] = {PORT: {'device': {'pid': '109c'}}}
        self.assertTrue(r.needs_restart(False))

    def test_user_pause_never_resumed(self):
        self.saved['paused'] = self.state['paused'] = True
        self.state['devices'] = {PORT: dict(observed_pid='109c')}
        self.assertTrue(r.needs_restart(True))
        self.manager.assert_called_once_with(23)

    def test_ambiguous_manager_or_calibration_blocks_both_paths(self):
        for bad in (dict(tmr={'busy_ports': [PORT]}), dict(scan_error='failed'),
                    dict(paused=True), dict(port_errors={PORT: 'conflict'})):
            with self.subTest(bad=bad), patch.dict(self.state, bad), self.assertRaises(BackendError):
                r.needs_restart(False)
        self.service['UnitFileState'] = 'disabled'
        with self.assertRaises(BackendError):
            r.needs_restart(False)


class Migration(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        root = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        unit = root / 'system/update.service'
        link = unit.parent / 'multi-user.target.wants' / unit.name
        link.parent.mkdir(parents=True)
        self.source = root / 'lib/.private'
        self.source.mkdir(mode=0o700, parents=True)
        for name in ('desktop_receiver.py', 'core.pkg.tar.gz', *r.ARCHIVES):
            (self.source / name).write_bytes(b'test')
        self.owner = 'linux-cachyos'
        self.host = dict(distribution='cachyos', kernel='7.3.9-2-cachyos', boot=BOOT, uid=1000,
                         inventory={r.CORE: r.PREVIOUS, self.owner: '7.3.9-2',
                                    self.owner + '-headers': '7.3.9-2', 'gamesir-native-steam': '1',
                                    'linux-cachyos-lts': '6.18.68-1', 'clang': '23.1.7-3'}, restricted=False)
        self.plan = dict(verified_previous=True, reinstall=True, remove_error='', install_error='',
                         dependencies=[], repair_integrations=[], token='plan', policy='a' * 64)
        self.progress = Mock()
        self.current = dict(self.host, boot=NEXT)
        self.boot = root / 'boot'
        self.boot.write_text(BOOT)
        self.service = dict(LoadState='loaded', UnitFileState='enabled', ActiveState='inactive', SubState='dead')
        self.apply, self.enroll, self.start = Mock(), Mock(), Mock()
        self.pre = Mock()
        self.module = Mock(side_effect=['old', 'new'])
        self.identity = Mock(return_value=('user', 1000, 900, set(), set()))
        self.protected = Mock(side_effect=lambda p, **kw: p)
        self.needs = Mock(return_value=True)
        stack.enter_context(patch.multiple(r, ROOT=root / 'lib/receiver', UNIT=unit, LINK=link,
                                           __file__=str(self.source / 'desktop_receiver.py'),
                                           needs_restart=self.needs, protected=self.protected,
                                           local_identity=self.identity, inventory=lambda: {r.CORE: r.TARGET},
                                           ensure_access=self.enroll, check_archive=Mock(), check_core=Mock(),
                                           command=self.start))
        stack.enter_context(patch.multiple(os, getuid=lambda: 0, geteuid=lambda: 0))
        stat = Path.lstat

        def lstat(path):
            result = stat(path)
            if path == link:
                values = list(result)
                values[4] = 0
                return os.stat_result(values)
            return result
        stack.enter_context(patch.object(Path, 'lstat', lstat))
        stack.enter_context(patch.multiple(rt, _service=lambda version: self.service, _module=self.module,
                                           _target=lambda k, version: version.split('-')[0], pre_change=self.pre,
                                           MODULE=root / 'module', DRIVER=root / 'driver', SOCKET=root / 'socket',
                                           BOOT_ID=self.boot))
        stack.enter_context(patch.object(plan, 'platform_facts', return_value=self.current))
        stack.enter_context(patch.multiple(packages, inspect_packages=lambda *a: self.plan, apply_packages=self.apply,
                                           kernel_package=lambda *a: self.owner))
        self.compare = stack.enter_context(patch.object(r, 'version_compare', return_value=0))
        stack.enter_context(patch.object(worker, '_lock', side_effect=lambda: os.open(root, os.O_RDONLY)))

    def stage(self):
        self.assertFalse(r.pending())
        self.assertTrue(r.schedule(self.host, self.plan, False, 'old', self.progress))
        self.progress.assert_called_once_with('receiver_update')
        self.assertTrue(r.pending())
        self.digest = r._digest(r.ROOT)
        self.assertEqual(r.UNIT.read_text(), r._unit(self.digest))
        self.assertIn('Before=gamesir-native.service', r.UNIT.read_text())
        self.assertEqual(json.loads((r.ROOT / 'approval.json').read_text())['boot'], BOOT)
        self.apply.assert_not_called()
        self.start.assert_not_called()

    def boot_once(self):
        self.boot.write_text(NEXT)
        r.run_boot(self.digest)

    def test_immediate_path_does_not_prepare_boot(self):
        self.needs.return_value = False
        self.assertFalse(r.schedule(self.host, self.plan, False, 'old', self.progress))
        self.assertFalse(r.pending())
        self.progress.assert_not_called()

    def test_next_boot_transaction_once_and_autostart_restored(self):
        self.stage()
        self.module.side_effect = ('old', 'old', 'new')
        self.apply.side_effect = lambda *a, **kw: self.assertFalse(kw['handover']())
        self.boot_once()
        self.assertFalse(r.pending())
        self.pre.assert_called_once_with('repair', r.PREVIOUS)
        self.assertEqual([x.args[2] for x in self.module.call_args_list], [r.PREVIOUS, r.PREVIOUS, r.TARGET])
        self.apply.assert_called_once()
        self.assertEqual(self.apply.call_args.args[:3], ('repair', self.host['kernel'], r.TARGET))
        self.compare.assert_not_called()
        self.start.assert_called_once_with([rt.SYSTEMCTL, '--system', '--no-block', 'start', rt.UNIT])
        self.enroll.assert_called_once_with(1000)
        with self.assertRaises(BackendError):
            r.run_boot(self.digest)
        self.apply.assert_called_once()

    def test_legacy_23_keeps_its_own_approval(self):
        self.host['inventory'][r.CORE] = r.LEGACY
        self.stage()
        self.boot_once()
        self.pre.assert_called_once_with('repair', r.LEGACY)
        self.apply.assert_called_once()

    def test_previous_pending_job_blocks_a_second_approval(self):
        for revision in range(24, 44):
            job = f'gamesir-native-update-{revision}'
            for path in (r.UNIT.with_name(job + '.service'), r.LINK.with_name(job + '.service'),
                         r.ROOT.with_name(job)):
                path.symlink_to(self.source / 'absent')
                with self.subTest(path=path), self.assertRaisesRegex(BackendError, r.FAILED):
                    r.pending()
                path.unlink()
        self.apply.assert_not_called()

    def test_handover_revisions_never_enter_boot_path(self):
        for revision in (plan.PUBLIC_25, plan.PUBLIC_26, plan.LOCAL_27, plan.PUBLIC_28, plan.LOCAL_29,
                         plan.PUBLIC_30, plan.PUBLIC_31, plan.PUBLIC_32, plan.LOCAL_33, plan.LOCAL_34,
                         plan.PUBLIC_35, plan.PUBLIC_36, plan.PUBLIC_37, plan.PUBLIC_38, plan.LOCAL_39, plan.LOCAL_40, plan.LOCAL_41, plan.LOCAL_42, plan.LOCAL_43, plan.TARGET):
            self.host['inventory'][r.CORE] = revision
            with self.assertRaisesRegex(BackendError, r.FAILED):
                r.schedule(self.host, self.plan, False, 'old', self.progress)
        self.assertFalse(r.pending())
        self.apply.assert_not_called()

    def test_garuda_matches_exact_system_too(self):
        self.host['distribution'] = self.current['distribution'] = 'garuda'
        self.stage()
        self.boot_once()
        self.apply.assert_called_once()

    def kernel_update(self):
        self.compare.return_value = 1
        self.current.update(kernel='7.3.10-1-cachyos', inventory={
            **self.host['inventory'], self.owner: '7.3.10-1', self.owner + '-headers': '7.3.10-1',
            'linux-cachyos-lts': '6.18.69-1', 'clang': '23.1.7-4'})
        self.plan['token'] = 'fresh-transaction'

    def test_running_kernel_updated_with_headers_lts_and_compiler(self):
        self.stage()
        self.kernel_update()
        self.module.side_effect = ('old', 'old', 'new')
        self.apply.side_effect = lambda *a, **kw: self.assertFalse(kw['handover']())
        self.boot_once()
        self.compare.assert_called_once_with('7.3.10-1', '7.3.9-2')
        self.apply.assert_called_once()
        args = self.apply.call_args.args
        self.assertEqual(args[1:4], (self.current['kernel'], r.TARGET, self.current['inventory']))
        self.assertEqual(args[5]['token'], 'fresh-transaction')
        self.assertTrue(all(call.args[0] == self.current['kernel'] for call in self.module.call_args_list))
        self.enroll.assert_called_once_with(1000)
        self.start.assert_called_once()
        self.assertFalse(r.pending())

    def test_garuda_zen_upgrade_with_legacy_receiver(self):
        self.compare.return_value = 1
        self.host.update(distribution='garuda', kernel='6.18.6-zen1-1-zen')
        self.owner = 'linux-zen'
        self.host['inventory'] = {r.CORE: r.LEGACY, self.owner: '6.18.6.zen1-1',
                                  'linux-zen-headers': '6.18.6.zen1-1'}
        self.stage()
        self.current.update(distribution='garuda', kernel='6.18.7-zen1-1-zen',
                            inventory={r.CORE: r.LEGACY, self.owner: '6.18.7.zen1-1',
                                       'linux-zen-headers': '6.18.7.zen1-1'})
        self.plan['token'] = 'new-zen'
        self.boot_once()
        self.apply.assert_called_once()
        self.assertEqual(self.apply.call_args.args[1], self.current['kernel'])

    def test_no_exception_for_downgrade_duplicate_or_flavour_change(self):
        self.stage()
        self.kernel_update()
        self.module.side_effect = None
        self.module.return_value = 'old'
        approved = json.loads((r.ROOT / 'approval.json').read_text())
        for result in (0, -1):
            self.compare.return_value = result
            with self.assertRaises(BackendError):
                r._apply(approved)
        self.compare.return_value = 1
        self.owner = 'linux-cachyos-lts'
        self.current['inventory']['linux-cachyos-lts-headers'] = '6.18.69-1'
        self.current['kernel'] = '6.18.69-1-cachyos-lts'
        with self.assertRaises(BackendError):
            self.boot_once()
        self.apply.assert_not_called()
        self.assertFalse(r.pending())

    def test_kernel_change_preserves_scope_and_requires_matching_headers(self):
        self.stage()
        self.kernel_update()
        self.module.side_effect = None
        self.module.return_value = 'old'
        approved = json.loads((r.ROOT / 'approval.json').read_text())
        for change in (dict(policy='b' * 64), dict(add_helper=True), dict(verified_previous=False),
                       dict(dependencies=['linux-cachyos-headers']), dict(repair_integrations=['steam'])):
            with patch.dict(self.plan, change), self.assertRaises(BackendError):
                r._apply(approved)
        for change in ({'linux-cachyos-headers': '7.3.9-2'}, {'gamesir-native-steam': '2'},
                       {r.CORE: r.LEGACY}, {'new-package': '1'}):
            with patch.dict(self.current['inventory'], change), self.assertRaises(BackendError):
                r._apply(approved)
        for change in (dict(distribution='garuda'), dict(restricted=True)):
            with patch.dict(self.current, change), self.assertRaises(BackendError):
                r._apply(approved)
        self.module.return_value = 'different-source'
        with self.assertRaises(BackendError):
            self.boot_once()
        self.apply.assert_not_called()
        self.start.assert_not_called()
        self.assertFalse(r.pending())

    def test_locked_handover_rechecks_previous_module_after_replanning(self):
        self.stage()
        self.kernel_update()
        self.module.side_effect = ('old', 'changed-before-commit')
        committed = Mock()

        def apply(*args, handover):
            handover()
            committed()

        self.apply.side_effect = apply
        with self.assertRaises(BackendError):
            self.boot_once()
        committed.assert_not_called()
        self.start.assert_not_called()
        self.assertFalse(r.pending())

    def test_wrong_boot_id_never_consumes_or_starts(self):
        self.stage()
        for value in (BOOT, '', 'new'):
            self.boot.write_text(value)
            with self.assertRaises(BackendError):
                r.run_boot(self.digest)
            self.assertTrue(r.pending())
        self.apply.assert_not_called()

    def test_preexisting_job_not_overwritten(self):
        self.stage()
        with self.assertRaises(BackendError):
            r.schedule(self.host, self.plan, False, 'old', self.progress)
        self.assertEqual(r._digest(r.ROOT), self.digest)

    def test_partial_publish_cleans_temporary_work(self):
        with patch.object(Path, 'symlink_to', side_effect=OSError), self.assertRaises(OSError):
            r.schedule(self.host, self.plan, False, 'old', self.progress)
        self.assertFalse(r.pending())

    def test_modified_snapshot_or_unit_never_runs(self):
        self.stage()
        data = r.ROOT / 'core.pkg.tar.gz'
        data.write_bytes(b'changed')
        with self.assertRaises(BackendError):
            self.boot_once()
        data.write_bytes(b'test')
        r.UNIT.write_text('other')
        with self.assertRaises(BackendError):
            self.boot_once()
        self.apply.assert_not_called()

    def test_unverified_or_network_delta_not_staged(self):
        for change in (dict(verified_previous=False), dict(dependencies=['dkms']),
                       dict(install_error='offline'), dict(repair_integrations=['steam'])):
            with patch.dict(self.plan, change), self.assertRaises(BackendError):
                r.schedule(self.host, self.plan, False, 'old', self.progress)
            self.assertFalse(r.pending())

    def test_established_service_or_binding_refused(self):
        self.stage()
        approved = json.loads((r.ROOT / 'approval.json').read_text())
        for path in (rt.DRIVER, rt.MODULE, rt.SOCKET):
            path.touch()
            with self.assertRaises(BackendError):
                r._apply(approved)
            path.unlink()
        for state in (dict(ActiveState='active'), dict(UnitFileState='disabled')):
            with patch.dict(self.service, state), self.assertRaises(BackendError):
                r._apply(approved)
        self.apply.assert_not_called()
        self.start.assert_not_called()

    def test_changed_kernel_inventory_plan_and_account(self):
        self.stage()
        self.module.side_effect = None
        self.module.return_value = 'old'
        approved = json.loads((r.ROOT / 'approval.json').read_text())
        for change in (dict(distribution='garuda'), dict(kernel='other'), dict(restricted=True),
                       dict(inventory={r.CORE: r.TARGET}), dict(inventory={**self.host['inventory'], 'other': '1'})):
            with patch.dict(self.current, change), self.assertRaises(BackendError):
                r._apply(approved)
        with patch.dict(self.plan, token='other'), self.assertRaises(BackendError):
            r._apply(approved)
        self.identity.return_value = ('different', 1000, 900)
        with self.assertRaises(BackendError):
            self.boot_once()
        self.assertFalse(r.pending())
        self.apply.assert_not_called()
        self.enroll.assert_not_called()

    def test_unchanged_module_never_passes_verification(self):
        self.stage()
        self.module.side_effect = ('old', 'old')
        with self.assertRaises(BackendError):
            self.boot_once()
        self.enroll.assert_not_called()
        self.start.assert_not_called()
        self.assertFalse(r.pending())

    def test_guard_failure_cleans_job_and_leaves_autostart(self):
        self.stage()
        self.apply.side_effect = BackendError('package_failed')
        self.module.side_effect = ('old', 'old')
        with (patch.object(packages, '_verified_previous', return_value=True),
              patch.object(r, 'inventory', return_value={r.CORE: r.PREVIOUS}),
              self.assertRaisesRegex(BackendError, 'package_failed')):
            self.boot_once()
        self.assertFalse(r.pending())
        self.start.assert_called_once()
        self.enroll.assert_not_called()


if __name__ == '__main__':
    unittest.main()
