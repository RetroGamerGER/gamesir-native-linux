#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Compact desktop tests. No real input, broker, network or authorization."""
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import Mock, patch

from test_desktop_ui import Controller, fixture, ROOT
from compact import CompactModel, EMPTY
from compact_catalog import APP_VERSION
from gyro_pose import GyroPose
from g7_family import EXPERIMENTAL_PIDS
from desktop_client import DesktopController
from desktop_plan import PREVIOUS, TARGET
from desktop_ui import create_desktop
from stick_calibration import Calibration
from PySide6.QtCore import QCoreApplication, QEvent, QObject, QPointF, Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtTest import QTest


FUTURE = '0.1.0.alpha' + str(int(APP_VERSION.split('alpha')[-1]) + 1)


class GyroRotation(unittest.TestCase):
    def test_right_handed_body_rotations(self):
        # The columns of the matrix point right, up and towards the player.
        for axis, column, expected in ((0, 2, [0, -1, 0]), (1, 2, [1, 0, 0]),
                                       (2, 0, [0, 1, 0])):
            pose = GyroPose()
            sample = dict(connected=True, gyro=[0., 0., 0.])
            sample['gyro'][axis] = 90.
            for tick in range(31):
                result = pose.feed(sample, tick / 30)
            for actual, want in zip(result[3 * column:3 * column + 3], expected):
                self.assertAlmostEqual(actual, want, places=5)

    def test_compose_turns_around_local_axes(self):
        pose = GyroPose()
        for i, velocity in enumerate(([100, 0, 0], [0, 100, 0])):
            # Start and finish at rest. The two ramps add one interval.
            for tick in range(11):
                sample = dict(connected=True, gyro=velocity if 0 < tick < 10 else [0]*3)
                result = pose.feed(sample, i + tick / 10)
        for actual, want in zip(result, [0,1,0, 0,0,1, 1,0,0]):
            self.assertAlmostEqual(actual, want, places=5)

    def test_center_does_not_carry_over_the_previous_motion(self):
        pose = GyroPose()
        spin = dict(connected=True, gyro=[450., 0., 0.])
        initial = pose.feed(spin, 1.)
        self.assertNotEqual(pose.feed(spin, 1.1), initial)
        self.assertEqual(pose.feed(spin, None), initial)
        self.assertEqual(pose.feed(dict(spin, gyro=[0., 0., 0.]), 1.15), initial)

    def test_ignore_noise_stalls_and_changed_receivers(self):
        pose = GyroPose()
        sample = dict(connected=True, instance='A', pid='109c', port='1-1', gyro=[.21, -.49, .07])
        initial = pose.feed(sample, 0)
        self.assertEqual(pose.feed(sample, .1), initial)
        self.assertEqual(sample['gyro'], [.21, -.49, .07])
        sample['gyro'] = [0, 90, 0]
        moved = pose.feed(sample, .2)
        self.assertNotEqual(moved, initial)
        self.assertEqual(pose.feed(sample, 2), moved)
        self.assertEqual(pose.feed(sample, 2), moved)
        self.assertEqual(pose.feed(dict(sample, instance='B'), 2.1), initial)
        for change in (dict(connected=False), dict(gyro=[]), dict(gyro=[1, 2]),
                       dict(gyro=[1, 2, float('nan')]), dict(gyro=None)):
            self.assertEqual(pose.feed(dict(sample, **change), 3), [])
            self.assertEqual(pose.feed(sample, 3.1), initial)


