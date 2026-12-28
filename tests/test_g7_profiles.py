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
        self.info = dict(kind='receiver', pid='109c', owner='xpad', instance='a'*64, daemon=123, node='/test/usb')
        self.candidate = self.enterContext(patch.object(device, 'candidate', return_value=self.info.copy()))
        self.read = self.enterContext(patch.object(access, 'execute', return_value=(snap(), access.decode(snap()))))
        self.driver, self.reader = Controller(), Mock()
        self.reader.sample.return_value = EMPTY

    def open(self, state):
        self.driver.initial = state
        self.engine = create_desktop(self.driver, self.home/'prefs.ini', auto_install=False,
                                     compact_factory=lambda model: CompactModel(model, self.reader, None,
                                                                                vibrate=Mock()))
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
        self.reader.sample.return_value = dict(EMPTY, connected=True, pid=pid, port='2-1', error='', battery=82)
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

    def test_explicit_pause_never_loads_or_resumes(self):
        self.active('109c')
        self.driver.result = paused()
        self.dialog()
        self.assertTrue(self.api.view['canPause'])
        self.api.load(2)
        self.api.pause()
        self.wait(lambda: not self.setup.job)
        self.assertFalse(self.api.visible)
        self.assertEqual([x[0] for x in self.driver.writes], ['pause'])
        self.read.assert_not_called()
        self.candidate.assert_not_called()

    def test_verifiable_pause_selected_bank_not_active_bank(self):
        self.open(paused())
        self.dialog()
        self.assertTrue(self.api.view['canRead'])
        self.assertFalse(self.api.view['canSave'])
        self.api.save(dict(rate=500))
        for bank in (0, 5):
            self.api.load(bank)
        self.read.assert_not_called()
        self.api.load(2)
        self.wait(lambda: not self.api.busy)
        self.read.assert_called_once_with(self.info, 2, {}, None)
        self.assertEqual((self.api.view['bank'], self.api.view['current']), (2, 4))
        self.assertTrue(self.api.view['canSave'])
        self.read.side_effect = ProfileError('uncertain')
        self.api.save(dict(rate=500))
        self.wait(lambda: not self.api.busy)
        self.read.assert_called_with(self.info, 2, snap(), dict(rate=500))
        self.assertEqual(self.api.note, 'uncertain')
        self.assertFalse(self.api.view['canSave'])
        self.api.save(dict(rate=500))
        self.assertEqual(self.read.call_count, 2)
        self.assertFalse(self.driver.writes)

    def test_wired_profile_without_native_receiver(self):
        self.candidate.return_value.update(pid='105d', kind='wired')
        self.open(fixture('missing', manager=dict(phase='idle', pid='', driver='', remaining=0, paused=False),
                          unknown_usb=['3537:105d  bcdDevice=0631  IF0=ff/47/d0  IF1=ff/47/d0']))
        self.assertTrue(self.panel.view['wiredConfig'])
        self.dialog()
        self.api.load(2)
        self.wait(lambda: not self.api.busy)
        self.assertEqual(self.api.note, 'loaded')
        self.assertTrue(self.api.view['canSave'])
        self.assertFalse(self.driver.writes)
        self.reader.sample.assert_not_called()

    def test_no_receiver_claim_for_cable_only(self):
        self.active('105e')
        self.dialog()
        self.assertEqual(self.api.note, 'cable')
        self.api.load(1)
        self.api.pause()
        self.candidate.assert_not_called()
        self.read.assert_not_called()
        self.assertFalse(self.driver.writes)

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

    def test_wrong_pid_and_ambiguous_device(self):
        self.open(paused('106b'))
        self.dialog()
        self.assertFalse(self.api.view['canRead'])
        self.panel.dismiss()
        self.candidate.side_effect = ProfileError('multiple')
        self.dialog()
        self.assertEqual(self.api.note, 'multiple')
        self.api.load(1)
        self.read.assert_not_called()

    def test_replacement_invalidates_previous_bank(self):
        self.open(paused())
        self.dialog()
        self.api.load(2)
        self.wait(lambda: not self.api.busy)
        self.candidate.return_value = dict(self.info, instance='b'*64)
        self.api.settle = 0
        self.api.poll()
        self.assertFalse(self.api.view['canRead'] or self.api.view['canSave'] or self.api.snapshot)
        self.assertEqual(self.api.note, 'changed')

    def test_cancel_stays_paused_and_excludes_other_operations(self):
        self.open(paused())
        self.dialog()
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
