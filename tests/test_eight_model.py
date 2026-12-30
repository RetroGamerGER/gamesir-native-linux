#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Integrated desktop with synthetic USB lifetimes. Never open a real controller."""
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import Mock, patch

from test_desktop_ui import Controller, fixture
from test_eight_settings import Pad
from compact import CompactModel, EMPTY
from desktop_client import DesktopController
from desktop_plan import TARGET
from desktop_ui import create_desktop
from eight_hid import EXPERIMENTAL_MOTION, WIRED, RECEIVERS
from eight_model import EightModel, Channel, EightError, inventory
from PySide6.QtCore import QCoreApplication, QEvent, QObject
from PySide6.QtGui import QGuiApplication
from PySide6.QtTest import QTest


class Connected(Pad):
    def __init__(self):
        super().__init__()
        self.closed = False
        self.pulses = []

    def sample(self):
        return dict(EMPTY, connected=True, battery=82, error='', lx=-.2, ly=.3, rx=.4, ry=-.7,
                    lt=.82, rt=.20, buttons=['A', 'LB', 'L4'])

    def pulse(self, side):
        self.pulses.append(side)

    def select(self, bank):
        self.active = bank

    def close(self):
        self.closed = True


class Desktop8K(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QGuiApplication.instance() or QGuiApplication([])
        cls.app.setQuitOnLastWindowClosed(False)

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        self.enterContext(patch.object(Path, 'home', return_value=self.home))
        self.driver, self.pad = Controller(), Connected()
        self.info = self.pad.info
        self.access = Mock()
        self.access.installed.return_value = False
        self.access.usb_status.return_value = "missing"
        self.factory = Mock(return_value=self.pad)
        self.channel = Channel(lambda: self.info, self.factory, self.access)
        self.reader = Mock()
        self.reader.sample.return_value = EMPTY

    def open(self, state='available', **kw):
        self.driver.initial = fixture(state, eight=self.info.copy(), **kw)
        self.engine = create_desktop(self.driver, self.home / 'prefs.ini', auto_install=True,
                                     compact_factory=lambda model: CompactModel(model, self.reader, None),
                                     eight_factory=lambda model: EightModel(model, self.channel))
        self.addCleanup(self.close)
        self.setup = self.engine.desktop_model
        self.eight = self.setup.eight
        self.setup.setLanguage('de')
        self.engine.window.resize(938, 604)
        self.wait(lambda: self.setup.snapshot['state'] == state)

    def close(self):
        self.setup.shutdown()
        self.engine.window.close()
        self.engine.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.app.processEvents()
        self.assertFalse(self.engine.qml_errors, self.engine.qml_errors)
        self.assertEqual(self.driver.writes, [])

    def wait(self, test):
        end = time.monotonic() + 4
        while not test():
            self.assertLess(time.monotonic(), end)
            QTest.qWait(8)
        QTest.qWait(16)

    def ready(self):
        self.wait(lambda: not self.eight.action)

    def connect(self):
        self.eight.reload()
        self.ready()
        self.assertTrue(self.eight.view['connected'], self.eight.note)

    def test_dashboard_reads_active_bank_once_without_click_or_dkms(self):
        self.pad.active = 3
        self.open()
        self.assertTrue(self.engine.window.findChild(QObject, 'eightDashboard').isVisible())
        self.wait(lambda: self.eight.view['connected'])
        self.assertEqual(self.eight.settings['profile'], 3)
        self.assertFalse(self.engine.window.findChild(QObject, 'eightConnect').isVisible())
        self.assertFalse(self.engine.window.findChild(QObject, 'eightDialog').property('visible'))
        self.assertTrue(self.pad.reads)
        reads = list(self.pad.reads)
        for _ in range(3):
            self.channel.next_scan = 0
            self.eight.poll()
            self.wait(lambda: self.eight.task is None)
        self.assertEqual(self.pad.reads, reads)
        self.factory.assert_called_once()
        self.assertFalse(self.pad.pulses or self.pad.writes)
        self.assertFalse(self.setup.actions())
        self.setup.request('install')
        self.setup.compact.action('vibration')
        self.assertFalse(self.setup.compact.dialog)
        self.assertEqual(self.eight.view['battery'], 82)
        self.assertEqual(self.eight.view['settings']['rate'], 1000)
        self.assertFalse(self.reader.sample.called)
        self.access.authorize.assert_not_called()

    def test_phantom_firmware_follows_connection_and_language_and_does_not_poll(self):
        self.info.update(pid='0928', kind='receiver', name='Phantom Blade Zero', motionRevision='0142')
        self.pad.firmware = Mock(return_value=dict(controller='2.2.9', receiver='1.4.2'))
        self.open('repair', version=TARGET, installed='0.1.0.alpha3-39')
        self.wait(lambda: self.eight.view['connected'])
        self.assertIn('-41', self.eight.view['motionHint'])
        line = self.engine.window.findChild(QObject, 'eightFirmware')
        self.assertEqual(line.property('text'), 'Firmware · Controller 2.2.9 · Empfänger 1.4.2')
        self.setup.setLanguage('en')
        self.wait(lambda: 'Receiver 1.4.2' in line.property('text'))
        self.eight.poll()
        self.wait(lambda: self.eight.task is None)
        self.pad.firmware.assert_called_once()
        self.info.update(pid='0927', kind='wired', instance='second', motionRevision='0242')
        self.pad.firmware.return_value = dict(controller='2.4.2')
        self.channel.next_scan = 0
        self.wait(lambda: self.eight.view['firmware'] == 'Firmware · Controller 2.4.2')
        self.assertEqual(self.pad.firmware.call_count, 2)
        self.info.clear()
        self.channel.next_scan = 0
        self.wait(lambda: not self.eight.view['connected'])
        self.assertFalse(self.eight.view['firmware'] or self.channel.versions or line.isVisible())
        self.assertFalse(self.pad.writes or self.pad.pulses)

    def test_firmware_is_optional_but_identity_checks_remain_required(self):
        self.info.update(pid='0928', kind='receiver', name='Phantom Blade Zero', motionRevision='0142')
        self.pad.firmware = Mock(side_effect=EightError('timeout'))
        self.open()
        self.wait(lambda: self.eight.view['connected'])
        self.assertTrue(self.eight.view['canSave'])
        self.assertEqual(self.eight.view['firmware'], 'Firmware nicht bestätigt')
        self.setup.setLanguage('en')
        self.pad.firmware.side_effect = EightError('protocol')
        self.connect()
        self.assertEqual(self.eight.view['firmware'], 'Firmware unconfirmed')
        self.assertEqual(self.eight.settings['rate'], 1000)
        self.pad.firmware.side_effect = EightError('changed')
        self.eight.reload()
        self.ready()
        self.assertFalse(self.eight.view['canSave'] or self.eight.view['firmware'])
        self.assertFalse(self.pad.writes or self.pad.pulses)

    def test_unmeasured_usb_revision_explains_motion_without_version_command(self):
        self.info.update(pid='0928', kind='receiver', name='Phantom Blade Zero', usbRevision='0143')
        self.pad.firmware = Mock()
        self.open()
        self.wait(lambda: self.eight.view['connected'])
        self.assertIn('USB-Revision 0143', self.eight.view['motionHint'])
        self.assertFalse(self.eight.view['firmware'] or self.eight.view['canGyro'])
        self.setup.setLanguage('en')
        self.info.update(pid='10b8', kind='fallback', instance='fallback', usbRevision='0142')
        self.channel.next_scan = 0
        self.wait(lambda: not self.eight.view['connected'])
        self.assertEqual(self.eight.view['firmware'], 'USB revision 0142')
        self.assertTrue(self.eight.view['directMode'])
        self.assertFalse(any(self.eight.view[k] for k in ('verifiedHid', 'canRead', 'canSetup')))
        self.pad.firmware.assert_not_called()
        self.assertFalse(self.pad.writes or self.pad.pulses)

    def test_shift_is_live_read_only_until_physical_change_and_reload(self):
        self.info.update(pid='0927', kind='wired', name='Phantom Blade Zero', motionRevision='0242')
        self.pad.firmware = Mock(return_value=dict(controller='2.4.2'))
        self.pad.confirm_rate = Mock()
        self.pad.active = 5
        base = self.pad.sample()
        self.pad.sample = lambda: dict(base, **self.info, gyro=[0., 90., 0.],
                                       motion=[(time.monotonic(), (0., 90., 0.))])
        self.open()
        self.wait(lambda: self.eight.view['canGyro'])
        self.assertTrue(self.eight.view['shift'])
        self.assertIn('Shift aktiv', self.eight.view['message'])
        self.assertFalse(self.eight.view['canSave'] or self.eight.settings or self.pad.reads)
        self.pad.confirm_rate.assert_called_once_with(None)
        self.eight.pulse('left')
        self.eight.save(dict(rate=500))
        self.eight.selectProfile(2)
        self.ready()
        self.assertEqual(self.pad.active, 5)
        self.assertFalse(self.pad.writes or self.pad.pulses)
        self.pad.active = 3
        self.connect()
        self.assertTrue(self.eight.view['canSave'])
        self.assertFalse(self.eight.view['shift'])
        self.assertEqual(self.eight.settings['profile'], 3)
        self.pad.confirm_rate.assert_called_with(1000)
        self.pad.active = 5
        self.eight.selectProfile(2)
        self.ready()
        self.assertEqual(self.pad.active, 5)
        self.assertFalse(self.eight.view['canSave'] or self.pad.writes)
        self.assertTrue(self.eight.view['shift'])
        self.pad.active = 2
        self.connect()
        self.pad.active = 5
        self.eight.save(dict(rate=500))
        self.ready()
        self.assertTrue(self.eight.view['connected'] and self.eight.view['shift'])
        self.assertFalse(self.eight.view['canSave'] or self.eight.settings or self.pad.writes)

    def test_rate_readback_without_usb_change_is_automatic_and_never_resends(self):
        self.info.update(pid='0928', kind='receiver', name='Phantom Blade Zero', motionRevision='0142')
        self.pad.firmware = Mock(return_value=dict(controller='2.4.2', receiver='1.4.2'))
        self.pad.confirm_rate = Mock()
        self.pad.table[1, 46] = b'\x04'
        self.open()
        self.wait(lambda: self.eight.view['canSave'])
        self.pad.confirm_rate.assert_called_once_with(4000)
        self.eight.save(dict(rate=8000))
        self.wait(lambda: self.eight.note == 'confirmed')
        self.assertEqual(self.pad.writes, [(1, 46, b'\x05')])
        self.assertEqual(self.eight.settings['rate'], 8000)
        self.pad.confirm_rate.assert_called_with(8000)
        self.eight.save(dict(rate=4000))
        self.ready()
        self.assertEqual(self.eight.note, 'reconnect')
        self.pad.table[1, 46] = b'\x05'  # The device stayed at its previous setting.
        self.wait(lambda: self.eight.note == 'mismatch')
        self.assertEqual(self.pad.writes, [(1, 46, b'\x05'), (1, 46, b'\x04')])
        self.assertEqual(self.eight.settings['rate'], 8000)
        self.assertEqual(self.factory.call_count, 3)

    def test_driver_motion_visible_without_hid_connection_or_permission(self):
        self.info.update(pid='0928', kind='receiver', name='Phantom Blade Zero',
                         motionDriver=True, autonomous=True, motionRevision='0137')
        self.access.usb_status.return_value = 'ready'
        with patch('eight_model.motion_state') as state:
            self.factory.side_effect = EightError('permission')
            state.return_value = 'live'
            self.open('missing', installed=TARGET)
            self.wait(lambda: self.eight.view['needsAccess'])
            for value, de, en in (('live', 'auch bei geschlossener App', 'even with the app closed'),
                                  ('waiting', 'wartet', 'waiting'), ('stopped', 'gestoppt', 'stopped'),
                                  ('', 'nicht bestätigt', 'unconfirmed')):
                with self.subTest(state=value):
                    state.return_value = value
                    self.eight.poll()
                    self.wait(lambda: self.eight.task is None)
                    self.assertFalse(self.eight.view['connected'])
                    self.assertFalse(self.eight.view['canSave'])
                    self.assertFalse(self.eight.view['canGyro'])
                    self.assertEqual(self.eight.view['linuxMotion'], value == 'live')
                    self.setup.setLanguage('de')
                    self.assertIn(de, self.eight.view['motionHint'])
                    self.setup.setLanguage('en')
                    self.assertIn(en, self.eight.view['motionHint'])
            self.factory.assert_called_once()
            self.access.authorize.assert_not_called()
            state.return_value = 'live'
            self.eight.poll()
            self.wait(lambda: self.eight.task is None)
            self.assertTrue(self.eight.view['needsAccess'])
            self.assertTrue(self.eight.view['linuxMotion'])
            self.info.clear()
            self.channel.next_scan = 0
            self.eight.poll()
            self.wait(lambda: self.eight.task is None)
            self.assertFalse(self.eight.view.get('linuxMotion'))
            self.assertFalse(self.eight.view['motionHint'])
            self.access.authorize.assert_not_called()

    def test_auto_load_all_editions_after_wake_or_transport_change(self):
        self.enterContext(patch('eight_model.motion_state', return_value='waiting'))
        self.info.update(pid='10b8', kind='fallback')
        self.open()
        self.eight.timer.stop()
        for pid, kind in (('0575', 'idle'), ('', 'multiple'), ('10cc', 'unverified'),
                          ('0928', 'wired'), ('0927', 'receiver'), ('ffff', 'preview')):
            self.info.update(pid=pid, kind=kind, instance='blocked')
            self.channel.next_scan = 0
            for _ in range(2):
                self.eight.poll()
                self.wait(lambda: self.eight.task is None)
            self.assertFalse(self.eight.view['connected'])
        self.factory.assert_not_called()
        for i, pid in enumerate(sorted(WIRED | RECEIVERS), 1):
            with self.subTest(pid=pid):
                self.info.update(pid=pid, kind='wired' if pid in WIRED else 'receiver',
                                 instance='device-' + pid, motionDriver=True, autonomous=True)
                self.pad.active = 1 + i % 4
                self.channel.next_scan = 0
                self.eight.poll()
                self.wait(lambda: self.eight.task is None)
                self.assertFalse(self.eight.view['canSave'])
                self.assertFalse(self.eight.settings)
                self.eight.poll()
                self.ready()
                self.assertEqual(self.eight.settings['profile'], self.pad.active)
                self.assertEqual(self.factory.call_count, i)
        self.assertEqual(self.factory.call_count, 14)
        self.assertFalse(self.pad.pulses or self.pad.writes)
        self.access.authorize.assert_not_called()

    def test_busy_retries_are_bounded_and_reload_recovers(self):
        self.factory.side_effect = EightError('busy')
        self.open()
        self.eight.timer.stop()
        for attempt in range(3):
            if attempt:
                self.assertGreater(self.eight.auto_at, time.monotonic())
                self.eight.auto_at = 0.
            self.eight.poll()
            self.ready()
            self.assertEqual(self.factory.call_count, attempt + 1)
            self.assertEqual(self.eight.note, 'busy')
        for _ in range(3):
            self.eight.poll()
            self.wait(lambda: self.eight.task is None)
        self.assertEqual(self.factory.call_count, 3)
        self.factory.side_effect = None
        self.engine.window.findChild(QObject, 'eightReload').click()
        self.ready()
        self.assertTrue(self.eight.view['canSave'])
        self.assertFalse(self.pad.pulses or self.pad.writes)
        self.access.authorize.assert_not_called()

    def test_automatic_read_revalidates_instance_and_never_uses_stale_selection(self):
        self.open()
        self.eight.timer.stop()
        self.info.update(instance='replacement')
        self.eight.poll()
        self.ready()
        self.factory.assert_not_called()
        self.assertFalse(self.eight.settings)
        self.eight.poll()
        self.ready()
        self.factory.assert_called_once_with(self.info)
        self.assertTrue(self.eight.view['connected'])
        self.assertFalse(self.pad.pulses or self.pad.writes)

    def test_failed_edit_is_never_retried_on_same_or_new_receiver(self):
        self.open()
        self.wait(lambda: self.eight.view['canSave'])
        self.eight.timer.stop()
        self.wait(lambda: self.eight.task is None)
        with patch('eight_model.eight_settings.apply', side_effect=EightError('busy')) as apply:
            self.eight.save(dict(vib_left=55))
            self.ready()
            self.assertIsNone(self.eight.auto_at)
            self.assertFalse(self.eight.view['canSave'])
            self.info['instance'] = 'another'
            self.channel.next_scan = 0
            self.eight.poll()
            self.wait(lambda: self.eight.task is None)
            self.eight.poll()
            self.ready()
            self.assertTrue(self.eight.view['canSave'])
            self.assertEqual(self.eight.settings['vib_left'], 10)
            apply.assert_called_once()
        self.assertFalse(self.pad.pulses or self.pad.writes)

    def test_wake_on_same_receiver_after_offline_retries(self):
        self.info.update(pid='0928', kind='receiver', motionDriver=True, autonomous=True)
        self.factory.side_effect = EightError('offline')
        with patch('eight_model.motion_state', return_value='waiting') as state:
            self.open()
            self.eight.timer.stop()
            for _ in range(3):
                self.eight.auto_at = 0.
                self.eight.poll()
                self.ready()
            self.assertIsNone(self.eight.auto_at)
            self.factory.side_effect = None
            state.return_value = 'live'
            self.eight.poll()
            self.wait(lambda: self.eight.task is None)
            self.eight.poll()
            self.ready()
            self.assertTrue(self.eight.view['connected'])
        self.assertFalse(self.pad.pulses or self.pad.writes)

    def test_driver_update_from_8k_is_visible_and_requires_review(self):
        old = '0.1.0.alpha3-38'
        self.open('repair', version=TARGET, installed=old, auto_update=True)
        self.assertIn('-39', self.eight.view['motionHint'])
        self.eight.updates()
        self.wait(lambda: not self.setup.compact.task)
        self.assertEqual(self.setup.compact.update_status, 'bundled')
        line = self.engine.window.findChild(QObject, 'compactUpdateDriver')
        self.assertIn(old, line.property('text'))
        self.assertIn(TARGET, line.property('text'))
        self.engine.window.findChild(QObject, 'compactDialog').close()
        self.wait(lambda: self.eight.allowed())
        self.engine.window.findChild(QObject, 'eightSwitch').click()
        self.wait(lambda: not self.setup.job)
        self.assertFalse(self.eight.visible)
        self.assertIn('repair', self.setup.actions())
        self.engine.window.findChild(QObject, 'compactManage').click()
        self.engine.window.findChild(QObject, 'compactRepair').click()
        self.wait(lambda: self.setup.review == 'repair')
        self.assertFalse(self.driver.writes)

    def test_profile_save_and_rate_reconnect(self):
        self.open(distribution='garuda')
        self.connect()
        self.eight.selectProfile(3)
        self.ready()
        self.assertEqual(self.eight.settings['profile'], 3)
        self.eight.save(dict(vib_left=55.0))
        self.ready()
        self.assertEqual(self.eight.note, 'saved')
        self.assertEqual(self.eight.settings['vib_left'], 55)
        self.eight.pulse('right')
        self.ready()
        self.assertEqual(self.pad.pulses, ['right'])
        self.eight.save(dict(rate=8000))
        self.ready()
        self.assertEqual(self.eight.note, 'reconnect')
        self.assertFalse(self.eight.view['connected'])
        self.assertFalse(self.eight.view['canSave'])
        self.info['instance'] = 'another'
        self.channel.next_scan = 0
        self.eight.poll()
        self.wait(lambda: self.eight.info.get('instance') == 'another')
        with patch('eight_model.unrecognized_usb', return_value=[]):
            self.eight.copyDiagnostics()
        rows = self.app.clipboard().text()
        self.assertIn('USB samples', rows)
        self.assertNotIn('another', rows)
        self.assertNotIn('first', rows)
        self.wait(lambda: self.eight.note == 'confirmed')
        self.assertEqual(self.factory.call_count, 2)
        self.assertEqual(len(self.pad.writes), 2)

    def test_future_preview_never_selects_writes_or_pulses(self):
        self.info.update(pid='ffff', kind='preview')
        self.open()
        self.connect()
        self.assertFalse(self.eight.view['canSave'])
        self.assertEqual(self.eight.note, 'preview')
        self.eight.save(dict(rate=500))
        self.eight.selectProfile(3)
        self.eight.pulse('right')
        self.assertEqual((self.pad.active, self.pad.pulses, self.pad.reads, self.pad.writes), (1, [], [], []))

    def test_0927_cable_access_failure_offers_combined_setup_even_with_legacy_rule(self):
        self.info.update(pid='0927', kind='wired', name='Phantom Blade Zero')
        self.access.installed.return_value = True
        self.factory.side_effect = EightError('permission')
        self.open()
        self.wait(lambda: self.eight.view['needsAccess'])
        self.assertTrue(self.eight.view['canSetup'])
        self.assertTrue(self.eight.view['needsAccess'])
        self.assertFalse(self.eight.view['canGrant'])
        self.access.usb_status.return_value = 'ready'
        self.eight.setupUsb()
        self.ready()
        self.access.authorize.assert_called_once_with(True, setup=True)
        self.assertTrue(self.eight.view['usbReady'])
        self.assertFalse(self.eight.view['canSetup'])
        self.assertIn('neu einstecken', self.eight.view['hint'])

    def test_0928_as_receiver_on_garuda(self):
        self.info.update(pid='0928', kind='receiver', name='Phantom Blade Zero')
        self.open(distribution='garuda')
        self.wait(lambda: self.eight.view['connected'])
        self.assertTrue(self.eight.view['canSave'])
        self.assertIn('Phantom Blade Zero', self.eight.view['name'])
        self.eight.save(dict(vib_left=55))
        self.ready()
        self.assertEqual(self.eight.settings['vib_left'], 55)
        self.eight.pulse('left')
        self.ready()
        self.assertEqual(self.pad.pulses, ['left'])
        self.access.authorize.assert_not_called()

    def test_experimental_editions_show_bilingual_warning_without_phantom_setup(self):
        self.open()
        self.eight.timer.stop()
        self.eight.usb = 'missing'
        for pid in sorted(EXPERIMENTAL_MOTION):
            with self.subTest(pid=pid):
                info = dict(self.info, pid=pid, kind='wired' if pid in WIRED else 'receiver')
                self.eight.info = info
                self.eight.sample = dict(self.pad.sample(), **info, gyro=[90., 0., 0.],
                                         motion=[(time.monotonic(), (90., 0., 0.))])
                self.eight._motion(info)
                self.assertTrue(self.eight.view['canGyro'])
                self.assertTrue(self.eight.view['experimentalMotion'])
                self.assertFalse(self.eight.view['canSetup'])
                self.eight.setupUsb()
                self.setup.setLanguage('de')
                self.assertIn('Gyro experimentell', self.eight.view['hint'])
                self.setup.setLanguage('en')
                self.assertIn('Experimental gyro', self.eight.view['hint'])
        self.access.authorize.assert_not_called()

    def test_motion_cube_follows_reports_with_stick_mapping_off(self):
        self.info.update(pid='0928', kind='receiver', name='Phantom Blade Zero')
        base = self.pad.sample()
        def motion():
            return dict(base, **self.info, gyro=[0., 90., 0.],
                        motion=[(time.monotonic(), (0., 90., 0.))])
        self.pad.sample = motion
        self.open()
        self.connect()
        self.assertEqual(self.eight.settings['gyro'], 0)
        self.assertTrue(self.eight.view['canGyro'])
        self.assertFalse(self.eight.view['experimentalMotion'])
        self.assertNotIn('motion', self.eight.view)
        self.assertFalse(self.eight.gyroAxes)
        dialog = self.engine.window.findChild(QObject, 'eightDialog')
        dialog.begin('gyro', 0)
        self.wait(lambda: self.eight.gyroAxes and self.eight.gyroAxes[6] > .10)
        self.assertTrue(self.engine.window.findChild(QObject, 'eightGyro').property('live'))
        self.engine.window.findChild(QObject, 'eightGyroCenter').click()
        self.assertEqual(self.eight.gyroAxes, [1,0,0, 0,1,0, 0,0,1])
        self.wait(lambda: self.eight.gyroAxes and self.eight.gyroAxes[6] > .05)
        self.pad.sample = lambda: dict(base, **self.info, gyro=[0., 90., 0.])
        self.wait(lambda: not self.eight.gyroAxes)
        self.assertFalse(self.engine.window.findChild(QObject, 'eightGyroCenter').isEnabled())
        self.assertTrue(dialog.property('visible'))
        self.pad.sample = motion
        self.wait(lambda: self.eight.gyroAxes and self.eight.gyroAxes[6] > .05)
        dialog.close()
        self.wait(lambda: not self.eight.testing_gyro)
        self.assertFalse(self.eight.gyroAxes)
        self.assertFalse(self.pad.writes or self.pad.pulses)

    def test_batch_integration_skips_old_duplicate_and_replaced_samples(self):
        self.info.update(pid='0927', kind='wired', name='Phantom Blade Zero')
        self.open()
        self.connect()
        model = self.eight
        model.timer.stop()
        self.wait(lambda: model.task is None)
        self.assertFalse(model.view['canGyro'])
        identity = model.info.copy()
        def batch(*frames, **attrs):
            model.sample = dict(dict(connected=True, **identity, gyro=[0., 0., 0.],
                                     motion=frames), **attrs)
            model._motion(identity)
        first = (0., 0., 0.)
        speed = (0., 900., 0.)
        with patch('eight_model.time') as clock:
            start = time.monotonic() + 1
            clock.monotonic.return_value = start
            batch((start - .01, first))
            model.setGyroTest(True)
            clock.monotonic.return_value = start + .21
            batch((start - .001, speed), (start + .01, first), (start + .11, speed), (start + .21, first))
            # A 200 ms triangular impulse with both endpoints at rest.
            self.assertAlmostEqual(model.gyroAxes[6], 1., places=5)
            model.centerGyro()
            clock.monotonic.return_value = start + .35
            batch((start + .2, speed), (start + .25, first), (start + .25, speed),
                  (start + .24, speed), (start + .35, first))
            self.assertEqual(model.gyroAxes, [1,0,0, 0,1,0, 0,0,1])
            clock.monotonic.return_value = start + .4
            batch((start + .4, (float('nan'), 0, 0)))
            self.assertFalse(model.gyroAxes)
            self.assertTrue(model.testing_gyro)
            batch((start + .35, speed), instance='other')
            self.assertFalse(model.view['canGyro'])
            self.assertFalse(model.gyroAxes)
            self.assertFalse(model.testing_gyro)
        self.assertFalse(self.pad.writes)

    def test_direct_receiver_requires_no_hid_setup_and_resets_on_sleep(self):
        self.info.update(kind='direct', pid='10b8', directCapable=True, motionDriver=True,
                         autonomous=True, motionRevision='0137', name='')
        native = Mock()
        self.channel.direct = Mock(return_value=native)
        gyro = [0., 90., 0.]
        native.sample.side_effect = lambda: dict(EMPTY, **self.info, connected=True, error='',
                                                 buttons=['A', 'R4'], gyro=gyro,
                                                 linuxMotion=True, linuxMotionState='live',
                                                 motion=[(time.monotonic(), gyro)])
        self.open('missing', installed=TARGET)
        self.wait(lambda: self.eight.view['canGyro'])
        self.assertIn('HID', self.eight.view['status'])
        self.assertIn('ausschalten', self.eight.view['motionHint'])
        self.assertEqual(self.eight.view['battery'], -1)
        self.assertEqual(self.eight.view['settings'], {})
        self.assertFalse(any(self.eight.view[k] for k in ('canRead','canSave','canGrant','canRevoke','canSetup')))
        self.eight.reload()
        self.eight.save(dict(rate=500))
        self.eight.selectProfile(2)
        self.eight.setupUsb()
        self.eight.grant()
        self.eight.revoke()
        self.eight.pulse('left')
        self.assertFalse(self.eight.action)
        self.channel.direct.assert_called_once()
        self.engine.window.findChild(QObject, 'eightEditgyro').click()
        self.wait(lambda: self.eight.gyroAxes and self.eight.gyroAxes[6] > .05)
        self.info.update(kind='idle', pid='0575', instance='asleep')
        self.channel.next_scan = 0.
        self.wait(lambda: not self.eight.view['connected'])
        self.assertFalse(self.eight.view['canGyro'] or self.eight.gyroAxes or self.eight.view['buttons'])
        self.factory.assert_not_called()
        native.close.assert_called_once()
        self.access.authorize.assert_not_called()

    def test_unrecognized_revision_keeps_basic_inputs_without_authorization_or_upgrade(self):
        self.info.update(kind='fallback', pid='10b8', basicHid=True, usbRevision='0229', name='')
        native = Mock()
        self.channel.direct = Mock(return_value=native)
        native.sample.return_value = dict(EMPTY, connected=True, error='', buttons=['A'], lx=.4)
        self.open('repair', version=TARGET, installed='0.1.0.alpha3-41', auto_update=True)
        self.wait(lambda: self.eight.view['connected'])
        view = self.eight.view
        self.assertTrue(view['basicHid'] and view['verifiedHid'] and view['directMode'])
        self.assertEqual(view['firmware'], 'USB-Revision 0229')
        self.assertEqual(view['buttons'], ['A'])
        self.assertEqual(view['lx'], .4)
        self.assertIn('Linux', view['hint'])
        self.assertNotIn('Treiber', view['hint'])
        self.assertFalse(any(view[k] for k in ('hidReceiver', 'canSetup', 'canRead', 'canSave', 'canGyro',
                                              'canGrant', 'canRevoke')))
        self.eight.setupUsb()
        self.eight.save(dict(rate=500))
        self.eight.reload()
        self.eight.pulse('left')
        self.setup.setLanguage('en')
        self.assertEqual(self.eight.view['firmware'], 'USB revision 0229')
        self.assertIn('standard Linux inputs', self.eight.view['hint'])
        self.assertFalse(self.eight.action or self.setup.review)
        self.factory.assert_not_called()
        self.access.authorize.assert_not_called()

    def test_0137_existing_direct_driver_needs_no_upgrade(self):
        self.info.update(kind='fallback', pid='10b8', usbRevision='0137', directCapable=True)
        self.open('repair', version=TARGET, installed='0.1.0.alpha3-40', auto_update=True)
        self.assertEqual(self.eight.view['firmware'], 'Empfänger · USB-Revision 0137')
        self.assertIn('inaktiv', self.eight.view['hint'])
        self.assertNotIn('Reparieren', self.eight.view['hint'])
        self.assertFalse(self.setup.review)
        self.access.authorize.assert_not_called()

    def test_direct_candidate_before_install_uses_review_not_hid(self):
        self.info.update(kind='fallback', pid='10b8', directCapable=True, usbRevision='0137')
        self.open()
        self.assertIn('-40', self.eight.view['hint'])
        self.assertFalse(self.eight.view['canGrant'])
        self.assertFalse(self.engine.window.findChild(QObject, 'eightReload').isVisible())
        self.engine.window.findChild(QObject, 'eightSwitch').click()
        self.wait(lambda: not self.setup.job)
        self.assertIn('install', self.setup.actions())
        self.factory.assert_not_called()
        self.access.authorize.assert_not_called()

    def test_direct_candidate_can_review_previous_driver_upgrade(self):
        self.info.update(kind='fallback', pid='10b8', directCapable=True, usbRevision='0142')
        self.open('repair', version=TARGET, installed='0.1.0.alpha3-41', auto_update=True)
        self.assertTrue(self.eight.visible)
        self.assertIn('-42', self.eight.view['hint'])
        switch = self.engine.window.findChild(QObject, 'eightSwitch')
        self.assertIn(switch.property('text'), self.eight.view['hint'])
        self.assertIn('Treiber verwalten', self.eight.view['hint'])
        self.setup.setLanguage('en')
        self.assertIn('driver -42', self.eight.view['hint'])
        self.assertIn(switch.property('text'), self.eight.view['hint'])
        self.assertFalse(self.eight.view['connected'] or self.setup.review)
        hint = self.eight.view['hint']
        switch.click()
        self.wait(lambda: not self.setup.job)
        self.assertIn('repair', self.setup.actions())
        for button in ('compactManage', 'compactRepair'):
            action = self.engine.window.findChild(QObject, button)
            self.assertIn(action.property('text'), hint)
            action.click()
        self.wait(lambda: self.setup.review == 'repair')
        self.factory.assert_not_called()
        self.access.authorize.assert_not_called()

    def test_driver_39_is_sufficient_for_xinput_motion_only(self):
        self.info.update(kind='receiver', pid='0928', name='Phantom Blade Zero')
        self.open('repair', version=TARGET, installed='0.1.0.alpha3-39', auto_update=True)
        self.assertIn('Linux-Gyro inaktiv', self.eight.view['motionHint'])
        self.assertNotIn('-40', self.eight.view['motionHint'])

    def test_direct_recovers_from_missing_evdev_permission_without_hid_authorization(self):
        self.info.update(kind='direct', pid='10b8', directCapable=True, motionDriver=True,
                         autonomous=True, motionRevision='0137', name='')
        native = Mock()
        self.channel.direct = Mock(return_value=native)
        native.sample.return_value = dict(EMPTY, error='permission')
        self.open('missing', installed=TARGET)
        self.wait(lambda: self.eight.view['needsAccess'])
        self.assertIn('Linux-Gamepad', self.eight.view['hint'])
        self.assertFalse(self.eight.view['canGrant'])
        native.sample.return_value = dict(EMPTY, **self.info, connected=True, error='', buttons=['R5'])
        self.eight.poll()
        self.wait(lambda: self.eight.view['connected'])
        self.assertFalse(self.eight.view['needsAccess'] or self.eight.view['canGyro'])
        self.assertEqual(self.eight.view['buttons'], ['R5'])
        self.assertIn('Linux-Sensor', self.eight.view['hint'])
        self.factory.assert_not_called()
        self.access.authorize.assert_not_called()

    def test_setup_fallback_only_changes_usb_after_consent(self):
        self.info.update(pid='10b8', kind='fallback', directCapable=True, usbRevision='0142')
        self.open()
        self.eight.poll()
        self.wait(lambda: self.eight.view['canSetup'])
        self.assertIn('-42', self.eight.view['hint'])
        self.access.authorize.assert_not_called()
        self.access.authorize.side_effect = EightError('cancelled')
        self.eight.setupUsb()
        self.ready()
        self.assertEqual(self.eight.note, 'cancelled')
        self.assertFalse(self.eight.view['usbReady'])
        self.access.authorize.side_effect = None
        self.access.usb_status.return_value = 'ready'
        self.eight.setupUsb()
        self.ready()
        self.assertTrue(self.eight.view['usbReady'])
        self.assertNotIn('2 Sekunden', self.eight.view['hint'])
        self.assertFalse(self.eight.view['canRead'])
        self.factory.assert_not_called()
        self.info.update(pid='0928', kind='receiver', instance='fresh')
        self.eight.poll()
        self.wait(lambda: self.eight.view['connected'])
        self.factory.assert_called_once_with(self.info)

    def test_changed_device_prevents_usb_setup(self):
        self.info.update(pid='10b8', kind='fallback', directCapable=True, usbRevision='0142')
        self.open()
        self.eight.poll()
        self.wait(lambda: self.eight.view['canSetup'])
        self.info.update(pid='1034', kind='wired', instance='fresh')
        self.eight.setupUsb()
        self.ready()
        self.access.authorize.assert_not_called()
        self.assertFalse(self.eight.view['canSetup'])

    def test_existing_optional_xinput_setup_can_be_removed_from_verified_hid(self):
        self.info.update(pid='10b8', kind='fallback', directCapable=True, usbRevision='0142')
        self.access.usb_status.return_value = 'ready'
        self.open()
        self.wait(lambda: self.eight.view['canRevoke'])
        self.access.authorize.assert_not_called()
        self.access.usb_status.return_value = 'missing'
        self.eight.revoke()
        self.ready()
        self.access.authorize.assert_called_once_with(False)
        self.assertFalse(self.eight.view['canRevoke'])
        self.assertTrue(self.eight.view['canSetup'])
        self.factory.assert_not_called()

    def test_10b8_only_diagnosis_until_verified_usb_lifetime(self):
        self.info.update(pid='10b8', kind='fallback')
        self.open()
        self.eight.reload()
        self.eight.grant()
        self.assertFalse(self.eight.view['canRead'])
        self.factory.assert_not_called()
        self.access.authorize.assert_not_called()
        self.info.update(pid='0914', kind='receiver', instance='fresh')
        self.eight.poll()
        self.wait(lambda: self.eight.view['connected'])
        self.factory.assert_called_once_with(self.info)

    def test_replaced_before_save(self):
        self.open()
        self.connect()
        self.info['instance'] = 'replacement'
        self.eight.save(dict(vib_left=90))
        self.ready()
        self.assertFalse(self.eight.view['canSave'])
        self.assertTrue(self.pad.closed)
        self.assertFalse(self.pad.writes)

    def test_access_denial_and_explicit_revoke(self):
        self.factory.side_effect = EightError('permission')
        self.open()
        self.wait(lambda: self.eight.view['canGrant'])
        self.access.authorize.assert_not_called()
        self.assertTrue(self.eight.view['canGrant'])
        self.access.installed.return_value = True
        self.eight.grant()
        self.ready()
        self.access.authorize.assert_called_once_with(True)
        self.assertTrue(self.eight.view['canRevoke'])
        self.eight.revoke()
        self.ready()
        self.access.authorize.assert_called_with(False)
        self.assertFalse(self.eight.view['canRead'])
        self.eight.poll()
        self.wait(lambda: self.eight.task is None)
        self.factory.assert_called_once()

    def test_native_in_use_requires_explicit_switch(self):
        self.open('active')
        self.assertFalse(self.eight.visible)
        self.assertTrue(self.engine.window.findChild(QObject, 'showEight').isVisible())
        self.eight.switchDevice()
        self.assertTrue(self.eight.visible)
        self.connect()
        self.eight.switchDevice()
        self.wait(lambda: not self.setup.job)
        self.assertTrue(self.pad.closed)
        self.assertFalse(self.eight.visible)

    def test_8k_updates_without_installed_driver(self):
        self.open()
        self.eight.updates()
        self.wait(lambda: not self.setup.compact.task)
        self.assertEqual(self.setup.compact.dialog, 'updates')
        self.assertEqual(self.setup.compact.result, 'offline')
        self.assertFalse(self.setup.compact.update_status)
        self.engine.window.findChild(QObject, 'compactDialog').close()
        self.wait(lambda: self.eight.allowed())

    def test_no_package_review_until_switching_to_native(self):
        self.open()
        self.eight.switchDevice()
        self.wait(lambda: not self.setup.job)
        self.assertFalse(self.setup.review)
        self.assertIn('install', self.setup.actions())
        self.eight.switchDevice()
        self.assertTrue(self.eight.visible)
        self.assertFalse(self.setup.actions())

    def test_disappearance_during_preflight_keeps_dkms_opt_in(self):
        scan = Mock(side_effect=[self.info, None])
        client = DesktopController(object(), inspect=lambda uid: [fixture()], eight_reader=scan)
        with patch('eight_access.installed', return_value=False):
            view = client.inspect()
        self.assertEqual(view['eight'], self.info)
        self.assertEqual(view['fingerprint'], 'a' * 64)

    def test_future_pid_only_gets_diagnostics(self):
        with patch('eight_model.scan', return_value=None), patch('eight_model.unrecognized_usb',
              return_value=['3537:abcd  IF0=ff/5d/01  IF1=03/00/00']):
            self.info = inventory()
        self.assertEqual(self.info['pid'], 'abcd')
        self.open()
        self.assertFalse(self.eight.view['canRead'])
        with patch('eight_model.unrecognized_usb', return_value=[]):
            self.eight.copyDiagnostics()
        self.assertIn('3537:abcd', self.app.clipboard().text())
        self.factory.assert_not_called()


if __name__ == '__main__':
    unittest.main()
