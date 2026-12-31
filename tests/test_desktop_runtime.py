#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Desktop runtime checks against temporary trees, in-memory peers and fake units."""
import hashlib
import json
from pathlib import Path
import stat
import struct
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools/control_center'))
import desktop_runtime as rt
from artifacts import BackendError

KERNEL = '7.3.8-1-cachyos'
VERSION = '0.1.0.alpha3-44'
PUBLIC_26 = '0.1.0.alpha3-26'
BASE = '0.1.0.alpha3'
SOURCE = '8AF4202815708402A51EAB3'
SERVICE = ROOT / 'packaging/systemd' / rt.UNIT
PREVIOUS_SERVICE = SERVICE.read_text().replace('Wants=gamesir-8k-motion@boot.service\n', '')
BOOT = 'cdfc0395-e459-4284-a06a-aaef1db80b0b'


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        tree = tempfile.TemporaryDirectory()
        self.addCleanup(tree.cleanup)
        self.root = Path(tree.name)
        for name in ('VENDOR', 'USB', 'DRIVER', 'MODULE', 'STATE', 'SOCKET', 'BOOT_ID'):
            self.stub(rt, name, self.root / str(getattr(rt, name)).lstrip('/'))
        rt.USB.mkdir(parents=True)
        self.write(rt.BOOT_ID, BOOT)
        self.uid = 1000
        self.release = KERNEL
        self.status = ''
        self.info = {'srcversion': SOURCE, 'version': BASE, 'vermagic': KERNEL + ' SMP',
                     'gamesir_package': '44'}
        self.motion = {'version': BASE, 'vermagic': KERNEL + ' SMP', 'alias': '', 'gamesir_package': '44'}
        self.motion_queries = []
        self.reply = dict(ok=True, paused=False, devices={}, returned=False, upgrade_ready=False,
                          scan_error='', port_errors={}, tmr={'busy_ports': []})
        self.received = []
        self.changes = []
        self.steps = []
        self.fields = dict(LoadState='not-found', ActiveState='inactive', SubState='dead',
                           MainPID='0', ControlPID='0', UnitFileState='', FragmentPath='',
                           DropInPaths='', NeedDaemonReload='no')
        self.stub(rt.os, 'uname', lambda: SimpleNamespace(machine='x86_64', release=self.release))
        self.stub(rt.os, 'geteuid', lambda: self.uid)
        self.stub(rt.subprocess, 'run', Mock(side_effect=AssertionError('unexpected process')))
        self.stub(rt.socket, 'socket', Mock(side_effect=AssertionError('unexpected socket')))
        self.stub(rt, 'protected', self.protected)
        self.stub(rt, '_signature_enforced', lambda: False)
        self.stub(rt, '_change', self.change)
        self.stub(rt, '_manager', self.manager)
        self.stub(rt, '_live', lambda: self.assertEqual(self.uid, 0))
        self.stub(rt, 'command', self.command)

    def stub(self, obj, key, value):
        replaced = patch.object(obj, key, value)
        replaced.start()
        self.addCleanup(replaced.stop)

    def protected(self, path, **kwargs):
        self.assertTrue(path.is_relative_to(self.root) or path == Path('/usr/src/gamesir-native-' + BASE + '/dkms.conf'))
        return path

    def write(self, path, value):
        self.assertTrue(path.is_relative_to(self.root))
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(value)

    def save(self, paused=False, leases=None, **extra):
        state = dict(paused=paused, leases=leases or {}, recent_failures=[], attempted=['previous'],
                     budgets={'1-2': [15.0]}, boot_id=BOOT)
        state.update(extra)
        self.write(rt.STATE, json.dumps(state))
        rt.STATE.parent.chmod(0o700)
        rt.STATE.chmod(0o600)
        return state

    def command(self, args, **kwargs):
        if args[0] == rt.SYSTEMCTL:
            self.assertIn('show', args)
            self.assertEqual(args[-1], rt.UNIT)
            return '\n'.join(k + '=' + v for k, v in self.fields.items())
        if args[0] == rt.DKMS:
            self.assertEqual(args, [rt.DKMS, 'status', '-m', 'gamesir-native'])
            return self.status
        if args[-1] == 'gs8_motion':
            self.assertEqual(args, [rt.MODINFO, '-k', self.release, '-F', args[4], 'gs8_motion'])
            self.motion_queries.append(args[4])
            if not self.motion:
                raise BackendError('system_evidence_unavailable')
            return self.motion[args[4]]
        self.assertEqual(args, [rt.MODINFO, '-k', self.release, '-F', args[4], 'gs_native'])
        return self.info[args[4]]

    def change(self, args, timeout, failure):
        self.assertEqual(self.uid, 0)
        self.changes.append(args)
        if args[0] == rt.DKMS:
            self.assertEqual(args, [rt.DKMS, 'install', '-m', 'gamesir-native', '-v', BASE,
                                    '-k', self.release, '-a', 'x86_64'])
            self.build()
        elif args == [rt.SYSTEMCTL, '--system', 'enable', rt.UNIT]:
            self.fields['UnitFileState'] = 'enabled'
        elif args == [rt.SYSTEMCTL, '--system', 'start', rt.UNIT]:
            self.start()
        else:
            self.fail(f'unexpected action {args}')

    def manager(self, pid, request='status'):
        self.assertEqual((self.uid, pid), (0, 77))
        self.received.append(request)
        if request == 'resume':
            self.reply['paused'] = False
        elif request in ('pause', 'release'):
            self.reply.update(paused=True, returned=True)
        return dict(self.reply)

    def unit(self, version=VERSION):
        self.write(rt.VENDOR, SERVICE.read_text() if version in (rt.LOCAL_39, rt.LOCAL_40, rt.LOCAL_41, rt.LOCAL_42, rt.LOCAL_43, VERSION) else PREVIOUS_SERVICE)

    def package(self, version=VERSION):
        self.unit(version)
        self.fields.update(LoadState='loaded', FragmentPath=str(rt.VENDOR), UnitFileState='disabled')

    def build(self):
        self.status = f'gamesir-native/{BASE}, {self.release}, x86_64: installed'

    def start(self):
        self.fields.update(ActiveState='active', SubState='running', MainPID='77')
        self.write(rt.MODULE / 'version', BASE)
        self.write(rt.MODULE / 'srcversion', SOURCE)
        self.write(rt.MODULE / 'parameters' / 'profile_abi', '1')
        for name in ('bootstrap_mode', 'persistent_mode', 'enable_output', 'experimental_tmr'):
            self.write(rt.MODULE / 'parameters' / name, 'Y')
        for pid in rt.PIDS:
            self.write(rt.DRIVER / ('acquire_' + pid), '')
            self.write(rt.DRIVER / ('return_xpad_' + pid), '')

    def running(self):
        self.package()
        self.build()
        self.start()
        self.fields['UnitFileState'] = 'enabled'

    def receiver(self, pid='109c', live=True, gamepad=True):
        port = rt.USB / '1-2.3'
        self.write(port / 'idVendor', '3537')
        self.write(port / 'idProduct', pid)
        interface = port / '1-2.3:1.0'
        interface.mkdir(exist_ok=True)
        if not (interface / 'driver').is_symlink():
            (interface / 'driver').symlink_to(rt.DRIVER)
        if gamepad:
            self.write(interface / 'input/input7/name', 'GameSir G7 Pro')
            (interface / 'input/input7/event9').mkdir(exist_ok=True)
        self.write(interface / 'power_supply/gsnative-battery-1-2.3:1.0/online', '1' if live else '0')
        return interface

    def inspect(self):
        return rt.inspect_runtime(self.release, VERSION)

    def recovery(self, pid='109c', live=True):
        self.uid = 0
        self.running()
        port = self.receiver(pid, live).parent
        self.write(port / 'busnum', '1')
        self.write(port / 'devnum', '10')
        self.write(rt.DRIVER / ('release_upgrade_' + pid), '')
        st = port.stat()
        token = f'{BOOT}:{port.resolve()}:{st.st_dev}:{st.st_ino}:1:10:{pid}'
        d = dict(port=port.name, driver='gs_native', pid=pid, token=token)
        self.save(True, {port.name: dict(device=d)})
        row = dict(phase='blocked', observed_driver='gs_native', observed_pid=pid, pid=pid, present=True,
                   busy=False, status_conflict='', end_confirmed=True, error='return deadline')
        self.reply.update(paused=True, return_state='recoverable', devices={port.name: row})
        return port, row, d

    def complete_recovery(self, port, row, device, phase, **extra):
        self.save(False, {port.name: dict(device=device)})
        row.update(phase=phase, origin_pid=device['pid'], error='', claim_reason='recover',
                   claim_driver='free', end_confirmed=False)
        row.update(extra)
        self.reply.update(paused=False, return_state='')
        return self.reply

    def test_manager_and_desktop_worker_reconnect_without_usb_replacement(self):
        import test_service_manager as f
        import desktop_client
        import test_desktop_plan as plan
        for product in ('109c', '106b'):
            port, _, dev = self.recovery(product)
            host = f.Fake([f.service.Device(port.name, dev['token'], 'hub', product, 1, 10, 'xpad')])
            host.boot_id = BOOT
            manager = f.service.Manager(host, lambda: host.now)
            manager.tick()
            native = host.devices[port.name]
            proof = f.proof(native).replace('handover=1', 'handover=0').replace('pad=1', 'pad=0')
            host.attest[port.name] = (0, proof)
            host.complete('bootstrap', output=proof)
            manager.tick()
            manager.tick()
            self.assertEqual(manager.entries[port.name].phase, 'active')
            manager.command('release')
            manager.tick()
            host.complete('end')
            manager.tick()
            host.now += 31
            manager.tick()
            public = plan.snapshot(VERSION, state='waiting')[0]
            available = desktop_client.with_manager(public, f.service.desktop_status(manager))
            self.assertEqual(available['actions'], ['recover'])
            def peer(daemon, request='status'):
                self.assertEqual(daemon, 77)
                return manager.command(request)
            def advance(dt):
                host.now += dt
                if manager.entries[port.name].phase == 'bootstrapping':
                    fresh = proof.replace('instance_token=10', 'instance_token=42')
                    host.attest[port.name] = (0, fresh)
                    host.complete('bootstrap', output=fresh)
                manager.tick()
            with (patch.object(rt, '_manager', peer), patch.object(rt, '_saved', host.load),
                  patch.object(rt.time, 'monotonic', lambda: host.now), patch.object(rt.time, 'sleep', advance)):
                prior = rt.pre_change('recover', VERSION)
                state = rt.manager_change('recover', KERNEL, VERSION, self.steps.append, prior_paused=prior)
            self.assertEqual(state['state'], 'ready')
            self.assertEqual(host.devices[port.name], native)
            self.assertEqual(host.calls.count(('end', port.name)), 1)
            self.assertEqual(host.calls.count(('release_upgrade_' + product, port.name)), 1)
            self.assertEqual(host.calls.count(('claim', port.name)), 2)
            self.assertEqual(f.service.desktop_status(manager)['phase'], 'active')
            self.assertFalse(manager.returned() or manager.paused or host.saved['paused'])

    def test_explicit_recovery_validates_usb_and_persistent_lease_before_and_after(self):
        for pid, live, expected in (('109c', True, 'ready'), ('106b', False, 'waiting')):
            port, row, device = self.recovery(pid, live)
            self.received.clear()
            self.steps.clear()
            def peer(daemon, request='status'):
                self.assertEqual(daemon, 77)
                self.received.append(request)
                if request == 'recover':
                    return self.complete_recovery(port, row, device, 'bootstrapping')
                if not self.reply['paused']:
                    row.update(phase='active' if live else 'receiver_wait')
                return self.reply
            with patch.object(rt, '_manager', peer), patch.object(rt.time, 'sleep'):
                self.assertTrue(rt.pre_change('recover', VERSION))
                result = rt.manager_change('recover', KERNEL, VERSION, self.steps.append, prior_paused=True)
            self.assertEqual(result['state'], expected)
            self.assertEqual(self.received, ['status', 'status', 'recover', 'status'])
            self.assertEqual(self.steps, ['activating', 'verifying'])
            self.assertFalse(self.changes)

    def test_recovery_requires_private_permission_before_any_mutation(self):
        port, row, device = self.recovery()
        for change in (dict(end_confirmed=False), dict(present=False), dict(observed_driver='xpad'),
                       dict(busy=True), dict(status_conflict='conflict'), dict(observed_pid='106b')):
            with self.subTest(change=change):
                self.reply['devices'][port.name] = dict(row, **change)
                with self.assertRaises(BackendError):
                    rt.manager_change('recover', KERNEL, VERSION, self.steps.append, prior_paused=True)
        self.reply['devices'][port.name] = row
        for action in ('pause', 'resume', 'remove', 'repair', 'steam_off'):
            with self.assertRaises(BackendError):
                rt.pre_change(action, VERSION)
        self.reply.update(return_state='native')
        with self.assertRaises(BackendError):
            rt.pre_change('recover', VERSION)
        self.reply.update(return_state='recoverable')
        self.write(port / 'devnum', '11')
        with self.assertRaises(BackendError):
            rt.manager_change('recover', KERNEL, VERSION, self.steps.append, prior_paused=True)
        self.assertEqual(set(self.received), {'status'})
        self.assertFalse(self.changes or self.steps)

    def test_recovery_rejects_replacement_failed_claim_and_wrong_origin_without_retries(self):
        port, row, device = self.recovery()
        before = dict(row)
        for change in (dict(claim_reason='resume'), dict(observed_driver='xpad'),
                       dict(origin_pid='100a'), dict(error='failed'), dict(present=False), {}):
            self.received.clear()
            self.save(True, {port.name: dict(device=device)})
            self.reply.update(paused=True, return_state='recoverable')
            self.reply['devices'][port.name] = row = dict(before)
            self.write(port / 'devnum', '10')
            def peer(daemon, request='status'):
                self.received.append(request)
                if request == 'recover':
                    if not change:
                        self.write(port / 'devnum', '12')
                    return self.complete_recovery(port, row, device, 'active', **change)
                return self.reply
            with self.subTest(change=change), patch.object(rt, '_manager', peer):
                with self.assertRaises(BackendError):
                    rt.manager_change('recover', KERNEL, VERSION, self.steps.append, prior_paused=True)
                self.assertEqual(self.received, ['status', 'recover'])
        self.assertFalse(self.changes)

    def finish(self, action='install', paused=None, replaced=True):
        self.uid = 0
        return rt.finish_change(action, self.release, VERSION, self.steps.append,
                                prior_paused=paused, replaced=replaced)

    def test_profile_abi_required_for_38_through_42(self):
        self.running()
        self.assertTrue(rt._matches(rt._loaded(), BASE, SOURCE, rt.TARGET))
        self.assertTrue(rt._matches(rt._loaded(), BASE, SOURCE, rt.PUBLIC_38))
        abi = rt.MODULE / 'parameters' / 'profile_abi'
        for value in (None, '0', '2'):
            if value is None:
                abi.unlink()
            else:
                self.write(abi, value)
            self.assertFalse(rt._matches(rt._loaded(), BASE, SOURCE, rt.TARGET))
            self.assertFalse(rt._matches(rt._loaded(), BASE, SOURCE, rt.PUBLIC_38))
            self.assertTrue(rt._matches(rt._loaded(), BASE, SOURCE, rt.PUBLIC_37))

    def test_pinned_unit_matches_source(self):
        self.assertEqual(hashlib.sha256(SERVICE.read_bytes()).hexdigest(), rt.UNIT_SHA256)
        self.assertEqual(hashlib.sha256(PREVIOUS_SERVICE.encode()).hexdigest(), rt.PREVIOUS_UNIT_SHA256)
        self.assertNotEqual(rt.UNIT_SHA256, rt.PREVIOUS_UNIT_SHA256)

    def test_predecessor_cannot_be_substituted_for_target_or_vice_versa(self):
        self.running()
        self.uid = 0
        with self.assertRaisesRegex(BackendError, 'runtime_conflict'):
            rt.pre_change('repair', rt.PUBLIC_38)
        self.unit(rt.PUBLIC_38)
        self.assertEqual(rt.inspect_runtime(KERNEL, rt.PUBLIC_38)['state'], 'missing')
        self.assertEqual(rt.upgrade_source(KERNEL, rt.PUBLIC_38), SOURCE)
        self.assertFalse(self.motion_queries)
        self.assertEqual(self.inspect()['state'], 'blocked')
        with self.assertRaisesRegex(BackendError, 'runtime_conflict'):
            rt.pre_change('repair', VERSION)
        self.assertFalse(self.changes or self.received)

    def test_39_uses_current_service_but_requires_matching_predecessor_modules(self):
        self.running()
        self.assertEqual(rt._service(rt.LOCAL_39)['MainPID'], '77')
        with patch.dict(self.info, gamesir_package='39'), patch.dict(self.motion, gamesir_package='39'):
            self.assertEqual(rt.upgrade_source(KERNEL, rt.LOCAL_39), SOURCE)
            with self.assertRaises(BackendError):
                rt._module(KERNEL, BASE, VERSION)
            with patch.dict(self.motion, gamesir_package='44'), self.assertRaises(BackendError):
                rt.upgrade_source(KERNEL, rt.LOCAL_39)
        self.unit(rt.PUBLIC_38)
        with self.assertRaises(BackendError):
            rt._service(rt.LOCAL_39)

    def test_40_uses_current_service_but_requires_matching_predecessor_modules(self):
        self.running()
        self.assertEqual(rt._service(rt.LOCAL_40)['MainPID'], '77')
        with patch.dict(self.info, gamesir_package='40'), patch.dict(self.motion, gamesir_package='40'):
            self.assertEqual(rt.upgrade_source(KERNEL, rt.LOCAL_40), SOURCE)
            with self.assertRaises(BackendError):
                rt._module(KERNEL, BASE, VERSION)
            with patch.dict(self.motion, gamesir_package='44'), self.assertRaises(BackendError):
                rt.upgrade_source(KERNEL, rt.LOCAL_40)
        self.unit(rt.PUBLIC_38)
        with self.assertRaises(BackendError):
            rt._service(rt.LOCAL_40)

    def test_41_uses_current_service_but_requires_matching_predecessor_modules(self):
        self.running()
        self.assertEqual(rt._service(rt.LOCAL_41)['MainPID'], '77')
        with patch.dict(self.info, gamesir_package='41'), patch.dict(self.motion, gamesir_package='41'):
            self.assertEqual(rt.upgrade_source(KERNEL, rt.LOCAL_41), SOURCE)
            with self.assertRaises(BackendError):
                rt._module(KERNEL, BASE, VERSION)
            with patch.dict(self.motion, gamesir_package='44'), self.assertRaises(BackendError):
                rt.upgrade_source(KERNEL, rt.LOCAL_41)
        self.unit(rt.PUBLIC_38)
        with self.assertRaises(BackendError):
            rt._service(rt.LOCAL_41)

    def test_42_uses_current_service_but_requires_matching_predecessor_modules(self):
        self.running()
        self.assertEqual(rt._service(rt.LOCAL_42)['MainPID'], '77')
        with patch.dict(self.info, gamesir_package='42'), patch.dict(self.motion, gamesir_package='42'):
            self.assertEqual(rt.upgrade_source(KERNEL, rt.LOCAL_42), SOURCE)
            with self.assertRaises(BackendError):
                rt._module(KERNEL, BASE, VERSION)
            with patch.dict(self.motion, gamesir_package='44'), self.assertRaises(BackendError):
                rt.upgrade_source(KERNEL, rt.LOCAL_42)
        self.unit(rt.PUBLIC_38)
        with self.assertRaises(BackendError):
            rt._service(rt.LOCAL_42)

    def test_43_uses_current_service_but_requires_matching_predecessor_modules(self):
        self.running()
        self.assertEqual(rt._service(rt.LOCAL_43)['MainPID'], '77')
        with patch.dict(self.info, gamesir_package='43'), patch.dict(self.motion, gamesir_package='43'):
            self.assertEqual(rt.upgrade_source(KERNEL, rt.LOCAL_43), SOURCE)
            with self.assertRaises(BackendError):
                rt._module(KERNEL, BASE, VERSION)
            with patch.dict(self.motion, gamesir_package='44'), self.assertRaises(BackendError):
                rt.upgrade_source(KERNEL, rt.LOCAL_43)
        self.unit(rt.PUBLIC_38)
        with self.assertRaises(BackendError):
            rt._service(rt.LOCAL_43)

    def test_missing_stale_or_auto_loading_8k_module_never_starts_the_service(self):
        self.package()
        self.build()
        for fields in ({'alias': 'usb:v3537p0928*'}, {'version': '0.1.0.alpha39'},
                       {'vermagic': 'another-kernel SMP'}, {'gamesir_package': ''},
                       {'gamesir_package': '38'}, {'gamesir_package': '39'}, {'gamesir_package': '40'},
                       {'gamesir_package': '41'}, {'gamesir_package': '42'}, {'gamesir_package': '43'}):
            with self.subTest(fields=fields), patch.dict(self.motion, fields), self.assertRaisesRegex(
                    BackendError, 'verification_failed'):
                self.finish()
        with patch.dict(self.motion, clear=True), self.assertRaisesRegex(BackendError, 'verification_failed'):
            self.finish()
        with patch.dict(self.info, gamesir_package=''), self.assertRaisesRegex(BackendError, 'verification_failed'):
            self.finish()
        self.assertFalse(self.changes or self.received)
        self.assertEqual(set(self.motion_queries), {'version', 'vermagic', 'alias', 'gamesir_package'})

    def test_fresh_no_service_and_nothing_to_activate_without_confirmation(self):
        self.assertEqual(self.inspect()['state'], 'missing')
        self.assertIs(self.inspect()['unit'], False)
        self.assertFalse(self.changes or self.received)
        with self.assertRaises(BackendError):
            rt.finish_change('install', KERNEL, VERSION, self.steps.append, prior_paused=None, replaced=True)
        self.assertFalse(self.changes or self.received)

    def test_install_checks_manager_on_both_kernel_flavors(self):
        for kernel in ('7.3.9-2-cachyos', '7.2.11-1-garuda'):
            with self.subTest(kernel=kernel), patch.object(rt, 'MODULE', self.root / kernel):
                self.release = kernel
                self.info['vermagic'] = self.motion['vermagic'] = kernel + ' SMP'
                self.package()
                self.build()
                self.fields.update(ActiveState='inactive', SubState='dead', MainPID='0')
                self.changes.clear()
                self.received.clear()
                self.assertEqual(self.finish()['state'], 'missing')
                self.assertEqual([a[2] for a in self.changes], ['start', 'enable'])
                self.assertEqual(self.received, ['status', 'status'])
                self.assertEqual(self.steps[-1], 'verifying')

    def test_uid_pause_and_usb_do_not_change_service_approval_token(self):
        self.running()
        public = self.inspect()
        self.assertTrue(public['unit'])
        self.uid = 0
        self.receiver()
        self.save(paused=True)
        self.reply['paused'] = True
        self.assertEqual(self.inspect()['token'], public['token'])
        self.assertFalse(self.received or self.changes)
        self.fields.update(UnitFileState='disabled')
        self.assertNotEqual(self.inspect()['token'], public['token'])

    def test_only_live_native_data_and_published_gamepad_count_as_ready(self):
        self.running()
        token = self.inspect()['token']
        self.assertEqual(self.inspect()['state'], 'missing')
        self.receiver(pid='100a', gamepad=False)
        self.assertEqual(self.inspect()['state'], 'waiting')
        self.receiver(gamepad=False)
        self.assertNotEqual(self.inspect()['state'], 'ready')
        self.receiver(live=False)
        self.assertNotEqual(self.inspect()['state'], 'ready')
        interface = self.receiver()
        self.assertEqual(self.inspect()['state'], 'ready')
        self.assertEqual(self.inspect()['token'], token)
        self.assertFalse(self.received or self.changes)
        self.receiver(pid='105e')
        self.assertEqual(self.inspect()['state'], 'ready')
        (interface / 'driver').unlink()
        self.assertNotEqual(self.inspect()['state'], 'ready')

    def test_postcheck_requires_matching_cached_manager_binding(self):
        self.running()
        self.receiver()
        self.assertNotEqual(self.finish('repair', replaced=False)['state'], 'ready')
        self.reply['devices']['1-2.3'] = dict(phase='active', present=True, observed_pid='109c',
                                             observed_driver='gs_native')
        self.assertEqual(self.finish('repair', replaced=False)['state'], 'ready')
        self.reply['devices']['1-2.3']['phase'] = 'blocked'
        self.assertNotEqual(self.finish('repair', replaced=False)['state'], 'ready')

    def test_dd2_receiver_waiting_and_exact_postcheck(self):
        self.running()
        self.receiver(pid='106b', live=False)
        self.assertEqual(self.inspect()['state'], 'waiting')
        self.receiver(pid='106b')
        self.assertEqual(self.inspect()['state'], 'ready')
        entry = dict(phase='active', present=True, observed_pid='109c', observed_driver='gs_native')
        self.reply['devices']['1-2.3'] = entry
        self.assertEqual(self.finish('repair', replaced=False)['state'], 'waiting')
        entry['observed_pid'] = '106b'
        self.assertEqual(self.finish('repair', replaced=False)['state'], 'ready')

    def test_sunset_receiver_waiting_and_exact_postcheck(self):
        self.running()
        self.receiver(pid='0924', live=False)
        self.assertEqual(self.inspect()['state'], 'waiting')
        self.receiver(pid='0924')
        self.assertEqual(self.inspect()['state'], 'ready')
        entry = dict(phase='active', present=True, observed_pid='109c', observed_driver='gs_native')
        self.reply['devices']['1-2.3'] = entry
        self.assertEqual(self.finish('repair', replaced=False)['state'], 'waiting')
        entry['observed_pid'] = '0924'
        self.assertEqual(self.finish('repair', replaced=False)['state'], 'ready')

    def test_upgrade_31_accepts_old_module_but_32_needs_sunset_endpoint(self):
        self.running()
        (rt.DRIVER / 'acquire_0924').unlink()
        self.assertEqual(rt.upgrade_source(KERNEL, rt.PUBLIC_31), SOURCE)
        with self.assertRaisesRegex(BackendError, 'host_changed'):
            rt.upgrade_source(KERNEL, rt.PUBLIC_32)
        with self.assertRaisesRegex(BackendError, 'host_changed'):
            rt.upgrade_source(KERNEL, rt.LOCAL_33)
        with self.assertRaisesRegex(BackendError, 'host_changed'):
            rt.upgrade_source(KERNEL, rt.LOCAL_34)
        with self.assertRaisesRegex(BackendError, 'host_changed'):
            rt.upgrade_source(KERNEL, rt.PUBLIC_35)
        self.assertEqual(rt.inspect_runtime(KERNEL, VERSION)['state'], 'restart')
        with self.assertRaisesRegex(BackendError, 'host_changed'):
            rt.upgrade_source(KERNEL, VERSION)

    def test_each_module_requires_only_its_own_xpad_endpoints(self):
        self.running()
        for pid in rt.PIDS:
            path = rt.DRIVER / ('return_xpad_' + pid)
            path.unlink()
            with self.subTest(pid=pid):
                self.assertEqual(self.inspect()['state'], 'restart')
                self.assertEqual(rt.upgrade_source(KERNEL, rt.LOCAL_34), SOURCE)
                for version in (rt.PUBLIC_35, rt.PUBLIC_36):
                    if pid in rt.EXPERIMENTAL_PIDS:
                        self.assertEqual(rt.upgrade_source(KERNEL, version), SOURCE)
                    else:
                        with self.assertRaisesRegex(BackendError, 'host_changed'):
                            rt.upgrade_source(KERNEL, version)
            self.write(path, '')
        self.assertEqual(self.inspect()['state'], 'missing')

    def test_experimental_pause_receipts_are_scoped_to_the_new_manager(self):
        for pid in rt.EXPERIMENTAL_PIDS:
            row = dict(phase='released', pid=pid, present=True, busy=False,
                       status_conflict='', observed_pid=pid, observed_driver='xpad')
            reply = dict(paused=True, returned=True, scan_error='', port_errors={}, upgrade_ready=False,
                         tmr={'busy_ports': []}, devices={'1-1': row})
            with self.subTest(pid=pid):
                self.assertEqual(rt._pause_return(reply, VERSION), 'returned')
                self.assertIsNone(rt._pause_return(reply, rt.PUBLIC_36))
                row['observed_pid'] = '100a'
                self.assertIsNone(rt._pause_return(reply, VERSION))

    def test_sunset_pause_requires_same_identity_and_xpad(self):
        row = dict(phase='released', pid='0924', present=True, busy=False,
                   status_conflict='', observed_pid='0924', observed_driver='xpad')
        reply = dict(paused=True, returned=True, scan_error='', port_errors={}, upgrade_ready=False,
                     tmr={'busy_ports': []}, devices={'1-1': row})
        self.assertEqual(rt._pause_return(reply), 'returned')
        for change in (dict(observed_pid='105e'), dict(observed_driver='gs_native'), dict(present=False)):
            self.assertIsNone(rt._pause_return(dict(reply, devices={'1-1': dict(row, **change)})))

    def test_upgrade_26_requires_existing_features_then_the_new_106b_interface(self):
        self.running()
        self.receiver()
        for revision in (rt.LOCAL_27, rt.PUBLIC_28, rt.LOCAL_29, rt.PUBLIC_30, rt.PUBLIC_31, rt.PUBLIC_32,
                         rt.LOCAL_33, rt.LOCAL_34):
            self.assertEqual(rt.upgrade_source(KERNEL, revision), SOURCE)
        (rt.DRIVER / 'acquire_106b').unlink()
        self.unit(PUBLIC_26)
        for revision in (rt.LOCAL_27, rt.PUBLIC_28, rt.LOCAL_29, rt.PUBLIC_30, rt.PUBLIC_31, rt.PUBLIC_32,
                         rt.LOCAL_33, rt.LOCAL_34):
            self.assertEqual(rt.inspect_runtime(KERNEL, revision)['state'], 'restart')
            with self.assertRaisesRegex(BackendError, 'host_changed'):
                rt.upgrade_source(KERNEL, revision)
        self.assertEqual(rt.inspect_runtime(KERNEL, PUBLIC_26)['state'], 'ready')
        self.assertEqual(rt.upgrade_source(KERNEL, PUBLIC_26), SOURCE)
        self.unit(VERSION)
        self.assertEqual(self.inspect()['state'], 'restart')
        with self.assertRaisesRegex(BackendError, 'host_changed'):
            rt.upgrade_source(KERNEL, VERSION)
        (rt.DRIVER / 'acquire_109c').unlink()
        self.unit(PUBLIC_26)
        self.assertEqual(rt.inspect_runtime(KERNEL, PUBLIC_26)['state'], 'restart')
        with self.assertRaisesRegex(BackendError, 'host_changed'):
            rt.upgrade_source(KERNEL, PUBLIC_26)
        self.assertFalse(self.changes or self.received)

    def handover_fixture(self, port, product):
        path = rt.USB / port
        self.write(path / 'busnum', '1')
        self.write(path / 'devnum', '3')
        self.write(path / 'idVendor', '3537')
        self.write(path / 'idProduct', product)
        (path / (port + ':1.0')).mkdir()
        self.write(rt.DRIVER / ('release_upgrade_' + product), '')
        self.reply['devices'][port] = dict(phase='active', present=True, observed_pid=product,
                                          observed_driver='gs_native')
        token = f'{BOOT}:{path.resolve()}:{path.stat().st_dev}:{path.stat().st_ino}:1:3:{product}'
        return dict(device=dict(port=port, pid=product, driver='gs_native', token=token))

    def test_mixed_handover_requires_each_own_release_gate_and_lease(self):
        self.running()
        self.uid = 0
        leases = {'1-2.3': self.handover_fixture('1-2.3', '106b'), '1-4': self.handover_fixture('1-4', '109c')}
        self.save(leases=leases)
        self.reply['devices']['1-2.3']['phase'] = 'receiver_wait'
        pid, targets = rt.handover_snapshot(False)
        self.assertEqual(targets, {port: lease['device']['token'] for port, lease in leases.items()})
        rt._check_receivers(targets)
        self.assertEqual(rt._wait_handover(pid, targets), self.reply)
        (rt.DRIVER / 'release_upgrade_106b').unlink()
        with self.assertRaisesRegex(BackendError, 'runtime_conflict'):
            rt.handover_snapshot(False)
        with self.assertRaisesRegex(BackendError, 'activation_failed'):
            rt._check_receivers(targets)
        self.write(rt.DRIVER / 'release_upgrade_106b', '')
        leases['1-2.3']['device']['pid'] = '109c'
        self.save(leases=leases)
        with self.assertRaisesRegex(BackendError, 'runtime_conflict'):
            rt.handover_snapshot(False)
        with self.assertRaisesRegex(BackendError, 'activation_failed'):
            rt._wait_handover(pid, targets)
        self.assertNotIn('resume', self.received)

    def test_replacement_at_same_port_fails_before_and_after_resume(self):
        self.running()
        self.uid = 0
        lease = self.handover_fixture('1-2.3', '106b')
        self.save(leases={'1-2.3': lease})
        pid, targets = rt.handover_snapshot(False)
        for field, value in (('idProduct', '109c'), ('idVendor', '1234'), ('devnum', '4')):
            path = rt.USB / '1-2.3' / field
            previous = path.read_text()
            self.write(path, value)
            with self.assertRaisesRegex(BackendError, 'activation_failed'):
                rt._check_receivers(targets)
            self.write(path, previous)
        lease['device']['token'] = 'foreign:106b'
        self.save(leases={'1-2.3': lease})
        with self.assertRaisesRegex(BackendError, 'activation_failed'):
            rt._wait_handover(pid, targets)
        self.reply['devices']['1-2.3']['observed_pid'] = '109c'
        with self.assertRaisesRegex(BackendError, 'activation_failed'):
            rt._wait_handover(pid, targets)

    def test_verified_first_install_hook_is_not_a_stale_upgrade(self):
        self.running()
        self.assertEqual(self.finish('install')['state'], 'missing')
        self.assertFalse(self.changes)
        self.assertEqual(self.received, ['status', 'status'])
        self.received.clear()
        self.assertEqual(self.finish('repair', replaced=True)['state'], 'restart')
        self.assertFalse(self.changes or self.received)
        self.write(rt.MODULE / 'srcversion', 'stale')
        self.assertEqual(self.finish('install')['state'], 'restart')
        self.assertFalse(self.changes or self.received)

    def test_previous_module_must_still_match_when_authorizing(self):
        self.running()
        self.assertEqual(rt.upgrade_source(self.release, '0.1.0.alpha3-24'), SOURCE)
        self.write(rt.MODULE / 'srcversion', 'other')
        with self.assertRaisesRegex(BackendError, 'host_changed'):
            rt.upgrade_source(self.release, '0.1.0.alpha3-24')
        self.assertFalse(self.changes or self.received)

    def test_unchanged_build_after_update_cannot_start(self):
        self.package()
        self.build()
        self.uid = 0
        with self.assertRaisesRegex(BackendError, 'verification_failed'):
            rt.finish_change('repair', self.release, VERSION, self.steps.append,
                             prior_paused=False, replaced=True, previous_source=SOURCE)
        self.assertFalse(self.changes or self.received)
        result = rt.finish_change('repair', self.release, VERSION, self.steps.append,
                                  prior_paused=False, replaced=True, previous_source='old')
        self.assertEqual(result['state'], 'missing')

    def test_only_attested_userspace_updates_expect_an_identical_kernel_build(self):
        self.package()
        self.build()
        self.uid = 0
        old = '0.1.0.alpha3-25'
        for before, after, source in (
                ('0.1.0.alpha3-24', PUBLIC_26, SOURCE),
                (old, VERSION, SOURCE),
                (PUBLIC_26, VERSION, SOURCE),
                (rt.LOCAL_27, VERSION, SOURCE),
                (rt.PUBLIC_28, '0.1.0.alpha3-32', SOURCE),
                (rt.LOCAL_29, '0.1.0.alpha3-32', SOURCE),
                (rt.PUBLIC_30, VERSION, SOURCE),
                (rt.PUBLIC_31, VERSION, SOURCE),
                (rt.PUBLIC_32, VERSION, SOURCE),
                (rt.LOCAL_33, VERSION, SOURCE),
                (rt.LOCAL_34, VERSION, SOURCE),
                (rt.PUBLIC_35, rt.PUBLIC_36, 'unexpected'),
                (rt.PUBLIC_35, rt.PUBLIC_36, None),
                (rt.PUBLIC_35, VERSION, SOURCE),
                (rt.PUBLIC_36, VERSION, SOURCE),
                (rt.PUBLIC_37, VERSION, SOURCE),
                (rt.PUBLIC_38, VERSION, SOURCE),
                (rt.PUBLIC_32, rt.LOCAL_34, 'unexpected'),
                (rt.PUBLIC_32, rt.LOCAL_34, None),
                (rt.LOCAL_33, rt.LOCAL_34, 'unexpected'),
                (rt.LOCAL_33, rt.LOCAL_34, None),
                (rt.PUBLIC_30, rt.LOCAL_29, SOURCE),
                (rt.LOCAL_29, rt.PUBLIC_28, SOURCE),
                (rt.PUBLIC_28, rt.PUBLIC_31, 'unexpected'),
                (rt.PUBLIC_28, rt.PUBLIC_31, None),
                (rt.LOCAL_29, rt.PUBLIC_31, 'unexpected'),
                (rt.LOCAL_29, rt.PUBLIC_31, None),
                (rt.PUBLIC_30, rt.PUBLIC_31, 'unexpected'),
                (rt.PUBLIC_30, rt.PUBLIC_31, None),
                (old, PUBLIC_26, 'unexpected'),
                (old, PUBLIC_26, None)):
            self.unit(after)
            with self.subTest(before=before, after=after, source=source), self.assertRaisesRegex(
                    BackendError, 'verification_failed'):
                rt.finish_change('repair', self.release, after, self.steps.append, prior_paused=False,
                                 replaced=True, previous_source=source, verified_from=before)
        self.assertFalse(self.changes or self.received)
        state = rt.finish_change('repair', self.release, PUBLIC_26, self.steps.append, prior_paused=False,
                                 replaced=True, previous_source=SOURCE, verified_from=old)
        self.assertEqual(state['state'], 'missing')

    def test_31_requires_repair_and_package_replacement_for_identical_sources(self):
        self.package(rt.PUBLIC_31)
        self.build()
        self.uid = 0
        for before in (rt.PUBLIC_28, rt.LOCAL_29, rt.PUBLIC_30):
            for action, replaced in (('install', True), ('repair', False)):
                with self.subTest(before=before, action=action), self.assertRaisesRegex(
                        BackendError, 'verification_failed'):
                    rt.finish_change(action, self.release, rt.PUBLIC_31, self.steps.append, prior_paused=False,
                                     replaced=replaced, previous_source=SOURCE, verified_from=before)
        self.assertFalse(self.changes or self.received)

    def test_28_to_31_reacquires_same_109c_after_module_reload(self):
        self.check_same_source_handover(rt.PUBLIC_28)

    def test_29_to_31_reacquires_same_109c_after_module_reload(self):
        self.check_same_source_handover(rt.LOCAL_29)

    def test_30_to_31_reacquires_active_109c(self):
        self.check_same_source_handover(rt.PUBLIC_30)

    def test_30_to_31_reacquires_active_106b(self):
        self.check_same_source_handover(rt.PUBLIC_30, '106b')

    def test_30_to_31_reacquires_waiting_109c(self):
        self.check_same_source_handover(rt.PUBLIC_30, waiting=True)

    def test_30_to_31_reacquires_waiting_106b(self):
        self.check_same_source_handover(rt.PUBLIC_30, '106b', waiting=True)

    def test_31_to_34_requires_changed_module_and_reacquires_109c(self):
        self.check_same_source_handover(rt.PUBLIC_31, after=rt.LOCAL_34, previous='previous-build')

    def test_31_to_34_reacquires_waiting_106b(self):
        self.check_same_source_handover(rt.PUBLIC_31, '106b', waiting=True, after=rt.LOCAL_34, previous='previous-build')

    def test_32_to_34_reacquires_active_106b(self):
        self.check_same_source_handover(rt.PUBLIC_32, '106b', after=rt.LOCAL_34)

    def test_32_to_34_reacquires_waiting_109c(self):
        self.check_same_source_handover(rt.PUBLIC_32, '109c', waiting=True, after=rt.LOCAL_34)

    def test_33_to_34_reacquires_active_109c(self):
        self.check_same_source_handover(rt.LOCAL_33, '109c', after=rt.LOCAL_34)

    def test_33_to_34_reacquires_waiting_106b(self):
        self.check_same_source_handover(rt.LOCAL_33, '106b', waiting=True, after=rt.LOCAL_34)

    def test_37_to_38_reacquires_active_109c_with_changed_module(self):
        self.check_same_source_handover(rt.PUBLIC_37, after=rt.PUBLIC_38, previous='previous-build')

    def test_37_to_38_reacquires_waiting_106b_with_changed_module(self):
        self.check_same_source_handover(rt.PUBLIC_37, '106b', waiting=True,
                                        after=rt.PUBLIC_38, previous='previous-build')

    def test_37_to_38_preserves_deliberate_pause(self):
        self.check_paused_update(rt.PUBLIC_37, rt.PUBLIC_38, 'previous-build')

    def test_34_to_38_reacquires_active_109c_with_changed_module(self):
        self.check_same_source_handover(rt.LOCAL_34, after=rt.PUBLIC_38, previous='previous-build')

    def test_32_to_38_reacquires_waiting_106b_with_changed_module(self):
        self.check_same_source_handover(rt.PUBLIC_32, '106b', waiting=True,
                                        after=rt.PUBLIC_38, previous='previous-build')

    def test_36_to_38_reacquires_active_109c_with_changed_module(self):
        self.check_same_source_handover(rt.PUBLIC_36, after=rt.PUBLIC_38, previous='previous-build')

    def test_36_to_38_reacquires_waiting_106b_with_changed_module(self):
        self.check_same_source_handover(rt.PUBLIC_36, '106b', waiting=True,
                                        after=rt.PUBLIC_38, previous='previous-build')

    def test_38_to_44_reacquires_active_109c_with_changed_module(self):
        self.check_same_source_handover(rt.PUBLIC_38, after=VERSION, previous='previous-build')

    def test_38_to_44_reacquires_waiting_106b_with_changed_module(self):
        self.check_same_source_handover(rt.PUBLIC_38, '106b', waiting=True,
                                        after=VERSION, previous='previous-build')

    def test_38_to_44_preserves_deliberate_pause(self):
        self.check_paused_update(rt.PUBLIC_38, VERSION, 'previous-build')

    def test_39_to_44_reacquires_active_109c(self):
        self.check_same_source_handover(rt.LOCAL_39, after=VERSION, previous='previous-build')

    def test_39_to_44_reacquires_waiting_106b(self):
        self.check_same_source_handover(rt.LOCAL_39, '106b', waiting=True,
                                        after=VERSION, previous='previous-build')

    def test_39_to_44_keeps_deliberate_pause(self):
        self.check_paused_update(rt.LOCAL_39, VERSION, 'previous-build')

    def test_40_to_44_reacquires_active_109c(self):
        self.check_same_source_handover(rt.LOCAL_40, after=VERSION, previous='previous-build')

    def test_40_to_44_reacquires_waiting_106b(self):
        self.check_same_source_handover(rt.LOCAL_40, '106b', waiting=True,
                                        after=VERSION, previous='previous-build')

    def test_40_to_44_keeps_deliberate_pause(self):
        self.check_paused_update(rt.LOCAL_40, VERSION, 'previous-build')

    def test_41_to_44_reacquires_active_109c(self):
        self.check_same_source_handover(rt.LOCAL_41, after=VERSION, previous='previous-build')

    def test_41_to_44_reacquires_waiting_106b(self):
        self.check_same_source_handover(rt.LOCAL_41, '106b', waiting=True,
                                        after=VERSION, previous='previous-build')

    def test_41_to_44_keeps_deliberate_pause(self):
        self.check_paused_update(rt.LOCAL_41, VERSION, 'previous-build')

    def test_42_to_44_reacquires_active_109c(self):
        self.check_same_source_handover(rt.LOCAL_42, after=VERSION, previous='previous-build')

    def test_42_to_44_reacquires_waiting_106b(self):
        self.check_same_source_handover(rt.LOCAL_42, '106b', waiting=True,
                                        after=VERSION, previous='previous-build')

    def test_42_to_44_keeps_deliberate_pause(self):
        self.check_paused_update(rt.LOCAL_42, VERSION, 'previous-build')

    def test_43_to_44_reacquires_active_109c(self):
        self.check_same_source_handover(rt.LOCAL_43, after=VERSION, previous='previous-build')

    def test_43_to_44_reacquires_waiting_106b(self):
        self.check_same_source_handover(rt.LOCAL_43, '106b', waiting=True,
                                        after=VERSION, previous='previous-build')

    def test_43_to_44_keeps_deliberate_pause(self):
        self.check_paused_update(rt.LOCAL_43, VERSION, 'previous-build')

    def test_35_to_36_reacquires_active_109c(self):
        self.check_same_source_handover(rt.PUBLIC_35, after=rt.PUBLIC_36)

    def test_35_to_36_reacquires_waiting_109c(self):
        self.check_same_source_handover(rt.PUBLIC_35, waiting=True, after=rt.PUBLIC_36)

    def test_35_to_36_reacquires_active_106b(self):
        self.check_same_source_handover(rt.PUBLIC_35, '106b', after=rt.PUBLIC_36)

    def test_35_to_36_reacquires_waiting_106b(self):
        self.check_same_source_handover(rt.PUBLIC_35, '106b', waiting=True, after=rt.PUBLIC_36)

    def check_same_source_handover(self, before, product='109c', waiting=False, *,
                                   after=rt.PUBLIC_31, previous=SOURCE):
        self.package(after)
        self.build()
        self.uid = 0
        port = '1-2.3'
        lease = self.handover_fixture(port, product)
        entry = self.reply['devices'].pop(port)
        if waiting:
            entry['phase'] = 'receiver_wait'
        self.reply['paused'] = True
        self.save(paused=True)

        def manager(pid, request='status'):
            if request == 'resume':
                self.receiver(pid=product, live=not waiting, gamepad=not waiting)
                self.save(leases={port: lease})
                self.reply['devices'][port] = entry
            return self.manager(pid, request)

        with patch.object(rt, '_manager', manager):
            result = rt.finish_change('repair', self.release, after, self.steps.append, prior_paused=False,
                                      replaced=True, previous_source=previous, verified_from=before,
                                      warm=(76, {port: lease['device']['token']}))
        self.assertEqual(result['state'], 'waiting' if waiting else 'ready')
        self.assertEqual(self.received, ['status', 'resume', 'status'])
        self.assertEqual([a[2] for a in self.changes], ['start', 'enable'])

    def test_driver_34_keeps_explicit_pause_when_upgrading_32(self):
        self.check_paused_update(rt.PUBLIC_32, rt.LOCAL_34, SOURCE)

    def test_driver_34_keeps_explicit_pause_when_upgrading_33(self):
        self.check_paused_update(rt.LOCAL_33, rt.LOCAL_34, SOURCE)

    def test_driver_38_keeps_explicit_pause_when_upgrading_34(self):
        self.check_paused_update(rt.LOCAL_34, VERSION, 'previous-build')

    def test_driver_36_keeps_explicit_pause_when_upgrading_35(self):
        self.check_paused_update(rt.PUBLIC_35, rt.PUBLIC_36, SOURCE)

    def test_unchanged_source_does_not_authorize_reusing_a_running_module(self):
        self.running()
        self.uid = 0
        for before, after in (('0.1.0.alpha3-25', PUBLIC_26), (rt.PUBLIC_28, rt.LOCAL_29),
                              (rt.PUBLIC_28, rt.PUBLIC_30), (rt.LOCAL_29, rt.PUBLIC_30),
                              (rt.PUBLIC_28, rt.PUBLIC_31), (rt.LOCAL_29, rt.PUBLIC_31), (rt.PUBLIC_30, rt.PUBLIC_31),
                              (rt.PUBLIC_32, rt.LOCAL_34), (rt.LOCAL_33, rt.LOCAL_34), (rt.PUBLIC_35, rt.PUBLIC_36)):
            self.unit(after)
            args = dict(prior_paused=False, replaced=True, previous_source=SOURCE, verified_from=before)
            result = rt.finish_change('repair', self.release, after, self.steps.append, **args)
            self.assertEqual(result['state'], 'restart')
            with patch.dict(self.info, srcversion='unexpected'), self.assertRaisesRegex(
                    BackendError, 'verification_failed'):
                rt.finish_change('repair', self.release, after, self.steps.append, **args)
        self.assertFalse(self.changes or self.received)

    def test_restart_after_upgrade_still_requires_a_new_on_disk_build(self):
        self.running()
        self.uid = 0
        with self.assertRaisesRegex(BackendError, 'verification_failed'):
            rt.finish_change('repair', self.release, VERSION, self.steps.append,
                             prior_paused=False, replaced=True, previous_source=SOURCE)
        result = rt.finish_change('repair', self.release, VERSION, self.steps.append,
                                  prior_paused=False, replaced=True, previous_source='old')
        self.assertEqual(result['state'], 'restart')
        self.assertFalse(self.changes or self.received)

    def test_stale_loaded_module_never_forces_reload(self):
        self.running()
        self.write(rt.MODULE / 'srcversion', 'STALE')
        self.assertEqual(self.inspect()['state'], 'restart')
        self.assertEqual(self.finish('repair', replaced=False)['state'], 'restart')
        self.assertFalse(self.changes or self.received)

    def test_preexisting_module_on_fresh_install_is_blocked(self):
        rt.MODULE.mkdir(parents=True)
        self.assertEqual(self.inspect()['state'], 'blocked')
        self.uid = 0
        with self.assertRaisesRegex(BackendError, 'runtime_conflict'):
            rt.pre_change('install', '')
        self.assertFalse(self.changes or self.received)

    def test_inactive_repair_no_reinstall_and_no_unnecessary_start(self):
        self.package()
        self.build()
        self.assertEqual(self.inspect()['state'], 'repair')
        self.finish('repair', replaced=False)
        self.assertEqual([a[2] for a in self.changes], ['start', 'enable'])
        self.changes.clear()
        self.finish('repair', replaced=False)
        self.assertFalse(self.changes)

    def test_missing_current_build_uses_exact_kernel_then_verifies_again(self):
        self.package()
        self.status = f'gamesir-native/{BASE}, other-kernel, x86_64: installed'
        self.finish('repair', replaced=False)
        self.assertEqual(self.steps, ['building', 'activating', 'verifying'])
        self.assertEqual(self.changes[0][0], rt.DKMS)

    def test_wrong_version_vermagic_or_dkms_entry_never_start_service(self):
        self.package()
        self.build()
        for code, value in (('version', 'wrong'), ('vermagic', 'other-kernel SMP')):
            with self.subTest(code=code), patch.dict(self.info, {code: value}):
                with self.assertRaisesRegex(BackendError, 'verification_failed'):
                    self.finish()
        self.assertFalse(any(c[0] == rt.SYSTEMCTL for c in self.changes))

    def test_older_blocked_receiver_stops_update_before_any_change(self):
        self.running()
        self.unit(rt.PUBLIC_28)
        self.uid = 0
        self.save()
        for installed, driver in ((rt.PUBLIC_28, 'xpad'), (rt.LOCAL_29, None),
                                  (rt.PUBLIC_30, 'gs_native'), (rt.PUBLIC_30, 'xpad')):
            for pid in ('109c', '106b'):
                self.reply['devices'] = {'1-2': dict(pid=pid, phase='blocked', observed_driver=driver)}
                with self.assertRaisesRegex(BackendError, 'receiver_blocked'):
                    rt.pre_change('repair', installed)
        self.assertEqual(self.received, ['status'] * 8)
        self.assertEqual(self.changes, [])

    def test_30_to_31_preserves_preexisting_pause_with_no_managed_devices(self):
        self.check_paused_update(rt.PUBLIC_30, rt.PUBLIC_31, SOURCE)

    def test_31_to_34_preserves_preexisting_pause_with_no_managed_devices(self):
        self.check_paused_update(rt.PUBLIC_31, rt.LOCAL_34, 'previous-build')

    def check_paused_update(self, before, after, previous):
        self.package(after)
        self.build()
        self.uid = 0
        self.save(paused=True)
        self.reply['paused'] = True
        result = rt.finish_change('repair', self.release, after, self.steps.append, prior_paused=True,
                                  replaced=True, previous_source=previous, verified_from=before)
        self.assertEqual(result['state'], 'paused')
        self.assertNotIn('resume', self.received)

    def test_preflight_observes_and_preserves_existing_pause(self):
        self.running()
        self.uid = 0
        self.reply['paused'] = True
        self.save(paused=True)
        before = rt.pre_change('repair', VERSION)
        self.assertIs(before, True)
        result = self.finish('repair', paused=before, replaced=False)
        self.assertEqual(result['state'], 'paused')
        self.assertNotIn('resume', self.received)

    def test_preloaded_module_needs_normal_reboot_for_opt_in(self):
        self.running()
        self.write(rt.MODULE / 'parameters' / 'experimental_tmr', 'N')
        self.assertEqual(self.finish('repair', replaced=False)['state'], 'restart')
        self.assertEqual(self.changes, [])
        self.assertNotIn('resume', self.received)

    def test_fresh_load_with_disabled_option_never_reports_success(self):
        self.package()
        self.build()
        start = self.start
        def custom_config():
            start()
            self.write(rt.MODULE / 'parameters' / 'experimental_tmr', 'N')
        self.start = custom_config
        with self.assertRaisesRegex(BackendError, 'runtime_conflict'):
            self.finish()

    def request(self, action):
        self.uid = 0
        paused = rt.pre_change(action, VERSION)
        return rt.manager_change(action, KERNEL, VERSION, self.steps.append, prior_paused=paused)['state']

    def test_pause_resume_idempotent_and_integrations_preserve_pause(self):
        self.running()
        self.assertEqual(self.request('pause'), 'paused')
        self.save(paused=True)
        self.assertEqual(self.request('pause'), 'paused')
        for action in rt.INTEGRATIONS:
            self.assertEqual(self.request(action), 'paused')
        # Steam-only is internal verification after the guarded repair, not
        # another publicly invokable manager operation.
        prior = rt.pre_change('repair', VERSION)
        verified = rt.manager_change('steam_update', KERNEL, VERSION, self.steps.append, prior_paused=prior)
        self.assertEqual(verified['state'], 'paused')
        self.assertEqual(self.received.count('pause'), 1)
        self.assertNotIn('release', self.received)
        self.assertNotIn('resume', self.received)
        self.assertEqual(self.request('resume'), 'missing')
        self.save()
        self.assertEqual(self.request('resume'), 'missing')
        self.assertEqual(self.received.count('resume'), 1)
        self.assertFalse(self.changes)

    def test_pause_blocks_busy_calibration_and_unverified_return(self):
        self.running()
        self.reply['tmr'] = {'busy_ports': ['1-2']}
        with self.assertRaisesRegex(BackendError, 'runtime_conflict'):
            self.request('pause')
        self.assertNotIn('release', self.received)
        self.assertNotIn('pause', self.received)
        self.reply.update(paused=True, returned=False, tmr={'busy_ports': []})
        with patch.object(rt.time, 'monotonic', side_effect=[0, 61]):
            with self.assertRaisesRegex(BackendError, 'activation_failed'):
                self.request('pause')
        self.assertNotIn('resume', self.received)

    def paused_port(self, product, driver, phase='blocked'):
        return dict(pid=product, observed_pid=product, phase=phase, present=True,
                    observed_driver=driver, busy=False, status_conflict='')

    def direct_pause(self, product):
        port, row, device = self.recovery(product)
        owner = port / (port.name + ':1.0/driver')
        xpad = rt.DRIVER.with_name('xpad')
        xpad.mkdir(exist_ok=True)
        owner.unlink()
        owner.symlink_to(xpad)
        receipt = dict(device=dict(device, driver='xpad'), origin_pid=product)
        self.save(paused=True, paused_xpad={port.name: receipt})
        row.update(phase='released', observed_driver='xpad', origin_pid=product,
                   error='', xpad_confirmed=True)
        self.reply.update(return_state='xpad', returned=True)
        return port, row, receipt

    def test_35_direct_pause_requires_explicit_verified_resume_before_package_change(self):
        self.check_direct_pause_requires_explicit_verified_resume_before_package_change(rt.PUBLIC_35)

    def test_37_direct_pause_requires_explicit_verified_resume_before_package_change(self):
        self.check_direct_pause_requires_explicit_verified_resume_before_package_change(rt.PUBLIC_37)

    def test_36_direct_pause_requires_explicit_verified_resume_before_package_change(self):
        self.check_direct_pause_requires_explicit_verified_resume_before_package_change(rt.PUBLIC_36)

    def test_38_direct_pause_requires_explicit_verified_resume_before_package_change(self):
        self.check_direct_pause_requires_explicit_verified_resume_before_package_change(rt.PUBLIC_38)

    def check_direct_pause_requires_explicit_verified_resume_before_package_change(self, version):
        _, row, _ = self.direct_pause('109c')
        self.unit(version)
        with self.assertRaisesRegex(BackendError, 'receiver_xpad'):
            rt.pre_change('repair', version)
        with patch.dict(row, xpad_confirmed=False), self.assertRaisesRegex(BackendError, 'receiver_blocked'):
            rt.manager_change('resume', KERNEL, version, self.steps.append, prior_paused=True)
        self.assertNotIn('resume', self.received)
        result = rt.manager_change('resume', KERNEL, version, self.steps.append, prior_paused=True)
        self.assertEqual(result['state'], 'waiting')
        self.assertEqual(self.received.count('resume'), 1)

    def test_explicit_direct_pause_rechecks_receipt_and_live_xpad_before_resume(self):
        for product in ('109c', '106b'):
            with self.subTest(product=product):
                self.received.clear()
                self.direct_pause(product)
                self.assertEqual(self.request('pause'), 'paused')
                self.assertEqual(self.request('resume'), 'waiting')
                self.assertEqual(self.received.count('resume'), 1)
                self.assertNotIn('release', self.received)
        self.assertFalse(self.changes)

    def test_manager_worker_dashboard_and_resume_after_same_id_xpad_pause(self):
        import desktop_client
        import test_desktop_plan as plan
        import test_service_manager as f
        from test_service_pause import Host

        self.running()
        xpad = rt.DRIVER.with_name('xpad')
        xpad.mkdir()
        for product in ('109c', '106b', '105e', '0924'):
            interface = self.receiver(product)
            port = interface.parent
            owner = interface / 'driver'
            self.write(port / 'busnum', '1')
            self.write(port / 'devnum', '10')
            st = port.stat()
            token = f'{BOOT}:{port.resolve()}:{st.st_dev}:{st.st_ino}:1:10:{product}'
            host = Host([f.service.Device(port.name, token, 'hub', product, 1, 10, 'xpad')])
            host.boot_id = BOOT
            manager = f.service.Manager(host, lambda: host.now)
            manager.tick()
            native = host.devices[port.name]
            proof = f.proof(native)
            host.attest[port.name] = (0, proof)
            host.complete('bootstrap', output=proof)
            manager.tick()
            manager.tick()
            self.assertEqual(manager.entries[port.name].phase, 'active')

            def peer(daemon, request='status'):
                self.assertEqual(daemon, 77)
                self.assertIn(request, ('pause', 'resume', 'status'))
                return manager.command(request)

            def advance(dt):
                host.now += dt
                if manager.entries[port.name].phase == 'ending':
                    host.complete('end')
                manager.tick()
                if host.devices[port.name].driver == 'xpad' and owner.resolve() != xpad:
                    owner.unlink()
                    owner.symlink_to(xpad)

            with (self.subTest(product=product), patch.object(rt, '_manager', peer),
                  patch.object(rt, '_saved', host.load), patch.object(rt.time, 'monotonic', lambda: host.now),
                  patch.object(rt.time, 'sleep', advance)):
                self.assertEqual(self.request('pause'), 'paused')
                self.assertLess(host.now, 5)
                self.assertEqual(host.calls.count(('end', port.name)), 1)
                self.assertTrue(manager.status()['devices'][port.name]['xpad_confirmed'])
                public = plan.snapshot(VERSION, state='waiting')[0]
                result = desktop_client.with_manager(public, f.service.desktop_status(manager))
                self.assertEqual(result['manager']['return_state'], 'xpad')
                self.assertIn('resume', result['actions'])
                self.assertEqual('remove' in result['actions'], product in ('105e', '0924'))
                self.assertEqual(host.devices[port.name].token, token)
                self.assertEqual(self.request('resume'), 'waiting')
                manager.tick()
                self.assertEqual(host.devices[port.name], native)
                owner.unlink()
                owner.symlink_to(rt.DRIVER)
                host.complete('bootstrap', output=proof)
                manager.tick()
                manager.tick()
                self.assertEqual(f.service.desktop_status(manager)['phase'], 'active')
                self.assertFalse(host.saved.get('paused_xpad'))

    def test_direct_pause_does_not_authorize_package_work(self):
        self.direct_pause('109c')
        for action in ('repair', 'remove', 'install'):
            with self.subTest(action=action), self.assertRaisesRegex(BackendError, 'receiver_xpad'):
                rt.pre_change(action, VERSION)
        self.save(paused=True)
        with self.assertRaisesRegex(BackendError, 'receiver_xpad'):
            rt.pre_change('remove', VERSION)
        self.assertEqual(self.received, ['status'])
        self.assertFalse(self.changes)

    def test_direct_pause_requires_matching_idle_management_and_usb_owner(self):
        port, row, receipt = self.direct_pause('106b')
        for changes in (dict(xpad_confirmed=False), dict(xpad_confirmed=1), dict(end_confirmed=False),
                        dict(origin_pid='0924'), dict(error='stale'), dict(observed_driver='gs_native'),
                        dict(phase='active'), dict(observed_pid='109c'), dict(busy=True)):
            with self.subTest(changes=changes), patch.dict(row, changes), self.assertRaises(BackendError):
                self.request('resume')
        self.assertIsNone(rt._pause_return(self.reply, rt.LOCAL_34))
        for saved in ({}, {'1-1': receipt}, {port.name: None}, {port.name: dict(receipt, origin_pid='109c')},
                      *({port.name: dict(receipt, device=dict(receipt['device'], **fields))} for fields in (
                          dict(token='wrong:106b'), dict(port='1-4'), dict(driver='gs_native'), dict(pid='109c')))):
            self.save(paused=True, paused_xpad=saved)
            with self.subTest(saved=saved), self.assertRaises(BackendError):
                self.request('resume')
        self.save(paused=True, paused_xpad={port.name: receipt})
        self.write(port / 'devnum', '11')
        with self.assertRaises(BackendError):
            self.request('resume')
        self.write(port / 'devnum', '10')
        owner = port / (port.name + ':1.0/driver')
        owner.unlink()
        owner.symlink_to(rt.DRIVER)
        for action in ('pause', 'resume'):
            with self.subTest(action=action), self.assertRaises(BackendError):
                self.request(action)
        self.assertEqual(set(self.received), {'status'})

    def test_legacy_manager_never_receives_pause_command(self):
        self.running()
        self.unit(rt.LOCAL_34)
        self.uid = 0
        state = rt.manager_change('pause', KERNEL, rt.LOCAL_34, self.steps.append, prior_paused=False)
        self.assertEqual(state['state'], 'paused')
        self.assertEqual(self.received, ['status', 'release', 'status'])

    def test_explicit_pause_exits_on_confirmed_receiver_block_after_return_attempt(self):
        self.running()
        for product in ('106b', '109c'):
            for driver in ('gs_native', 'xpad', None):
                with self.subTest(product=product, driver=driver):
                    self.received.clear()
                    entry = self.paused_port(product, driver, 'active')
                    self.reply.update(paused=False, devices={'1-2.3': entry}, returned=False)
                    self.save()

                    def manager(pid, request='status'):
                        if request == 'pause':
                            self.received.append(request)
                            self.save(paused=True, leases={'1-2.3': {}})
                            self.reply.update(paused=True)
                            entry.update(phase='returning')
                            return dict(self.reply)
                        return self.manager(pid, request)

                    def hit_return_deadline(seconds):
                        self.assertEqual(seconds, 0.25)
                        self.assertEqual(entry['phase'], 'returning')
                        entry.update(phase='blocked')

                    with patch.object(rt, '_manager', manager), patch.object(
                            rt.time, 'sleep', side_effect=hit_return_deadline) as wait:
                        with self.assertRaisesRegex(BackendError, 'receiver_blocked'):
                            self.request('pause')
                    wait.assert_called_once()
                    self.assertEqual(self.received, ['status', 'status', 'pause', 'status'])
                    self.assertTrue(rt._saved()['paused'])
                    self.assertIn('1-2.3', rt._saved()['leases'])
        self.assertFalse(self.changes)

    def test_pause_does_not_infer_terminal_block_from_incomplete_or_busy_data(self):
        self.running()
        blocked = self.paused_port('106b', 'gs_native')
        self.reply.update(paused=True, returned=False, devices={'1-2': blocked})
        for changed in ({'scan_error': 'pending'}, {'port_errors': {'1-2': 'unavailable'}},
                        {'upgrade_ready': True}, {'tmr': {}},
                        {'devices': {'1-2': blocked, '1-4': self.paused_port('109c', 'gs_native', 'ending')}},
                        *({'devices': {'1-2': dict(blocked, **fields)}} for fields in (
                            dict(busy=True), dict(present=None), dict(status_conflict='pending'),
                            dict(observed_pid='100a'), dict(observed_driver='other'), dict(phase='returning')))):
            with self.subTest(changed=changed), patch.dict(self.reply, changed), patch.object(
                    rt.time, 'monotonic', side_effect=[0, 61]), self.assertRaisesRegex(
                    BackendError, 'activation_failed'):
                self.request('pause')
        self.assertEqual(set(self.received), {'status'})

    def test_resume_requires_clean_stable_scan_and_verified_return_on_every_port(self):
        self.running()
        self.save(paused=True)
        released = self.paused_port('100a', 'xpad', 'released')
        self.reply.update(paused=True, returned=True, devices={'1-2': released})
        for changed in ({'scan_error': 'pending'}, {'port_errors': {'1-7': 'unavailable'}},
                        {'tmr': {'busy_ports': ['1-4']}}, {'tmr': None}, {'tmr': {}},
                        {'upgrade_ready': True}, {'returned': False},
                        *({'devices': {'1-2': released, '1-4': entry}} for entry in (
                            self.paused_port('106b', 'xpad'), self.paused_port('109c', 'gs_native'),
                            self.paused_port('106b', 'xpad', 'released'), self.paused_port('100a', None, 'released'),
                            dict(released, busy=True), dict(released, present=False), dict(released, phase='ending'),
                            dict(released, observed_pid='109c'), dict(released, status_conflict='stale')))):
            with self.subTest(changed=changed), patch.dict(self.reply, changed), self.assertRaises(BackendError):
                self.request('resume')
        for field in ('scan_error', 'port_errors', 'tmr', 'upgrade_ready', 'returned'):
            with self.subTest(field=field), patch.dict(self.reply), self.assertRaises(BackendError):
                del self.reply[field]
                self.request('resume')
        self.reply.update(returned=False, devices={'1-4': self.paused_port('106b', 'xpad')})
        with self.assertRaisesRegex(BackendError, 'receiver_blocked'):
            self.request('resume')
        self.assertEqual(set(self.received), {'status'})
        self.assertTrue(rt._saved()['paused'])

    def test_resume_excludes_unresolved_saved_ownership_and_native_bindings(self):
        self.running()
        self.reply.update(paused=True, returned=True)
        with self.assertRaises(BackendError):
            self.request('resume')
        for changed in (dict(boot_id='bad'), dict(boot_id='00000000-0000-0000-0000-000000000000'),
                        dict(leases={'1-4': {}})):
            self.save(paused=True, **changed)
            with self.subTest(changed=changed), self.assertRaises(BackendError):
                self.request('resume')
        self.save(paused=True)
        (rt.DRIVER / '1-2:1.0').symlink_to(rt.USB / '1-2')
        with self.assertRaisesRegex(BackendError, 'runtime_conflict'):
            self.request('resume')
        self.assertEqual(set(self.received), {'status'})

    def test_explicit_resume_accepts_verified_stock_and_direct_xpad_returns(self):
        self.running()
        self.save(paused=True)
        self.reply.update(paused=True, returned=True, devices={'1-2': self.paused_port('100a', 'xpad', 'released'),
                                                               '1-4': self.paused_port('105e', 'xpad', 'released')})
        self.assertEqual(self.request('resume'), 'missing')
        self.assertEqual(self.received.count('resume'), 1)

    def test_manager_replacement_invalidates_block_or_resume_observation(self):
        self.running()
        self.save(paused=True)
        self.uid = 0
        previous = rt._service()
        for action, error in (('pause', 'activation_failed'), ('resume', 'runtime_conflict')):
            self.reply.update(paused=True, returned=action == 'resume',
                              devices={} if action == 'resume' else {'1-2': self.paused_port('106b', 'gs_native')})
            with self.subTest(action=action), patch.object(
                    rt, '_service', side_effect=[previous, dict(previous, MainPID='78')]), self.assertRaisesRegex(
                    BackendError, error):
                rt.manager_change(action, KERNEL, VERSION, self.steps.append, prior_paused=True)
        self.assertEqual(self.received, ['status', 'status'])

    def test_pause_must_still_be_confirmed_at_final_verification(self):
        self.running()
        self.uid = 0
        self.reply.update(paused=True, returned=True)
        with patch.object(rt, '_manager', side_effect=[self.reply, dict(self.reply, scan_error='pending')]), \
                self.assertRaisesRegex(BackendError, 'verification_failed'):
            rt.manager_change('pause', KERNEL, VERSION, self.steps.append, prior_paused=True)

    def test_no_accidental_resume_after_reinstall_or_inactive_service(self):
        self.package()
        self.build()
        self.uid = 0
        self.save(paused=True)
        self.assertIs(rt.pre_change('repair', VERSION), True)
        self.reply['paused'] = True
        self.assertEqual(self.finish(paused=True)['state'], 'paused')
        self.assertEqual(self.finish('repair', paused=None, replaced=False)['state'], 'paused')
        self.assertNotIn('resume', self.received)

    def test_only_repair_of_previously_running_unpaused_service_restores_control(self):
        self.running()
        self.uid = 0
        before = rt.pre_change('repair', VERSION)
        self.assertIs(before, False)
        self.save(paused=True)
        self.reply['paused'] = True
        self.fields.update(ActiveState='inactive', SubState='dead', MainPID='0')
        previous = rt.MODULE
        with patch.object(rt, 'MODULE', previous.with_name('reloaded')):
            self.assertEqual(self.finish('repair', paused=before)['state'], 'missing')
        self.assertEqual(self.received.count('resume'), 1)

    def test_unresolved_state_blocks_automatic_return(self):
        self.package()
        self.build()
        self.save(paused=True, leases={'port': {}})
        self.reply['paused'] = True
        with self.assertRaisesRegex(BackendError, 'runtime_conflict'):
            self.finish('repair', paused=False)
        self.assertNotIn('resume', self.received)

    def test_unit_override_mask_tampering_or_duplicate_evidence_blocks_changes(self):
        self.package()
        for key, value in (('LoadState', 'masked'), ('FragmentPath', '/other'),
                           ('DropInPaths', '/local'), ('NeedDaemonReload', 'yes'),
                           ('ControlPID', '55'), ('UnitFileState', 'static')):
            with self.subTest(key=key), patch.dict(self.fields, {key: value}):
                self.assertEqual(self.inspect()['state'], 'blocked')
                with self.assertRaisesRegex(BackendError, 'runtime_conflict'):
                    self.finish()
        self.write(rt.VENDOR, 'changed')
        self.assertEqual(self.inspect()['state'], 'blocked')
        self.assertFalse(self.changes)

    def test_no_success_when_manager_unreachable_or_persistent_enable_fails(self):
        self.package()
        self.build()
        with patch.object(rt, '_manager', side_effect=TimeoutError()):
            with self.assertRaisesRegex(BackendError, 'activation_failed'):
                self.finish()
        self.assertEqual(self.fields['UnitFileState'], 'disabled')
        with patch.object(rt, '_change', return_value=None):
            with self.assertRaisesRegex(BackendError, 'verification_failed'):
                self.finish('repair', replaced=False)

    def test_verified_removal_and_remaining_module_or_failed_dkms(self):
        removed = self.finish('remove')
        self.assertEqual(removed['state'], 'missing')
        self.assertIs(removed['unit'], False)
        self.build()
        with self.assertRaisesRegex(BackendError, 'removal_failed'):
            self.finish('remove')
        self.status = ''
        rt.MODULE.mkdir(parents=True)
        with self.assertRaisesRegex(BackendError, 'removal_failed'):
            self.finish('remove')
        self.assertFalse(self.changes or self.received)

    def test_remove_preserves_session_preferences_on_reinstall(self):
        self.uid = 0
        for paused in (False, True):
            with self.subTest(paused=paused):
                initial = self.save(paused=paused)
                self.reply['paused'] = paused
                with patch.dict(self.fields), patch.object(rt, 'MODULE', self.root / 'before'):
                    self.running()
                    before = rt.pre_change('remove', VERSION)
                    self.assertIs(before, paused)
                    self.save(paused=True)  # Existing package release hook.
                rt.VENDOR.unlink()
                self.status = ''
                self.finish('remove', paused=before, replaced=False)
                self.assertEqual(json.loads(rt.STATE.read_text()), initial)
                self.assertEqual(stat.S_IMODE(rt.STATE.stat().st_mode), 0o600)
                self.assertFalse(rt.STATE.with_name('state.new').exists())
                self.assertIs(rt.pre_change('install', ''), True if paused else None)
                self.assertNotIn('resume', self.received)

    def test_never_clear_uncertain_pause_or_unverified_removal(self):
        for extra in (dict(boot_id='older'), dict(unknown_field=True), dict(budgets=None)):
            with self.subTest(extra=extra):
                original = self.save(paused=True, **extra)
                self.finish('remove', paused=False)
                self.assertEqual(json.loads(rt.STATE.read_text()), original)
        original = self.save(paused=True)
        self.finish('remove', paused=None)
        self.assertEqual(json.loads(rt.STATE.read_text()), original)
        self.write(rt.STATE.with_name('state.new'), 'pending')
        self.finish('remove', paused=False)
        self.assertEqual(json.loads(rt.STATE.read_text()), original)
        self.assertEqual(rt.STATE.with_name('state.new').read_text(), 'pending')
        rt.STATE.with_name('state.new').unlink()
        self.build()
        with self.assertRaisesRegex(BackendError, 'removal_failed'):
            self.finish('remove', paused=False)
        self.assertEqual(json.loads(rt.STATE.read_text()), original)

    def test_retained_leases_require_a_proven_previous_boot_and_remain_untouched(self):
        for boot in ('invalid', BOOT):
            original = self.save(paused=True, leases={'port': {}}, boot_id=boot)
            with self.assertRaisesRegex(BackendError, 'removal_failed'):
                self.finish('remove', paused=False)
            self.assertEqual(json.loads(rt.STATE.read_text()), original)
        self.write(rt.BOOT_ID, 'a' + BOOT[1:])
        self.finish('remove', paused=False)
        self.assertEqual(json.loads(rt.STATE.read_text()), original)


