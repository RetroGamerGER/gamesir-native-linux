#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Connected receivers across a module replacement in the same simulated boot.

Run both installed CLIs, the manager, its socket dispatcher, the USB metadata
adapter and the desktop activation checks. Only the temporary fixture's sysfs
and state files exist to these tests. No USB, package or service operations.
"""
from contextlib import redirect_stderr, redirect_stdout
import io
import json
import os
import struct
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import test_desktop_runtime as desktop
import test_service_manager as manager_tests
from test_packaging_alpha import remove
from input_pair_readiness import Sensor

rt = desktop.rt
service = manager_tests.service
PORT = '1-2.3'
VERSION = '0.1.0.alpha3-26'
FIRST = (1 << 56) + 1
SECOND = (1 << 58) + 1


class Handoff(unittest.TestCase):
    def setUp(self):
        # Reuse the public-metadata fixture and its process and socket traps.
        self.system = desktop.RuntimeTests()
        self.addCleanup(self.system.doCleanups)
        self.system.setUp()
        self.system.uid = 0
        self.system.package(VERSION)
        self.system.build()
        self.system.fields['UnitFileState'] = 'enabled'
        self.system.stub(rt, '_manager', self.request)
        self.system.stub(rt, 'time', self)
        self.system.stub(service, 'time', self)
        self.system.stub(service.subprocess, 'Popen', Mock(side_effect=AssertionError('real child')))
        self.system.start = self.new_service
        self.sysfs = self.system.root / 'sys'
        rt.STATE.parent.mkdir(parents=True, mode=0o700)
        self.now = 10.
        self.generation = 0
        self.events = []
        self.origin = self.native = '109c'
        self.failure = ''
        self.waiting = False

    def monotonic(self):
        return self.now

    def sleep(self, seconds):
        self.assertLess(self.now + seconds, 180, 'unbounded simulated wait')
        until = self.now + seconds
        while self.now < until:
            self.now = min(self.now + .1, until)
            self.manager.tick()

    def new_service(self):
        # Reloading the module changes its ownership tokens, never the USB
        # address, physical instance, boot ID or interface inode.
        self.generation += 1
        if self.generation == 1:
            self.device = manager_tests.Adapter.fixture(self, PORT, self.origin)
            self.interface = self.device / (PORT + ':1.0')
            (rt.USB / self.interface.name).symlink_to(self.interface)
            if self.origin == '100a':
                (self.device / 'devnum').write_text('8')
        # Use distinct 64-bit module seeds. Only a cold 100a transition
        # increments the instance while retaining the original port token.
        self.tokens = ([FIRST, FIRST + int(self.origin == '100a')] if self.generation == 1
                       else [SECOND, SECOND])
        desktop.RuntimeTests.start(self.system)
        self.system.fields['MainPID'] = str(70 + self.generation)
        for name in ('return_xpad_100a', 'return_xpad_105e', 'return_xpad_0924', 'release_upgrade_109c', 'release_upgrade_106b'):
            self.system.write(rt.DRIVER / name, '')
        self.host = service.Host('/never/executed', rt.STATE.parent, self.sysfs, self.system.root / 'proc')
        self.host.load = lambda: rt._saved() or {}
        self.host.log = Mock()
        self.host.readiness_enabled = True
        self.host.input_sensor = self.sensor
        self.host.start = self.job
        self.host.poll = self.poll
        self.host.claim = self.claim
        self.host.check_return_support()
        self.manager = service.Manager(self.host, self.monotonic)
        self.events.append('start')
        self.sleep(1.2)

    def claim(self, device):
        self.assertEqual(device.driver, 'xpad' if self.generation == 1 else None)
        service.Host.claim(self.host, device)
        acquire = rt.DRIVER / ('acquire_' + device.pid)
        self.assertEqual(acquire.read_text(), self.host.claim_request(device))
        (self.interface / 'driver').unlink(missing_ok=True)
        (self.interface / 'driver').symlink_to(rt.DRIVER)
        (rt.DRIVER / device.interface).symlink_to(self.interface)
        self.events.append('claim')

    def job(self, operation, device, tokens):
        if service.requires_tokens(operation, device.pid):
            self.assertEqual(tokens, self.tokens)
        self.assertEqual(device, self.host.scan()[PORT])
        self.events.append(operation)
        return operation

    def poll(self, job):
        port, instance = self.tokens
        if job in ('bootstrap', 'boot-info'):
            if job == 'bootstrap' and self.host.scan()[PORT].pid == '100a':
                # Only the initial cold start may enumerate a new 109c.
                self.assertEqual(self.generation, 1)
                self.device.rename(self.system.root / 'before-startup')
                manager_tests.Adapter.fixture(self, PORT, self.native)
                (self.interface / 'driver').unlink()
                (self.interface / 'driver').symlink_to(rt.DRIVER)
            if self.waiting:
                state, pad, imu, text = 9, 0, 0, 'Native receiver waiting.'
            else:
                state, pad, imu, text = 7, 1, 1, 'Native startup completed.'
            if self.failure == 'stale-proof' and self.generation == 2 and job == 'boot-info':
                port, instance = FIRST, FIRST
            return (0, f'bootstrap state={state} error=0 failed_stage=0 pad={pad} imu={imu} handover=0 '
                    f'port_token={port} instance_token={instance}\n{text}')
        if job in ('input-info', 'publish-input'):
            if job == 'publish-input':
                self.system.receiver(self.native)
            meta = dict(flags=7 if job == 'publish-input' else 5, port=port, instance=instance,
                        sensor='input7', uniq=f'gsn-{self.interface.name}-{instance}', gyro=100, accel=100)
            return 0, 'input-publication ' + json.dumps(meta)
        if job == 'info':
            if self.host.scan()[PORT].pid == '100a':
                return 0, 'pid=100a state=1 error=0 OUT=0 session=0 pad=1'
            return 0, f'pid={self.native} state=1 error=0 OUT=1 session=1 pad=1'
        self.assertEqual(job, 'end')
        if self.failure == 'replaced':
            (self.device / 'devnum').write_text('11')
        return int(self.failure == 'end'), ''

    def sensor(self, binding, meta):
        self.assertEqual(meta['instance'], self.tokens[1])
        node = f'processed-{self.generation}'
        return Sensor(binding, node, node, True, (100,) * 3, (100,) * 3)

    def kernel_write(self, fd, data):
        """Stand in for the kernel only at the final write to our fake sysfs."""
        self.assertTrue(os.path.samestat(os.fstat(fd), (rt.DRIVER / ('release_upgrade_' + self.native)).stat()))
        current = self.host.scan()[PORT]
        self.assertEqual(current.driver, 'gs_native')
        self.assertTrue(rt._saved()['leases'][PORT]['end_succeeded'])
        self.assertEqual(self.events.count('end'), 1)
        self.assertEqual(data, (f'1 {current.interface} 6 9 {current.sysfs_inode} {current.parent_inode} '
                                f'{self.interface.stat().st_ino} {self.tokens[0]} {self.tokens[1]}\n').encode())
        self.events.append('detach')
        if self.failure == 'refused':
            raise OSError('kernel declined release')
        (self.interface / 'driver').unlink()
        (rt.DRIVER / current.interface).unlink()
        for name in ('input', 'power_supply'):
            path = self.interface / name
            if path.exists():
                path.rename(self.system.root / ('old-' + name))
        return len(data)

    def request(self, pid, request='status'):
        self.assertEqual(str(pid), self.system.fields['MainPID'])
        self.events.append(request)
        return dict(ok=True, **self.manager.command(request))

    def exchange(self, data):
        server = service.ControlServer(self.manager, Mock(), Mock(), self.monotonic)
        peer = Mock()
        peer.getsockopt.return_value = struct.pack('3i', 15, 0, 0)
        peer.send.side_effect = len
        server.attach(peer)
        key = SimpleNamespace(fileobj=peer)
        # A partial upgrade request must never dispatch the removal verb.
        for piece in (data[:7], data[7:]):
            if piece:
                peer.recv.return_value = piece
                server.handle(key, service.selectors.EVENT_READ)
                server.tick()
        server.handle(key, service.selectors.EVENT_WRITE)
        server.close()
        return bytes(peer.send.call_args.args[0])

    def invoke(self, argv, **kwargs):
        if argv[0] == '/usr/bin/gamesir-native':
            self.events.append(argv[1])
            with (patch.object(service.socket, 'socket') as sock, redirect_stdout(io.StringIO()),
                  patch.object(os, 'write', self.kernel_write)):
                client = sock.return_value.__enter__.return_value
                client.recv.side_effect = lambda size: self.exchange(client.sendall.call_args.args[0])
                if service.main(argv[1:]):
                    raise remove.RemovalBlocked('manager denied release')
        elif argv == ['/usr/bin/systemctl', 'stop', rt.UNIT]:
            self.events.append('stop')
            self.manager.stopping = True
            self.manager.tick()
            self.assertTrue(self.manager.upgrade_ready())
            self.assertFalse(self.manager.returned())
            self.system.fields.update(ActiveState='inactive', SubState='dead', MainPID='0')
        elif argv == ['/usr/bin/rmmod', 'gs_native']:
            self.assertFalse(rt._saved()['leases'])
            self.assertFalse((self.interface / 'driver').is_symlink())
            self.events.append('unload')
            rt.MODULE.rename(self.system.root / 'old-module')
            rt.DRIVER.rename(self.system.root / 'old-driver')
        else:
            self.fail(f'unexpected host operation {argv}')

    def guard(self, mode='--upgrade'):
        host = remove.Host()
        host.run = self.invoke
        host.service_state = lambda: dict(self.system.fields, MainPID=int(self.system.fields['MainPID']),
                                          ControlPID=0, Result='success', ExecMainCode=1, ExecMainStatus=0)
        host.unresolved_ownership = lambda **kw: bool(rt._saved()['leases'])
        host.native_bindings = lambda: list(rt.DRIVER.glob('*:*'))
        host.module_loaded = lambda: rt.MODULE.is_dir()
        # This predecessor fixture has no separately installed 8K trial.
        host.motion_loaded = lambda: False
        host.module_references = lambda: int(self.failure == 'reference')
        self.diagnostic = io.StringIO()
        with (patch.object(remove, 'Host', return_value=host), patch.object(sys, 'argv', ['hook', mode]),
              redirect_stdout(io.StringIO()), redirect_stderr(self.diagnostic)):
            return remove.main()

    def replace_module(self):
        self.new_service()
        self.assertEqual(self.manager.entries[PORT].phase, 'receiver_wait' if self.waiting else 'active')
        self.assertEqual(self.manager.entries[PORT].origin_pid, self.origin)
        old = self.host.scan()[PORT]
        self.assertEqual(old.pid, self.native)
        inode = self.interface.stat().st_ino
        previous_version = '0.1.0.alpha3-27' if self.native == '106b' else VERSION
        previous = rt.pre_change('repair', previous_version)
        witness = rt.handover_snapshot(previous, previous_version)
        self.assertEqual(witness, (71, {PORT: old.token}))
        self.assertEqual(self.guard(), 0, self.diagnostic.getvalue())
        self.assertIsNone(self.host.scan()[PORT].driver)
        self.assertFalse(rt.MODULE.exists())
        self.assertTrue(rt._saved()['paused'])
        if self.failure == 'different-device':
            (self.device / 'devnum').write_text('12')
        self.system.unit(desktop.VERSION)
        result = rt.finish_change('repair', self.system.release, desktop.VERSION, self.system.steps.append,
                                  prior_paused=previous, replaced=True, warm=witness,
                                  previous_source='A' * 24 if previous_version != desktop.VERSION else None,
                                  verified_from=previous_version)
        self.assertEqual(self.host.scan()[PORT], old)
        self.assertEqual(self.interface.stat().st_ino, inode)
        self.assertEqual(rt._saved()['boot_id'], desktop.BOOT)
        self.assertEqual(rt._saved()['leases'][PORT]['kernel_tokens'], [SECOND, SECOND])
        self.assertFalse(rt._saved()['paused'])
        lifecycle = ('start', 'claim', 'bootstrap', 'release-upgrade', 'end', 'detach', 'stop', 'unload', 'resume')
        self.assertEqual([x for x in self.events if x in lifecycle],
                         ['start', 'claim', 'bootstrap', 'release-upgrade', 'end', 'detach',
                          'stop', 'unload', 'start', 'resume', 'claim', 'bootstrap'])
        return result

    def test_direct_106b_repair_reacquires_exact_interface(self):
        self.native = self.origin = '106b'
        self.assertEqual(self.replace_module()['state'], 'ready')
        self.assertEqual(self.events.count('publish-input'), 2)

    def test_106b_from_stock_reacquires_standby_interface(self):
        self.native = '106b'
        self.origin = '100a'
        self.waiting = True
        self.assertEqual(self.replace_module()['state'], 'waiting')
        self.waiting = False
        self.sleep(4)
        self.assertEqual(self.manager.entries[PORT].phase, 'active')
        self.assertEqual(self.manager.entries[PORT].device.pid, '106b')

    def test_106b_replacement_during_end_is_never_detached(self):
        self.native = self.origin = '106b'
        self.refuse('replaced')
        self.assertNotIn('detach', self.events)

    def test_active_109c_republishes_input_on_same_usb_instance(self):
        self.assertEqual(self.replace_module()['state'], 'ready')
        self.assertEqual(self.events.count('publish-input'), 2)
        self.assertEqual(self.manager.entries[PORT].phase, 'active')

    def test_controller_initially_started_as_100a_restarts_directly_as_109c(self):
        self.origin = '100a'
        self.assertEqual(self.replace_module()['state'], 'ready')
        self.assertEqual(self.manager.entries[PORT].origin_pid, '109c')
        self.assertEqual(self.events.count('publish-input'), 2)

    def test_waiting_109c_is_reacquired_before_controller_wakes(self):
        self.waiting = True
        self.assertEqual(self.replace_module()['state'], 'waiting')
        self.assertNotIn('publish-input', self.events)
        self.waiting = False
        self.sleep(4)
        self.assertEqual(self.manager.entries[PORT].phase, 'active')
        self.assertEqual(self.events.count('publish-input'), 1)

    def refuse(self, failure, mode='--upgrade'):
        self.new_service()
        self.failure = failure
        self.assertEqual(self.guard(mode), 1)
        self.assertTrue(rt.MODULE.exists())
        self.assertNotIn('unload', self.events)
        self.assertNotIn('resume', self.events)
        self.assertLessEqual(self.events.count('end'), 1)

    def test_failed_end_never_authorizes_detach(self):
        self.refuse('end')
        self.assertIn('end', self.events)
        self.assertNotIn('detach', self.events)

    def test_open_foreign_controller_handle_leaves_original_driver_active(self):
        self.new_service()
        fd = self.host.proc / '90001/fd/7'
        fd.parent.mkdir(parents=True)
        fd.symlink_to(self.host.scan()[PORT].node)
        self.assertEqual(self.guard(), 1)
        self.assertNotIn('end', self.events)
        self.assertFalse(rt._saved()['paused'])
        self.assertEqual(self.manager.entries[PORT].phase, 'active')

    def test_calibration_in_progress_is_not_interrupted(self):
        self.new_service()
        self.manager.tmr.runs[PORT] = object()
        self.assertEqual(self.guard(), 1)
        self.assertIn(PORT, self.manager.tmr.runs)
        self.assertFalse(rt._saved()['paused'])
        self.assertNotIn('end', self.events)

    def test_replacement_during_end_is_never_detached(self):
        self.refuse('replaced')
        self.assertNotIn('detach', self.events)

    def test_declined_kernel_write_is_not_repeated(self):
        self.refuse('refused')
        self.assertEqual(self.events.count('detach'), 1)

    def test_references_still_block_module_unload(self):
        self.refuse('reference')
        self.assertEqual(self.events.count('detach'), 1)

    def test_removal_keeps_its_stricter_return_requirement(self):
        self.refuse('', '--remove')
        self.assertIn('release', self.events)
        self.assertNotIn('release-upgrade', self.events)
        self.assertNotIn('detach', self.events)

    def test_new_runtime_does_not_accept_old_instance_attestation(self):
        self.failure = 'stale-proof'
        with self.assertRaises(desktop.BackendError):
            self.replace_module()
        self.assertEqual(self.generation, 2)
        self.assertEqual(self.events.count('publish-input'), 1)

    def test_another_109c_at_same_port_is_not_a_successful_handover(self):
        self.failure = 'different-device'
        with self.assertRaises(desktop.BackendError) as error:
            self.replace_module()
        self.assertEqual(error.exception.code, 'activation_failed')
        self.assertTrue(self.manager.paused)
        self.assertNotIn('resume', self.events)
        self.assertEqual(self.events.count('publish-input'), 1)


if __name__ == '__main__':
    unittest.main()
