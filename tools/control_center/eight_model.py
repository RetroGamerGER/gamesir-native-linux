# SPDX-License-Identifier: GPL-2.0-only
"""One 8K session for the visible dashboard. No USB mode changes or native claims."""
from collections import deque
import math
import time

from PySide6.QtCore import QObject, Property, QThreadPool, QTimer, Signal, Slot
from PySide6.QtGui import QGuiApplication

from compact import EMPTY, Task
from compact_catalog import APP_VERSION
from desktop_inputs import unrecognized_usb
from desktop_plan import HANDOVER_VERSIONS, TARGET
from eight_hid import (DIRECT_REVISIONS, EXPERIMENTAL_MOTION, PHANTOM, RECEIVERS, WIRED, DirectSession,
                       EightError, Session, motion_state, scan)
from eight_motion import REVISIONS
from gyro_pose import GyroPose
import eight_access
import eight_settings


def inventory():
    """Called on the desktop inspection worker, never in the root package plan."""
    device = scan()
    if not device:
        # A future edition can expose only a generic Xbox product string.
        # This is a display hint, never a new candidate for commands.
        for line in unrecognized_usb():
            if 'IF1=03/' in line and ('IF0=ff/5d/01' in line or 'IF0=03/00/00' in line):
                device = dict(pid=line[5:9], name='GameSir USB', kind='unknown',
                              instance='', port='')
                break
    return device


def supports_setup(info):
    # 10b8 is shared. Only offer the explicitly labelled option, never
    # infer an edition, open that HID channel or change modes here.
    return (info.get('pid') in PHANTOM and info.get('kind') in ('wired', 'receiver', 'unverified')
            or info.get('pid') == '10b8' and info.get('kind') == 'fallback' and bool(info.get('instance'))
            and bool(info.get('directCapable')) and info.get('usbRevision') in DIRECT_REVISIONS)


def _driver_since(snapshot, minimum):
    """Keep earlier working revisions eligible when the bundled package changes."""
    if snapshot.get('state') == 'newer':
        return True
    installed = snapshot.get('installed')
    return installed in HANDOVER_VERSIONS and int(installed.rsplit('-', 1)[1]) >= minimum


def known_link(info):
    """Only matching edition/transport pairs. Session rechecks the full HID identity."""
    return bool(info.get('instance') and info.get('port') and
                (info.get('kind') == 'wired' and info.get('pid') in WIRED or
                 info.get('kind') == 'receiver' and info.get('pid') in RECEIVERS))


