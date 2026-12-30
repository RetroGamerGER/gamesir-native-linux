#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Real Qt Quick desktop setup with synthetic snapshots and a recording controller."""
import os
from pathlib import Path
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import Mock

os.environ.update(QT_QPA_PLATFORM='offscreen', QT_QUICK_BACKEND='software', QT_QUICK_CONTROLS_STYLE='Basic')
from PySide6.QtCore import QCoreApplication, QEvent, QObject, QPointF, QSettings, Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtTest import QTest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools/control_center'))
from desktop_client import DesktopController
from desktop_ui import ERRORS, create_desktop


VERSION = '0.1.0.alpha3-43'
CORE = 'gamesir-native-dkms'
REMOVALS = ['gamesir-native-trigger-bridge', 'gamesir-native-steam-gamescope',
            'gamesir-native-steam', 'gamesir-native-tmr-helper', CORE]


def fixture(state='available', **changes):
    installed = state not in ('available', 'removed')
    return dict(dict(state=state, distribution='cachyos', kernel='7.3.9-2-cachyos',
                     installed=VERSION if installed else '', version=VERSION,
                     actions=['repair', 'remove'] if installed else ['install'],
                     fingerprint='a' * 64, dependencies=[] if installed else ['linux-cachyos-headers', 'dkms'],
                     remove=REMOVALS if installed else [], receiver='connected', error=''), **changes)


class Controller:
    def __init__(self, hold_step='building'):
        self.initial, self.result = fixture(), fixture('ready', fingerprint='b' * 64)
        self.inspections, self.writes = [], []
        self.hold_step = hold_step
        self.proceed = threading.Event()
        self.proceed.set()

    def inspect(self):
        self.inspections.append(threading.get_ident())
        return self.initial

    def execute(self, action, fingerprint, progress):
        self.writes.append((action, fingerprint, threading.get_ident()))
        progress('checking')
        progress(self.hold_step)
        if not self.proceed.wait(timeout=5) or self.result is None:
            raise RuntimeError('secret command arguments')
        progress('verifying')
        return self.result


