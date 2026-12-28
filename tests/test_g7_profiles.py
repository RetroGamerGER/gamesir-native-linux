# SPDX-License-Identifier: GPL-2.0-only
"""Regular G7 Pro, real desktop with synthetic controller, USB and manager."""
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import Mock, patch

from test_desktop_ui import Controller, fixture
from test_g7_access import snap
from compact import CompactModel, EMPTY
from desktop_ui import create_desktop
import g7_device as device
import g7_access as access
from g7_protocol import ProfileError
from PySide6.QtCore import QCoreApplication, QEvent, QObject
from PySide6.QtGui import QGuiApplication
from PySide6.QtTest import QTest


def paused(pid='109c'):
    return fixture('paused', manager=dict(phase='paused', paused=True, pid=pid, driver='xpad',
                                          remaining=0, return_state='xpad'), actions=['resume'])


class Profiles(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QGuiApplication.instance() or QGuiApplication([])
        cls.app.setQuitOnLastWindowClosed(False)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.enterContext(patch.object(Path, 'home', return_value=self.home))
        self.info = dict(kind='native', pid='109c', instance='a'*64)
        self.native = Mock(return_value=(snap(4), access.decode(snap(4))))
        self.candidate = self.enterContext(patch.object(device, 'candidate', return_value=self.info.copy()))
        self.read = self.enterContext(patch.object(access, 'execute', return_value=(snap(), access.decode(snap()))))
        self.driver, self.reader = Controller(), Mock()
        self.reader.sample.return_value = EMPTY

    def open(self, state):
        self.driver.initial = state
        self.engine = create_desktop(self.driver, self.home/'prefs.ini', auto_install=False,
                                     compact_factory=lambda model: CompactModel(model, self.reader, None,
                                                                                vibrate=Mock(), profile_client=self.native))
        self.setup = self.engine.desktop_model
        self.addCleanup(self.close)
        self.setup.setLanguage('de')
        self.engine.window.resize(938, 604)
        self.wait(lambda: self.setup.snapshot['state'] == state['state'] and not self.setup.job)
        self.panel = self.setup.compact
        self.api = self.panel.profiles
        self.read.assert_not_called()
        self.candidate.assert_not_called()

    def active(self, pid):
        self.reader.sample.return_value = dict(EMPTY, connected=True, pid=pid, port='2-1', error='', battery=82, instance='a'*64)
        self.open(fixture('ready', manager=dict(phase='active', paused=False, pid=pid, driver='gs_native',
                                                remaining=0), actions=['pause']))
        self.wait(lambda: self.panel.view['connected'])

    def dialog(self):
        self.panel.action('settings')
        self.wait(lambda: self.api.visible)
        self.assertTrue(self.engine.window.findChild(QObject, 'g7Dialog').property('visible'))
        self.read.assert_not_called()

    def close(self):
        self.setup.shutdown()
        self.engine.window.close()
        self.engine.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.app.processEvents()
        self.assertFalse(self.engine.qml_errors, self.engine.qml_errors)

    def wait(self, cond):
        end = time.monotonic() + 4
        while not cond():
            self.assertLess(time.monotonic(), end)
            QTest.qWait(8)
        QTest.qWait(20)

    def test_prefetch_once_native_no_usb_or_pause(self):
        self.active('109c')
        self.wait(lambda: self.api.note == 'loaded')
        self.native.assert_called_once_with(self.info, 0, {}, None)
        self.assertIn('1000 Hz', self.engine.window.findChild(QObject, 'g7Summary').property('text'))
        for _ in range(2):
            self.dialog()
            self.assertTrue(self.api.view['canRead'] and self.api.view['canSave'])
            self.assertEqual(self.api.view['bank'], 4)
            self.reader.sample.return_value = dict(self.reader.sample.return_value, lt=.76, rt=.55)
            self.wait(lambda: self.panel.view['lt'] == .76)
            self.assertEqual(self.engine.window.findChild(QObject, 'g7LiveLt').property('text'), '76 %')
            self.panel.dismiss()
        self.native.assert_called_once()
        self.read.assert_not_called()
        self.candidate.assert_not_called()
        self.assertFalse(self.driver.writes)

    def test_native_select_without_changing_active_bank(self):
        self.active('109c')
        self.dialog()
        self.wait(lambda: not self.api.busy)
        self.native.return_value = snap(), access.decode(snap())
        self.api.load(2)
        self.wait(lambda: not self.api.busy)
        self.native.assert_called_with(self.info, 2, snap(4), None)
        self.assertEqual((self.api.view['bank'], self.api.view['current']), (2, 4))
        self.native.side_effect = ProfileError('uncertain')
        self.api.save(dict(rate=500))
        self.wait(lambda: not self.api.busy)
        self.native.assert_called_with(self.info, 2, snap(), dict(rate=500))
        self.assertEqual(self.api.note, 'uncertain')
        self.assertFalse(self.api.view['canSave'])
        self.api.save(dict(rate=500))
        self.assertEqual(self.native.call_count, 3)
        self.assertFalse(self.driver.writes)

    def test_prefetch_slow_neither_reserves_setup_nor_blocks_input(self):
        release = threading.Event()
        self.addCleanup(release.set)
        def wait(*args):
            release.wait(3)
            return self.native.return_value
        self.native.side_effect = wait
        self.active('109c')
        self.assertTrue(self.api.busy)
        self.assertFalse(self.panel.reserved())
        self.assertFalse(self.panel.view['busy'])
        self.reader.sample.return_value = dict(self.reader.sample.return_value, lt=.42)
        self.wait(lambda: self.panel.view['lt'] == .42)
        self.dialog()
        self.assertFalse(self.api.view['canSave'])
        release.set()
        self.wait(lambda: self.api.view['canSave'])
        self.native.assert_called_once()

    def test_error_no_fallback_to_usb_or_prompt(self):
        self.native.side_effect = ProfileError('permission')
        self.active('105e')
        self.wait(lambda: self.api.note == 'access')
        self.dialog()
        self.assertTrue(self.api.view['canRead'])
        self.assertFalse(self.api.view['canSave'])
        self.panel.dismiss()
        self.dialog()
        self.native.assert_called_once()
        self.candidate.assert_not_called()
        self.read.assert_not_called()
        self.native.side_effect = None
        self.api.load(0)
        self.wait(lambda: self.api.view['canSave'])
        self.assertEqual(self.native.call_count, 2)

    def test_paused_receiver_stays_paused_without_raw_access(self):
        self.open(paused())
        self.dialog()
        self.assertEqual(self.api.note, 'paused')
        self.api.load(2)
        self.native.assert_not_called()
        self.candidate.assert_not_called()
        self.read.assert_not_called()
        self.assertFalse(self.driver.writes)

    def wired(self):
        self.candidate.return_value.update(pid='105d', kind='wired', owner='xpad')
        self.open(fixture('missing', manager=dict(phase='idle', pid='', driver='', remaining=0, paused=False),
                          unknown_usb=['3537:105d  bcdDevice=0631  IF0=ff/47/d0  IF1=ff/47/d0']))
        self.assertTrue(self.panel.view['wiredConfig'])
        self.dialog()
        self.native.assert_not_called()

    def test_wired_profile_without_native_receiver(self):
        self.wired()
        self.api.load(2)
        self.wait(lambda: not self.api.busy)
        self.assertEqual(self.api.note, 'loaded')
        self.assertTrue(self.api.view['canSave'])
        self.assertFalse(self.driver.writes)
        self.reader.sample.assert_not_called()

    def test_edition_with_unverified_profile_route_keeps_live_features(self):
        self.active('0924')
        self.assertTrue(self.panel.view['canTest'])
        self.dialog()
        self.assertEqual(self.api.note, 'unsupported')
        self.assertFalse(self.api.view['canRead'])
        self.candidate.assert_not_called()

    def test_blocked_manager_not_configurable(self):
        self.open(fixture('paused', manager=dict(phase='blocked', paused=True, pid='109c',
                                                  driver='gs_native', remaining=0, return_state='failed')))
        self.panel.action('settings')
        self.assertFalse(self.api.visible)
        self.candidate.assert_not_called()

    def test_ambiguous_device_has_no_service_or_raw_access(self):
        self.reader.sample.return_value = dict(EMPTY, error='multiple')
        self.open(fixture('ready', manager=dict(phase='active', paused=False, pid='', driver='', remaining=0)))
        self.wait(lambda: self.panel.view['error'] == 'multiple')
        self.dialog()
        self.assertEqual(self.api.note, 'multiple')
        self.api.load(1)
        self.read.assert_not_called()
        self.native.assert_not_called()
        self.candidate.assert_not_called()

    def test_native_connection_switch_invalidates_old_result(self):
        release = threading.Event()
        self.addCleanup(release.set)
        def wait(*args):
            release.wait(3)
            return self.native.return_value
        self.native.side_effect = wait
        self.active('106b')
        self.dialog()
        self.reader.sample.return_value = dict(self.reader.sample.return_value, instance='b'*64)
        self.wait(lambda: self.panel.view.get('instance') == 'b'*64)
        release.set()
        self.wait(lambda: not self.api.busy)
        self.assertFalse(self.api.snapshot or self.api.view['canSave'])
        self.native.assert_called_once()
        self.assertEqual(self.api.note, 'replaced')
        self.assertFalse(self.api.view['canRead'])

    def test_disconnect_during_save_never_applies_a_late_success(self):
        self.active('109c')
        self.dialog()
        self.wait(lambda: self.api.view['canSave'])
        release = threading.Event()
        self.addCleanup(release.set)
        def wait(*args):
            release.wait(3)
            return self.native.return_value
        self.native.side_effect = wait
        self.api.save(dict(rate=500))
        self.assertTrue(self.api.busy)
        self.reader.sample.return_value = dict(self.reader.sample.return_value, lt=.42)
        self.wait(lambda: self.panel.view['lt'] == .42)
        self.reader.sample.return_value = dict(EMPTY, pid='109c', error='offline')
        self.wait(lambda: self.api.note == 'uncertain')
        release.set()
        self.wait(lambda: not self.api.busy)
        self.assertEqual(self.api.note, 'uncertain')
        self.assertFalse(self.api.snapshot or self.api.view['canSave'])
        self.assertEqual(self.native.call_count, 2)
        self.assertFalse(self.driver.writes)
        self.read.assert_not_called()

    def test_replacement_invalidates_previous_bank(self):
        self.wired()
        self.api.load(2)
        self.wait(lambda: not self.api.busy)
        self.candidate.return_value = dict(self.info, instance='b'*64)
        self.api.settle = 0
        self.api.poll()
        self.assertFalse(self.api.view['canRead'] or self.api.view['canSave'] or self.api.snapshot)
        self.assertEqual(self.api.note, 'changed')

    def test_wired_cancel_excludes_other_operations(self):
        self.wired()
        release = threading.Event()
        self.addCleanup(release.set)
        def cancel(*args):
            release.wait(3)
            raise ProfileError('cancelled')
        self.read.side_effect = cancel
        self.api.load(2)
        self.panel.dismiss()
        self.api.load(1)
        for action in ('resume', 'updates', 'vibration'):
            self.panel.action(action)
        self.assertEqual(self.panel.dialog, 'settings')
        release.set()
        self.wait(lambda: not self.api.busy)
        self.assertEqual(self.api.note, 'cancelled')
        self.assertFalse(self.api.snapshot)
        self.assertFalse(self.driver.writes)
        self.read.assert_called_once()


if __name__ == '__main__':
    unittest.main()
