#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Actual compact Qt interface with synthetic updater events. No network or device access."""
from functools import partial
import threading
import unittest
from unittest.mock import patch

import test_compact_qml as dashboard
from desktop_ui import create_desktop
from PySide6.QtCore import QObject, QPointF, Qt, QTimer
from PySide6.QtTest import QTest


class Recorder:
    """Hold synthetic transfers open until a user skip or an explicit result."""
    def __init__(self):
        self.release = threading.Event()
        self.requests = []
        self.result = 'local'

    def run(self, *, automatic, manual, previous, cancelled, progress):
        self.requests.append((automatic, manual, previous))
        if manual is None:
            return 'local'
        if manual == 'download':
            progress('downloading', '0.1.0.alpha26', '0.1.0.alpha3-32', 25)
        while not self.release.wait(.005):
            if cancelled():
                return 'cancelled'
        return self.result


class UpdateScreen(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        dashboard.CompactDashboard.setUpClass()

    def setUp(self):
        self.ui = dashboard.CompactDashboard()
        self.addCleanup(self.ui.doCleanups)
        self.backend = Recorder()
        self.addCleanup(self.backend.release.set)
        with patch.object(dashboard, 'create_desktop', partial(create_desktop, updater=self.backend)):
            self.ui.open()
        self.model = self.ui.model
        self.window = self.ui.window
        self.assertEqual(self.backend.requests, [(True, None, None)])

    def tearDown(self):
        self.assertFalse(self.ui.panel.commands or self.ui.driver.writes)
        self.assertFalse(self.ui.engine.qml_errors, self.ui.engine.qml_errors[:3])

    def visible(self, name):
        obj = self.window.findChild(QObject, name)
        self.assertIsNotNone(obj, name)
        return obj.property('visible')

    def test_progress_and_explanations_fit_both_languages_and_window_sizes(self):
        self.model.start_update('held')
        for size in ((938, 604), (320, 360)):
            self.window.resize(*size)
            for language in ('de', 'en'):
                self.model.setLanguage(language)
                for phase, de, en in (('checking', 'Suche', 'Checking'), ('downloading', 'geladen', 'Downloading'),
                                      ('verifying', 'geprüft', 'Verifying'), ('starting', 'gestartet', 'Starting'),
                                      ('current', 'aktuell', 'up to date'), ('offline', 'nicht möglich', 'Unable'),
                                      ('failed', 'fehlgeschlagen', 'failed')):
                    with self.subTest(size=size, language=language, phase=phase):
                        download = phase == 'downloading'
                        self.model.update_progress(phase, '0.1.0.alpha26', '0.1.0.alpha3-32',
                                                   57 if download else -1)
                        QTest.qWait(20)
                        self.assertFalse(self.visible('desktopScroll'))
                        title = self.ui.item('desktopUpdateTitle')
                        self.assertIn(de if language == 'de' else en, title.property('text'))
                        versions = self.ui.item('desktopUpdateVersions').property('text')
                        self.assertIn('0.1.0.alpha26', versions)
                        self.assertIn('0.1.0.alpha3-32', versions)
                        self.assertEqual(self.visible('desktopSkipUpdate'), phase != 'starting')
                        self.assertEqual(self.visible('desktopUpdatePercent'), download)
                        self.assertEqual(self.visible('desktopUpdateProgress'),
                                         phase not in ('failed', 'offline', 'current'))
                        if download:
                            self.assertEqual(self.ui.item('desktopUpdatePercent').property('text'), '57 %')
                            self.assertEqual(self.ui.item('desktopUpdateProgress').property('value'), 57)
                        if phase == 'checking':
                            self.assertTrue(self.ui.item('desktopUpdateProgress').property('indeterminate'))
                        for name in ('Title', 'Versions', 'Message', 'Progress', 'Percent'):
                            if self.visible('desktopUpdate' + name):
                                self.assert_inside(self.ui.item('desktopUpdate' + name))
                        if phase != 'starting':
                            self.assert_inside(self.ui.item('desktopSkipUpdate'))

    def assert_inside(self, item):
        origin = item.mapToScene(QPointF(0, 0))
        end = item.mapToScene(QPointF(item.width(), item.height()))
        self.assertGreaterEqual(min(origin.x(), origin.y()), 0, item.objectName())
        self.assertLessEqual(end.x(), self.window.width(), item.objectName())
        self.assertLessEqual(end.y(), self.window.height(), item.objectName())

    def test_escape_and_click_only_skip_when_allowed(self):
        self.model.start_update('held')
        QTest.keyClick(self.window, Qt.Key.Key_Escape)
        self.ui.wait(lambda: not self.model.update_phase and not self.model.job)
        self.assertTrue(self.visible('desktopScroll'))
        self.model.start_update('download')
        self.ui.wait(lambda: self.model.update_phase == 'downloading')
        self.assertEqual(self.ui.item('desktopUpdatePercent').property('text'), '25 %')
        self.ui.click('desktopSkipUpdate')
        self.ui.wait(lambda: not self.model.update_phase and not self.model.job)
        self.model.start_update('held')
        self.model.update_progress('starting', '', '', -1)
        QTest.keyClick(self.window, Qt.Key.Key_Escape)
        self.window.close()
        QTest.qWait(20)
        self.assertTrue(self.window.isVisible())
        self.assertEqual(self.model.update_phase, 'starting')
        self.assertFalse(self.model.update_job.cancel.is_set())

    def test_verified_handoff_exits_even_while_manual_close_is_blocked(self):
        self.backend.result = 'launched'
        self.model.start_update('held')
        self.model.update_progress('starting', '', '', -1)
        # A plain quit request can be vetoed by the closing guard in Desktop.qml.
        app = self.ui.app
        timeout = QTimer()
        timeout.setSingleShot(True)
        timeout.timeout.connect(lambda: app.exit(1))
        timeout.start(2000)
        QTimer.singleShot(0, self.backend.release.set)
        self.assertEqual(app.exec(), 0)
        timeout.stop()
        self.assertTrue(self.model.closed)

    def test_failure_stays_visible_until_continue(self):
        self.backend.result = 'failed'
        self.backend.release.set()
        self.model.start_update('download')
        self.ui.wait(lambda: self.model.update_phase == 'failed')
        self.assertEqual(self.ui.item('desktopSkipUpdate').property('text'), 'Weiter')
        self.assertFalse(self.model.auto_install)
        self.ui.click('desktopSkipUpdate')
        self.ui.wait(lambda: not self.model.update_phase and not self.model.job)
        self.assertTrue(self.visible('desktopScroll'))

    def test_preference_checkbox_only_in_update_dialog_and_dialog_yields_to_handoff(self):
        self.ui.panel.showDialog.emit('updates')
        QTest.qWait(30)
        box = self.ui.item('compactAutomaticUpdates')
        self.assertTrue(box.property('checked'))
        self.assertIn('Start', box.property('text'))
        self.ui.click('compactAutomaticUpdates')
        self.assertFalse(box.property('checked'))
        self.assertFalse(self.model.settings.value('compact/automatic', True, type=bool))
        self.model.setLanguage('en')
        self.assertIn('startup', box.property('text'))
        self.ui.click('compactAutomaticUpdates')
        self.assertTrue(self.model.settings.value('compact/automatic', False, type=bool))
        self.model.start_update('download')
        self.ui.wait(lambda: not self.visible('compactDialog'))
        self.assertTrue(self.visible('desktopUpdate'))
        self.assertFalse(self.visible('compactAutomaticUpdates'))

    def test_hidden_preference_in_preview_or_unrelated_tools(self):
        self.model.updater = None
        self.model.updateChanged.emit()
        self.ui.panel.showDialog.emit('updates')
        QTest.qWait(30)
        self.assertFalse(self.visible('compactAutomaticUpdates'))
        self.ui.click('compactDismiss')
        self.model.updater = self.backend
        self.model.updateChanged.emit()
        self.ui.panel.showDialog.emit('gyro')
        QTest.qWait(30)
        self.assertFalse(self.visible('compactAutomaticUpdates'))
        self.ui.click('compactDismiss')
        self.assertTrue(self.model.automatic)


if __name__ == '__main__':
    unittest.main()