class Desktop(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QGuiApplication.instance() or QGuiApplication([])
        cls.app.setQuitOnLastWindowClosed(False)

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.settings = Path(self.directory.name) / 'settings.ini'
        self.controller = Controller()
        self.center = Mock()
        self.engine = None

    def open(self, initial=None, *, controller=None):
        if initial:
            self.controller.initial = initial
        self.engine = create_desktop(controller or self.controller, self.settings, open_center=self.center)
        self.model = self.engine.desktop_model
        self.window = self.engine.window
        self.window.resize(682, 562)
        self.model.setLanguage('de')
        self.wait(lambda: self.model.job is None and self.model.view['state'] != 'checking')

    def wait(self, condition):
        until = time.monotonic() + 6
        while not condition():
            self.assertLess(time.monotonic(), until, self.model.view)
            self.app.processEvents()
            time.sleep(.005)
        QTest.qWait(20)

    def tearDown(self):
        self.controller.proceed.set()
        if self.engine:
            self.model.shutdown()
            self.app.processEvents()
            self.window.close()
            self.engine.deleteLater()
            QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
            self.app.processEvents()
        self.directory.cleanup()

    def item(self, name):
        obj = self.window.findChild(QObject, 'desktop' + name)
        self.assertIsNotNone(obj, name)
        return obj

    def click(self, name):
        button = self.item(name)
        self.assertTrue(button.property('visible') and button.property('enabled'), name)
        point = button.mapToScene(QPointF(button.width() / 2, button.height() / 2)).toPoint()
        self.assertTrue(0 < point.y() < self.window.height(), name)
        QTest.mouseClick(self.window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, point)
        QTest.qWait(25)

    def check_only_write(self, action, fingerprint='a' * 64):
        self.assertEqual(len(self.controller.writes), 1)
        op, pin, thread = self.controller.writes[0]
        self.assertEqual((op, pin), (action, fingerprint))
        self.assertNotEqual(thread, threading.get_ident())

    def test_passive_open_localized_plan_includes_dependencies_and_no_writes(self):
        self.open()
        self.assertEqual(self.window.title(), 'GameSir Control Center · ALPHA')
        self.assertEqual(self.item('Stage').property('text'), 'ALPHA')
        self.assertEqual(self.controller.writes, [])
        self.assertNotIn(threading.get_ident(), self.controller.inspections)
        self.assertTrue(self.model.view['canInstall'])
        values = [row['value'] for row in self.model.view['facts']]
        self.assertIn('CachyOS', values)
        self.assertIn('linux-cachyos-headers, dkms', values)
        self.assertIn('Systemdialog', self.model.view['note'])
        self.assertIn('Vibrationsmotoren', self.model.view['note'])
        self.assertIn('Controller-Profile', self.model.view['note'])
        self.click('En')
        self.assertEqual(self.window.title(), 'GameSir Control Center · ALPHA')
        self.assertEqual(self.item('Stage').property('text'), 'ALPHA')
        self.assertIn('vibration motors', self.model.view['note'])
        self.assertIn('controller profiles', self.model.view['note'])
        self.assertEqual(self.item('Install').property('text'), 'Set up driver')
        self.assertEqual(QSettings(str(self.settings), QSettings.Format.IniFormat).value('language'), 'en')
        self.click('Details')
        self.assertTrue(self.item('Diagnostics').property('visible'))
        self.assertIn('7.3.9-2-cachyos', self.item('Diagnostics').property('text'))
        self.click('More')
        self.center.assert_called_once_with()
        self.assertFalse(self.controller.writes)

    def test_one_click_install_waits_for_worker_and_fresh_input(self):
        self.open(fixture(distribution='garuda', kernel='7.3.9-1-garuda'))
        self.assertEqual(self.model.view['facts'][0]['value'], 'Garuda Linux')
        self.controller.proceed.clear()
        self.click('Install')
        self.wait(lambda: self.model.step == 'building')
        self.assertIn('Kernel', self.item('Title').property('text'))
        self.assertTrue(self.item('Progress').property('visible'))
        self.model.request('install')
        self.model.confirm()
        self.model.refresh()
        self.model.openCenter()
        self.window.close()
        self.assertTrue(self.window.isVisible())
        self.center.assert_not_called()
        self.assertEqual(len(self.controller.inspections), 1)
        self.controller.proceed.set()
        self.wait(lambda: self.model.view['state'] == 'ready')
        self.check_only_write('install')
        self.assertEqual(self.item('Title').property('text'), 'Spielbereit')
        self.assertFalse(self.model.view['canInstall'])

    def test_repair_lists_upgrade_and_uses_inspected_fingerprint_only_after_confirmation(self):
        self.open(fixture('repair', installed='0.1.0.alpha3-20.1', dependencies=['linux-headers']))
        self.assertIn('Update verfügbar', self.model.view['title'])
        self.click('Repair')
        self.assertIn('aktualisieren', self.model.view['title'])
        facts = self.model.view['facts']
        self.assertEqual(facts[2]['value'], '0.1.0.alpha3-20.1  →  ' + VERSION)
        self.assertEqual(facts[3]['value'], 'linux-headers')
        self.model.request('remove')
        self.model.refresh()
        self.model.openCenter()
        self.assertFalse(self.model.timer.isActive())
        self.assertFalse(self.controller.writes)
        self.center.assert_not_called()
        self.click('Confirm')
        self.model.confirm()
        self.wait(lambda: self.model.view['state'] == 'ready')
        self.check_only_write('repair')

    def test_cancel_repair_never_invokes_backend(self):
        self.open(fixture('paused'))
        self.click('Repair')
        self.click('Cancel')
        self.model.confirm()
        self.assertEqual(self.model.review, '')
        self.assertEqual(self.model.view['title'], 'Treiber pausiert')
        self.assertFalse(self.controller.writes)

    def test_blocked_receiver_explains_recovery_in_both_languages(self):
        self.open(fixture('failed', error='receiver_blocked', actions=[]))
        self.assertIn('Prüfe den Status erneut', self.item('Body').property('text'))
        self.click('En')
        self.assertIn('Check the status again', self.item('Body').property('text'))
        self.assertFalse(self.controller.writes)

    def test_xpad_package_guard_is_explained_in_both_languages(self):
        self.open(fixture('failed', error='receiver_xpad', actions=[]))
        self.assertIn('GameSir-Empfänger ab', self.item('Body').property('text'))
        self.click('En')
        self.assertIn('unplug the GameSir receiver', self.item('Body').property('text'))
        self.assertFalse(self.controller.writes)

    def test_pause_progress_explains_actual_return_window(self):
        self.controller.hold_step = 'verifying'
        self.controller.proceed.clear()
        self.controller.result = fixture('paused')
        self.open(fixture('ready', actions=['pause']))
        self.model.auxiliary('pause')
        self.wait(lambda: self.model.step == 'verifying')
        self.assertIn('Rückgabe läuft', self.model.view['title'])
        self.assertIn('30 Sekunden', self.model.view['body'])
        self.assertIn('xpad', self.model.view['body'])
        self.model.setLanguage('en')
        self.assertIn('Returning receiver', self.model.view['title'])
        self.assertIn('30 seconds', self.model.view['body'])
        self.assertIn('xpad', self.model.view['body'])
        self.controller.proceed.set()
        self.wait(lambda: self.model.job is None)
        self.check_only_write('pause')

    def test_unresolved_return_only_polls_without_allowing_changes(self):
        self.open(fixture('waiting', actions=['pause', 'resume', 'remove', 'repair'],
                          manager=dict(phase='blocked', paused=True)))
        self.assertEqual(self.model.timer.interval(), 1000)
        self.assertTrue(self.model.timer.isActive())
        for action in ('pause', 'resume'):
            self.model.auxiliary(action)
        self.model.request('repair')
        self.model.request('remove')
        self.assertFalse(self.model.job or self.model.review or self.controller.writes)

    def test_receiver_preparation_and_error_in_manual_upgrade(self):
        self.controller.hold_step = 'receiver_update'
        self.controller.proceed.clear()
        self.controller.result = fixture('failed', error='receiver_update_failed', actions=[])
        self.open(fixture('repair', installed='0.1.0.alpha3-24', auto_update=True))
        self.click('Repair')
        self.assertIn('Bei Bedarf', self.item('Body').property('text'))
        self.click('Confirm')
        self.wait(lambda: self.model.step == 'receiver_update')
        self.assertIn('nächsten Neustart', self.item('Title').property('text'))
        self.assertIn('eingesteckt', self.item('Body').property('text'))
        self.click('En')
        self.assertIn('plugged in', self.item('Body').property('text'))
        self.controller.proceed.set()
        self.wait(lambda: self.model.view['state'] == 'failed')
        self.assertIn('next restart', self.item('Body').property('text'))
        self.assertFalse(self.model.view['canRepair'])
        self.check_only_write('repair')

    def test_scheduled_upgrade_distinguishes_versions_and_blocks_all_actions(self):
        self.open(fixture('scheduled', installed='0.1.0.alpha3-24', auto_update=False, actions=[], fingerprint=''))
        self.assertEqual(self.item('Title').property('text'), 'Update vorbereitet')
        self.assertIn('nächsten Neustart', self.item('Body').property('text'))
        self.assertEqual(self.model.view['facts'][1:], [
            {'name': 'Installiert', 'value': '0.1.0.alpha3-24'},
            {'name': 'Vorbereitet', 'value': VERSION}])
        self.click('En')
        self.assertEqual(self.item('Title').property('text'), 'Update scheduled')
        self.assertIn('close the app', self.item('Body').property('text'))
        for name in ('Progress', 'Actions', 'Refresh', 'Details', 'More', 'Confirm', 'Repair', 'Remove'):
            self.assertFalse(self.item(name).property('visible'), name)
        self.assertFalse(self.model.timer.isActive())
        self.assertFalse(self.controller.writes)

    def test_remove_all_five_review_escape_and_confirm(self):
        self.open(fixture('active'))
        self.controller.result = fixture('removed', fingerprint='b' * 64)
        self.click('Remove')
        self.assertFalse(self.controller.writes)
        self.assertEqual(self.model.view['facts'][-1]['value'].splitlines(), REMOVALS)
        self.assertTrue(self.item('Cancel').property('activeFocus'))
        QTest.keyClick(self.window, Qt.Key.Key_Escape)
        self.wait(lambda: self.model.review == '')
        self.assertFalse(self.controller.writes)
        self.assertTrue(self.model.timer.isActive())
        self.click('Remove')
        self.click('Confirm')
        self.wait(lambda: self.model.view['state'] == 'removed')
        self.check_only_write('remove')
        self.assertTrue(self.model.view['canInstall'])

    def test_fresh_restart_after_removal_does_not_reuse_prior_confirmation(self):
        self.open(fixture('ready'))
        self.controller.result = fixture('removed', fingerprint='b' * 64)
        self.model.request('remove')
        self.model.confirm()
        self.wait(lambda: self.model.view['state'] == 'removed')
        self.controller.result = fixture('waiting', receiver='waiting')
        self.click('Install')
        self.wait(lambda: self.model.view['state'] == 'waiting')
        self.assertEqual([(a, pin) for a, pin, _ in self.controller.writes],
                         [('remove', 'a' * 64), ('install', 'b' * 64)])

    def test_change_during_review_prevents_authorization_in_real_controller(self):
        payload = Mock()
        plan = Mock(return_value=(fixture('active'), {}, {}))
        current = DesktopController(payload, inspect=plan, uid=1000)
        self.open(controller=current)
        self.click('Remove')
        self.assertIn('gamesir-native-trigger-bridge', self.model.view['facts'][-1]['value'])
        plan.return_value = (fixture('active', remove=[CORE], fingerprint='b' * 64), {}, {})
        self.click('Confirm')
        self.wait(lambda: self.model.view['state'] == 'blocked')
        self.assertIn('host_changed', self.model.view['details'])
        self.assertNotIn('host_changed', self.model.view['body'])
        self.assertFalse(self.model.timer.isActive())
        self.click('Refresh')
        self.wait(lambda: self.model.view['state'] == 'active')
        self.click('Remove')
        self.assertEqual(self.model.view['facts'][-1]['value'], CORE)
        payload.invoke.assert_not_called()

    def test_busy_and_hotplug_refresh_never_trigger_privileged_action(self):
        self.open(fixture('busy', error='package_database_locked'))
        for state, status in (('missing', 'Empfänger einstecken'), ('waiting', 'Controller einschalten'),
                              ('active', 'Treiber aktiv'), ('ready', 'Spielbereit')):
            self.assertTrue(self.model.timer.isActive())
            self.controller.initial = fixture(state)
            self.model.timer.start(1)
            self.wait(lambda: self.model.view['state'] == state)
            self.assertEqual(self.item('Title').property('text'), status)
        self.assertEqual(len(self.controller.inspections), 5)
        self.assertFalse(self.controller.writes)

    def test_newer_install_is_untouched_even_when_offered_an_action(self):
        self.open(fixture('newer', installed='0.1.0.alpha3-43', error='unsupported_version'))
        self.assertIn('bleibt erhalten', self.model.view['body'])
        for action in ('install', 'repair', 'remove', 'resume', 'unexpected'):
            self.model.request(action)
            self.model.confirm()
        self.assertFalse(self.controller.writes)
        self.assertFalse(self.model.timer.isActive())

    def test_cancel_and_failure_require_manual_refresh_no_blind_retry(self):
        self.open()
        for result in ('cancelled', 'failed', 'uncertain', 'restart'):
            self.controller.result = fixture(result, actions=['install', 'repair', 'remove'])
            self.click('Install')
            self.wait(lambda: self.model.view['state'] == result)
            count = len(self.controller.writes)
            self.model.request('repair')
            self.model.confirm()
            self.assertFalse(self.model.timer.isActive())
            self.assertEqual(len(self.controller.writes), count)
            self.click('Refresh')
            self.wait(lambda: self.model.view['state'] == 'available')
            self.assertEqual(len(self.controller.writes), count)

    def test_disappearing_worker_is_uncertain_and_never_leaks_details(self):
        self.open()
        self.controller.result = None
        self.click('Install')
        self.wait(lambda: self.model.view['state'] == 'uncertain')
        self.assertNotIn('secret', str(self.model.view))
        self.assertFalse(self.model.timer.isActive())
        self.check_only_write('install')

    def test_haptics_setup_failure_explains_refresh_then_repair_without_retry(self):
        self.open()
        self.controller.result = fixture('uncertain', error='haptics_setup_failed', actions=[])
        self.controller.initial = fixture('ready')
        self.click('Install')
        self.wait(lambda: self.model.view['state'] == 'uncertain')
        self.assertFalse(self.model.view['canRepair'])
        for lang, refresh, repair in (('de', 'Aktualisieren', 'Reparieren'), ('en', 'Refresh', 'Repair')):
            self.model.setLanguage(lang)
            note = self.item('Notice').property('text')
            self.assertIn('vibration', note.lower())
            self.assertLess(note.index(refresh), note.index(repair))
        self.click('Refresh')
        self.wait(lambda: self.model.view['state'] == 'ready')
        self.assertTrue(self.model.view['canRepair'])
        self.check_only_write('install')

    def test_invalid_offer_and_malformed_report_are_not_executable(self):
        self.open(fixture('ready', fingerprint=''))
        self.model.request('remove')
        self.model.confirm()
        self.assertFalse(self.controller.writes)
        self.controller.initial = {'state': 'not-valid', 'error': '/private/path'}
        self.click('Refresh')
        self.wait(lambda: self.model.view['state'] == 'blocked')
        self.assertNotIn('/private/path', str(self.model.view))
        self.assertFalse(self.model.view['canInstall'])

    def test_localized_errors_and_narrow_width(self):
        self.open(fixture('blocked', error='secure_boot', actions=[]))
        for code in ERRORS:
            self.model.snapshot = fixture('blocked', error=code, actions=[])
            for language in ('de', 'en'):
                self.model.setLanguage(language)
                self.assertIn(code, self.model.view['details'])
                self.assertNotIn(code, self.model.view['body'])
                self.assertFalse(self.model.view['canInstall'])
        self.window.resize(340, 380)
        QTest.qWait(25)
        self.assertLessEqual(self.item('Scroll').property('contentWidth'), self.window.width())
        self.assertGreater(self.item('Scroll').property('contentHeight'), self.window.height())
        self.assertFalse(self.window.grabWindow().isNull())

    def test_shutdown_waits_for_operation_and_no_late_poll(self):
        self.open()
        self.controller.proceed.clear()
        self.click('Install')
        self.wait(lambda: self.model.step == 'building')
        self.controller.proceed.set()
        self.model.shutdown()
        self.app.processEvents()
        self.check_only_write('install')
        self.assertEqual(self.model.pool.activeThreadCount(), 0)
        self.model.refresh()
        self.assertFalse(self.model.timer.isActive())
        self.assertEqual(len(self.controller.inspections), 1)


if __name__ == '__main__':
    unittest.main()
