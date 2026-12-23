#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Exercise the actual dashboard with synthetic input and a recording controller."""
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import Mock

from test_desktop_ui import Controller, fixture
from compact import CompactModel, EMPTY
from desktop_ui import create_desktop
from PySide6.QtCore import QCoreApplication, QEvent, QObject, QPointF, Qt, Slot
from PySide6.QtGui import QGuiApplication
from PySide6.QtTest import QTest


class Panel(CompactModel):
    """Keep the live view bindings but supply samples and record actions synchronously."""
    def __init__(self, desktop):
        super().__init__(desktop, Mock(), Mock(), vibrate=Mock())
        self.commands = []
        self.sample = dict(EMPTY, connected=True, pid='109c', lx=-.25, ly=.37, battery=82, error='')

    @Slot()
    def sync(self):
        self.changed.emit()

    @Slot(str)
    def action(self, command):
        self.commands.append(command)


class CompactDashboard(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QGuiApplication.instance() or QGuiApplication([])
        cls.app.setQuitOnLastWindowClosed(False)

    def open(self, state='ready', *, hold_step='building', **changes):
        settings = tempfile.TemporaryDirectory()
        self.addCleanup(settings.cleanup)
        self.driver = Controller(hold_step)
        self.driver.initial = fixture(state, **changes)
        if state == 'ready':
            self.driver.initial.update(tmr=True, steam=True)
            self.driver.initial['actions'] += ['pause', 'resume', 'steam_off', 'gamescope_on']
        if state == 'available' or changes.get('auto_update'):
            self.driver.proceed.clear()
        self.engine = create_desktop(self.driver, Path(settings.name) / 'prefs.ini',
                                     compact_factory=Panel, auto_install=True)
        self.addCleanup(self.close)
        self.model = self.engine.desktop_model
        self.panel = self.model.compact
        self.model.setLanguage('de')
        self.window = self.engine.window
        self.window.resize(938, 604)
        self.wait(lambda: self.model.snapshot['state'] == state)

    def close(self):
        self.driver.proceed.set()
        self.model.shutdown()
        self.window.close()
        self.engine.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.app.processEvents()

    def wait(self, condition):
        until = time.monotonic() + 4
        while not condition():
            self.assertLess(time.monotonic(), until)
            QTest.qWait(5)
        QTest.qWait(20)

    def item(self, name):
        obj = self.window.findChild(QObject, name)
        self.assertIsNotNone(obj, name)
        self.assertTrue(obj.isVisible(), name)
        return obj

    def click(self, name):
        button = self.item(name)
        self.assertTrue(button.isEnabled(), name)
        point = button.mapToScene(QPointF(button.width() / 2, button.height() / 2)).toPoint()
        self.assertTrue(0 < point.y() < self.window.height(), name)
        QTest.mouseClick(self.window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, point)
        QTest.qWait(20)

    def test_signed_axes_language_and_disconnect(self):
        self.open()
        self.assertEqual(self.item('compactLx').property('text'), '−0,25')
        self.assertEqual(self.item('compactLy').property('text'), '+0,37')
        self.assertEqual(self.item('compactRx').property('text'), '0,00')
        self.assertEqual(self.item('compactBattery').property('text'), '82 %')
        self.click('compactEn')
        self.panel.sample.update(ry=-.5)
        self.panel.changed.emit()
        self.assertEqual(self.item('compactRy').property('text'), '−0.50')
        self.panel.sample = EMPTY
        self.panel.changed.emit()
        for label in ('Lx', 'Ly', 'Rx', 'Ry', 'Battery'):
            self.assertEqual(self.item('compact' + label).property('text'), '—')
        for action in ('Calibrate', 'Vibration'):
            self.assertFalse(self.item('compact' + action).isEnabled())
        self.click('compactResume')
        self.assertEqual(self.panel.commands, ['resume'])

    def test_all_direct_actions_and_busy_protection(self):
        self.open()
        actions = ('Calibrate', 'Inputs', 'Paddles', 'Vibration', 'Gyro', 'Steam', 'Gamescope', 'Pause', 'Updates')
        for name in actions:
            self.click('compact' + name)
        self.assertEqual(self.panel.commands, [action.lower() for action in actions])
        self.assertFalse(self.driver.writes)
        self.panel.task = Mock()
        self.panel.changed.emit()
        for name in actions + ('Repair', 'Remove'):
            self.assertFalse(self.item('compact' + name).isEnabled(), name)
        self.window.close()
        self.assertTrue(self.window.isVisible())

    def test_dd2_all_actions_and_pending_hardware_notice_in_both_languages(self):
        self.open()
        self.panel.sample.update(pid='106b')
        self.panel.changed.emit()
        for lang, state, hint in (('de', 'Testphase', 'noch nicht am Gerät getestet'),
                                  ('en', 'Preview', 'yet to be tested on this model')):
            self.model.setLanguage(lang)
            self.assertIn(state, self.item('compactStatus').property('text'))
            notice = self.item('compactHint').property('text')
            self.assertIn('Dragon’s Dogma 2', notice)
            self.assertIn(hint, notice)
            for name in ('Inputs', 'Paddles', 'Gyro', 'Steam', 'Gamescope', 'Vibration', 'Calibrate'):
                self.assertTrue(self.item('compact' + name).isEnabled())
            self.click('compactCalibrate')
            self.click('compactVibration')
        self.assertEqual(self.panel.commands, ['calibrate', 'vibration'] * 2)
        self.panel.sample.update(pid='105e')
        self.panel.changed.emit()
        self.assertTrue(self.item('compactCalibrate').isEnabled())
        self.assertTrue(self.item('compactVibration').isEnabled())
        self.assertFalse(self.driver.writes)

    def test_driver_controls_require_review_and_respect_newer_version(self):
        self.open()
        for name in ('Repair', 'Remove'):
            self.click('compact' + name)
            self.assertEqual(self.model.review, name.lower())
            notice = self.item('desktopNotice').property('text')
            self.assertEqual('Vibrationsmotoren' in notice, name == 'Repair')
            self.item('desktopConfirm')
            self.click('desktopCancel')
            self.item('compactDashboard')
        self.model.receive(fixture('newer', installed='0.1.0.alpha3-30'))
        for name in ('Repair', 'Remove'):
            self.assertFalse(self.item('compact' + name).isEnabled())
        self.assertFalse(self.driver.writes)

    def test_vibration_distinguishes_missing_access_from_pending_sign_in(self):
        self.open()
        CompactModel.action(self.panel, 'vibration')
        for result, de, en in (('permission', 'Reparieren', 'Repair'), ('relogin', 'wieder an', 'Sign out')):
            self.model.setLanguage('de')
            self.panel.vibrate.return_value = result
            self.panel.motor(2)
            self.wait(lambda: self.panel.result == result)
            self.assertIn(de, self.item('compactMotorResult').property('text'))
            self.model.setLanguage('en')
            self.assertIn(en, self.item('compactMotorResult').property('text'))
        self.assertEqual(self.panel.vibrate.call_count, 2)
        self.assertFalse(self.driver.writes)

    def test_auto_install_progress_then_dashboard(self):
        self.open('available')
        self.wait(lambda: self.model.step == 'building')
        self.assertIn('TMR', self.item('compactInstallationNotice').property('text'))
        self.assertIn('Apps deines Kontos', self.item('compactInstallationNotice').property('text'))
        self.assertIn('Kernel', self.item('compactInstallationStatus').property('text'))
        self.driver.proceed.set()
        self.wait(lambda: self.model.snapshot['state'] == 'ready')
        self.item('compactDashboard')
        self.assertEqual([action for action, *_ in self.driver.writes], ['install'])

    def test_verified_upgrade_progress_shows_both_revisions(self):
        self.open('repair', installed='0.1.0.alpha3-26', auto_update=True, steam=True, upgrade_steam=True)
        self.wait(lambda: self.model.step == 'building')
        self.assertIn('aktualisieren', self.item('compactSetupTitle').property('text'))
        self.assertEqual(self.item('compactStep2').property('text'),
                         '0.1.0.alpha3-26  →  0.1.0.alpha3-29')
        self.assertFalse(self.model.review)
        self.assertIn('Neustart', self.item('compactInstallationNotice').property('text'))
        self.assertIn('Vibrationsmotoren', self.item('compactInstallationNotice').property('text'))
        self.assertIn('Steam-Integration', self.item('compactInstallationNotice').property('text'))
        self.model.setLanguage('en')
        self.assertIn('vibration motors', self.item('compactInstallationNotice').property('text'))
        self.assertIn('Steam integration', self.item('compactInstallationNotice').property('text'))
        self.assertEqual(self.item('compactSetupTitle').property('text'), 'Update driver')
        self.driver.result.update(steam=True)
        self.driver.proceed.set()
        self.wait(lambda: self.model.snapshot['state'] == 'ready')
        self.item('compactDashboard')
        self.assertIn('Sign out', self.item('compactHint').property('text'))
        self.assertEqual([action for action, *_ in self.driver.writes], ['repair'])

    def test_update_preparation_finishes_without_extra_click_or_restart(self):
        self.open('repair', installed='0.1.0.alpha3-24', auto_update=True, hold_step='receiver_update')
        self.wait(lambda: self.model.step == 'receiver_update')
        self.window.resize(736, 564)
        for lang, keep, restart in (('de', 'USB-Empfänger eingesteckt', 'nächsten Neustart'),
                                    ('en', 'USB receiver plugged in', 'next restart')):
            self.model.setLanguage(lang)
            status = self.item('compactInstallationStatus')
            self.assertIn(keep, status.property('text'))
            self.assertIn(restart, status.property('text'))
            self.assertEqual(self.item('compactStep2').property('text'), '0.1.0.alpha3-24  →  0.1.0.alpha3-29')
            self.assertFalse(self.model.review)
        self.driver.result = fixture('scheduled', installed='0.1.0.alpha3-24', actions=[], auto_update=False,
                                     fingerprint='', step='', error='')
        self.driver.proceed.set()
        self.wait(lambda: self.model.snapshot['state'] == 'scheduled')
        for lang, title, close, installed, planned in (
                ('de', 'Update vorbereitet', 'App jetzt schließen', 'Installiert', 'Vorbereitet'),
                ('en', 'Update scheduled', 'close the app', 'Installed', 'Scheduled')):
            self.model.setLanguage(lang)
            self.assertEqual(self.item('compactSetupTitle').property('text'), title)
            self.assertIn(close, self.item('compactInstallationStatus').property('text'))
            self.assertEqual(self.item('compactStep1').property('text'), installed + '  ·  0.1.0.alpha3-24')
            self.assertEqual(self.item('compactStep2').property('text'), planned + '  ·  0.1.0.alpha3-29')
            self.assertIn('kernel', self.item('compactInstallationStatus').property('text').lower())
        self.assertFalse(self.model.timer.isActive())
        self.assertFalse(self.model.view['busy'])
        self.window.close()
        self.assertFalse(self.window.isVisible())
        self.assertEqual([action for action, *_ in self.driver.writes], ['repair'])
        self.assertFalse(self.engine.qml_errors)

    def test_reopening_scheduled_update_shows_only_status_and_language(self):
        self.open('scheduled', installed='0.1.0.alpha3-24', auto_update=False, actions=[], fingerprint='', step='')
        self.assertEqual(self.item('compactSetupTitle').property('text'), 'Update vorbereitet')
        self.assertIn('USB-Empfänger eingesteckt', self.item('compactInstallationStatus').property('text'))
        self.assertIn('Du entscheidest', self.item('compactInstallationNotice').property('text'))
        self.click('compactEn')
        self.assertIn('update automatically', self.item('compactInstallationStatus').property('text'))
        for name in ('compactStep3', 'compactDashboard', 'compactRepair', 'compactRemove', 'compactResume',
                     'desktopRefresh', 'desktopDetails', 'desktopConfirm'):
            item = self.window.findChild(QObject, name)
            self.assertFalse(item and item.isVisible(), name)
        self.assertFalse(self.model.auto_install or self.model.timer.isActive() or self.model.job)
        self.assertFalse(self.driver.writes or self.engine.qml_errors)

    def test_receiver_error_requires_only_passive_refresh_before_another_choice(self):
        self.open('repair', installed='0.1.0.alpha3-24', auto_update=True, hold_step='receiver_update')
        self.wait(lambda: self.model.step == 'receiver_update')
        self.driver.result = fixture('uncertain', installed='0.1.0.alpha3-24', actions=[], fingerprint='',
                                     error='receiver_update_failed', step='receiver_update')
        self.driver.proceed.set()
        self.wait(lambda: self.model.snapshot['state'] == 'uncertain')
        for lang, refresh, restart in (('de', 'Aktualisieren', 'nächsten Neustart'), ('en', 'Refresh', 'next restart')):
            self.model.setLanguage(lang)
            note = self.item('desktopNotice').property('text')
            self.assertIn(refresh, note)
            self.assertIn(restart, note)
            self.assertNotIn('receiver_update_failed', note)
            self.assertFalse(self.model.view['canRepair'] or self.model.view['canRemove'])
            self.assertFalse(self.model.timer.isActive())
        self.click('desktopRefresh')
        self.wait(lambda: self.model.snapshot['state'] == 'repair')
        self.item('compactRepair')
        self.assertEqual([action for action, *_ in self.driver.writes], ['repair'])
        self.assertFalse(self.engine.qml_errors)

    def test_responsive_controls_fit(self):
        self.open()
        for width, height in ((938, 604), (736, 564), (660, 564), (320, 990)):
            self.window.resize(width, height)
            QTest.qWait(30)
            self.assertLessEqual(self.item('compactDashboard').height(), height)
            for name in ('Calibrate', 'Inputs', 'Gamescope', 'Repair', 'Remove'):
                item = self.item('compact' + name)
                point = item.mapToScene(QPointF(item.width(), item.height()))
                self.assertTrue(0 < point.x() <= width and 0 < point.y() <= height, (width, name, point))


if __name__ == '__main__':
    unittest.main()