class Channel:
    """All accesses serialized by EightModel.pool. Retain the verified snapshot privately."""

    def __init__(self, discover=inventory, factory=Session, access=eight_access, direct=DirectSession):
        self.discover, self.factory, self.access = discover, factory, access
        self.direct = direct
        self.session = self.snapshot = None
        self.versions, self.shift = {}, False
        self.rate = None
        self.next_scan = 0.
        self.usb = ''

    def close(self):
        if self.session:
            self.session.close()
        self.session = self.snapshot = None
        self.versions, self.shift = {}, False

    def _open(self, info):
        if info.get('kind') not in ('receiver', 'wired', 'preview') or not info.get('instance'):
            raise EightError('unverified')
        self.close()
        self.session = self.factory(info)
        # A load reads the active bank. It never selects or writes a profile.
        if info['kind'] == 'preview':
            self.session.profile()
            return 'preview'
        if info['pid'] in PHANTOM and info.get('motionRevision') in REVISIONS[info['pid']]:
            try:
                self.versions = self.session.firmware()
            except EightError as exc:
                # A missing or malformed optional reply provides no version.
                # Identity, permission and connection failures still end the session.
                if str(exc) not in ('protocol', 'timeout'):
                    raise
        try:
            self.snapshot = eight_settings.load(self.session)
        except EightError as exc:
            if str(exc) in ('protocol', 'timeout'):
                return 'partial'  # Input can work while profile reads are unavailable.
            raise
        if self.rate:
            port, pid, bank, expected, deadline = self.rate
            self.rate = None
            if (time.monotonic() <= deadline and
                    (info['port'], info['pid'], self.snapshot['profile']) == (port, pid, bank)):
                return 'confirmed' if self.snapshot['rate'] == expected else 'mismatch'
        return 'loaded'

    def _command(self, info, action, arg):
        if info.get('pid') == '10b8' and not (supports_setup(info) and action in ('phantom', 'revoke')):
            raise EightError('unverified')
        if action == 'phantom':
            if not supports_setup(info):
                raise EightError('unverified')
            self.close()
            self.access.authorize(True, setup=True)
            return 'configured'
        if action in ('grant', 'revoke'):
            self.close()
            if action == 'grant' and info.get('kind') not in ('receiver', 'wired', 'preview'):
                raise EightError('unverified')
            self.access.authorize(action == 'grant')
            return 'granted' if action == 'grant' else 'revoked'
        if action == 'load':
            return self._open(info)
        if (info.get('kind') not in ('receiver', 'wired') or not self.session
                or self.session.info != info or self.shift):
            raise EightError('changed')
        if action == 'pulse' and arg in ('left', 'right'):
            self.session.pulse(arg)
            return 'pulse'
        if not self.snapshot:
            raise EightError('changed')
        if action == 'profile' and type(arg) is int and 1 <= arg <= 4:
            active = self.session.profile()
            if active == 5:
                raise EightError('shift')
            if self.snapshot['profile'] != active:
                raise EightError('changed')
            self.session.select(arg)
            self.snapshot = eight_settings.load(self.session)
            if self.snapshot['profile'] != arg:
                raise EightError('changed')
            return 'loaded'
        if action == 'save':
            result = eight_settings.apply(self.session, info, self.snapshot, arg)
            if result == 'reconnect':
                self.rate = info['port'], info['pid'], self.snapshot['profile'], arg['rate'], time.monotonic() + 10
                # The device may re-enumerate or stay on the same address.
                # Always start a fresh read without replaying the write.
                self.close()
                return 'reconnect'
            try:
                self.snapshot = eight_settings.load(self.session)
                if any(self.snapshot.get(k) != v for k, v in arg.items()):
                    raise EightError('uncertain')
            except EightError:
                raise EightError('uncertain') from None
            return result
        raise EightError('invalid')

    def run(self, info, action='', arg=None):
        sample, message = EMPTY, ''
        try:
            now = time.monotonic()
            refresh = action or now >= self.next_scan
            if refresh:
                self.next_scan = now + .55
                current = self.discover() or {}
                if info != current:
                    self.close()
                    info = current.copy()
                    if action:
                        raise EightError('changed')
                    message = 'reconnect' if self.rate else 'reset'
            if action:
                try:
                    message = self._command(info, action, arg)
                except EightError as exc:
                    if str(exc) != 'shift' or not self.session:
                        raise
                    # The physical Shift layer may also appear just before
                    # an edit. Discard the old bank, keep live input and gyro.
                    self.snapshot, self.rate, self.shift = None, None, True
                    if action != 'load':
                        self.session.confirm_rate(None)
                    message = 'shift'
            if not self.session and (info.get('kind') == 'direct' or info.get('basicHid')):
                # Read only Linux state, including buttons held before launch.
                self.session = self.direct(info)
            if self.session:
                sample = self.session.sample()
                if not sample['connected']:
                    raise EightError(sample['error'])
                if self.versions or self.shift:
                    sample = dict(sample, firmwareVersions=self.versions, shift=self.shift)
        except EightError as error:
            message = str(error)
            self.close()
        except Exception:
            self.close()
            message = 'uncertain' if action in ('profile', 'save') else 'protocol'
        if not self.session and info.get('autonomous') and info.get('kind') != 'direct':
            # Keep changing sensor status out of the USB identity and settings
            # fingerprint. A live Linux sensor needs no open HID session here.
            state = motion_state(info)
            sample = dict(sample, linuxMotionState=state, linuxMotion=state == 'live')
        if refresh:
            status = getattr(self.access, 'usb_status', lambda: 'missing')()
            self.usb = status if isinstance(status, str) else 'missing'
        return info, sample, dict(self.snapshot or {}), message, self.access.installed()


