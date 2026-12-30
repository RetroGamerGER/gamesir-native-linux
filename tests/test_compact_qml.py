#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Exercise the actual dashboard with synthetic input and a recording controller."""
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import Mock, patch

from test_desktop_ui import Controller, fixture
from compact import CompactModel, EMPTY
from desktop_ui import create_desktop
from g7_family import EDITIONS, EXPERIMENTAL_PIDS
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


class ProfilePanel(Panel):
    """Route only the settings action to its real dialog, with a stub USB candidate."""
    @Slot(str)
    def action(self, command):
        if command == 'settings':
            CompactModel.action(self, command)
        else:
            super().action(command)


class CompactDashboard(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QGuiApplication.instance() or QGuiApplication([])
        cls.app.setQuitOnLastWindowClosed(False)

    def open(self, state='ready', *, hold_step='building', panel=Panel, **changes):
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
                                     compact_factory=panel, auto_install=True)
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

    def find(self, name):
        obj = self.window.findChild(QObject, name)
        if obj is not None:
            return obj
        # Repeater delegates belong to the visual tree.
        todo = [self.window.contentItem()]
        while todo:
            child = todo.pop()
            if child.objectName() == name:
                return child
            todo.extend(child.childItems())

    def inactive(self, name):
        obj = self.find(name)
        self.assertFalse(obj and obj.isVisible() and obj.isEnabled(), name)

    def item(self, name):
        obj = self.find(name)
        self.assertIsNotNone(obj, name)
        self.assertTrue(obj.isVisible(), name)
        return obj

    def click(self, name):
        # Qt positions newly visible Flow items on the next frame.
        QTest.qWait(20)
        button = self.item(name)
        self.assertTrue(button.isEnabled(), name)
        point = button.mapToScene(QPointF(button.width() / 2, button.height() / 2)).toPoint()
        self.assertTrue(0 < point.y() < self.window.height(), name)
        QTest.mouseClick(self.window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, point)
        QTest.qWait(20)

    def test_dashboard_live_triggers_and_all_keys(self):
        self.open()
        # Repeater children are owned by the visual tree.
        stack, keys = [self.window.contentItem()], {}
        while stack:
            child = stack.pop()
            if child.objectName().startswith('compactKey'):
                keys[child.objectName().removeprefix('compactKey')] = child
            stack.extend(child.childItems())
        self.assertEqual(set(keys), set('A B X Y LB RB L3 R3 Select Start Home Share M Up Down Left Right L4 R4 L5 R5'.split()))
        self.panel.sample.update(lt=.82, rt=1., buttons=['Y', 'Start', 'Up', 'L4'])
        self.panel.changed.emit()
        self.assertEqual(self.item('compactLt').property('text'), '82 %')
        self.assertEqual(self.item('compactRt').property('text'), '100 %')
        self.assertEqual({name for name, key in keys.items() if key.property('pressed')},
                         {'Y', 'Start', 'Up', 'L4'})
        self.panel.sample = EMPTY
        self.panel.changed.emit()
        self.assertEqual(self.item('compactLt').property('text'), '—')
        self.assertEqual(self.item('compactRt').property('text'), '—')
        self.assertFalse(any(key.property('pressed') for key in keys.values()))
        self.assertFalse(self.engine.qml_errors or self.driver.writes)

    def test_controller_settings_entry_requires_ready_state(self):
        self.open()
        self.inactive('g7Settings')
        self.click('compactEditsticks')
        self.assertEqual(self.panel.commands, ['calibrate'])
        self.panel.task = Mock()
        self.panel.changed.emit()
        self.inactive('compactEditsticks')
        self.panel.task = None
        self.model.receive(fixture('paused', manager=dict(phase='blocked', paused=True,
                                                        remaining=0, pid='109c', driver='gs_native')))
        self.inactive('compactEditsticks')
        self.assertFalse(self.driver.writes or self.engine.qml_errors)

    def test_wired_settings_do_not_show_unknown_device_or_start_a_read(self):
        report = ('3537:109b  bcdDevice=0155  IF0=ff/47/d0  driver=xpad  product=other',)
        manager = dict(phase='idle', paused=False, pid='', driver='', remaining=0)
        candidate = dict(kind='wired', pid='109b', instance='A', owner='xpad')
        with patch('g7_profiles.device.candidate', return_value=candidate), patch('g7_profiles.g7_access.execute') as transfer:
            self.open('missing', receiver='missing', manager=manager, unknown_usb=report, panel=ProfilePanel)
            self.assertEqual(self.item('compactStatus').property('text'), 'Kabel erkannt')
            self.assertIn('3537:109b', self.item('compactReceiverDetail').property('text'))
            for name in ('Calibrate', 'ExtraDiagnostics', 'CopyDiagnostics'):
                self.inactive('compact' + name)
            for _ in range(2):
                self.click('g7Settings')
                self.assertTrue(self.panel.profiles.view['canRead'])
                self.assertIn('Kabel', self.item('g7Status').property('text'))
                self.click('g7Cancel')
                self.assertEqual(self.panel.dialog, '')
                self.assertFalse(self.panel.profiles.timer.isActive())
            transfer.assert_not_called()
        self.assertFalse(self.driver.writes or self.engine.qml_errors)

    def test_signed_axes_language_and_disconnect(self):
        self.open()
        self.assertEqual(self.item('compactLx').property('text'), '−0,25')
        self.assertEqual(self.item('compactLy').property('text'), '+0,37')
        self.assertEqual(self.item('compactRx').property('text'), '0,00')
        self.assertEqual(self.item('compactBattery').property('text'), 'Akku 82 %')
        self.click('compactEn')
        self.panel.sample.update(ry=-.5)
        self.panel.changed.emit()
        self.assertEqual(self.item('compactRy').property('text'), '−0.50')
        self.panel.sample = EMPTY
        self.panel.changed.emit()
        for label in ('Lx', 'Ly', 'Rx', 'Ry'):
            self.assertEqual(self.item('compact' + label).property('text'), '—')
        for action in ('Editsticks', 'Editvibration', 'Battery'):
            self.inactive('compact' + action)
        self.click('compactResume')
        self.assertEqual(self.panel.commands, ['resume'])

    def test_alpha_stage_in_dashboard_title_and_badge(self):
        self.open()
        for language in ('de', 'en'):
            self.model.setLanguage(language)
            self.assertEqual(self.window.title(), 'GameSir Control Center · ALPHA')
            self.assertEqual(self.item('compactStage').property('text'), 'ALPHA')

    def test_all_direct_actions_and_busy_protection(self):
        self.open()
        actions = ('Editsticks', 'Inputs', 'Edittriggers', 'Editpaddles', 'Editvibration',
                   'Editgyro', 'Steam', 'Gamescope', 'Updates', 'Manage', 'Pause')
        for name in actions:
            self.click('compact' + name)
        self.assertEqual(self.panel.commands, ['calibrate', 'inputs', 'inputs', 'paddles', 'vibration',
                                               'gyro', 'steam', 'gamescope', 'updates', 'pause'])
        self.assertFalse(self.driver.writes)
        self.panel.task = Mock()
        self.panel.changed.emit()
        for name in actions + ('Repair', 'Remove'):
            self.inactive('compact' + name)
        self.window.close()
        self.assertTrue(self.window.isVisible())

    def test_sunset_blvd_exposes_all_actions_in_both_languages(self):
        self.open()
        self.panel.sample.update(pid='0924')
        self.panel.changed.emit()
        for lang, state in (('de', 'Testphase'), ('en', 'Preview')):
            self.model.setLanguage(lang)
            self.assertIn(state, self.item('compactStatus').property('text'))
            self.assertIn('Sunset BLVD', self.item('compactHint').property('text'))
            self.assertTrue(self.panel.view['hasM1'])
            for name in ('Inputs', 'Editpaddles', 'Editgyro', 'Steam', 'Gamescope', 'Editvibration', 'Editsticks'):
                self.assertTrue(self.item('compact' + name).isEnabled())
        self.assertFalse(self.driver.writes)

    def test_all_edition_names_experimental_notice_and_full_controls(self):
        self.open()
        for language, marker in (('de', 'Testphase'), ('en', 'Preview')):
            self.model.setLanguage(language)
            for pid, name in EDITIONS.items():
                with self.subTest(pid=pid, lang=language):
                    self.panel.sample.update(pid=pid)
                    self.panel.changed.emit()
                    self.assertIn(name, self.item('compactReceiverDetail').property('text'))
                    self.assertTrue(self.panel.view['edition'])
                    if pid in EXPERIMENTAL_PIDS:
                        self.assertTrue(self.panel.view['experimental'])
                        self.assertTrue(self.panel.view['hasM1'])
                        self.assertIn(marker, self.item('compactStatus').property('text'))
                        hint = self.item('compactHint').property('text')
                        self.assertIn('simul', hint.lower())
                        self.assertIn('GitHub', hint)
                        self.assertIn('3537:' + pid.upper(), hint)
                        self.assertIn('GitHub', self.item('compactFeedback').property('text'))
                        self.assertNotIn('Dragon', self.panel.view['editionNotice'])
                    for feature in ('Inputs', 'Editpaddles', 'Editgyro', 'Steam', 'Gamescope', 'Editvibration', 'Editsticks'):
                        self.assertTrue(self.item('compact' + feature).isEnabled(), feature)
        self.assertFalse(self.engine.qml_errors or self.driver.writes)

    def test_optional_confirmation_link_is_scoped_and_never_submits(self):
        with patch('compact.open_feedback', return_value='ok') as opener:
            self.open()
            self.assertFalse(self.window.findChild(QObject, 'compactFeedback').isVisible())
            self.panel.openFeedback()
            self.panel.sample.update(pid='10a8')
            self.panel.changed.emit()
            opener.assert_not_called()
            self.click('compactFeedback')
            self.wait(lambda: self.panel.task is None)
            opener.assert_called_once_with()
            opener.return_value = 'error'
            self.click('compactFeedback')
            self.wait(lambda: self.panel.task is None)
            self.assertIn('github.com/', self.item('compactHint').property('text'))
            self.panel.sample = EMPTY
            self.panel.changed.emit()
            self.panel.openFeedback()
            self.assertEqual(opener.call_count, 2)
            self.assertFalse(self.driver.writes)

    def test_unknown_usb_only_copies_on_request_and_never_appears_as_white(self):
        report = ('3537:1004  bcdDevice=0155  IF0=ff/5d/01  driver=xpad  product=other',)
        manager = dict(phase='idle', paused=False, pid='', driver='', remaining=0)
        with patch('compact.QGuiApplication') as application:
            copied = application.clipboard.return_value.setText
            self.open('missing', receiver='missing', manager=manager, unknown_usb=report,
                      actions=['pause', 'steam_on', 'gamescope_on'])
            self.panel.sample = EMPTY
            self.panel.changed.emit()
            self.assertEqual(self.item('compactProduct').property('text'), 'GameSir USB')
            self.assertFalse(self.panel.view['edition'])
            self.assertIn('3537:1004', self.item('compactReceiverDetail').property('text'))
            for feature in ('Inputs', 'Editpaddles', 'Editgyro', 'Editvibration', 'Pause', 'Steam', 'Gamescope'):
                self.inactive('compact' + feature)
            self.inactive('compactEditsticks')
            copied.assert_not_called()
            self.assertIn('Seriennummern', self.item('compactHint').property('text'))
            self.click('compactEn')
            self.assertIn('serial numbers', self.item('compactHint').property('text'))
            self.click('compactCopyDiagnostics')
            copied.assert_called_once()
            self.assertEqual(copied.call_args.args[0].splitlines()[1:], list(report))
            self.assertEqual(self.item('compactCopyDiagnostics').property('text'), 'Copied')
            self.model.receive(fixture('missing', manager=manager))
            self.assertFalse(self.panel.copyDiagnostics())
            self.assertFalse(self.window.findChild(QObject, 'compactCopyDiagnostics').isVisible())
            copied.assert_called_once()
        self.assertFalse(self.engine.qml_errors or self.driver.writes)

    def test_mixed_unknown_and_supported_usb_keeps_live_device_usable(self):
        self.open(unknown_usb=('3537:aabb  bcdDevice=?  IF0=?/?/?  driver=?  product=?',))
        self.assertIn(EDITIONS['109c'], self.item('compactReceiverDetail').property('text'))
        self.assertTrue(self.item('compactEditsticks').isEnabled())
        self.inactive('compactExtraDiagnostics')
        self.item('compactCopyDiagnostics')
        self.assertFalse(self.engine.qml_errors or self.driver.writes)

    def test_dd2_all_actions_and_pending_hardware_notice_in_both_languages(self):
        self.open()
        self.panel.sample.update(pid='106b')
        self.panel.changed.emit()
        for lang, state, hint in (('de', 'Testphase', 'Stick-Kalibrierung am Gerät noch ungeprüft'),
                                  ('en', 'Preview', 'Stick calibration still needs hardware testing')):
            self.model.setLanguage(lang)
            self.assertIn(state, self.item('compactStatus').property('text'))
            notice = self.item('compactHint').property('text')
            self.assertIn('Dragon’s Dogma 2', notice)
            self.assertIn(hint, notice)
            for name in ('Inputs', 'Editpaddles', 'Editgyro', 'Steam', 'Gamescope', 'Editvibration', 'Editsticks'):
                self.assertTrue(self.item('compact' + name).isEnabled())
            self.click('compactEditsticks')
            self.click('compactEditvibration')
        self.assertEqual(self.panel.commands, ['calibrate', 'vibration'] * 2)
        self.panel.sample.update(pid='105e')
        self.panel.changed.emit()
        self.assertTrue(self.item('compactEditsticks').isEnabled())
        self.assertTrue(self.item('compactEditvibration').isEnabled())
        self.assertFalse(self.driver.writes)

    def test_driver_controls_require_review_and_respect_newer_version(self):
        self.open()
        for name in ('Repair', 'Remove'):
            self.click('compactManage')
            self.click('compact' + name)
            self.assertEqual(self.model.review, name.lower())
            notice = self.item('desktopNotice').property('text')
            self.assertEqual('Vibrationsmotoren' in notice, name == 'Repair')
            self.item('desktopConfirm')
            self.click('desktopCancel')
            self.item('compactDashboard')
        self.model.receive(fixture('newer', installed='0.1.0.alpha3-42'))
        self.click('compactManage')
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
                         '0.1.0.alpha3-26  →  0.1.0.alpha3-42')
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
            self.assertEqual(self.item('compactStep2').property('text'), '0.1.0.alpha3-24  →  0.1.0.alpha3-42')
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
            self.assertEqual(self.item('compactStep2').property('text'), planned + '  ·  0.1.0.alpha3-42')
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
        self.click('compactManage')
        self.item('compactRepair')
        self.assertEqual([action for action, *_ in self.driver.writes], ['repair'])
        self.assertFalse(self.engine.qml_errors)

    def test_responsive_controls_fit(self):
        self.open()
        for width, height in ((938, 604), (736, 564), (660, 564), (320, 990)):
            self.window.resize(width, height)
            QTest.qWait(30)
            page = self.item('compactDashboard')
            if width == 938:
                self.assertLessEqual(page.height(), height)
            for name in ('Editsticks', 'Inputs', 'Gamescope', 'Manage', 'Lt', 'Rt'):
                item = self.item('compact' + name)
                point = item.mapToScene(QPointF(item.width(), item.height()))
                self.assertTrue(0 < point.x() <= width and 0 < point.y() <= page.height(), (width, name, point))

    def test_return_failed_overrides_pause_and_stale_sample_and_can_only_refresh(self):
        manager = dict(phase='blocked', paused=True, pid='106b', driver='xpad', remaining=0)
        self.open('paused', manager=manager, actions=['pause', 'resume', 'repair', 'remove', 'steam_on'])
        for language, title, action in (('de', 'Rückgabe fehlgeschlagen', 'Nur den betroffenen'),
                                        ('en', 'Receiver return failed', 'Unplug only the affected')):
            self.model.setLanguage(language)
            self.assertEqual(self.item('compactStatus').property('text'), title)
            self.assertIn(action, self.item('compactHint').property('text'))
            self.assertIn('3537:106b · xpad', self.item('compactReceiverDetail').property('text'))
            self.assertEqual(self.item('compactLx').property('text'), '—')
            self.assertFalse(self.panel.view['paused'] or self.panel.view['connected'])
            for name in ('Pause', 'Resume'):
                self.inactive('compact' + name)
            for name in ('Inputs', 'Editpaddles', 'Editvibration', 'Editsticks', 'Editgyro', 'Steam',
                         'Gamescope', 'Repair', 'Remove'):
                self.inactive('compact' + name)
        previous = len(self.driver.inspections)
        self.click('compactCheckStatus')
        self.wait(lambda: len(self.driver.inspections) > previous and not self.model.job)
        self.assertFalse(self.panel.commands or self.driver.writes or self.engine.qml_errors)

    def test_dashboard_wait_pause_return_and_cooldown(self):
        self.open(manager=dict(phase='receiver_wait', pid='106b', driver='gs_native', remaining=0))
        self.assertEqual(self.item('compactStatus').property('text'), 'Warte auf Controller')
        self.assertIn('Schalte den Controller ein', self.item('compactHint').property('text'))
        for name in ('Inputs', 'Editgyro'):
            self.inactive('compact' + name)
        self.assertFalse(self.window.findChild(QObject, 'compactResume').isVisible())
        self.click('compactManage')
        self.assertEqual(self.item('compactPause').property('text'), 'Pausieren')
        self.click('compactCloseManager')
        for phase, label, seconds in (('returning', 'Rückgabe läuft', 14), ('cooldown', 'Startpause', 529),
                                      ('unknown', 'Empfängerstatus unklar', 0)):
            self.model.receive(fixture('waiting', manager=dict(phase=phase, paused=(phase == 'paused'), pid='106b',
                                                               driver='gs_native', remaining=seconds)))
            text = self.item('compactStatus').property('text')
            self.assertIn(label, text)
            if seconds:
                self.assertIn(f'{seconds} s', text)
            self.inactive('compactRepair')
            self.item('compactCheckStatus')
        paused = dict(phase='paused', paused=True, pid='', driver='', remaining=0)
        self.model.receive(fixture('paused', manager=dict(paused, phase='returning'), actions=[]))
        self.assertIn('warte', self.item('compactHint').property('text'))
        self.assertNotIn('eingesteckt', self.item('compactHint').property('text'))
        self.model.receive(fixture('paused', manager=paused, actions=[]))
        self.assertIn('Neustart', self.item('compactHint').property('text'))
        self.assertNotIn('Fortsetzen', self.item('compactHint').property('text'))
        self.assertFalse(self.item('compactResume').isEnabled())
        self.model.receive(fixture('paused', manager=paused, actions=['pause', 'resume']))
        self.assertIn('Fortsetzen', self.item('compactHint').property('text'))
        self.assertEqual(self.item('compactStatus').property('text'), 'Pausiert')
        self.assertEqual(self.item('compactResume').property('text'), 'Fortsetzen')
        self.assertFalse(self.driver.writes or self.panel.commands)
        self.click('compactResume')
        self.assertEqual(self.panel.commands, ['resume'])
        self.assertFalse(self.engine.qml_errors)

    def test_recover_is_visible_only_for_recoverable_timeout_and_fits_both_languages(self):
        self.open()
        row = dict(phase='blocked', paused=True, remaining=0, pid='109c', driver='gs_native',
                   return_state='recoverable')
        self.model.receive(fixture('waiting', manager=row, actions=['recover']))
        for width, height in ((938, 604), (660, 564), (320, 990)):
            self.window.resize(width, height)
            for code, text in (('de', 'GameSir wieder verbinden'), ('en', 'Reconnect GameSir')):
                self.model.setLanguage(code)
                QTest.qWait(20)
                button = self.item('compactRecover')
                self.assertEqual(button.property('text'), text)
                self.assertTrue(button.isEnabled())
                self.inactive('compactEditsticks')
                self.inactive('compactPause')
                self.click('compactManage')
                self.assertFalse(self.item('compactRemove').isEnabled() or self.item('compactRepair').isEnabled())
                self.click('compactCloseManager')
                self.assertIn('eingesteckt' if code == 'de' else 'plugged in', self.item('compactHint').property('text'))
                self.assertLessEqual(self.item('compactDashboard').height(), height)
                p = button.mapToScene(QPointF(button.width(), button.height()))
                self.assertTrue(0 < p.x() <= width and 0 < p.y() <= height, p)
        self.assertFalse(self.driver.writes or self.panel.commands)
        self.click('compactRecover')
        self.assertEqual(self.panel.commands, ['recover'])
        self.model.receive(fixture('waiting', manager=dict(row, return_state='native'), actions=['recover']))
        self.assertFalse(self.window.findChild(QObject, 'compactRecover').isVisible())

    def test_return_details_in_both_languages_keep_native_timeout_locked(self):
        self.open()
        cases = (
            ('blocked', 'native', '106b', 'gs_native', 'Weiter im nativen Modus', 'Still in native mode'),
            ('blocked', 'failed', '106b', 'xpad', 'Rückgabe fehlgeschlagen', 'Receiver return failed'),
            ('paused', 'absent', '', '', 'Empfänger entfernt', 'Receiver removed'),
            ('paused', 'native', '109c', 'free', 'Empfänger im nativen Modus', 'Receiver in native mode'),
            ('paused', 'xpad', '106b', 'xpad', 'xpad aktiv · Testphase', 'xpad active · Preview'),
            ('paused', 'xpad', '1004', 'xpad', 'xpad aktiv · Testphase', 'xpad active · Preview'),
            *(('paused', 'xpad', pid, 'xpad', 'Xbox-Treiber aktiv', 'Xbox driver active')
              for pid in ('109c', '105e', '0924')),
            ('paused', 'stock', '100a', 'xpad', 'Xbox-Modus bestätigt', 'Xbox mode confirmed'))
        for width, height in ((938, 604), (660, 564), (320, 990)):
            self.window.resize(width, height)
            for phase, result, pid, owner, de, en in cases:
                status = dict(phase=phase, paused=True, remaining=0, return_state=result, pid=pid, driver=owner)
                self.model.receive(fixture('paused', manager=status, actions=['resume', 'repair', 'remove']))
                for code, text in (('de', de), ('en', en)):
                    self.model.setLanguage(code)
                    QTest.qWait(20)
                    self.assertEqual(self.item('compactStatus').property('text'), text)
                    hint = self.item('compactHint').property('text')
                    if pid == '1004':
                        self.assertIn('T4 Kaleid', hint)
                        self.assertIn('Fortsetzen' if code == 'de' else 'Resume', hint)
                    if phase == 'blocked':
                        self.assertIn('nur diesen empfänger ab' if code == 'de' else 'unplug only this receiver',
                                      hint.lower())
                        self.assertIn('„Empfänger entfernt“' if code == 'de' else '“Receiver removed”', hint)
                        self.inactive('compactPause')
                        self.item('compactCheckStatus')
                        self.click('compactManage')
                        self.assertFalse(self.item('compactRepair').isEnabled() or self.item('compactRemove').isEnabled())
                        self.click('compactCloseManager')
                    else:
                        self.assertEqual(self.item('compactResume').property('text'),
                                         'Fortsetzen' if code == 'de' else 'Resume')
                        self.assertTrue(self.item('compactResume').isEnabled())
                    if pid:
                        self.assertIn(pid, self.item('compactReceiverDetail').property('text'))
                    else:
                        self.assertFalse(self.window.findChild(QObject, 'compactReceiverDetail').isVisible())
                    if result == 'xpad':
                        self.assertIn('xpad', self.item('compactReceiverDetail').property('text'))
                        self.assertEqual('100a' in hint, pid in ('109c', '106b'))
                        self.click('compactManage')
                        for control in ('Repair', 'Remove'):
                            self.assertEqual(self.item('compact' + control).isEnabled(), pid in ('105e', '0924', '1004'))
                        self.click('compactCloseManager')
                    self.assertFalse(self.panel.view['connected'] or self.panel.view['canCalibrate']
                                     or self.panel.view['canTest'] or self.panel.view['canVibrate'])
                    label = (width, phase, result, code)
                    self.assertLessEqual(self.item('compactDashboard').height(), height, label)
                    for name in ('Status', 'Hint', 'Resume' if phase == 'paused' else 'CheckStatus'):
                        item = self.item('compact' + name)
                        point = item.mapToScene(QPointF(item.width(), item.height()))
                        self.assertTrue(0 < point.x() <= width and 0 < point.y() <= height, (label, name, point))
        self.assertFalse(self.driver.writes or self.panel.commands or self.engine.qml_errors)

    def test_incomplete_installation_does_not_offer_repair_during_direct_pause(self):
        self.open()
        manager = dict(phase='paused', paused=True, remaining=0, return_state='xpad', pid='109c', driver='xpad')
        self.model.receive(fixture('repair', manager=manager, actions=['repair', 'remove']))
        self.assertIn('100a', self.item('compactHint').property('text'))
        self.click('compactManage')
        self.assertFalse(self.item('compactRepair').isEnabled() or self.item('compactRemove').isEnabled())
        self.assertTrue(self.model.timer.isActive())

    def test_manager_status_and_buttons_fit_compact_view(self):
        self.open()
        for width, height in ((938, 604), (736, 564), (660, 564), (320, 990)):
            self.window.resize(width, height)
            for phase in ('blocked', 'returning', 'unknown', 'paused', 'receiver_wait', 'cooldown'):
                self.model.receive(fixture('waiting', manager=dict(phase=phase, paused=(phase == 'paused'), pid='106b',
                                                                   driver='gs_native', remaining=30)))
                for code in ('de', 'en'):
                    self.model.setLanguage(code)
                    QTest.qWait(20)
                    label = (width, phase, code)
                    self.assertLessEqual(self.item('compactDashboard').height(), height, label)
                    for name in ('Status', 'ReceiverDetail', 'Hint', 'Updates', 'Manage',
                                 'Resume' if phase == 'paused' else 'Manage' if phase == 'receiver_wait' else 'CheckStatus'):
                        item = self.item('compact' + name)
                        point = item.mapToScene(QPointF(item.width(), item.height()))
                        self.assertTrue(0 < point.x() <= width and 0 < point.y() <= height, (label, name, point))
        self.assertFalse(self.driver.writes or self.panel.commands or self.engine.qml_errors)


if __name__ == '__main__':
    unittest.main()
