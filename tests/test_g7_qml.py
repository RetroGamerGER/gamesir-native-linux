# SPDX-License-Identifier: GPL-2.0-only
"""Regular G7 Pro editor, using only the actual QML and an in-memory controller."""
import os
from pathlib import Path
import unittest

os.environ.update(QT_QPA_PLATFORM='offscreen', QT_QUICK_BACKEND='software', QT_QUICK_CONTROLS_STYLE='Basic')
from PySide6.QtCore import QCoreApplication, QEvent, QObject, QPointF, Property, Qt, QUrl, Signal, Slot
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import QQuickWindow
from PySide6.QtTest import QTest


QML = Path(__file__).resolve().parents[1] / 'tools/control_center/qml'
WINDOW = b'''import QtQuick
import QtQuick.Controls.Basic
ApplicationWindow {
    width: 938; height: 604; visible: true
    Loader { source: "G7Settings.qml"; onLoaded: item.open() }
}'''


def values():
    cfg = dict(rate=1000, stick_bits=11, left_raw=0, right_raw=1, lt_hair=2, rt_hair=0,
               dpad_swap=1, dpad_lock=0, x_as_a=0, aim_invert_y=1, aim_invert_yaw=0, tilt_invert_x=0,
               vib_lt_mode=1, vib_rt_mode=2, vib_left=60, vib_right=90, vib_lt=70, vib_rt=50, dock_brightness=35,
               dock_auto=1, sleep=10, l4=0, r4=1, l5=31, r5=32, gyro=0)
    for axis in ('left', 'right', 'lt', 'rt'):
        for field, value in dict(min=5, max=90, anti_min=1, anti_max=99, curve=0).items():
            cfg[axis + '_' + field] = value
        if axis in ('left', 'right'):
            for field, value in dict(sensitivity=80, invert_x=0, invert_y=1).items():
                cfg[axis + '_' + field] = value
    return cfg


class Stub(QObject):
    changed = Signal()

    def __init__(self):
        super().__init__()
        self.calls = []
        self.state = dict(de=True, visible=True, busy=False, canRead=True, canSave=True,
                          status='Profil gelesen', hint='Änderungen werden im Controller gespeichert.',
                          pid='109b', kind='wired', bank=2, current=3, instance='A', settings=values())

    @Property(QObject, constant=True)
    def profiles(self):
        return self

    @Property('QVariantMap', notify=changed)
    def view(self):
        return self.state

    def push(self, **kw):
        self.state.update(kw)
        self.changed.emit()
        QTest.qWait(20)

    @Slot(int)
    def load(self, bank):
        self.calls.append(('read', bank))

    @Slot('QVariantMap')
    def save(self, data):
        self.calls.append(dict(data))

    @Slot()
    def dismiss(self):
        self.calls.append('dismiss')