_NOTES = {
    'load': ('Profil wird gelesen …', 'Reading profile …'),
    'profile': ('Profil wird gewechselt …', 'Switching profiles …'),
    'save': ('Einstellungen werden geprüft …', 'Checking settings …'),
    'phantom': ('USB wird eingerichtet …', 'Setting up USB …'),
    'configured': ('USB-Kompatibilität eingerichtet.', 'USB compatibility enabled.'),
    'usb_conflict': ('Vorhandene USB-Konfiguration prüfen. Keine fremden Einträge überschrieben.',
                     'Check existing USB configuration. No third-party entries overwritten.'),
    'grant': ('Systemfreigabe ausstehend …', 'Waiting for system approval …'),
    'revoke': ('Systemfreigabe ausstehend …', 'Waiting for system approval …'),
    'pulse': ('Vibrationsimpuls', 'Vibration pulse'),
    'loaded': ('Profil gelesen.', 'Profile loaded.'),
    'shift': ('Shift aktiv. Zum Bearbeiten am Controller zurückwechseln und „Neu lesen“ wählen.',
              'Shift active. To edit, switch back on the controller and select Reload.'),
    'saved': ('Änderungen gespeichert und geprüft.', 'Changes saved and verified.'),
    'confirmed': ('Neue Abfragerate bestätigt.', 'New polling rate confirmed.'),
    'mismatch': ('Andere Abfragerate gemeldet. Bitte Einstellung prüfen.',
                 'Different polling rate reported. Check your settings.'),
    'reconnect': ('Die App liest die Abfragerate erneut.', 'Reading back the polling rate.'),
    'preview': ('Kennung aus Community-Bericht. Nur Live-Anzeige. Profile und Motoren sind gesperrt.',
                'Community-reported ID. Live view only. Profiles and motors are locked.'),
    'partial': ('Profil nicht lesbar. Vom Dock nehmen und erneut laden.',
                'Cannot read profile. Lift the controller off the dock and reload.'),
    'offline': ('Controller einschalten. Bei Bedarf „Neu lesen“ wählen.',
                'Turn on your controller. Select Reload if needed.'),
    'busy': ('Gerät belegt. Andere Controller-Apps schließen.', 'Device busy. Close other controller apps.'),
    'permission': ('Zugriff fehlt. Nach der Freigabe den USB-Stecker neu einstecken.',
                   'Access denied. Reconnect USB after granting access.'),
    'granted': ('Zugriff eingerichtet. USB-Stecker neu einstecken.', 'Access enabled. Reconnect USB.'),
    'revoked': ('Regel entfernt. USB-Stecker neu einstecken.', 'Rule removed. Reconnect USB.'),
    'access_failed': ('Einrichtung fehlgeschlagen. USB-Konfiguration prüfen.',
                      'Setup failed. Check USB configuration.'),
    'cancelled': ('Freigabe abgebrochen.', 'Authorization cancelled.'),
    'invalid': ('Einstellung ungültig. Abfragerate separat ändern.', 'Invalid setting. Change polling rate separately.'),
    'backup': ('Sicherung fehlgeschlagen. Keine Änderung.', 'Backup failed. Nothing changed.'),
    'rolled_back': ('Speichern fehlgeschlagen. Ursprüngliche Werte wiederhergestellt.',
                    'Save failed. Original values restored.'),
    'uncertain': ('Änderung unbestätigt. Vor weiteren Änderungen neu laden.',
                  'Change unconfirmed. Reload before editing again.'),
    'changed': ('Verbindung oder Profil geändert. Bei Bedarf „Neu lesen“ wählen.',
                'Device or profile changed. Select Reload if needed.'),
    'absent': ('USB-Verbindung getrennt.', 'USB disconnected.'),
    'copied': ('USB-Daten ohne Seriennummer kopiert.', 'USB details copied without serial numbers.'),
    'timeout': ('Keine Antwort. Vom Dock nehmen und „Neu lesen“ wählen.',
                'No response. Lift the controller off the dock and select Reload.'),
    'protocol': ('Antwort nicht erkannt. Einstellungen bleiben gesperrt.', 'Unknown response. Settings locked.'),
    'unverified': ('HID-Schnittstelle nicht bestätigt.', 'HID interface not verified.'),
}