class Compact(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QGuiApplication.instance() or QGuiApplication([])
        cls.app.setQuitOnLastWindowClosed(False)

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.settings = Path(directory.name) / 'settings.ini'
        self.controller = Controller()
        self.reader = Mock()
        self.reader.sample.return_value = dict(EMPTY, connected=True, pid='109c', lx=-.25, ly=.37, battery=82,
                                              error='', gyro=[1, 0, -.5], buttons=['L4'], lt=.5)
        self.vibrate = Mock(return_value='ok')
        self.calibrate = Mock()
        self.update = Mock(return_value=({'app': {'version': APP_VERSION},
                                          'driver': {'version': TARGET}}, b'fixture'))

    def open(self, initial=None, auto=True, *, updater=None, forwarded=False):
        self.controller.initial = initial or fixture('ready', tmr=True)
        self.engine = create_desktop(self.controller, self.settings, auto_install=auto,
            updater=updater, forwarded=forwarded,
            compact_factory=lambda setup: CompactModel(setup, self.reader, self.calibrate,
                                                       update=self.update, vibrate=self.vibrate))
        self.model = self.engine.desktop_model
        self.panel = self.model.compact
        self.window = self.engine.window
        self.addCleanup(self.close)
        self.window.resize(938, 604)
        self.model.setLanguage('de')
        self.wait(lambda: self.model.job is None and self.model.snapshot['state'] != 'checking')

    def close(self):
        self.model.shutdown()
        self.window.close()
        self.engine.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.assertFalse(self.engine.qml_errors, self.engine.qml_errors[:2])

    def test_only_explicit_recovery_click_changes_an_eligible_block(self):
        block = dict(phase='blocked', paused=True, remaining=0, pid='109c', driver='gs_native',
                     return_state='recoverable')
        self.open(fixture('waiting', manager=block, actions=['recover'], tmr=True, steam=True))
        self.assertTrue(self.panel.view['canRecover'])
        self.assertTrue(self.panel.view['checkOnly'])
        self.assertFalse(self.panel.view['canPause'] or self.panel.view['canSteam']
                         or self.panel.view['canVibrate'] or self.panel.view['canCalibrate'])
        for action in ('resume', 'pause', 'steam', 'gamescope', 'calibrate', 'inputs', 'gyro', 'paddles', 'vibration'):
            self.panel.action(action)
        self.assertFalse(self.model.job or self.panel.reserved() or self.controller.writes)
        self.controller.result = fixture('ready', actions=['pause'], manager=dict(
            phase='active', paused=False, remaining=0, pid='109c', driver='gs_native'))
        self.panel.action('recover')
        self.panel.action('recover')
        self.wait(lambda: not self.model.job and self.panel.view['connected'])
        self.assertEqual([row[0] for row in self.controller.writes], ['recover'])
        self.assertFalse(self.panel.view['canRecover'])
        self.assertTrue(self.panel.view['canPause'])
        self.panel.action('recover')
        self.assertIsNone(self.model.job)

    def wait(self, check):
        until = time.monotonic() + 4
        while not check():
            self.assertLess(time.monotonic(), until, self.engine.qml_errors[:3])
            QTest.qWait(8)
        QTest.qWait(20)

    def slow_poll(self, result):
        started, release = threading.Event(), threading.Event()
        self.addCleanup(release.set)

        def inspect():
            started.set()
            if not release.wait(5):
                raise TimeoutError
            return result

        self.controller.inspect = inspect
        self.assertEqual(self.model.timer.interval(), 5000)
        self.model.timer.start(0)
        self.wait(started.is_set)
        return release

    def test_passive_poll_keeps_dashboard_enabled_and_honors_one_real_click(self):
        self.open()
        self.wait(lambda: self.panel.view['connected'])
        button = self.window.findChild(QObject, 'compactInputs')
        sections = self.panel.profiles.view['availableSections']
        self.assertIn('sticks', sections)
        release = self.slow_poll(dict(self.controller.initial))
        self.assertFalse(self.panel.view['busy'] or self.model.view['busy'])
        self.assertTrue(button.isEnabled() and self.panel.view['canCalibrate'])
        self.assertEqual(self.panel.profiles.view['availableSections'], sections)
        self.assertFalse(self.panel.live.open())
        self.calibrate.assert_not_called()
        point = button.mapToScene(QPointF(button.width()/2, button.height()/2)).toPoint()
        QTest.mouseClick(self.window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, point)
        self.assertTrue(self.panel.view['busy'] and self.model.view['busy'])
        self.panel.action('calibrate')
        self.model.request('remove')
        self.assertFalse(self.model.review or self.panel.dialog)
        self.reader.sample.return_value = dict(self.reader.sample.return_value, lx=.5)
        self.wait(lambda: self.panel.view['lx'] == .5)
        release.set()
        self.wait(lambda: self.panel.dialog == 'inputs')
        self.assertFalse(self.controller.writes or self.calibrate.called or self.model.review)

    def test_profile_buttons_and_rate_stay_available_during_passive_poll(self):
        manager = dict(phase='active', paused=False, pid='109c', driver='gs_native', remaining=0)
        self.reader.sample.return_value = dict(self.reader.sample.return_value, instance='a'*64)
        self.open(fixture('ready', manager=manager, actions=['pause']))
        api = self.panel.profiles
        api.native = Mock(return_value=(dict(bank=1, current=1), dict(rate=500, left_min=5)))
        self.wait(lambda: api.view['dashboardSave'])
        release = self.slow_poll(dict(self.controller.initial))
        self.assertTrue(api.view['dashboardRead'] and api.view['dashboardSave'])
        self.panel.openSection('bank', 2)
        api.native.assert_called_once()
        self.panel.openSection('bank', 3)
        release.set()
        self.wait(lambda: api.native.call_count == 2 and not api.busy)
        self.assertEqual(api.native.call_args.args[1], 2)
        self.assertFalse(self.controller.writes)

    def test_poll_rejects_pending_action_on_new_plan_or_live_replacement(self):
        initial = fixture('ready', actions=['pause'])
        self.open(initial)
        self.wait(lambda: self.panel.view['connected'])
        release = self.slow_poll(dict(initial, fingerprint='b'*64))
        self.panel.action('pause')
        release.set()
        self.wait(lambda: self.model.job is None)
        self.assertEqual(self.model.snapshot['fingerprint'], 'b'*64)
        self.assertFalse(self.controller.writes)
        release = self.slow_poll(dict(self.model.snapshot))
        self.panel.action('pause')
        self.reader.sample.return_value = dict(self.reader.sample.return_value, instance='c'*64)
        self.wait(lambda: self.panel.sample.get('instance') == 'c'*64)
        release.set()
        self.wait(lambda: self.model.job is None)
        self.assertFalse(self.controller.writes)
        release = self.slow_poll(fixture('busy', error='package_database_locked'))
        self.panel.action('pause')
        release.set()
        self.wait(lambda: self.model.job is None)
        self.assertEqual(self.model.view['state'], 'busy')
        self.assertFalse(self.panel.panel() or self.controller.writes)

    def test_poll_honors_pause_once_when_only_empty_diagnostics_appear(self):
        self.open(fixture('ready', actions=['pause']))
        self.wait(lambda: self.panel.view['connected'])
        self.assertFalse(self.model.auto_install)
        release = self.slow_poll(dict(self.controller.initial, eight=None, eight_rule=True, unknown_usb=()))
        self.panel.action('pause')
        self.panel.action('pause')
        self.assertFalse(self.controller.writes)
        release.set()
        self.wait(lambda: not self.model.job)
        self.assertEqual([w[:2] for w in self.controller.writes], [('pause', 'a' * 64)])

    def test_poll_defers_review_without_confirmation_and_locks_real_transaction(self):
        self.open()
        self.wait(lambda: self.panel.view['connected'])
        release = self.slow_poll(dict(self.controller.initial))
        self.model.request('repair')
        self.model.request('remove')
        self.assertFalse(self.controller.writes or self.model.review)
        release.set()
        self.wait(lambda: self.model.review == 'repair')
        self.assertFalse(self.controller.writes)
        self.controller.proceed.clear()
        self.addCleanup(self.controller.proceed.set)
        self.model.confirm()
        self.wait(lambda: self.model.step == 'building')
        self.assertTrue(self.model.view['working'] and self.model.view['busy'] and self.panel.view['busy'])
        self.panel.action('inputs')
        self.model.request('remove')
        self.model.refresh()
        self.controller.proceed.set()
        self.wait(lambda: not self.model.job)
        self.assertEqual([w[0] for w in self.controller.writes], ['repair'])
        self.assertFalse(self.model.review or self.panel.dialog)

    def test_closing_drops_pending_click(self):
        self.open(fixture('ready', actions=['pause']))
        self.wait(lambda: self.panel.view['connected'])
        release = self.slow_poll(self.controller.initial)
        self.panel.action('pause')
        self.model.stopPolling()
        release.set()
        self.wait(lambda: self.model.job is None)
        self.assertFalse(self.controller.writes)

    def test_new_app_handoff_does_not_repeat_network_or_reinstall_same_driver(self):
        updater = Mock()
        self.open(fixture('ready', installed=TARGET), updater=updater, forwarded=True)
        self.wait(lambda: self.panel.view['connected'])
        updater.run.assert_not_called()
        self.assertFalse(self.controller.writes)

    def test_new_app_handoff_requests_one_verified_predecessor_upgrade(self):
        updater = Mock()
        self.open(fixture('repair', installed='0.1.0.alpha3-30', auto_update=True),
                  updater=updater, forwarded=True)
        self.model.refresh()
        self.wait(lambda: self.model.job is None)
        updater.run.assert_not_called()
        self.assertEqual([row[0] for row in self.controller.writes], ['repair'])

    def test_startup_completes_before_the_local_upgrade(self):
        updater = Mock()
        def run(**kwargs):
            self.assertFalse(self.controller.inspections or self.controller.writes)
            return 'local'
        updater.run.side_effect = run
        self.open(fixture('repair', installed='0.1.0.alpha3-30', auto_update=True), updater=updater)
        updater.run.assert_called_once()
        self.assertTrue(updater.run.call_args.kwargs['automatic'])
        self.assertEqual([row[0] for row in self.controller.writes], ['repair'])

    def test_cancelled_new_app_never_prompts_to_install_older_payload(self):
        updater = Mock()
        updater.run.return_value = 'cancelled'
        self.open(fixture('repair', installed='0.1.0.alpha3-30', auto_update=True), updater=updater)
        self.assertFalse(self.controller.writes)
        self.assertTrue(self.model.view['canRepair'])

    def test_older_public_version_is_informational_only(self):
        updater = Mock()
        updater.run.return_value = 'local'
        self.update.return_value = ({'app': {'version': '0.1.0.alpha23'},
                                     'driver': {'version': '0.1.0.alpha3-30'}}, None)
        self.open(updater=updater)
        self.panel.action('updates')
        self.wait(lambda: not self.panel.task)
        self.assertEqual(self.panel.view['updateStatus'], 'ahead')
        self.assertFalse(self.model.update_phase or self.controller.writes)
        updater.run.assert_called_once()

    def test_manual_check_hands_off_verified_bytes_and_closes_dialog_once(self):
        updater = Mock()
        updater.run.side_effect = ['local', 'cancelled']
        self.update.return_value = ({'app': {'version': FUTURE},
                                     'driver': {'version': '0.1.0.alpha3-45'}}, b'future')
        self.open(updater=updater)
        self.model.setAutomaticUpdates(False)
        self.panel.action('updates')
        self.wait(lambda: updater.run.call_count == 2 and not self.model.update_phase and not self.model.job)
        self.assertEqual(updater.run.call_args.kwargs['manual'], b'future')
        self.assertFalse(updater.run.call_args.kwargs['automatic'])
        self.assertFalse(self.panel.dialog or self.controller.writes)
        self.assertFalse(self.window.findChild(QObject, 'compactDialog').property('visible'))

    def test_authorize_one_update_for_verified_previous_only(self):
        self.controller.result = fixture('ready', tmr=True)
        self.open(fixture('repair', installed=PREVIOUS, auto_update=True, tmr=True))
        self.assertEqual(self.model.snapshot['installed'], TARGET)
        self.assertFalse(self.calibrate.called or self.update.called)
        self.model.refresh()
        self.wait(lambda: self.model.job is None)
        self.assertEqual([(a, f) for a, f, _ in self.controller.writes], [('repair', 'a' * 64)])

    def test_current_driver_prompts_once_for_an_existing_steam_update(self):
        self.controller.result = fixture('ready', tmr=True, steam=True)
        self.open(fixture('ready', installed=TARGET, auto_update=True, tmr=True, steam=True,
                          upgrade_steam=True, steam_only=True), forwarded=True)
        self.assertTrue(self.model.integration_changed)
        self.model.refresh()
        self.wait(lambda: self.model.job is None)
        self.assertEqual([(a, f) for a, f, _ in self.controller.writes], [('repair', 'a' * 64)])

    def test_manual_steam_only_review_explains_the_exact_scope(self):
        self.open(fixture('ready', installed=TARGET, auto_update=True, tmr=True, steam=True,
                          upgrade_steam=True, steam_only=True), auto=False)
        self.assertFalse(self.controller.writes)
        self.assertIn('Steam', self.panel.view['hint'])
        self.model.request('repair')
        self.wait(lambda: self.model.review == 'repair')
        for language in ('de', 'en'):
            self.model.setLanguage(language)
            self.assertIn('Steam', self.model.view['title'])
            self.assertIn('Steam', self.model.view['body'])
            self.assertNotIn('motor', self.model.view['note'].lower())
        self.model.cancel()
        self.assertFalse(self.controller.writes)

    def test_cancelled_upgrade_stays_manual_after_refresh(self):
        self.controller.result = fixture('cancelled')
        self.open(fixture('repair', installed=PREVIOUS, auto_update=True, distribution='garuda'))
        self.assertEqual(self.model.view['state'], 'cancelled')
        self.model.refresh()
        self.wait(lambda: self.model.job is None)
        self.model.request('repair')
        self.assertEqual(self.model.review, 'repair')
        self.assertIn('aktualisieren', self.model.view['title'])
        self.model.cancel()
        self.assertEqual([x[0] for x in self.controller.writes], ['repair'])

    def test_unverified_or_wrong_version_never_prompts(self):
        self.open(fixture('repair', installed=PREVIOUS, auto_update=False))
        self.assertFalse(self.controller.writes)
        for changes in (dict(installed=TARGET), dict(installed='0.1.0.alpha3-45'),
                        dict(installed='0.1.0.alpha3-20.2'), dict(distribution='arch'),
                        dict(error='host_changed'), dict(actions=[]), dict(fingerprint='')):
            self.model.auto_install = True
            self.model.receive(dict(fixture('repair', installed=PREVIOUS, auto_update=True), **changes))
            self.assertIsNone(self.model.job)
        self.assertFalse(self.controller.writes)

    def test_upgrade_revision_and_existing_integrations_must_be_verified(self):
        previous = fixture('repair', installed=PREVIOUS, auto_update=True, tmr=True, steam=True, upgrade_steam=True)
        target = fixture('ready', installed=TARGET, auto_update=False, tmr=True, steam=True, upgrade_steam=False)
        for changes, expected in (({}, 'ready'), ({'steam': False}, 'uncertain'), ({'tmr': False}, 'uncertain'),
                                  ({'upgrade_steam': True}, 'uncertain'),
                                  ({'installed': PREVIOUS}, 'uncertain'), ({'state': 'repair'}, 'uncertain')):
            snapshots = iter((previous, previous, dict(target, **changes)))
            payload = Mock()
            payload.invoke.return_value = ('ready', '', 'verifying')
            client = DesktopController(payload, inspect=lambda uid: (next(snapshots),), uid=1000)
            result = client.execute('repair', client.inspect()['fingerprint'], Mock())
            self.assertEqual(result['state'], expected)
            payload.invoke.assert_called_once()

    def test_auto_only_once_even_after_uninstall(self):
        self.open(fixture())
        self.assertEqual([x[0] for x in self.controller.writes], ['install'])
        self.controller.result = fixture('removed')
        self.model.request('remove')
        self.assertEqual(self.model.review, 'remove')
        self.model.confirm()
        self.wait(lambda: self.model.job is None)
        self.model.refresh()
        self.wait(lambda: self.model.job is None)
        self.assertEqual(self.model.snapshot['state'], 'available')
        self.assertEqual([x[0] for x in self.controller.writes], ['install', 'remove'])

    def test_cancellation_consumes_automatic_request(self):
        self.controller.result = fixture('cancelled')
        self.open(fixture(distribution='garuda'))
        self.assertEqual(self.model.view['state'], 'cancelled')
        self.model.refresh()
        self.wait(lambda: self.model.job is None)
        self.assertTrue(self.model.view['canInstall'])
        self.assertEqual(len(self.controller.writes), 1)

    def test_first_locked_does_not_prompt_later(self):
        self.open(fixture('busy', installed=''))
        self.controller.initial = fixture()
        self.model.refresh()
        self.wait(lambda: self.model.job is None)
        self.assertFalse(self.controller.writes)

    def test_incomplete_plan_is_not_automatic(self):
        self.open(fixture(fingerprint=''))
        self.assertFalse(self.controller.writes)
        self.assertFalse(self.model.view['canInstall'])

    def test_newer_is_read_only_even_with_bogus_actions(self):
        self.open(fixture('newer', installed='0.1.0.alpha3-45', tmr=True, actions=['remove', 'repair', 'pause']))
        self.wait(lambda: self.panel.view['connected'])
        for action in ('calibrate', 'vibration', 'pause', 'resume', 'steam', 'gamescope'):
            self.panel.action(action)
        self.model.request('remove')
        self.assertFalse(self.model.review or self.controller.writes or self.calibrate.called or self.vibrate.called)

    @patch('compact.open_library')
    def test_steam_button_runs_once_off_thread_and_reports_failure(self, launch):
        self.open()
        self.panel.openSteam()
        launch.assert_not_called()
        self.panel.action('paddles')
        button = self.window.findChild(QObject, 'compactOpenSteam')
        notice = self.window.findChild(QObject, 'compactSteamNotice')
        self.wait(lambda: button.isVisible() and button.isEnabled())
        self.assertFalse(notice.isVisible())
        release = threading.Event()
        threads = []
        def delayed():
            threads.append(threading.get_ident())
            release.wait(3)
            return 'error'
        launch.side_effect = delayed
        try:
            point = button.mapToScene(QPointF(button.width()/2, button.height()/2)).toPoint()
            QTest.mouseClick(self.window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, point)
            self.wait(lambda: threads and not button.isEnabled())
            self.assertNotEqual(threads[0], threading.get_ident())
            self.panel.openSteam()
            self.assertTrue(self.panel.view['running'])
            launch.assert_called_once_with()
        finally:
            release.set()
        self.wait(lambda: button.isEnabled() and notice.isVisible())
        self.assertIn('nicht geöffnet', notice.property('text'))
        self.model.setLanguage('en')
        self.assertIn('Could not open Steam', notice.property('text'))
        launch.side_effect = ['pending', 'ok']
        self.panel.openSteam()
        self.wait(lambda: self.panel.result == 'pending')
        self.assertIn('taking longer', notice.property('text'))
        self.panel.openSteam()
        self.wait(lambda: self.panel.result == 'ok')
        self.assertFalse(notice.isVisible())
        self.assertFalse(self.controller.writes or self.calibrate.called or self.vibrate.called)
        self.assertEqual(launch.call_count, 3)

    @patch('compact.open_library')
    def test_late_steam_reply_after_closing_dialog_does_not_leak(self, launch):
        self.open()
        self.panel.action('paddles')
        self.wait(lambda: self.window.findChild(QObject, 'compactOpenSteam').isVisible())
        launch.return_value = 'error'
        self.panel.openSteam()
        self.window.findChild(QObject, 'compactDialog').close()
        self.wait(lambda: not self.panel.reserved())
        self.panel.action('inputs')
        self.panel.openSteam()
        self.assertEqual(self.panel.view['result'], '')
        launch.assert_called_once()

    def test_gyro_live_motion_center_and_signal_loss(self):
        sample = dict(self.reader.sample.return_value, gyro=[0., 90., 0.], instance='A')
        self.reader.sample.return_value = sample
        self.open()
        self.wait(lambda: self.panel.view['connected'])
        self.assertEqual(self.panel.gyroAxes, [])
        self.panel.action('gyro')
        # Equal samples must keep turning the cube, including in software Qt.
        self.wait(lambda: self.panel.gyroAxes and self.panel.gyroAxes[6] > .10)
        self.assertTrue(self.window.findChild(QObject, 'gyroCube').isVisible())
        center = self.window.findChild(QObject, 'compactGyroCenter')
        self.assertTrue(center.isEnabled())
        self.assertEqual(center.property('text'), 'Zentrieren')
        self.reader.sample.return_value = dict(sample, gyro=[0, 0, 0])
        self.wait(lambda: self.panel.sample['gyro'] == [0, 0, 0])
        center.click()
        self.assertEqual(self.panel.gyroAxes, [1,0,0, 0,1,0, 0,0,1])
        self.reader.sample.return_value = dict(sample, gyro=[])
        self.wait(lambda: not self.panel.gyroAxes and not center.isEnabled())
        self.assertEqual(self.window.findChild(QObject, 'gyroLive').property('text'), 'Kein Signal')
        self.reader.sample.return_value = EMPTY
        self.wait(lambda: not self.panel.sample['connected'])
        self.reader.sample.return_value = dict(sample, pid='105e', instance='B', gyro=[0,0,0])
        self.wait(lambda: center.isEnabled())
        self.assertEqual(self.panel.gyroAxes, [1,0,0, 0,1,0, 0,0,1])
        self.model.setLanguage('en')
        self.assertEqual(center.property('text'), 'Recenter')
        self.window.findChild(QObject, 'compactDialog').close()
        self.wait(lambda: not self.panel.reserved())
        self.assertEqual(self.panel.gyroAxes, [])
        self.assertFalse(self.controller.writes or self.calibrate.called or self.vibrate.called)

    def test_four_live_panels_and_disconnection(self):
        self.open()
        self.wait(lambda: self.panel.view['connected'])
        self.assertFalse(self.controller.writes or self.calibrate.called or self.update.called)
        self.assertEqual(self.panel.view['lx'], -.25)
        for name in ('inputs', 'gyro', 'paddles', 'vibration', 'updates'):
            self.panel.action(name)
            popup = self.window.findChild(QObject, 'compactDialog')
            self.wait(lambda: popup.property('visible') and not self.panel.task)
            self.model.request('remove')
            self.assertFalse(self.model.review)
            if name == 'updates':
                self.assertEqual(self.panel.view['updateStatus'], 'current')
            if name == 'inputs':
                def active(item):
                    if item.objectName() == 'testButtonL4' and item.property('down'):
                        return True
                    return any(active(child) for child in item.childItems())
                self.wait(lambda: active(self.window.contentItem()))
            if name == 'vibration':
                for motor in range(4):
                    self.panel.motor(motor)
                    self.panel.motor(motor)
                    self.wait(lambda: not self.panel.task)
                self.assertEqual(self.vibrate.call_count, 4)
            self.assertFalse(self.window.grabWindow().isNull())
            popup.close()
            self.wait(lambda: not self.panel.reserved())
        self.assertEqual(self.update.call_count, 1)
        self.reader.sample.return_value = EMPTY
        self.wait(lambda: not self.panel.view['connected'])
        self.assertEqual(self.panel.view['lx'], 0)
        self.assertFalse(self.panel.view['canCalibrate'])

    def test_dd2_m_button_in_extra_button_panel_is_independent_of_share(self):
        self.open()
        sample = dict(self.reader.sample.return_value, pid='106b', buttons=['Share'])
        self.reader.sample.return_value = sample
        self.wait(lambda: self.panel.view['pid'] == '106b')
        self.panel.action('paddles')

        def find_m(item):
            if item.objectName() == 'testButtonM':
                return item
            for child in item.childItems():
                result = find_m(child)
                if result is not None:
                    return result

        self.wait(lambda: find_m(self.window.contentItem()) is not None)
        control = find_m(self.window.contentItem())
        self.assertFalse(control.property('down'))
        self.reader.sample.return_value = dict(sample, buttons=['M'])
        self.wait(lambda: control.property('down'))
        self.assertFalse(self.controller.writes)

    def test_dd2_requires_explicit_pulse_and_finishes_on_connection_loss(self):
        dd2 = dict(self.reader.sample.return_value, pid='106b')
        self.reader.sample.return_value = dd2
        self.open()
        self.wait(lambda: self.panel.view['canVibrate'])
        self.panel.action('vibration')
        self.vibrate.assert_not_called()
        for channel in range(4):
            self.panel.motor(channel)
            self.wait(lambda: not self.panel.task)
            self.vibrate.assert_called_with(dd2, channel)
        self.reader.sample.return_value = dict(EMPTY, pid='106b', error='offline')
        self.wait(lambda: not self.panel.view['canVibrate'])
        self.panel.motor(2)
        self.assertEqual(self.vibrate.call_count, 4)
        self.assertFalse(self.calibrate.called or self.controller.writes)
        self.window.findChild(QObject, 'compactDialog').close()
        self.wait(lambda: not self.panel.reserved())

    def test_stock_or_unidentified_receivers_have_no_privileged_actions(self):
        self.open()
        for sample in (dict(self.reader.sample.return_value, pid='100a'),
                       dict(EMPTY, error='permission'), dict(EMPTY, pid='106b', error='offline'),
                       dict(EMPTY, error='multiple', selection_available=False)):
            self.reader.sample.return_value = sample
            self.wait(lambda: self.panel.sample == sample)
            self.assertFalse(self.panel.view['canCalibrate'] or self.panel.view['canVibrate'])
            self.panel.action('calibrate')
            self.panel.action('vibration')
            self.assertFalse(self.panel.live.open())
            self.assertFalse(self.panel.reserved() or self.calibrate.called or self.vibrate.called)
        self.reader.sample.return_value = dict(EMPTY, error='multiple', selection_available=True)
        self.wait(lambda: self.panel.view['canCalibrate'])
        self.assertFalse(self.panel.view['canVibrate'])

    def test_calibration_excludes_package_ops_and_no_replay(self):
        self.check_calibration('109c', 'GameSir G7 Pro')

    def test_dd2_calibration_uses_explicit_target_and_no_automatic_submission(self):
        self.check_calibration('106b', 'GameSir G7 Pro DD2')

    def test_zzz_calibration_uses_explicit_target_and_no_automatic_submission(self):
        self.check_calibration('105e', 'GameSir G7 Pro ZZZ')

    def test_zzz_trigger_calibration_is_explicit_and_never_uses_stick_plots(self):
        self.check_calibration('105e', 'GameSir G7 Pro ZZZ', triggers=True)

    def test_trigger_entry_rejects_unproven_receiver_or_offline_controller(self):
        self.open()
        self.wait(lambda: self.panel.view['canCalibrate'])
        self.assertFalse(self.panel.view['canCalibrateTriggers'])
        self.panel.action('calibrateTriggers')
        self.reader.sample.return_value = dict(EMPTY, pid='105e', error='offline')
        self.wait(lambda: self.panel.sample['pid'] == '105e')
        self.assertFalse(self.panel.view['canCalibrateTriggers'])
        self.panel.action('calibrateTriggers')
        self.assertFalse(self.panel.dialog or self.calibrate.called or self.controller.writes)

    def test_sunset_calibration_uses_explicit_target_and_no_automatic_submission(self):
        self.check_calibration('0924', 'GameSir G7 Pro Sunset BLVD')

    def test_wuchang_calibration_labels_the_experimental_target(self):
        self.check_calibration('10a8', 'GameSir G7 Pro Wuchang Fallen Feathers')

    def check_calibration(self, pid, label, *, triggers=False):
        self.reader.sample.return_value = dict(self.reader.sample.return_value, pid=pid)
        target = {'pid': int(pid, 16), 'port': '1-1', 'port_token': 11, 'instance_token': 22}
        view = Calibration().snapshot()
        calls = []
        def call(op, **fields):
            calls.append(op)
            if op == 'list':
                other = dict(target, pid=0x109c, port='2-1')
                return {'targets': [other, target] if triggers else [target]}
            if op == ('selectTriggers' if triggers else 'select'):
                self.assertEqual(fields, {'target': target})
                view.update(phase='ready', running=True, canStart=True)
            elif op == 'prepare':
                view.update(phase='measuring', canStart=False)
            elif op == 'poll' and view['phase'] == 'measuring':
                view.update(phase='ready_to_finish', canFinish=True)
            elif op == 'finish':
                view.update(phase='completed', canFinish=False, running=False)
            return {'view': dict(view)}
        self.calibrate.return_value.call.side_effect = call
        self.open()
        self.wait(lambda: self.panel.view['canCalibrate'])
        bridge = self.panel.live
        self.model.request('repair')
        self.assertFalse(bridge.open())
        self.model.cancel()
        self.wait(lambda: self.panel.view['canCalibrate'])
        if triggers:
            self.assertTrue(self.panel.view['canCalibrateTriggers'])
        self.panel.action('calibrateTriggers' if triggers else 'calibrate')
        self.wait(lambda: bridge.view['phase'] == 'selecting')
        self.assertEqual(bridge.view['triggers'], triggers)
        self.assertEqual(len(bridge.view['targets']), 1)
        self.assertEqual(calls, ['list'])
        choices = self.window.findChild(QObject, 'calibrationTarget')
        self.assertEqual(choices.property('currentText'), label + ' · USB 1-1')
        notice = self.window.findChild(QObject, 'calibrationDD2Notice')
        self.assertEqual(notice.isVisible(), pid in ('106b', '0924') or pid in EXPERIMENTAL_PIDS)
        if pid in EXPERIMENTAL_PIDS:
            self.assertIn('simul', notice.property('text'))
        if pid == '0924':
            self.assertIn('Sunset BLVD', notice.property('text'))
        self.model.request('remove')
        self.assertFalse(self.model.review)
        bridge.select(0)
        self.wait(lambda: bridge.view['canStart'])
        bridge.finish()
        bridge.start()
        self.wait(lambda: bridge.view['canFinish'])
        self.assertEqual(self.window.findChild(QObject, 'calibrationPlots').isVisible(), not triggers)
        self.assertEqual(self.window.findChild(QObject, 'calibrationTriggerProgress').isVisible(), triggers)
        self.assertTrue(self.window.findChild(QObject, 'calibrationFinish').isVisible())
        bridge.finish()
        bridge.finish()
        self.wait(lambda: not bridge.inUse and bridge.view['phase'] == 'completed')
        self.assertEqual(calls.count('prepare'), 1)
        self.assertEqual(calls.count('finish'), 1)
        self.window.findChild(QObject, 'calibrationDialog').close()
        self.wait(lambda: not self.panel.reserved())
        self.assertFalse(self.controller.writes)

    def test_unknown_calibration_completion_locks_changes_without_preventing_exit(self):
        self.calibrate.side_effect = ValueError()
        self.open()
        self.wait(lambda: self.panel.view['canCalibrate'])
        self.panel.action('calibrate')
        self.wait(lambda: self.panel.live.blocked and not self.panel.live.session_active)
        self.window.findChild(QObject, 'calibrationDialog').close()
        self.wait(lambda: not self.panel.dialog)
        self.model.request('repair')
        self.assertFalse(self.model.review or self.panel.view['busy'])
        self.assertTrue(self.panel.view['hint'])
        for name in ('Inputs', 'Manage', 'Repair', 'Remove', 'Updates'):
            self.assertFalse(self.window.findChild(QObject, 'compact' + name).property('enabled'))
        self.assertFalse(self.panel.profiles.view['availableSections'])
        for name in ('paddles', 'gyro', 'sticks', 'vibration'):
            self.panel.openSection(name, 0)
            self.assertFalse(self.panel.dialog or self.panel.task)
            self.assertTrue(self.panel.live.blocked)

    @patch('compact.QGuiApplication')
    def test_native_diagnostics_are_explicit_and_never_copy_the_session(self, gui):
        manager = dict(phase='active', paused=False, remaining=0, pid='109c', driver='gs_native')
        self.reader.sample.return_value.update(instance='b' * 64, port='2-1')
        self.open(fixture('ready', manager=manager))
        self.wait(lambda: self.panel.view['canCopy'])
        gui.clipboard.assert_not_called()
        self.assertTrue(self.panel.copyDiagnostics())
        gui.clipboard.return_value.setText.assert_called_once_with(
            f'GameSir Control Center {APP_VERSION} | bundled driver {TARGET}\n'
            '3537:109c  driver=gs_native  phase=active')
        self.panel.action('inputs')
        self.assertFalse(self.panel.copyDiagnostics())
        self.panel.dismiss()
        self.reader.sample.return_value = dict(EMPTY, connected=True, pid='106b', error='')
        self.wait(lambda: not self.panel.view['canCopy'])
        self.assertFalse(self.panel.copyDiagnostics())
        gui.clipboard.return_value.setText.assert_called_once()

    def test_pause_resume_clears_previous_pause(self):
        current = fixture('active', actions=['pause', 'resume'])
        payload = Mock()
        payload.invoke.side_effect = [('paused', '', 'verifying'), ('active', '', 'verifying')]
        client = DesktopController(payload, inspect=lambda uid: (current,), uid=1000)
        for command, expected in (('pause', 'paused'), ('resume', 'active')):
            plan = client.inspect()
            self.assertEqual(client.execute(command, plan['fingerprint'], Mock())['state'], expected)
        self.assertEqual(client.inspect()['state'], 'active')

    def test_usb_diagnostics_never_change_package_or_manager_approvals(self):
        current = fixture('missing', receiver='missing', actions=['pause'])
        manager = dict(phase='idle', paused=False, pid='', driver='', remaining=0)
        report = ('3537:aabb  bcdDevice=?  IF0=?/?/?  IF1=?/?/?  IF0_EP=?  driver=?  product=?',)
        scan = Mock(return_value=report)
        client = DesktopController(Mock(), inspect=lambda uid: (current,), uid=1000,
                                   status_reader=lambda _: manager, usb_reader=scan)
        plan = client.inspect()
        self.assertEqual(plan['unknown_usb'], report)
        self.assertNotIn('unknown_usb', current)
        self.assertEqual(plan['actions'], ['pause'])
        self.assertEqual(client.pending, (current['fingerprint'], frozenset({'pause'}), ''))
        self.assertNotIn('unknown_usb', client._inspect())
        scan.assert_called_once_with()

    def test_return_and_wait_stop_live_samples_and_do_not_auto_resume(self):
        manager = dict(phase='active', paused=False, pid='109c', driver='gs_native', remaining=0)
        current = fixture('ready', actions=['pause', 'resume', 'repair', 'steam_on'],
                          tmr=True, manager=manager)
        self.open(current)
        self.wait(lambda: self.panel.view['connected'])
        self.assertTrue(self.panel.view['canCalibrate'] and self.panel.view['canVibrate'])
        self.panel.action('resume')
        self.assertIsNone(self.model.job)
        for phase in ('receiver_wait', 'returning', 'blocked', 'unknown', 'cooldown', 'paused'):
            paused = phase in ('returning', 'blocked', 'paused')
            self.model.receive(dict(current, manager=dict(manager, phase=phase, paused=paused)))
            self.assertFalse(self.panel.timer.isActive())
            self.assertFalse(self.panel.view['connected'] or self.panel.view['canVibrate']
                             or self.panel.view['canCalibrate'])
            self.assertEqual(self.panel.view['paused'], phase == 'paused')
            self.assertEqual(self.panel.view['canPause'], phase in ('receiver_wait', 'paused'))
            if phase == 'blocked':
                self.assertIn('abziehen', self.panel.view['hint'])
            for name in ('calibrate', 'vibration', 'inputs', 'gyro'):
                self.panel.action(name)
            if phase not in ('receiver_wait', 'paused'):
                for name in ('pause', 'resume', 'steam', 'gamescope', 'inputs', 'gyro', 'paddles'):
                    self.panel.action(name)
            self.assertFalse(self.panel.reserved() or self.model.job)
        self.model.receive(current)
        self.wait(lambda: self.panel.view['connected'])
        self.assertFalse(self.controller.writes or self.calibrate.called or self.vibrate.called)

    def test_ambiguous_or_unpaused_receiver_never_recommends_unplugging(self):
        manager = dict(phase='active', pid='109c', driver='gs_native', paused=False, remaining=0)
        self.open(fixture('ready', actions=['pause', 'resume'], manager=manager))
        self.wait(lambda: self.panel.view['connected'])
        for row in (None, {}, dict(manager, phase='blocked'), dict(manager, phase='blocked', paused=True,
                                                                   driver='other'),
                    dict(manager, phase='blocked', paused=True, pid='', driver=''),
                    dict(manager, phase='paused'), dict(manager, driver='xpad'),
                    dict(manager, phase='unknown', pid='private-value', driver='private-value')):
            self.model.receive(fixture('waiting', actions=['pause', 'resume'], manager=row))
            self.assertTrue(self.panel.view['checkOnly'])
            self.assertNotIn('private-value', self.panel.view['receiverDetail'])
            self.assertNotIn('abziehen', self.panel.view['hint'])
            self.assertFalse(self.panel.view['connected'])
            self.panel.action('resume')
            self.assertIsNone(self.model.job)
        self.assertFalse(self.controller.writes)

    def test_live_pid_must_agree_with_manager_except_explicit_multi_selection(self):
        manager = dict(phase='active', pid='106b', driver='gs_native', paused=False, remaining=0)
        current = fixture('ready', tmr=True, manager=manager)
        self.open(current)
        self.wait(lambda: self.panel.sample['connected'])
        self.assertEqual(self.panel.view['managerPhase'], 'unknown')
        self.assertFalse(self.panel.view['connected'] or self.panel.view['canCalibrate']
                         or self.panel.view['canVibrate'])
        self.reader.sample.return_value = dict(EMPTY, pid='106b', error='offline')
        self.wait(lambda: self.panel.view['status'] == 'Controller einschalten')
        self.reader.sample.return_value = dict(EMPTY, error='multiple', selection_available=True)
        self.model.receive(dict(current, manager=dict(manager, pid='', driver='')))
        self.wait(lambda: self.panel.view['canCalibrate'])
        self.assertFalse(self.panel.view['connected'] or self.panel.view['canVibrate'])
        self.assertFalse(self.controller.writes or self.calibrate.called or self.vibrate.called)

    def test_toggle_requires_fresh_package_result(self):
        current = fixture('active', actions=['steam_on'], steam=False)
        payload = Mock()
        payload.invoke.return_value = ('active', '', 'verifying')
        client = DesktopController(payload, inspect=lambda uid: (current,), uid=1000)
        result = client.execute('steam_on', client.inspect()['fingerprint'], Mock())
        self.assertEqual(result['state'], 'uncertain')
        self.assertFalse(result['actions'])

    def test_dismiss_network_check_immediately_and_discard_late_result(self):
        started = threading.Event()
        unblock = threading.Event()
        def slow(cancelled, *, previous):
            started.set()
            unblock.wait(3)
            return {'app': {'version': FUTURE}, 'driver': {'version': TARGET}}, b'late'
        self.update.side_effect = slow
        self.open()
        self.addCleanup(unblock.set)
        self.panel.action('updates')
        self.wait(started.is_set)
        self.window.findChild(QObject, 'compactDialog').close()
        self.wait(lambda: not self.panel.reserved())
        self.panel.action('inputs')
        self.assertEqual(self.panel.dialog, 'inputs')
        unblock.set()
        self.wait(lambda: not self.panel.checks.activeThreadCount())
        self.assertEqual(self.panel.dialog, 'inputs')
        self.assertEqual(self.panel.view['remoteApp'], '')
        self.assertIsNone(self.model.settings.value('compact/catalog', None))

    def test_signed_app_update_with_unchanged_driver_and_failed_recheck(self):
        self.open()
        self.update.return_value = ({'app': {'version': FUTURE},
                                     'driver': {'version': TARGET}}, b'fixture')
        self.panel.action('updates')
        self.wait(lambda: not self.panel.task)
        self.assertEqual(self.panel.view['updateStatus'], 'published')
        self.assertEqual(self.panel.view['remoteApp'], FUTURE)
        self.assertIn(FUTURE, self.window.findChild(QObject, 'compactUpdateSource').property('text'))
        self.window.findChild(QObject, 'compactDialog').close()
        self.wait(lambda: not self.panel.reserved())
        self.update.side_effect = ValueError('untrusted')
        self.panel.action('updates')
        self.wait(lambda: not self.panel.task)
        self.assertEqual(self.update.call_args.kwargs['previous'], b'fixture')
        self.assertEqual(self.panel.view['result'], 'error')
        self.assertEqual(self.panel.view['updateStatus'], '')
        self.assertEqual(self.panel.view['remoteApp'], '')
        self.assertFalse(self.controller.writes)

    def test_invalid_feed_still_offers_the_local_repair(self):
        self.update.side_effect = ValueError('unsigned')
        self.open(fixture('repair', installed='0.1.0.alpha3-20.1', tmr=True))
        self.panel.action('updates')
        self.wait(lambda: not self.panel.task)
        self.assertEqual(self.panel.view['updateStatus'], 'bundled')
        self.assertEqual(self.panel.view['result'], 'error')
        self.assertFalse(self.controller.writes)

    def test_compact_preview_checks_only_local_version(self):
        self.update = None
        self.open()
        with patch('release_download.ReleaseDownloader.fetch_catalog') as remote:
            for language, phrase in (('de', 'Online-Prüfung'), ('en', 'Online checks')):
                self.model.setLanguage(language)
                self.panel.action('updates')
                self.wait(lambda: not self.panel.task)
                self.assertEqual(self.panel.view['result'], 'offline')
                self.assertEqual(self.panel.view['updateStatus'], '')
                label = self.window.findChild(QObject, 'compactUpdateSource')
                self.assertIn(phrase, label.property('text'))
                self.window.findChild(QObject, 'compactDialog').close()
                self.wait(lambda: not self.panel.reserved())
            remote.assert_not_called()
        self.assertFalse(self.controller.writes)

    def test_older_install_has_actionable_local_update(self):
        self.update = None
        self.open(fixture('repair', installed='0.1.0.alpha3-20.1', tmr=True))
        self.panel.action('updates')
        self.wait(lambda: not self.panel.task)
        self.assertEqual(self.panel.view['result'], 'offline')
        self.assertEqual(self.panel.view['updateStatus'], 'bundled')
        self.assertFalse(self.controller.writes)


if __name__ == '__main__':
    unittest.main()