class G7SettingsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QGuiApplication.instance() or QGuiApplication([])
        cls.app.setQuitOnLastWindowClosed(False)

    def setUp(self):
        self.api = Stub()
        self.engine = QQmlApplicationEngine()
        self.addCleanup(self.close)
        self.errors = []
        self.engine.warnings.connect(lambda events: self.errors.extend(e.toString() for e in events))
        self.engine.rootContext().setContextProperty('compact', self.api)
        self.engine.loadData(WINDOW, QUrl.fromLocalFile(str(QML / 'G7Test.qml')))
        self.assertTrue(self.engine.rootObjects(), self.errors)
        self.window: QQuickWindow = self.engine.rootObjects()[0]
        QTest.qWait(25)
        self.assertFalse(self.errors, self.errors[:3])

    def close(self):
        if hasattr(self, 'window'):
            self.window.close()
        self.engine.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.app.processEvents()
        self.assertFalse(self.errors, self.errors[:3])

    def item(self, name):
        obj = self.window.findChild(QObject, 'g7' + name)
        stack = [self.window.contentItem()]
        while obj is None and stack:
            child = stack.pop()
            if child.objectName() == 'g7' + name:
                obj = child
            stack.extend(child.childItems())
        self.assertIsNotNone(obj, name)
        return obj

    def click(self, name, fraction=.5):
        button = self.item(name)
        self.assertTrue(button.isVisible() and button.isEnabled(), name)
        p = button.mapToScene(QPointF(button.width() * fraction, button.height() / 2)).toPoint()
        self.assertTrue(0 <= p.y() < self.window.height(), name)
        QTest.mouseClick(self.window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, p)
        QTest.qWait(20)

    def test_select_bank_without_activating_requires_confirmation(self):
        self.assertTrue(self.item('Bank2').property('selected'))
        self.assertIn('3', self.item('Active').property('text'))
        self.click('Bank4')
        self.assertIn('Profil 4', self.item('Title').property('text'))
        self.assertIn('USB', self.item('Hint').property('text'))
        self.click('Cancel')
        self.click('Bank1')
        self.assertFalse(self.api.calls)
        self.click('Confirm')
        self.assertEqual(self.api.calls, [('read', 1)])

    def test_first_read_is_explicit_and_never_uses_guessed_values(self):
        self.api.push(bank=0, current=0, canSave=False, settings={})
        self.assertFalse(self.item('Bank1').property('selected'))
        self.assertFalse(self.item('Rate1000').property('selected'))
        self.assertFalse(self.item('Edittriggers').isEnabled())
        self.click('Confirm')
        self.assertFalse(self.api.calls)
        self.click('Confirm')
        self.assertEqual(self.api.calls, [('read', 1)])

    def test_native_read_without_pause_or_extra_confirmation(self):
        self.api.push(kind='native', connected=False, buttons=[], lx=0., ly=0., rx=0., ry=0., lt=0., rt=0.)
        self.click('Bank4')
        self.assertEqual(self.api.calls, [('read', 4)])
        self.click('Confirm')
        self.assertEqual(self.api.calls, [('read', 4), ('read', 0)])
        self.assertIn('aktiv', self.item('Active').property('text'))
        self.click('Rate500')
        self.assertEqual(len(self.api.calls), 2)
        self.click('Cancel')
        self.click('Editsticks')
        self.assertFalse(self.item('Confirm').isEnabled())

    def test_no_close_or_new_access_during_busy(self):
        self.api.push(busy=True)
        for action in ('Bank2','Rate500','Editsticks','Confirm','Cancel'):
            self.assertFalse(self.item(action).isEnabled(), action)
        QTest.keyClick(self.window, Qt.Key.Key_Escape)
        QTest.qWait(20)
        self.assertTrue(self.item('Dialog').property('visible'))
        self.api.push(busy=False)
        self.click('Cancel')
        self.assertEqual(self.api.calls, ['dismiss'])

    def test_rate_separate_from_other_changes(self):
        self.click('Rate500')
        self.assertIn('Abfragerate', self.item('Title').property('text'))
        self.assertFalse(self.api.calls)
        self.click('Confirm')
        self.assertEqual(self.api.calls, [dict(rate=500)])
        self.click('Rate250')
        self.api.push(instance='B')
        self.assertTrue(self.item('Rate1000').isVisible())
        self.assertEqual(self.api.calls, [dict(rate=500)])

    def test_groups_and_real_field_codes(self):
        for de in (True, False):
            self.api.push(de=de)
            for group in ('sticks', 'triggers', 'vibration', 'paddles', 'gyro', 'dock'):
                self.click('Edit' + group)
                self.assertFalse(self.item('Confirm').isEnabled())
                if group == 'paddles':
                    self.assertIn('Keine' if de else 'Unassigned', self.item('Choice_l4').property('currentText'))
                    self.assertEqual(self.item('Choice_l5').property('currentText'), 'L5')
                if group == 'gyro':
                    self.assertEqual(self.item('Choice_aim_invert_y').property('currentText'), 'Ein' if de else 'On')
                if group == 'vibration':
                    self.assertEqual(self.item('Choice_vib_rt_mode').property('currentText'), 'Synchronisieren' if de else 'Sync')
                if group == 'triggers':
                    self.assertEqual(self.item('Choice_lt_hair').property('currentText'), 'Fest' if de else 'Fixed')
                if group == 'sticks':
                    self.assertEqual(self.item('Choice_right_raw').property('currentText'), 'Rohdaten' if de else 'Raw')
                    self.assertEqual(self.item('Choice_stick_bits').property('currentText'), '11 bit')
                if group == 'dock':
                    self.assertEqual(self.item('Slider_sleep').property('from'), 1)
                self.click('Cancel')
        self.assertEqual(self.api.calls, [])

    def test_review_and_apply_single_change(self):
        self.click('Editvibration')
        self.click('Slider_vib_lt', .4)
        self.click('Confirm')
        self.assertIn('speichern', self.item('Title').property('text'))
        self.assertIn('Profil 2', self.item('Hint').property('text'))
        self.assertFalse(self.api.calls)
        self.click('Confirm')
        self.assertEqual(len(self.api.calls), 1)
        self.assertEqual(set(self.api.calls[0]), {'vib_lt'})
        self.assertTrue(35 <= self.api.calls[0]['vib_lt'] <= 45)

    def test_direct_tool_cannot_discard_pending_changes(self):
        self.click('Cancel')
        self.api.calls.clear()
        self.api.push(kind='native', connected=False, buttons=[], lx=0., ly=0., rx=0., ry=0., lt=0., rt=0.,
                      section='vibration', choice=0, tools={'vibration': 'vibration'})
        self.item('Dialog').open()
        QTest.qWait(20)
        self.assertTrue(self.item('Tool').isVisible() and self.item('Tool').isEnabled())
        self.assertFalse(self.item('Editvibration').isVisible())
        self.click('Slider_vib_lt', .4)
        self.assertFalse(self.item('Tool').isEnabled())
        self.click('Confirm')
        self.assertFalse(self.item('Tool').isVisible())
        self.assertFalse(self.api.calls)
        self.click('Cancel')
        self.assertEqual(self.api.calls, ['dismiss'])

    def test_anti_deadzone_rejected_and_unknown_fields_locked(self):
        self.click('Edittriggers')
        self.click('Slider_lt_anti_min', .7)
        self.click('Slider_lt_anti_max', .3)
        self.assertFalse(self.item('Confirm').isEnabled())
        self.click('Cancel')
        self.api.push(settings=dict(gyro=9, rate=8000, l4=-1, left_min=3))
        for name in ('Rate250', 'Editpaddles', 'Editvibration', 'Editsticks', 'Editgyro', 'Editdock'):
            self.assertFalse(self.item(name).isEnabled(),name)
        self.assertFalse(self.api.calls)

    def test_changed_profile_ends_review(self):
        self.click('Editdock')
        self.click('Slider_dock_brightness', .7)
        self.click('Confirm')
        self.assertIn('alle Profile', self.item('Hint').property('text'))
        self.api.push(current=1)
        self.assertTrue(self.item('Bank1').isVisible())
        self.assertFalse(self.api.calls)

    def test_fits_small_windows(self):
        for width, height in ((938,604),(640,480),(320,360)):
            self.window.resize(width, height)
            QTest.qWait(25)
            for name in ('Bank4','Rate1000','Editdock','Confirm','Cancel'):
                button = self.item(name)
                p = button.mapToScene(QPointF(button.width(),button.height())).toPoint()
                self.assertTrue(0 <= p.x() <= width, (name,p))
                if width == 938 or name in ('Confirm','Cancel'):
                    self.assertTrue(0 <= p.y() <= height, (name,p))


if __name__ == '__main__':
    unittest.main()