class EightModel(QObject):
    changed = Signal()
    gyroChanged = Signal()

    def __init__(self, setup, channel=None):
        super().__init__(setup)
        self.setup = setup
        self.channel = channel or Channel()
        self.info, self.settings, self.sample = {}, {}, EMPTY
        # Short in-memory sample history, not a kernel USB event trace.
        self.observed = deque(maxlen=8)
        self.rule = self.visible = self.manual_native = False
        self.usb = ''
        self.action = self.note = ''
        self.auto_at = self.revoked = None
        self.retries = 0
        self.task = self.queued = None
        self.pool = QThreadPool(self)
        self.pool.setMaxThreadCount(1)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.poll)
        self.pose = GyroPose()
        self.axes = []
        self.gyro_seen = self.testing_gyro = False
        self.gyro_stamp = 0.
        self.gyro_timeout = QTimer(self)
        self.gyro_timeout.setSingleShot(True)
        self.gyro_timeout.timeout.connect(self._no_motion)
        setup.changed.connect(self.changed)

    def offer(self, result):
        info = result.get('eight')
        self.info = info or {}
        self.rule = bool(result.get('eight_rule'))
        self.usb = ''
        # Do not displace a native session/error or interpret a sleeping
        # standard receiver as a configurable 8K.
        manager = result.get('manager') or {}
        normal = result['state'] in ('ready', 'waiting', 'active', 'paused', 'restart',
                                    'scheduled', 'uncertain', 'busy', 'newer', 'failed')
        if (not self.manual_native and not normal and manager.get('phase', 'idle') == 'idle'
                and info and (info['kind'] != 'idle' or not result.get('installed'))):
            self.show()

    def observe(self):
        state = (self.info.get('pid'), self.info.get('kind'), self.info.get('instance'))
        if not self.observed or self.observed[-1][1] != state:
            self.observed.append((time.monotonic(), state))

    def show(self):
        self.observed.clear()
        self.observe()
        self.visible = True
        self.manual_native = False
        self.setup.timer.stop()
        self.setup.compact.stop_reader()
        self.auto_at, self.retries = 0., 0
        self.timer.start(100)
        self.changed.emit()

    def stop(self):
        self.timer.stop()
        self.pool.waitForDone()
        self.task = self.queued = None
        self.auto_at = None
        self.action = ''
        self.channel.close()
        self.sample, self.settings, self.note = EMPTY, {}, ''
        self.gyro_seen = False
        self.setGyroTest(False)
        self.visible = False

    @Property('QVariantList', notify=gyroChanged)
    def gyroAxes(self):
        return self.axes

    def _set_axes(self, axes):
        if self.axes != axes:
            self.axes = axes
            self.gyroChanged.emit()

    def _no_motion(self):
        self.gyro_timeout.stop()
        self.pose.reset()
        self._set_axes([])

    @Slot(bool)
    def setGyroTest(self, active):
        self.testing_gyro = bool(active and self.gyro_seen and self.allowed())
        self.gyro_stamp = time.monotonic()
        self._no_motion()

    @Slot()
    def centerGyro(self):
        if self.testing_gyro and self.axes:
            # Drop outstanding reports from before the click. No HID writes.
            self.gyro_stamp = time.monotonic()
            self._set_axes(self.pose.feed(self.sample, None))

    def _motion(self, previous_info):
        # A batch belongs to exactly one read. Keep it out of the QML view
        # and integrate every new report, including constant angular rates.
        frames = self.sample.get('motion')
        if frames is not None:
            self.sample = self.sample.copy()
            self.sample.pop('motion')
            if self.sample.pop('motionReset', False):
                self._no_motion()
        if (previous_info != self.info or not self.sample.get('connected')
                or not self.info.get('instance') or self.info.get('kind') not in ('receiver', 'wired', 'direct')
                or any(self.sample.get(k) != self.info.get(k) for k in ('port', 'pid', 'instance'))):
            self.gyro_seen = False
            self.setGyroTest(False)
            return
        if self.info.get('kind') == 'direct' and not frames:
            self.gyro_seen = False
            self.setGyroTest(False)
            return
        if not frames:
            return  # The independent timer also blanks a stalled worker.
        now = time.monotonic()
        axes = None
        for frame in frames:
            if not isinstance(frame, (tuple, list)) or len(frame) != 2 or type(frame[0]) not in (int, float):
                self._no_motion()
                return
            stamp, rates = frame
            if not (self.gyro_stamp < stamp <= now and now - stamp <= GyroPose.MAX_GAP):
                continue
            if (not isinstance(rates, (tuple, list)) or len(rates) != 3 or
                    not all(type(v) in (float, int) and math.isfinite(v) for v in rates)):
                self._no_motion()
                return
            self.gyro_stamp = stamp
            self.gyro_seen = True
            if self.testing_gyro:
                axes = self.pose.feed(dict(self.sample, gyro=rates), stamp)
        if axes:
            self.gyro_timeout.start(max(1, round(1000 * (GyroPose.MAX_GAP - (now - self.gyro_stamp)))))
            self._set_axes(axes)

    def allowed(self):
        return bool(self.visible and not self.action and not self.setup.closed and not self.setup.job
                    and not self.setup.update_phase and not self.setup.compact.reserved())

    @Slot()
    def poll(self):
        if not self.allowed() or self.task is not None:
            return
        if (self.auto_at is not None and time.monotonic() >= self.auto_at
                and not self.sample['connected'] and known_link(self.info)
                and self.info['instance'] != self.revoked):
            self.request('load')
        else:
            self.start('', None)

    def start(self, action, arg):
        info = self.info.copy()
        self.task = Task(lambda: self.channel.run(info, action, arg), self.done)
        self.pool.start(self.task)

    def request(self, action, arg=None):
        if not self.allowed():
            return
        self.auto_at = None
        self.action = action
        self.changed.emit()
        if self.task:
            self.queued = (action, arg, self.info.copy())
        else:
            self.start(action, arg)

    @Slot(object)
    def done(self, value):
        if not self.task or self.sender() is not self.task.signals or self.setup.closed:
            return
        self.task = None
        previous = self.info, self.sample, self.settings, self.note, self.rule, self.usb, self.gyro_seen
        self.info, self.sample, self.settings, note, self.rule = value or ({}, EMPTY, {}, 'protocol', False)
        self._motion(previous[0])
        self.usb = self.channel.usb
        self.observe()
        replaced = previous[0] != self.info
        if note == 'revoked':
            # udev access on the old handle can outlast removal of the rule.
            self.revoked = self.info.get('instance')
        if replaced:
            self.auto_at, self.retries = 0., 0
        elif self.action == 'save' and note == 'reconnect':
            # 4,000 ↔ 8,000 Hz may not trigger a new USB lifetime.
            self.auto_at, self.retries = time.monotonic() + .55, 0
        elif self.sample['connected']:
            self.auto_at, self.retries = None, 0
        elif (self.action in ('', 'load') and note in ('offline', 'absent', 'busy', 'timeout')
              and known_link(self.info) and self.retries < 2):
            # An interface may appear before the first reports arrive. Never
            # retry a write, permission request or invalid protocol response.
            self.retries += 1
            self.auto_at = time.monotonic() + self.retries * .55
        elif (not self.action and not note and self.note == 'offline'
              and not previous[1].get('linuxMotion') and self.sample.get('linuxMotion')):
            # A sleeping pad can start streaming again on the same USB device.
            self.auto_at = 0.
        if self.info.get('pid') == '10b8' and self.sample['connected'] and self.note not in ('copied', 'configured'):
            self.note = ''
        if note:
            self.note = '' if note == 'reset' else note
        self.timer.setInterval(32 if self.sample['connected'] else 100 if replaced else 550)
        if self.queued:
            action, arg, expected = self.queued
            self.queued = None
            if expected == self.info and not note:
                self.start(action, arg)
                return
            self.note = 'changed'
        changed = self.action or previous != (self.info, self.sample, self.settings, self.note, self.rule, self.usb,
                                              self.gyro_seen)
        self.action = ''
        if changed:
            self.changed.emit()

    @Slot()
    def switchDevice(self):
        if self.visible and self.allowed():
            self.stop()
            self.manual_native = True
            self.setup.changed.emit()
            self.setup.refresh()
        elif (not self.visible and (self.info or self.rule) and not self.setup.reserved() and not self.setup.closed
              and not self.setup.job and not self.setup.review):
            self.show()
            self.setup.changed.emit()

    @Slot(str)
    def setLanguage(self, code):
        self.setup.setLanguage(code)

    @Slot()
    def reload(self):
        if self.view['canRead']:
            self.retries = 0
            self.request('load')

    @Slot('QVariantMap')
    def save(self, data):
        if self.view['canSave'] and data:
            self.request('save', dict(data))

    @Slot(int)
    def selectProfile(self, number):
        if self.view['canSave']:
            self.request('profile', number)

    @Slot(str)
    def pulse(self, side):
        if (self.info.get('kind') in ('receiver', 'wired') and self.sample['connected']
                and not self.sample.get('shift')):
            self.request('pulse', side)

    @Slot()
    def setupUsb(self):
        if self.view['canSetup']:
            self.request('phantom')

    @Slot()
    def grant(self):
        if self.view['canGrant']:
            self.request('grant')

    @Slot()
    def revoke(self):
        if self.view['canRevoke']:
            self.request('revoke')

    @Slot()
    def updates(self):
        if self.allowed():
            self.setup.compact.action('updates')

    @Slot()
    def copyDiagnostics(self):
        if not self.allowed():
            return
        pid = self.info.get('pid', '')
        rows = [r for r in unrecognized_usb() if r.startswith('3537:' + pid + '  ')]
        if not rows:
            rows = ['3537:' + pid] if pid else []
        if len(self.observed) > 1:
            rows.append('USB samples (changes only, not a disconnect log):')
            first = self.observed[0][0]
            for t, (seen, kind, _) in self.observed:
                rows.append(f'+{t-first:.1f}s ' + ('3537:' + seen if seen else kind or 'absent'))
        QGuiApplication.clipboard().setText('\n'.join(['GameSir Control Center ' + APP_VERSION, *rows]))
        self.note = 'copied'
        self.changed.emit()

    @Property('QVariantMap', notify=changed)
    def view(self):
        de = self.setup.code == 'de'
        def tr(ger, eng):
            return ger if de else eng
        kind = self.info.get('kind', '')
        live = self.sample['connected']
        can = known_link(self.info) or kind == 'preview' and bool(self.info.get('instance'))
        status = tr('Live · Testphase', 'Live · Preview') if live else tr('Verbinden …', 'Connecting …')
        hint = ''
        if can and not live and not self.action and (self.auto_at is None or self.revoked == self.info['instance']):
            status = tr('Zugriff fehlt', 'Access required') if self.note == 'permission' else tr(
                'Keine Live-Daten', 'No live data')
        if kind == 'preview' and self.note != 'preview':
            hint = tr('Kennung aus Community-Bericht. Nur Live-Anzeige.', 'Community-reported ID. Live view only.')
        if not can:
            status, hint = {
                'fallback': (tr('HID-Modus', 'HID mode'), ''),
                'idle': (tr('Empfänger in Ruhe', 'Idle receiver'), tr('Controller einschalten. Modell offen.',
                                                                    'Turn on controller. Model unknown.')),
                'multiple': (tr('Mehrere Geräte', 'Multiple devices'), tr('Nur einen 8K anschließen.',
                                                                          'Connect only one 8K.')),
                '': (tr('Getrennt', 'Disconnected'), tr('Empfänger oder Kabel anschließen.',
                                                         'Connect receiver or cable.')),
            }.get(kind, (tr('Zuordnung offen', 'Unverified ID'),
                         tr('Nur Diagnose. USB-Daten kopieren und Edition melden.',
                            'Diagnostics only. Copy USB details and report your edition.')))
        ready = self.usb == 'ready'
        setup = supports_setup(self.info) and self.usb in ('missing', 'repair')
        experimental = can and self.info.get('pid') in EXPERIMENTAL_MOTION
        if experimental:
            hint = tr('Gyro experimentell · Für diese Edition fehlt noch der Hardwaretest.',
                      'Experimental gyro · This edition still needs a hardware test.')
        if self.note == 'permission':
            hint = ''
        if supports_setup(self.info) and kind != 'fallback':
            if self.usb == 'conflict':
                hint = tr('Eigene USB-Regeln prüfen. Die App ersetzt keine fremden Dateien.',
                          'Check USB rules. The app preserves third-party files.')
            elif self.note == 'configured' or (kind == 'unverified' and ready):
                hint = tr('Kabel oder Empfänger neu einstecken. Im HID-Modus Ansicht + Menü 2 Sekunden halten.',
                          'Reconnect the cable or receiver. In HID mode hold View + Menu for 2 seconds.')
            elif not live and setup:
                hint = tr('USB einmalig für Kabel und Funk einrichten.', 'Set up USB once for wired and wireless use.')
        pid = self.info.get('pid')
        usb_revision = self.info.get('usbRevision')
        revision = self.info.get('motionRevision')
        firmware = motion_hint = ''
        if live and pid in PHANTOM and revision in REVISIONS[pid]:
            versions = self.sample.get('firmwareVersions', {})
            if versions:
                firmware = 'Firmware · Controller ' + versions['controller']
                if kind == 'receiver':
                    firmware += tr(' · Empfänger ', ' · Receiver ') + versions['receiver']
            else:
                firmware = tr('Firmware nicht bestätigt', 'Firmware unconfirmed')
        if can and kind in ('wired', 'receiver'):
            state = self.sample.get('linuxMotionState')
            if pid in PHANTOM and usb_revision and usb_revision not in REVISIONS[pid]:
                motion_hint = tr(f'Gyro für USB-Revision {usb_revision} noch nicht geprüft.',
                                 f'Gyro not yet tested on USB revision {usb_revision}.')
            elif state == 'live':
                if not live:
                    status = tr('Gyro aktiv', 'Gyro active')
                motion_hint = tr('Linux-Gyro aktiv, auch bei geschlossener App.',
                                 'Linux gyro active, even with the app closed.')
            elif state == 'waiting':
                motion_hint = tr('Der Treiber wartet auf Gyro-Daten.', 'Driver waiting for gyro data.')
            elif state == 'stopped':
                motion_hint = tr('Der Linux-Gyro ist gestoppt.', 'Linux gyro stopped.')
            elif self.info.get('autonomous'):
                motion_hint = tr('Linux-Gyro nicht bestätigt.', 'Linux gyro unconfirmed.')
            elif (revision in ('0242', '0142') and pid in PHANTOM
                  and not _driver_since(self.setup.snapshot, 41)):
                motion_hint = tr('Für diese Firmware braucht der Linux-Gyro Treiber -41 oder neuer.',
                                 'On this firmware, Linux gyro requires driver -41 or later.')
            elif _driver_since(self.setup.snapshot, 39):
                motion_hint = tr('Linux-Gyro inaktiv. Treiber und USB-Verbindung prüfen.',
                                 'Linux gyro inactive. Check the driver and USB connection.')
            else:
                motion_hint = tr('Gyro ohne App erfordert Treiber -39 oder neuer.',
                                 'Gyro without the app requires driver -39 or later.')
        direct = kind == 'direct'
        hid = pid == '10b8'
        basic = bool(hid and self.info.get('basicHid'))
        verified = bool(hid and (basic or self.info.get('directCapable')))
        message = _NOTES.get(self.action or self.note, ('', ''))[0 if de else 1]
        if hid and usb_revision:
            firmware = tr('USB-Revision ', 'USB revision ') + usb_revision
            if usb_revision in DIRECT_REVISIONS and verified:
                firmware = tr('Empfänger · ', 'Receiver · ') + firmware
        if direct:
            status = tr('Live · HID direkt', 'Live · Direct HID') if live else tr(
                'Warte auf Eingaben', 'Waiting for input')
            hint = tr('Akku, Profile, Abfragerate und Vibration sind im HID-Modus nicht verfügbar.',
                      'Battery, profiles, polling rate and rumble are unavailable in HID mode.')
            if self.note == 'permission':
                status = tr('Zugriff fehlt', 'Access required')
                hint = tr('Zugriff auf das Linux-Gamepad prüfen.', 'Check access to the Linux gamepad.')
            elif not live:
                hint = tr('Fehlen Eingaben, schalte den Controller aus und wieder ein.',
                          'If inputs are missing, turn the controller off and back on.')
            elif not self.gyro_seen:
                hint = tr('Gamepad aktiv. Der Linux-Sensor liefert noch keine Gyrodaten.',
                          'Gamepad active. Waiting for gyro data from the Linux sensor.')
            motion_hint = tr('Vor einem Treiberwechsel oder der Deinstallation den Controller ausschalten.',
                             'Turn off the controller before updating or removing the driver.')
            if self.note != 'copied':
                message = ''
        elif hid and not self.action:
            if not verified:
                status = tr('HID · Diagnose', 'HID · Diagnostics')
                hint = tr('USB-Aufbau nicht erkannt. Der bisherige Treiber bleibt aktiv.',
                          'Unrecognized USB layout. The existing driver stays in control.')
            elif self.note == 'permission':
                status = tr('Zugriff fehlt', 'Access required')
                hint = tr('Zugriff auf das Linux-Gamepad prüfen.', 'Check access to the Linux gamepad.')
            else:
                status = tr('HID · Standard', 'HID · Standard') if live else tr('HID-Modus', 'HID mode')
                minimum = {'0137': 40, '0142': 42}.get(usb_revision)
                if not minimum:
                    hint = tr('Die App liest nur die normalen Linux-Eingaben. Der HID-Modus bleibt unverändert.',
                              'The app reads only standard Linux inputs. HID mode stays unchanged.')
                elif _driver_since(self.setup.snapshot, minimum):
                    hint = tr('Gyro und Zusatztasten sind inaktiv. Schalte den Controller aus und wieder ein.',
                              'Gyro and extra buttons are inactive. Turn the controller off and back on.')
                elif (self.setup.snapshot.get('state') == 'repair'
                      and 'repair' in (self.setup.snapshot.get('actions') or ())):
                    release = TARGET.rsplit('-', 1)[1]
                    hint = tr(f'Für Gyro mit Treiber -{release} wähle „Treiber & G7 Pro“ → „Treiber verwalten“ → „Reparieren“.',
                              f'For gyro with driver -{release}, choose “Driver & G7 Pro” → “Manage driver” → “Repair”.')
                else:
                    hint = tr(f'Für Gyro und Zusatztasten brauchst du Treiber -{minimum} oder neuer.',
                              f'Gyro and extra buttons require driver -{minimum} or later.')
            if self.note not in ('copied', 'configured', 'revoked', 'cancelled', 'usb_conflict'):
                message = ''
        shift = bool(live and self.sample.get('shift'))
        return dict(self.sample, visible=self.visible, available=bool(self.info or self.rule), de=de,
                    pid=self.info.get('pid', ''), name=self.info.get('name', ''), kind=kind,
                    instance=self.info.get('instance', ''), port=self.info.get('port', ''),
                    status=status, hint=hint, message=message, busy=bool(self.action),
                    canRead=can and self.info.get('instance') != self.revoked,
                    firmware=firmware, shift=shift,
                    motionHint=motion_hint, autonomous=bool(self.info.get('autonomous')),
                    canSave=kind in ('receiver', 'wired') and live and not shift
                    and self.settings.get('profile') in (1, 2, 3, 4),
                    canGyro=self.gyro_seen and live, experimentalMotion=experimental,
                    charging=self.sample.get('charging', False), settings=self.settings,
                    canSetup=setup, usbReady=ready, needsAccess=self.note == 'permission',
                    canGrant=can and not setup and not self.rule and self.note == 'permission',
                    directMode=hid, basicHid=basic, verifiedHid=verified,
                    hidReceiver=verified and usb_revision in DIRECT_REVISIONS, canSwitch=True,
                    canRevoke=(not hid or supports_setup(self.info)) and
                    (self.rule or self.usb in ('repair', 'ready')), version=APP_VERSION)
