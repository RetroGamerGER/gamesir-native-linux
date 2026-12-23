# SPDX-License-Identifier: GPL-2.0-only
"""Compact control center. Sensor reads, calibration and setup have distinct lifetimes."""
import threading
import time

from PySide6.QtCore import QObject, Property, QRunnable, QThreadPool, QTimer, Signal, Slot

from desktop_ui import token
from desktop_inputs import NATIVE_PIDS
from gyro_pose import GyroPose
from desktop_plan import TARGET
from compact_catalog import APP_VERSION
from desktop_steam import open_library
from i18n import CATALOGS
from tmr_bridge import CalibrationLive


class Callback(QObject):
    done = Signal(object)


class Task(QRunnable):
    def __init__(self, func, slot):
        super().__init__()
        self.func = func
        self.signals = Callback()
        self.signals.done.connect(slot)

    def run(self):
        try:
            result = self.func()
        except Exception:
            result = None
        self.signals.done.emit(result)


EMPTY = dict(connected=False, lx=0., ly=0., rx=0., ry=0., lt=0., rt=0., buttons=[],
             gyro=[], error='absent', battery=-1, port='', pid='')
PANELS = ('active', 'ready', 'waiting', 'missing', 'repair', 'paused', 'newer')


class CompactModel(QObject):
    changed = Signal()
    gyroChanged = Signal()
    showDialog = Signal(str)
    languageChanged = Signal()

    def __init__(self, setup, reader, calibration, *, update=None, vibrate=None):
        super().__init__(setup)
        self.setup, self.reader = setup, reader
        self.update, self.vibrate = update, vibrate
        self.dialog = self.result = self.update_status = self.remote_app = ''
        self.task = self.read = None
        self.cancelled = threading.Event()
        self.sample = EMPTY
        self.pose = GyroPose()
        self.gyro_since = 0.
        self.axes = []
        self.live = CalibrationLive(calibration, parent=self, allow_open=self.allow_calibration)
        self.live.changed.connect(self.sync)
        self.timer = QTimer(self)
        self.timer.setInterval(33)
        self.timer.timeout.connect(self.sample_once)
        self.readers = QThreadPool(self)
        self.readers.setMaxThreadCount(1)
        self.jobs = QThreadPool(self)
        self.jobs.setMaxThreadCount(1)
        self.checks = QThreadPool(self)
        self.checks.setMaxThreadCount(1)
        setup.changed.connect(self.sync)
        setup.changed.connect(self.languageChanged)
        self.sync()

    @Property(QObject, constant=True)
    def calibration(self):
        return self.live

    @Property('QVariantMap', notify=languageChanged)
    def texts(self):
        return CATALOGS[self.setup.code]

    def tr(self, de, en):
        return de if self.setup.code == 'de' else en

    def reserved(self):
        return bool(self.dialog or self.task or self.live.inUse)

    def panel(self):
        return (not self.setup.closed and not self.setup.review
                and not (self.setup.job and self.setup.job.action)
                and self.setup.snapshot['state'] in PANELS and bool(self.setup.snapshot.get('installed')))

    @Slot()
    def sync(self):
        if self.setup.closed:
            return
        if self.panel() and self.setup.snapshot['state'] != 'paused' and not self.live.inUse:
            if not self.timer.isActive():
                self.timer.start()
                self.sample_once()
        elif self.timer.isActive():
            self.stop_reader()
        self.changed.emit()
        if not self.reserved() and not self.setup.timer.isActive():
            self.setup.schedule()

    @Slot()
    def sample_once(self):
        if self.read is None and self.timer.isActive():
            self.read = Task(self.timed_sample, self.accept_sample)
            self.readers.start(self.read)

    def timed_sample(self):
        sample = self.reader.sample()
        return time.monotonic(), sample

    @Slot(object)
    def accept_sample(self, result):
        # Ignore a queued snapshot from before a package or calibration operation.
        if self.read is None or self.sender() is not self.read.signals:
            return
        self.read = None
        stamp, value = result if result is not None else (time.monotonic(), None)
        if not isinstance(value, dict):
            value = dict(EMPTY, error='unavailable')
        # A constant angular velocity still changes the orientation every tick.
        if self.dialog == 'gyro':
            if stamp < self.gyro_since:
                return  # The worker finished this read before the user centered.
            self.update_pose(value, stamp)
        if value != self.sample:
            self.sample = value
            self.changed.emit()

    @Property('QVariantList', notify=gyroChanged)
    def gyroAxes(self):
        return self.axes

    def update_pose(self, value, stamp):
        axes = self.pose.feed(value, stamp)
        if self.axes != axes:
            self.axes = axes
            self.gyroChanged.emit()

    @Slot()
    def centerGyro(self):
        if self.dialog == 'gyro':
            self.gyro_since = time.monotonic()
            self.update_pose(self.sample, None)

    def stop_reader(self):
        self.timer.stop()
        self.readers.waitForDone()
        self.read = None
        self.reader.close()
        self.sample = EMPTY
        self.update_pose(EMPTY, 0)

    def shutdown(self):
        self.cancelled.set()
        self.stop_reader()
        self.live.shutdown()
        self.jobs.waitForDone()
        self.checks.waitForDone()

    def allow_calibration(self):
        data = self.setup.snapshot
        sample = self.sample
        # A mixed group still allows selecting an eligible controller. The
        # maintenance helper independently enforces the exact target and PID.
        eligible = (sample.get('selection_available') is True if sample['error'] == 'multiple'
                    else sample.get('pid') in NATIVE_PIDS
                    and (sample['connected'] or sample['error'] == 'permission'))
        return bool(self.panel() and not self.setup.job and not self.live.inUse
                    and self.dialog in ('', 'calibrate') and not self.task
                    and data.get('tmr') and self.live.factory
                    and data['state'] in ('active', 'ready', 'waiting', 'missing')
                    and eligible)

    @Property('QVariantMap', notify=changed)
    def view(self):
        tr, data = self.tr, self.setup.snapshot
        state = data['state']
        paused = state == 'paused'
        sample = self.sample
        connected = sample['connected']
        dd2 = sample.get('pid') == '106b'
        if paused:
            status = tr('Pausiert', 'Paused')
        elif connected and dd2:
            status = tr('Verbunden · Testphase', 'Connected · Preview')
        elif connected:
            status = tr('Spielbereit', 'Ready to play')
        elif sample['error'] == 'multiple':
            status = tr('Mehrere Empfänger', 'Multiple receivers')
        elif sample['error'] == 'permission':
            status = tr('Zugriff fehlt', 'Access denied')
        elif state == 'waiting' or sample['error'] == 'offline':
            status = tr('Controller einschalten', 'Turn on controller')
        else:
            status = tr('Nicht verbunden', 'Disconnected')
        hint = ''
        if self.live.blocked:
            hint = tr('Kalibrierung unklar. Prüfe den Controller, bevor du die App erneut öffnest.',
                      'Calibration uncertain. Check your controller before reopening the app.')
        elif state == 'newer':
            hint = tr('Neuere Treiberversion. Änderungen sind gesperrt.', 'Newer driver. Changes are disabled.')
        elif state == 'repair' and data.get('installed') != TARGET:
            hint = tr('Update verfügbar. Wähle Reparieren, um den Wechsel zu prüfen.',
                      'Update available. Choose Repair to review the change.')
        elif state == 'repair':
            hint = tr('Einrichtung unvollständig. Wähle Reparieren.', 'Setup incomplete. Choose Repair.')
        elif paused:
            hint = tr('Zum Spielen den Treiber fortsetzen.', 'Resume the driver to play.')
        elif self.setup.integration_changed:
            hint = tr('Zum Übernehmen einmal ab- und wieder anmelden.', 'Sign out and back in to apply the change.')
        elif sample['error'] == 'multiple':
            hint = tr('Für die Live-Anzeige nur einen Empfänger anschließen.',
                      'Connect one receiver for the live display.')
        elif sample['error'] == 'permission':
            hint = tr('Prüfe den Gerätezugriff deiner Sitzung.', 'Check device permissions for this session.')
        elif sample['error'] == 'unavailable':
            hint = tr('Eingaben nicht lesbar. Empfänger erneut anschließen.', 'Cannot read inputs. Reconnect receiver.')
        if dd2:
            hint = (hint + ' ' + self.texts['dd2_notice']).strip()
        steam = bool(data.get('steam'))
        gamescope = bool(data.get('gamescope'))
        actions = data.get('actions', ())
        return dict(sample, appVersion=APP_VERSION, remoteApp=self.remote_app, bundled=TARGET, installed=token(data.get('installed')), paused=paused, steam=steam, gamescope=gamescope,
                    distro={'garuda': 'Garuda', 'cachyos': 'CachyOS'}.get(data.get('distribution'), ''),
                    busy=bool(self.setup.job or self.live.session_active or self.task), blocked=self.live.blocked,
                    status=status, hint=hint, canCalibrate=self.allow_calibration(),
                    canVibrate=bool(connected and sample.get('pid') in NATIVE_PIDS
                                    and self.vibrate and state not in ('repair', 'newer', 'paused')),
                    canSteam=('steam_off' if steam else 'steam_on') in actions and not self.live.blocked,
                    canGamescope=('gamescope_off' if gamescope else 'gamescope_on') in actions and not self.live.blocked,
                    canPause=('resume' if paused else 'pause') in actions and not self.live.blocked,
                    dialog=self.dialog, result=self.result, running=bool(self.task), updateStatus=self.update_status)

    @Slot(str)
    def action(self, name):
        if self.reserved() or not self.panel() or self.setup.job:
            return
        if name in ('steam', 'gamescope', 'pause', 'resume'):
            if name in ('steam', 'gamescope'):
                name += '_off' if self.setup.snapshot.get(name) else '_on'
            self.setup.auxiliary(name)
            return
        if name not in ('calibrate', 'inputs', 'gyro', 'paddles', 'vibration', 'updates'):
            return
        if name == 'vibration' and not self.view['canVibrate']:
            return
        if name == 'calibrate' and not self.allow_calibration():
            return
        self.setup.timer.stop()
        self.dialog, self.result = name, ''
        if name == 'gyro':
            self.centerGyro()
        if name == 'calibrate' and not self.live.open():
            self.dismiss()
            return
        if name == 'updates':
            self.cancelled = cancel = threading.Event()
            self.update_status = self.remote_app = ''
            installed = self.view['installed']
            cached = self.setup.settings.value('compact/catalog', None)

            def compare():
                from package_alpm import version_compare
                available = version_compare(TARGET, installed) > 0
                local = 'bundled' if available else ''
                if self.update is None:
                    return 'offline', local, '', None
                try:
                    if cached is not None and (not isinstance(cached, str) or not 0 < len(cached) <= 32768):
                        raise ValueError('invalid cache')
                    previous = bytes.fromhex(cached) if cached is not None else None
                    record, raw = self.update(cancel.is_set, previous=previous)
                except (OSError, ValueError):
                    return 'error', local, '', None
                version = record['driver']['version']
                app = record['app']['version']
                status = 'published' if app != APP_VERSION else local or 'current'
                return version, status, app, raw.hex()
            self.task = Task(compare, self.completed)
            self.checks.start(self.task)
        self.changed.emit()
        self.showDialog.emit(name)

    @Slot()
    def dismiss(self):
        if self.dialog == 'gyro':
            self.update_pose(EMPTY, 0)
        if self.dialog == 'calibrate':
            self.live.close()
        self.cancelled.set()
        if self.dialog == 'updates':
            # DNS or TLS may still be pending. Drop this read without blocking other actions.
            self.checks.clear()
            self.task = None
        self.dialog = ''
        self.sync()

    @Slot(int)
    def motor(self, channel):
        if (self.dialog != 'vibration' or self.task or channel not in range(4)
                or not self.view['canVibrate'] or self.setup.closed):
            return
        sample = self.sample.copy()
        self.result = ''
        self.task = Task(lambda: self.vibrate(sample, channel), self.completed)
        self.jobs.start(self.task)
        self.changed.emit()

    @Slot(object)
    def completed(self, value):
        if self.task is None or self.sender() is not self.task.signals:
            return
        self.task = None
        if self.dialog and not self.setup.closed:
            if self.dialog == 'updates' and value:
                value, self.update_status, self.remote_app, signed = value
                if signed:
                    self.setup.settings.setValue('compact/catalog', signed)
                    self.setup.settings.sync()
            self.result = token(value) or 'error'
        self.sync()

    @Slot()
    def openSteam(self):
        if self.dialog != 'paddles' or self.task or self.setup.closed:
            return
        self.result = ''
        self.task = Task(open_library, self.completed)
        self.jobs.start(self.task)
        self.changed.emit()
