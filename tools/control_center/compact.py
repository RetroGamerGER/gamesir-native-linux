# SPDX-License-Identifier: GPL-2.0-only
"""Compact control center. Sensor reads, calibration and setup have distinct lifetimes."""
import threading
import time

from PySide6.QtCore import QObject, Property, QRunnable, QThreadPool, QTimer, Signal, Slot
from PySide6.QtGui import QGuiApplication

from desktop_client import direct_pause, recoverable, valid_return_status
from desktop_ui import token
from g7_family import EDITIONS, EXPERIMENTAL_PIDS, NATIVE_PIDS
from g7_fields import RATES
from gyro_pose import GyroPose
from g7_profiles import Profiles, wired_hint
from desktop_plan import TARGET
from compact_catalog import APP_VERSION
from desktop_steam import open_feedback, open_library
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
CHECK_ONLY = ('blocked', 'returning', 'unknown', 'cooldown')


class CompactModel(QObject):
    changed = Signal()
    gyroChanged = Signal()
    showDialog = Signal(str)
    languageChanged = Signal()

    def __init__(self, setup, reader, calibration, *, update=None, vibrate=None, profile_client=None):
        super().__init__(setup)
        self.setup, self.reader = setup, reader
        self.update, self.vibrate = update, vibrate
        self.dialog = self.result = self.update_status = self.remote_app = ''
        self.feedback_failed = ''
        self.task = self.read = None
        self.cancelled = threading.Event()
        self.sample = EMPTY
        self.connection_epoch = 0
        self.pose = GyroPose()
        self.gyro_since = 0.
        self.axes = []
        self.live = CalibrationLive(calibration, parent=self,
                                    allow_open=lambda: not self.setup.job and self.allow_calibration())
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
        self._profiles = Profiles(self, profile_client)
        # Section availability also follows the live tools on receivers
        # without an editable profile. Do not retain a stale action on unplug.
        self.changed.connect(self._profiles.refresh)
        self.sync()

    @Property(QObject, constant=True)
    def profiles(self):
        return self._profiles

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

    def eight_panel(self):
        return bool(getattr(self.setup, 'eight', None) and self.setup.eight.visible)

    def panel(self):
        return (not self.eight_panel() and not self.setup.closed and not self.setup.update_phase and not self.setup.review
                and not (self.setup.job and self.setup.job.action)
                and self.setup.snapshot['state'] in PANELS and bool(self.setup.snapshot.get('installed')))

    def manager_phase(self):
        data = self.setup.snapshot
        if 'manager' not in data:
            return ''  # Older drivers have no public session status.
        manager = data['manager']
        phase = manager.get('phase') if isinstance(manager, dict) else None
        if phase not in (*CHECK_ONLY, 'active', 'paused', 'receiver_wait', 'idle'):
            return 'unknown'
        if 'return_state' in manager and not valid_return_status(manager):
            return 'unknown'
        if phase == 'active' and (manager.get('pid') or manager.get('driver')) and (
                manager.get('driver') != 'gs_native' or manager.get('pid') not in NATIVE_PIDS):
            return 'unknown'
        if phase == 'paused' and manager.get('paused') is not True:
            return 'unknown'
        if phase in ('active', 'receiver_wait', 'idle', 'cooldown') and manager.get('paused'):
            return 'unknown'
        return phase

    @Slot()
    def sync(self):
        if self.setup.closed:
            return
        if (self.panel() and self.setup.snapshot['state'] != 'paused' and not self.live.inUse
                and self.manager_phase() in ('', 'active')):
            if not self.timer.isActive():
                self.timer.start()
                self.sample_once()
        elif self.timer.isActive():
            self.stop_reader()
        self._profiles.observe()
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
            if any(value.get(key) != self.sample.get(key) for key in
                   ('connected', 'pid', 'port', 'instance', 'error', 'selection_available')):
                self.connection_epoch += 1
            self.sample = value
            self.changed.emit()
        self._profiles.observe()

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
        self._profiles.shutdown()
        self.live.shutdown()
        self.jobs.waitForDone()
        self.checks.waitForDone()

    def allow_calibration(self, *, from_settings=False):
        data = self.setup.snapshot
        sample = self.sample
        # A mixed group still allows selecting an eligible controller. The
        # maintenance helper independently enforces the exact target and PID.
        eligible = (sample.get('selection_available') is True if sample['error'] == 'multiple'
                    else sample.get('pid') in NATIVE_PIDS
                    and (sample['connected'] or sample['error'] == 'permission'))
        return bool(self.panel() and not self.setup.busy() and not self.live.inUse
                    and (self.dialog in ('', 'calibrate') or from_settings and self.dialog == 'settings')
                    and not self.task
                    and data.get('tmr') and self.live.factory
                    and data['state'] in ('active', 'ready', 'waiting', 'missing')
                    and eligible and self.session_matches())

    def allow_trigger_calibration(self, *, from_settings=False):
        # Only the standard G7 Pro ZZZ receiver has a captured trigger run.
        return bool(self.sample.get('pid') == '105e' and self.sample.get('connected')
                    and self.setup.snapshot.get('installed') == TARGET
                    and self.allow_calibration(from_settings=from_settings))

    def session_matches(self):
        phase = self.manager_phase()
        if not phase:
            return True
        if phase != 'active':
            return False
        pid = self.setup.snapshot['manager'].get('pid')
        # With multiple native devices the manager intentionally omits the
        # single-device fields. Keep the helper's explicit selection flow.
        return (self.sample.get('pid') == pid if pid else self.sample['error'] == 'multiple')

    def session_message(self, phase, manager):
        tr = self.tr
        pid = manager.get('pid')
        driver = manager.get('driver')
        detail = ''
        if pid in (*NATIVE_PIDS, '100a'):
            detail = 'USB 3537:' + pid
            if driver in ('gs_native', 'xpad'):
                detail += ' · ' + driver
            elif driver == 'free':
                detail += tr(' · ungebunden', ' · unbound')
            elif driver == 'other':
                detail += tr(' · anderer Treiber', ' · other driver')
        remaining = manager.get('remaining', 0)
        result = manager.get('return_state')
        if phase == 'blocked' and result == 'recoverable':
            status = tr('Xbox-Modus ausstehend', 'Waiting for Xbox mode')
            if recoverable(self.setup.snapshot, manager):
                hint = tr('Lass den Empfänger eingesteckt. Verbinde GameSir oder warte auf den Xbox-Modus.',
                          'Keep the receiver plugged in. Reconnect GameSir or wait for Xbox mode.')
            else:
                hint = tr('Lass den Empfänger eingesteckt und prüfe den Status erneut.',
                          'Keep the receiver plugged in and check the status again.')
        elif phase == 'blocked' and result == 'native':
            status = tr('Weiter im nativen Modus', 'Still in native mode')
            hint = tr('Sitzung beendet. Ziehe nur diesen Empfänger ab und warte auf „Empfänger entfernt“.',
                      'Session ended. Unplug only this receiver and wait for “Receiver removed”.')
        elif phase == 'blocked' and result == 'failed':
            status = tr('Rückgabe fehlgeschlagen', 'Receiver return failed')
            hint = tr('Prüfe die USB-Kennung. Ziehe nur diesen Empfänger ab. Warte auf „Empfänger entfernt“.',
                      'Check the USB ID. Unplug only this receiver. Wait for “Receiver removed”.')
        elif phase == 'blocked':
            status = tr('Rückgabe fehlgeschlagen', 'Receiver return failed')
            if manager.get('paused') is not True:
                hint = tr('Verwaltung nicht pausiert. Prüfe den Status und das Dienstprotokoll.',
                          'Management is not paused. Check the status and service log.')
            elif detail and driver in ('gs_native', 'xpad') and pid in NATIVE_PIDS:
                hint = tr('Nur den betroffenen Empfänger abziehen. Warte, bis die Sperre aufgehoben ist.',
                          'Unplug only the affected receiver. Wait for the lock to clear.')
            else:
                hint = tr('Warte, bis die Sperre aufgehoben ist. Prüfe dann den Status.',
                          'Wait for the lock to clear, then check the status.')
        elif phase == 'returning':
            status = tr('Rückgabe läuft', 'Returning receiver')
            if pid:
                hint = tr('Lass den Empfänger eingesteckt. Der Dienst prüft die Rückgabe.',
                          'Keep the receiver plugged in. The service is checking the return.')
            else:
                hint = tr('Bitte warte, bis der Dienst die Prüfung abgeschlossen hat.',
                          'Please wait until the service finishes checking the receiver.')
        elif phase == 'cooldown':
            status = tr('Startpause', 'Startup delay')
            hint = tr('Zu viele Starts in kurzer Zeit. Der Dienst wartet vor dem nächsten Versuch.',
                      'Too many recent starts. The service will wait before trying again.')
        elif phase == 'unknown':
            status = tr('Empfängerstatus unklar', 'Receiver status unknown')
            hint = tr('Prüfe den Status erneut. Änderungen sind vorerst gesperrt.',
                      'Check the status again. Changes are temporarily disabled.')
        elif phase == 'receiver_wait':
            status = tr('Warte auf Controller', 'Waiting for controller')
            hint = tr('Empfänger erkannt. Schalte den Controller ein.',
                      'Receiver detected. Turn on the controller.')
        elif phase == 'paused' and result == 'absent':
            status = tr('Empfänger entfernt', 'Receiver removed')
            hint = tr('GameSir bleibt pausiert. Stecke den Empfänger wieder ein, um den Modus zu prüfen.',
                      'GameSir stays paused. Plug the receiver back in to check its mode.')
        elif phase == 'paused' and result == 'xpad':
            status = tr('Xbox-Treiber aktiv', 'Xbox driver active')
            if direct_pause(manager):
                hint = tr('Für Reparaturen fortsetzen. Deinstallation erst mit 100a oder ohne Empfänger.',
                          'Resume to repair. Uninstall only with USB ID 100a or the receiver unplugged.')
                if pid == '106b':
                    status = tr('xpad aktiv · Testphase', 'xpad active · Preview')
            elif pid == '1004':
                status = tr('xpad aktiv · Testphase', 'xpad active · Preview')
                hint = tr('xpad kann White als T4 Kaleid erkennen. Bei fehlender Eingabe „Fortsetzen“ wählen.',
                          'xpad may see White as a T4 Kaleid. Choose Resume if controls stop working.')
            else:
                hint = tr('xpad nutzt die bisherige USB-Kennung.', 'xpad uses the same USB ID.')
                if 'resume' in self.setup.snapshot.get('actions', ()):
                    hint += tr(' Mit „Fortsetzen“ wechselst du zu GameSir.', ' Choose Resume to switch to GameSir.')
        elif phase == 'paused' and result in ('stock', 'native'):
            if result == 'stock':
                status = tr('Xbox-Modus bestätigt', 'Xbox mode confirmed')
                hint = tr('Der Xbox-Treiber ist aktiv.', 'The Xbox driver is active.')
            else:
                status = tr('Empfänger im nativen Modus', 'Receiver in native mode')
                hint = tr('Der Xbox-Modus ist unbestätigt.', 'Xbox mode is unconfirmed.')
            if 'resume' in self.setup.snapshot.get('actions', ()):
                hint += tr(' Mit „Fortsetzen“ wechselst du zu GameSir.', ' Choose Resume to switch to GameSir.')
        else:
            status = tr('Pausiert', 'Paused')
            hint = tr('Die Pause bleibt nach einem Neustart erhalten.',
                      'The pause stays in effect after a restart.')
            if 'resume' in self.setup.snapshot.get('actions', ()):
                hint += tr(' Wähle zum Spielen „Fortsetzen“.', ' Choose Resume to play.')
        if phase in ('returning', 'cooldown') and type(remaining) is int and remaining > 0:
            status += f' · {remaining} s'
        return status, hint, detail

    @Slot(result=bool)
    def copyDiagnostics(self):
        """Only public versions, verified PID and driver, or the sanitized USB summary."""
        info = self.view
        if self.reserved() or not self.panel() or not info['canCopy']:
            return False
        clipboard = QGuiApplication.clipboard()
        if clipboard is None:
            return False
        rows = (self.setup.snapshot['unknown_usb'] if info['unknownUSB'] else
                [f"3537:{info['pid']}  driver=gs_native  phase=active"])
        lines = (f'GameSir Control Center {APP_VERSION} | bundled driver {TARGET}', *rows)
        clipboard.setText('\n'.join(lines))
        return True

    @Property('QVariantMap', notify=changed)
    def view(self):
        tr, data = self.tr, self.setup.snapshot
        state = data['state']
        phase = self.manager_phase()
        manager = data.get('manager')
        manager = manager if isinstance(manager, dict) else {}
        if phase == 'active' and (self.sample['connected'] or self.sample.get('pid')) and not self.session_matches():
            phase = 'unknown'
        paused = phase == 'paused' if phase else state == 'paused'
        check_only = phase in CHECK_ONLY
        sample = EMPTY if paused or phase not in ('', 'active') else self.sample
        connected = sample['connected']
        pid = sample.get('pid') or (manager.get('pid') if phase != 'unknown' else '')
        edition = EDITIONS.get(pid, '')
        experimental = pid in EXPERIMENTAL_PIDS
        preview = experimental or pid in ('106b', '0924')
        usb = data.get('unknown_usb') if not paused and not check_only else ()
        cable = wired_hint(usb or ())
        unknown_only = bool(usb and not cable and phase in ('', 'idle') and sample['error'] == 'absent'
                            and not pid and state == 'missing')
        hint = detail = notice = ''
        if paused or check_only or phase == 'receiver_wait':
            status, hint, detail = self.session_message(phase, manager)
        elif unknown_only:
            status = tr('Gerät nicht zugeordnet', 'Unrecognized device')
            detail = 'USB ' + usb[0].split()[0]
            hint = tr('USB-Daten ohne Seriennummern. Nur für die Zwischenablage.',
                      'USB details without serial numbers. Clipboard only.')
        elif cable and not connected and not pid and phase == 'idle':
            status = tr('Kabel erkannt', 'Cable detected')
            detail = 'USB 3537:' + cable
            hint = tr('Profile über die Controller-Einstellungen bearbeiten. Für die Live-Anzeige den Empfänger verwenden.',
                      'Edit profiles in Controller Settings. Use the receiver for live input.')
        elif connected and preview:
            status = tr('Verbunden · Testphase', 'Connected · Preview')
        elif connected:
            status = tr('Spielbereit', 'Ready to play')
        elif sample['error'] == 'multiple':
            status = tr('Mehrere Empfänger', 'Multiple receivers')
        elif sample['error'] == 'permission':
            status = tr('Zugriff fehlt', 'Access denied')
        elif (not phase and state == 'waiting') or sample['error'] == 'offline':
            status = tr('Controller einschalten', 'Turn on controller')
        else:
            status = tr('Nicht verbunden', 'Disconnected')
        if state == 'newer' and not check_only:
            hint = tr('Neuere Treiberversion. Änderungen sind gesperrt.', 'Newer driver. Changes are disabled.')
        elif state == 'repair' and not check_only and data.get('installed') != TARGET:
            hint = tr('Update verfügbar. Wähle Reparieren, um den Wechsel zu prüfen.',
                      'Update available. Choose Repair to review the change.')
        elif state == 'repair' and not check_only and not direct_pause(manager):
            hint = tr('Einrichtung unvollständig. Wähle Reparieren.', 'Setup incomplete. Choose Repair.')
        elif not hint and data.get('steam_only') and 'repair' in self.setup.actions():
            hint = tr('Update für die Steam-Integration verfügbar. Wähle „Treiber verwalten“ → „Reparieren“.',
                      'Steam integration update available. Choose “Manage driver” → “Repair”.')
        elif not hint and self.setup.integration_changed:
            hint = tr('Zum Übernehmen einmal ab- und wieder anmelden.', 'Sign out and back in to apply the change.')
        elif sample['error'] == 'multiple':
            hint = tr('Für die Live-Anzeige nur einen Empfänger anschließen.',
                      'Connect one receiver for the live display.')
        elif sample['error'] == 'permission':
            hint = tr('Prüfe den Gerätezugriff deiner Sitzung.', 'Check device permissions for this session.')
        elif sample['error'] == 'unavailable':
            hint = tr('Eingaben nicht lesbar. Empfänger erneut anschließen.', 'Cannot read inputs. Reconnect receiver.')
        feedback = bool(experimental and connected and not hint and not self.live.blocked
                        and state in ('active', 'ready', 'waiting', 'missing'))
        if self.live.blocked:
            hint = tr('Kalibrierung unklar. Prüfe den Controller, bevor du die App erneut öffnest.',
                      'Calibration uncertain. Check your controller before reopening the app.')
        elif preview and sample.get('pid'):
            notice = self.texts['experimental_notice' if experimental else
                                'sunset_notice' if pid == '0924' else 'dd2_notice']
            if feedback:
                if self.feedback_failed == pid:
                    hint = tr('Browser konnte nicht geöffnet werden. ', 'Could not open browser. ') + (
                        'github.com/RetroGamerGER/gamesir-native-linux/issues')
                else:
                    hint = tr('Bisher nur simuliert. Funktioniert alles? Bitte bestätige das auf GitHub mit deiner Edition und USB-ID ',
                              'Only tested in simulation. Does it work? Please confirm on GitHub with your edition and USB ID ') + (
                                  '3537:' + pid.upper() + '.')
            elif not hint or not experimental:
                hint = (hint + ' ' + notice).strip()
        steam = bool(data.get('steam'))
        gamescope = bool(data.get('gamescope'))
        actions = () if check_only or unknown_only else data.get('actions', ())
        return dict(sample, hasM1=preview, edition=edition, experimental=experimental, editionNotice=notice,
                    unknownUSB=bool(usb), unknownOnly=unknown_only, feedback=feedback,
                    canCopy=bool(usb or (phase == 'active' and connected and sample.get('pid') in NATIVE_PIDS)),
                    wiredConfig=bool(cable and not pid and phase == 'idle'),
                    appVersion=APP_VERSION, remoteApp=self.remote_app, bundled=TARGET,
                    installed=token(data.get('installed')), paused=paused, steam=steam, gamescope=gamescope,
                    distro={'garuda': 'Garuda', 'cachyos': 'CachyOS'}.get(data.get('distribution'), ''),
                    busy=bool(self.setup.busy() or self.live.session_active or self.task), blocked=self.live.blocked,
                    status=status, hint=hint, managerPhase=phase, receiverDetail=detail,
                    returnState=manager.get('return_state', '') if phase in ('paused', 'blocked') else '',
                    checkOnly=check_only, canTest=phase in ('', 'active') and not paused and not unknown_only,
                    canSettings=bool(data.get('installed') == TARGET and state in ('active', 'ready', 'waiting', 'paused', 'missing')
                                     and phase in ('active', 'paused', 'idle', '') and not self.live.blocked
                                     and not unknown_only and (pid or cable or connected or paused or sample.get('error') == 'multiple')),
                    canCalibrate=self.allow_calibration(),
                    canCalibrateTriggers=self.allow_trigger_calibration(),
                    canVibrate=bool(connected and sample.get('pid') in NATIVE_PIDS
                                    and self.vibrate and state not in ('repair', 'newer', 'paused')),
                    canSteam=('steam_off' if steam else 'steam_on') in actions and not self.live.blocked,
                    canGamescope=('gamescope_off' if gamescope else 'gamescope_on') in actions and not self.live.blocked,
                    canPause=('resume' if paused else 'pause') in actions and not self.live.blocked,
                    canRecover=phase == 'blocked' and not self.live.blocked and recoverable(data, manager),
                    dialog=self.dialog, result=self.result, running=bool(self.task), updateStatus=self.update_status)

    @Slot(str, int)
    def openSection(self, section, number):
        """Dashboard reads never select an active profile. All edits need review."""
        if (self.reserved() or not self.panel() or self.live.blocked
                or type(number) is not int or self.setup.defer(self.openSection, section, number)):
            return
        info = self.profiles.view
        if section in ('bank', 'reload'):
            if info['dashboardRead'] and (1 <= number <= 4 if section == 'bank' else number == 0):
                self.profiles.start(number, None)
            return
        if section == 'rate':
            rate = info['settings'].get('rate')
            if not info['dashboardSave'] or rate not in RATES or number not in RATES or number == rate:
                return
        elif number or section not in info['availableSections']:
            return
        elif section not in info['profileSections']:
            self.action(info['tools'][section])
            return
        self._action('settings', section, number)

    @Slot(str)
    def action(self, name):
        self._action(name)

    def _action(self, name, section='', number=0):
        eight = name == 'updates' and self.eight_panel() and self.setup.eight.allowed()
        if (self.reserved() or not (eight or self.panel()) or self.live.blocked
                or self.setup.defer(self._action, name, section, number)):
            return
        info = self.view
        if name == 'recover':
            if info['canRecover']:
                self.setup.auxiliary(name)
            return
        if (info['checkOnly'] or info['unknownOnly']) and name != 'updates':
            return
        if (name in ('pause', 'resume') and info['managerPhase']
                and (not info['canPause'] or (name == 'resume') != info['paused'])):
            return
        if name in ('steam', 'gamescope', 'pause', 'resume'):
            if name in ('steam', 'gamescope'):
                name += '_off' if self.setup.snapshot.get(name) else '_on'
            self.setup.auxiliary(name)
            return
        triggers = name == 'calibrateTriggers'
        if triggers:
            if not self.allow_trigger_calibration():
                return
            name = 'calibrate'
        if name == 'settings' and not info['canSettings']:
            return
        if name not in ('calibrate', 'inputs', 'gyro', 'paddles', 'vibration', 'updates', 'settings'):
            return
        if name in ('inputs', 'gyro') and not info['canTest']:
            return
        if name == 'vibration' and not self.view['canVibrate']:
            return
        if name == 'calibrate' and not self.allow_calibration():
            return
        self.setup.timer.stop()
        self.dialog, self.result = name, ''
        if name == 'settings':
            self.profiles.begin(section, number)
        if name == 'gyro':
            self.centerGyro()
        if name == 'calibrate' and not (self.live.open(triggers=True) if triggers else self.live.open()):
            self.dismiss()
            return
        if name == 'updates':
            self.cancelled = cancel = threading.Event()
            self.update_status = self.remote_app = ''
            installed = self.view['installed']
            cached = self.setup.settings.value('compact/catalog', None)

            def compare():
                from package_alpm import version_compare
                available = bool(installed) and version_compare(TARGET, installed) > 0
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
                if raw is None:
                    return version, local or 'ahead', app, None
                status = 'published' if app != APP_VERSION else local or 'current'
                return version, status, app, raw.hex()
            self.task = Task(compare, self.completed)
            self.checks.start(self.task)
        self.changed.emit()
        self.showDialog.emit(name)

    @Slot()
    def dismiss(self):
        if self.dialog == 'settings':
            if self.profiles.busy:
                return
            self.dialog = ''
            self.profiles.close()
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
                if signed and self.update_status == 'published' and self.setup.updater is not None:
                    self.setup.start_update(bytes.fromhex(signed))
                    return
                if signed:
                    self.setup.settings.setValue('compact/catalog', signed)
                    self.setup.settings.sync()
            self.result = token(value) or 'error'
        self.sync()

    @Slot()
    def openFeedback(self):
        if (self.setup.closed or self.reserved() or not self.view['feedback']
                or self.setup.defer(self.openFeedback)):
            return
        self.feedback_failed = ''
        self.task = Task(open_feedback, self.feedbackComplete)
        self.jobs.start(self.task)
        self.changed.emit()

    @Slot(object)
    def feedbackComplete(self, result):
        if self.task is None or self.sender() is not self.task.signals:
            return
        self.task = None
        if not self.setup.closed:
            if result not in ('ok', 'pending'):
                self.feedback_failed = self.sample.get('pid', '')
            self.sync()
            self.changed.emit()

    @Slot()
    def openSteam(self):
        if self.dialog != 'paddles' or self.task or self.setup.closed:
            return
        self.result = ''
        self.task = Task(open_library, self.completed)
        self.jobs.start(self.task)
        self.changed.emit()