class PrivateSocket(unittest.TestCase):
    def exchange(self, reply, *, uid=0, pid=45, mode=0o600):
        peer = Mock()
        self.peer = peer
        peer.getsockopt.return_value = struct.pack('3i', pid, uid, uid)
        peer.recv.side_effect = [reply[:4], reply[4:]]
        path = Mock()
        path.lstat.return_value = SimpleNamespace(st_mode=stat.S_IFSOCK | mode, st_uid=0)
        with patch.object(rt, 'SOCKET', path), patch.object(rt, 'protected'), \
                patch.object(rt.socket, 'socket') as sock:
            sock.return_value.__enter__.return_value = peer
            return rt._manager(45)

    def test_peer_checked_before_status_request(self):
        for case in (dict(uid=1000), dict(pid=46), dict(mode=0o666)):
            with self.subTest(case=case), self.assertRaises(BackendError):
                self.exchange(b'', **case)
            self.peer.sendall.assert_not_called()

    def test_complete_status_required(self):
        for data in (b'{}\n', b'{"ok":false}\n', b'{"ok":true,"paused":0,"devices":{}}\n',
                     b'{}\n{}\n', b'1234'):
            with self.subTest(data=data), self.assertRaises(BackendError):
                self.exchange(data)
        self.assertFalse(self.exchange(b'{"ok":true,"paused":false,"devices":{}}\n')['paused'])
        self.peer.sendall.assert_called_once_with(b'status\n')


if __name__ == '__main__':
    unittest.main()
