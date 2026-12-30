# SPDX-License-Identifier: GPL-2.0-only
"""8K dashboard clicks with an in-memory controller only, no USB or packages."""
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
WINDOW = b"""
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
ApplicationWindow {
    width: 938; height: 604; visible: true
    ScrollView {
        anchors.fill: parent; contentWidth: availableWidth
        ColumnLayout {
            width: parent.width; spacing: 0
            Loader {
                Layout.fillWidth: true
                sourceComponent: EightDashboard {}
            }
        }
    }
}
"""


class EightStub(QObject):
    changed = Signal()

    def __init__(self):
        super().__init__()
        self.calls = []
        self.motion = []
        config = dict(profile=2, rate=8000, bits=10, vib_left=55, vib_right=90, l4=0, r4=5,
                      l5=13, r5=-1, gyro=0, mode=1, brightness=50, dock_brightness=75, dock_mode=1, sleep=5)
        for i in range(1, 5):
            config['hue' + str(i)] = 80
            config['sat' + str(i)] = 100
        for axis in ['left', 'right', 'lt', 'rt']:
            config.update({axis + '_min': 2.5, axis + '_max': 99.0, axis + '_curve': 1})
        self.data = dict(visible=True, de=True, name='Black', pid='1035', kind='receiver',
                         port='3-8', instance='A', connected=True, busy=False,
                         canRead=True, canSave=True, canGrant=False, canRevoke=True, canSwitch=False,
                         battery=81, charging=True, buttons=['A', 'L4', 'R5', 'Down'],
                         lx=.28, ly=-.52, rx=-.35, ry=.46, lt=.42, rt=1., settings=config,
                         message='', hint='USB 3537:1035 · 2,4 GHz', status='Verbunden · Testphase',
                         version='0.1.0.alpha44')

    def push(self, **data):
        self.data.update(data)
        self.changed.emit()
        QTest.qWait(40)

    @Property('QVariantMap', notify=changed)
    def view(self):
        return self.data

    @Property('QVariantList', notify=changed)
    def gyroAxes(self):
        return [1,0,0, 0,1,0, 0,0,1] if self.data.get('gyro') else []

    @Slot(bool)
    def setGyroTest(self, active):
        self.motion.append(active)

    @Slot()
    def centerGyro(self):
        self.motion.append('center')

    @Property(str, notify=changed)
    def language(self):
        return 'de' if self.data['de'] else 'en'

    @Property(str, constant=True)
    def releaseStage(self):
        return 'ALPHA'

    @Slot(str)
    def setLanguage(self, code):
        self.push(de=code == 'de')

    @Slot(str)
    def pulse(self, side):
        self.calls.append(side)

    @Slot('QVariantMap')
    def save(self, data):
        self.calls.append(dict(data))

    @Slot(int)
    def selectProfile(self, number):
        self.calls.append(('profile', number))

    @Slot()
    def reload(self):
        self.calls.append('reload')

    @Slot()
    def setupUsb(self):
        self.calls.append('phantom')

    @Slot()
    def grant(self):
        self.calls.append('grant')

    @Slot()
    def revoke(self):
        self.calls.append('revoke')

    @Slot()
    def updates(self):
        self.calls.append('updates')

    @Slot()
    def switchDevice(self):
        self.calls.append('switch')

    @Slot()
    def copyDiagnostics(self):
        self.calls.append('copy')


class EightDashboardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QGuiApplication.instance() or QGuiApplication([])
        cls.app.setQuitOnLastWindowClosed(False)

    def setUp(self):
        self.api = EightStub()
        self.engine = QQmlApplicationEngine()
        self.addCleanup(self.close)
        self.errors = []
        self.engine.warnings.connect(lambda events: self.errors.extend(e.toString() for e in events))
        for name in ('desktopModel', 'eightModel'):
            self.engine.rootContext().setContextProperty(name, self.api)
        self.engine.loadData(WINDOW, QUrl.fromLocalFile(str(QML / 'EightTest.qml')))
        self.assertTrue(self.engine.rootObjects(), self.errors)
        self.window: QQuickWindow = self.engine.rootObjects()[0]
        QTest.qWait(30)
        self.assertFalse(self.errors, self.errors[:5])

    def close(self):
        if hasattr(self, 'window'):
            self.window.close()
        self.engine.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.app.processEvents()
        self.assertFalse(self.errors, self.errors[:4])

    def item(self, name):
        obj = self.window.findChild(QObject, 'eight' + name)
        # A Repeater owns its delegates in the visual tree, not via QObject.
        stack = [self.window.contentItem()]
        while obj is None and stack:
            child = stack.pop()
            if child.objectName() == 'eight' + name:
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
        QTest.qWait(30)

    def test_dashboard_live(self):
        self.assertLessEqual(self.item('Dashboard').height(), 604)
        self.assertEqual(self.item('Lx').property('text'), '+0,28')
        self.assertEqual(self.item('Rt').property('text'), '100 %')
        self.assertTrue(self.item('KeyL4').property('pressed'))
        self.assertFalse(self.item('KeyR4').property('pressed'))
        self.click('En')
        self.assertEqual(self.item('Lx').property('text'), '+0.28')
        self.assertIn('charging', self.item('Battery').property('text'))
        for action in ('Reload', 'Updates'):
            self.click(action)
        self.assertEqual(self.api.calls, ['reload', 'updates'])

    def test_firmware_versions_fit_and_disappear_on_disconnect(self):
        self.assertFalse(self.item('Firmware').isVisible())
        self.api.push(pid='0928', name='Phantom Blade Zero', de=True,
                      firmware='Firmware · Controller 2.4.2 · Empfänger 1.4.2')
        self.assertLessEqual(self.item('Dashboard').height(), 604)
        line = self.item('Firmware')
        for width in (320, 520, 720, 938):
            self.window.resize(width, 604)
            QTest.qWait(30)
            self.assertTrue(line.isVisible())
            self.assertIn('Empfänger 1.4.2', line.property('text'))
            self.assertLessEqual(line.property('contentWidth'), line.width() + 1)
            self.assertLessEqual(line.y() + line.height(), self.item('Battery').y())
        self.api.push(connected=False, canSave=False)
        self.assertFalse(line.isVisible())
        self.assertEqual(line.property('text'), '')

    def test_shift_keeps_gyro_and_input_without_profile_or_motor_commands(self):
        self.api.push(pid='0928', shift=True, settings={}, canSave=False, canGyro=True, gyro=[12, 0, 0])
        self.assertEqual(self.item('ProfileLabel').property('text'), 'Shift aktiv')
        self.assertTrue(self.item('KeyL4').property('pressed'))
        self.assertTrue(self.item('Reload').isEnabled())
        for name in ('Profile1', 'Profile4', 'Rate1000', 'Editpaddles', 'Editvibration', 'Editlight'):
            self.assertFalse(self.item(name).isEnabled(), name)
        self.click('En')
        self.assertEqual(self.item('ProfileLabel').property('text'), 'Shift active')
        self.click('Editgyro')
        self.assertTrue(self.item('Gyro').property('live'))
        self.assertFalse(self.item('Confirm').isVisible())
        self.click('Cancel')
        self.assertFalse(self.api.calls)

    def test_maximum_is_not_a_measured_bit_depth(self):
        self.api.push(settings=dict(self.api.data['settings'], bits=12))
        for lang in ('De', 'En'):
            self.click(lang)
            self.click('Editsticks')
            self.assertEqual(self.item('Choice_bits').property('currentText'), 'Maximum')
            self.click('Cancel')
        self.assertFalse(self.api.calls)

    def test_generic_hid_shows_only_basic_controls_and_neutral_revision(self):
        self.api.push(pid='10b8', directMode=True, verifiedHid=True, basicHid=True,
                      hidReceiver=False, name='', kind='fallback', firmware='USB-Revision 0229',
                      settings={}, canRead=False, canSave=False, canRevoke=False, canGyro=False)
        self.assertEqual(self.item('ReceiverDetail').property('text'), 'USB · 3537:10b8')
        self.assertEqual(self.item('Firmware').property('text'), 'USB-Revision 0229')
        self.assertTrue(self.item('KeyA').isVisible())
        self.assertTrue(self.item('KeyRight').isVisible())
        for name in ('Battery', 'Reload', 'Profile1', 'Rate1000', 'Revoke', 'Setup', 'SetupFooter',
                     'DirectMotion', 'Connect'):
            self.assertFalse(self.item(name).isVisible(), name)
        self.api.push(basicHid=False, kind='direct', canGyro=True, gyro=[1., 0., 0.])
        self.assertTrue(self.item('KeyL4').property('pressed'))
        self.assertTrue(self.item('DirectMotion').isVisible())
        self.assertFalse(self.api.calls)

    def test_direct_hid_is_live_without_profile_or_battery(self):
        self.api.push(pid='10b8', directMode=True, name='', kind='direct', battery=-1, charging=False,
                      settings={}, canRead=False, canSave=False, canRevoke=False, canGyro=True,
                      gyro=[180.5, 0., -23.], linuxMotion=True, canSwitch=True)
        self.assertTrue(self.item('DirectMotion').isVisible())
        self.assertIn('180,5', self.item('DirectX').property('text'))
        self.assertTrue(self.item('KeyL4').property('pressed'))
        for name in ('Battery', 'Reload', 'Profile1', 'Rate1000', 'Revoke', 'Setup', 'Connect'):
            self.assertFalse(self.item(name).isVisible(), name)
        self.assertLessEqual(self.item('Dashboard').height(), 604)
        self.click('En')
        self.assertIn('180.5', self.item('DirectX').property('text'))
        self.click('Editgyro')
        self.assertTrue(self.item('Gyro').isVisible())
        self.assertFalse(self.item('Confirm').isVisible())
        self.click('GyroCenter')
        self.assertIn('center', self.api.motion)
        self.api.push(connected=False, canGyro=False, linuxMotion=False, gyro=[])
        self.assertFalse(self.item('Dialog').property('visible'))
        self.assertFalse(self.item('DirectMotion').isVisible())
        self.assertEqual(self.api.calls, [])

    def test_explicit_grip_tests_keep_pending_edits(self):
        self.click('Editvibration')
        self.assertFalse(self.api.calls)
        self.assertFalse(self.item('Confirm').isEnabled())
        self.click('Slider_vib_left', .4)
        self.click('LeftPulse')
        self.assertEqual(self.api.calls, ['left'])
        self.assertFalse(self.item('RightPulse').isEnabled())
        # A queued or synthetic duplicate signal must also be rejected by the handler.
        self.item('LeftPulse').clicked.emit()
        self.assertEqual(self.api.calls, ['left'])
        self.api.push(busy=True)
        QTest.qWait(510)
        self.assertTrue(self.item('Dialog').property('visible'))
        self.assertFalse(self.item('RightPulse').isEnabled())
        self.assertFalse(self.item('Confirm').isEnabled())
        self.api.push(busy=False, lx=.5)
        self.item('RightPulse').forceActiveFocus()
        QTest.keyClick(self.window, Qt.Key.Key_Return)
        QTest.qWait(20)
        self.assertEqual(self.api.calls, ['left', 'right'])
        self.click('Confirm')
        self.assertFalse(self.item('LeftPulse').isVisible())
        self.assertEqual(self.api.calls, ['left', 'right'])
        self.click('Confirm')
        self.assertEqual(set(self.api.calls[2]), {'vib_left'})
        self.assertTrue(35 < self.api.calls[2]['vib_left'] < 45)

    def test_grip_pulse_remains_available_without_editable_profile(self):
        self.api.push(kind='wired', settings={}, canSave=False)
        self.click('En')
        self.click('Editvibration')
        self.assertFalse(self.item('Confirm').isVisible())
        self.assertEqual(self.item('Cancel').property('text'), 'Close')
        self.assertEqual(self.item('RightPulse').property('text'), 'Test right grip')
        self.click('RightPulse')
        self.click('Cancel')
        self.assertEqual(self.api.calls, ['right'])

    def test_motion_works_with_mapping_off_and_preserves_pending_changes(self):
        self.api.push(pid='0928', canGyro=True, gyro=[-2.5, 0, 17.25])
        self.click('Editgyro')
        self.assertEqual(self.item('Title').property('text'), 'Gyro')
        self.assertTrue(self.item('Gyro').property('live'))
        self.assertEqual(self.item('GyroCenter').property('text'), 'Zentrieren')
        self.assertEqual(self.item('Choice_gyro').property('currentText'), 'Aus')
        self.assertFalse(self.item('Confirm').isEnabled())
        self.click('Choice_gyro')
        QTest.keyClick(self.window, Qt.Key.Key_Down)
        QTest.keyClick(self.window, Qt.Key.Key_Return)
        QTest.qWait(20)
        self.click('GyroCenter')
        self.api.push(gyro=[0, 65, -44], lx=.35)
        self.assertTrue(self.item('Confirm').isEnabled())
        self.assertEqual(self.item('Choice_gyro').property('currentText'), 'Immer links')
        self.click('Confirm')
        self.assertFalse(self.item('GyroCenter').isVisible())
        self.assertEqual(self.api.motion, [True, 'center', False])
        self.assertFalse(self.api.calls)
        self.click('Confirm')
        self.assertEqual(self.api.calls, [{'gyro': 1}])

    def test_motion_without_profile_and_no_signal(self):
        self.api.push(kind='wired', pid='0927', canGyro=True, gyro=[45, 0, 0], settings={}, canSave=False)
        self.click('En')
        self.click('Editgyro')
        self.assertFalse(self.item('Confirm').isVisible())
        self.assertEqual(self.item('Cancel').property('text'), 'Close')
        self.assertEqual(self.item('GyroCenter').property('text'), 'Recenter')
        self.window.resize(320, 360)
        QTest.qWait(50)
        self.click('GyroCenter')
        self.api.push(gyro=[])
        self.assertFalse(self.item('Gyro').property('live'))
        self.assertFalse(self.item('GyroCenter').isEnabled())
        self.assertTrue(self.item('Dialog').property('visible'))
        self.api.push(gyro=[42, 0, 0])
        self.assertTrue(self.item('GyroCenter').isEnabled())
        self.api.push(instance='B')
        self.assertFalse(self.item('Dialog').property('visible'))
        self.assertEqual(self.api.motion, [True, 'center', False])
        self.assertFalse(self.api.calls)

    def test_motion_requires_live_verified_instance(self):
        self.api.push(settings={}, canSave=False, canGyro=True, gyro=[12, -22, 16])
        for state in (dict(instance=''), dict(canRead=False), dict(connected=False),
                      dict(kind='preview'), dict(kind='unverified'), dict(kind='fallback')):
            with self.subTest(state=state):
                self.api.push(**state)
                self.assertFalse(self.item('Editgyro').isEnabled())
                self.api.push(instance='A', canRead=True, connected=True, kind='receiver')
        self.assertFalse(self.api.motion)
        self.assertFalse(self.api.calls)

    def test_experimental_motion_label_does_not_hide_cube_or_mapping(self):
        self.api.push(pid='1035', experimentalMotion=True, canGyro=True, gyro=[2, 0, 0])
        self.click('Editgyro')
        self.assertTrue(self.item('Gyro').property('live'))
        self.assertEqual(self.item('Choice_gyro').property('currentText'), 'Aus')
        intro = self.item('Explanation')
        self.assertTrue(intro.isVisible())
        self.assertIn('noch ungeprüft', intro.property('text'))
        self.api.push(de=False)
        self.assertIn('Untested on this edition', intro.property('text'))
        self.click('Cancel')
        self.assertFalse(self.api.calls)

    def test_linux_sensor_status_only_for_explicit_driver_confirmation(self):
        self.api.push(pid='0928', canGyro=True, gyro=[0, 0, 0])
        self.click('Editgyro')
        self.assertNotIn('experimentell', self.item('Explanation').property('text'))
        status = self.item('LinuxMotion')
        self.assertFalse(status.isVisible())
        self.api.push(linuxMotion='true')
        self.assertFalse(status.isVisible())
        self.api.push(linuxMotion=True)
        self.assertTrue(status.isVisible())
        self.assertEqual(status.property('text'), 'Linux-Sensor aktiv')
        self.api.push(de=False)
        self.assertEqual(status.property('text'), 'Linux sensor active')
        self.api.push(gyro=[])
        self.assertFalse(status.isVisible())
        self.api.push(linuxMotion=False, gyro=[0, 0, 0])
        self.assertFalse(status.isVisible())
        self.click('Cancel')
        self.assertFalse(self.api.calls)

    def test_dashboard_has_no_connect_button_or_read_confirmation(self):
        self.api.push(pid='0928', connected=False, canSave=False, canRead=True, settings={},
                      status='Gyro aktiv', linuxMotion=True, autonomous=True, canSwitch=True,
                      motionHint='Linux-Gyro aktiv, auch bei geschlossener App.')
        self.assertIn('geschlossener App', self.item('Hint').property('text'))
        self.assertIn('Treiber', self.item('Switch').property('text'))
        for language in ('De', 'En'):
            self.click(language)
            for autonomous in (True, False):
                self.api.push(autonomous=autonomous, busy=True)
                self.assertFalse(self.item('Connect').isVisible())
                self.assertFalse(self.item('Reload').isEnabled())
                self.api.push(busy=False)
                self.click('Reload')
                self.assertFalse(self.item('Dialog').property('visible'))
        self.assertEqual(self.api.calls, ['reload'] * 4)

    def test_grip_pulse_requires_current_live_identity(self):
        for state in (dict(instance=''), dict(canRead=False), dict(connected=False),
                      dict(kind='preview'), dict(kind='fallback'), dict(kind='unknown')):
            with self.subTest(state=state):
                self.api.push(**state)
                self.assertFalse(self.item('Editvibration').isEnabled())
                self.api.push(instance='A', canRead=True, connected=True, kind='receiver')
        self.click('Editvibration')
        self.click('Slider_vib_left', .6)
        self.api.push(instance='B')
        self.assertFalse(self.item('Dialog').property('visible'))
        self.assertFalse(self.api.calls)

    def test_grip_tests_fit_small_displays(self):
        self.click('Editvibration')
        self.window.resize(320, 360)
        QTest.qWait(60)
        for name in ('LeftPulse', 'RightPulse'):
            button = self.item(name)
            edge = button.mapToScene(QPointF(button.width(), button.height()))
            self.assertLessEqual(edge.x(), 320)
            self.assertLess(edge.y(), self.item('Cancel').mapToScene(QPointF()).y())
        self.click('RightPulse')
        self.assertEqual(self.api.calls, ['right'])

    def test_confirmation_identity_and_cancel(self):
        self.click('Rate1000')
        self.assertIn('Abfragerate', self.item('Title').property('text'))
        self.click('Cancel')
        self.click('Profile3')
        self.api.push(instance='B')
        self.assertFalse(self.item('Dialog').property('visible'))
        self.assertEqual(self.api.calls, [])
        self.click('Profile4')
        self.click('Confirm')
        self.click('Rate1000')
        self.click('Confirm')
        self.assertEqual(self.api.calls, [('profile', 4), {'rate': 1000}])

    def test_settings_review_only_commits_changes(self):
        self.click('Editsticks')
        self.assertFalse(self.item('Confirm').isEnabled())
        self.click('Slider_left_min', .4)
        self.api.push(lx=.61, battery=83)
        self.click('Confirm')
        self.assertTrue(self.item('Dialog').property('visible'))
        self.assertFalse(self.api.calls)
        self.click('Confirm')
        self.assertEqual(len(self.api.calls), 1)
        self.assertEqual(set(self.api.calls[0]), {'left_min'})
        self.assertTrue(35 < self.api.calls[0]['left_min'] < 45)

    def test_no_save_on_disconnect_or_changed_settings(self):
        self.click('Editsticks')
        self.click('Slider_left_min', .4)
        self.click('Confirm')
        self.api.push(connected=False, canSave=False, settings={})
        self.assertFalse(self.item('Dialog').property('visible'))
        self.api.push(connected=True, canSave=True, settings=dict(profile=3, rate=1000))
        self.click('Rate8000')
        self.api.push(settings=dict(profile=1, rate=1000))
        self.assertFalse(self.item('Dialog').property('visible'))
        self.assertEqual(self.api.calls, [])

    def test_reject_crossed_deadzone_and_unknown_fields(self):
        self.click('Edittriggers')
        self.click('Slider_lt_min', .8)
        self.click('Slider_lt_max', .2)
        self.assertFalse(self.item('Confirm').isEnabled())
        self.click('Cancel')
        self.api.push(settings=dict(profile=1, bits=-1, gyro=-1, rate=-1, l4=-1))
        for name in ('Editgyro', 'Editpaddles', 'Editsticks', 'Rate1000'):
            self.assertFalse(self.item(name).isEnabled())
        self.assertEqual(self.api.calls, [])

    def test_combo_selection_saves_real_rate_independent_values(self):
        self.click('Editsticks')
        self.click('Choice_bits')
        QTest.keyClick(self.window, Qt.Key.Key_Down)
        QTest.keyClick(self.window, Qt.Key.Key_Return)
        QTest.qWait(20)
        self.click('Confirm')
        self.click('Confirm')
        self.assertEqual(self.api.calls, [{'bits': 11}])

    def test_small_width_and_inactive_controls(self):
        self.api.push(busy=True)
        for width in (320, 520, 720, 940):
            self.window.resize(width, 480)
            QTest.qWait(30)
            for name in ('Rate8000', 'Editgyro', 'Updates', 'Editvibration', 'Revoke'):
                item = self.item(name)
                self.assertLessEqual(item.mapToScene(QPointF(item.width(), 0)).x(), width, name)
                self.assertFalse(item.isEnabled(), name)

    def test_every_group_in_both_languages(self):
        for lang in ('De', 'En'):
            self.click(lang)
            for name in ('sticks', 'triggers', 'vibration', 'light', 'paddles', 'gyro'):
                self.click('Edit' + name)
                self.assertTrue(self.item('Dialog').property('visible'))
                self.click('Cancel')
        self.assertFalse(self.api.calls)

    def test_unconfirmed_ids_do_not_claim_identification(self):
        for kind in ('idle', 'unverified', 'unknown', 'multiple', ''):
            self.api.push(kind=kind, connected=False, settings={}, canRead=False, canSave=False)
            self.assertNotIn('8K', self.item('Product').property('text'))
            self.assertFalse(self.item('Connect').isVisible())
        self.assertFalse(self.api.calls)

    def test_phantom_compatibility_requires_confirmation_on_shared_id(self):
        self.api.push(connected=False, canSave=False, canRead=False, canSetup=True,
                      kind='fallback', pid='10b8', settings={}, directMode=True, verifiedHid=True)
        self.assertFalse(self.item('Connect').isVisible())
        self.click('SetupFooter')
        self.click('Cancel')
        self.assertFalse(self.api.calls)
        self.click('SetupFooter')
        self.api.push(instance='B')
        self.assertFalse(self.item('Dialog').property('visible'))
        self.assertFalse(self.api.calls)
        self.click('SetupFooter')
        self.click('Confirm')
        self.assertEqual(self.api.calls, ['phantom'])
        self.api.push(canSetup=False, usbReady=True)
        self.assertFalse(self.item('SetupFooter').isVisible())

    def test_phantom_setup_footer_keeps_reload_available(self):
        self.api.push(connected=False, canSave=False, canSetup=True, name='Phantom Blade Zero',
                      canRead=True, pid='0927', kind='wired', settings={})
        self.assertFalse(self.item('Connect').isVisible())
        self.assertTrue(self.item('Reload').isEnabled())
        self.click('SetupFooter')
        self.click('Cancel')
        self.api.push(needsAccess=True)
        self.assertFalse(self.item('Connect').isVisible())
        self.assertFalse(self.item('SetupFooter').isVisible())
        self.click('Setup')
        self.click('Confirm')
        self.assertEqual(self.api.calls, ['phantom'])

    def test_permission_dialog_and_unsupported_device(self):
        self.api.push(connected=False, canSave=False, canRead=False, canGrant=True, canRevoke=False,
                      status='Zugriff fehlt', canSwitch=True, settings={})
        self.click('Connect')
        self.assertFalse(self.api.calls)
        self.click('Confirm')
        self.api.push(canGrant=False, canRead=True, canRevoke=True)
        self.assertFalse(self.item('Connect').isVisible())
        self.click('Reload')
        self.click('Revoke')
        self.click('Confirm')
        self.api.push(kind='fallback', pid='10b8', canRead=False)
        self.assertFalse(self.item('Connect').isVisible())
        self.click('Diagnostics')
        self.click('Switch')
        self.assertEqual(self.api.calls, ['grant', 'reload', 'revoke', 'copy', 'switch'])
        self.api.push(kind='preview', pid='ffff', canRead=True, connected=True)
        for name in ('Editvibration', 'Reload', 'Editsticks', 'Rate1000', 'Profile1'):
            self.assertFalse(self.item(name).isEnabled(), name)
        self.assertFalse(self.item('Connect').isVisible())


if __name__ == '__main__':
    unittest.main()
