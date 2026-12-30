# SPDX-License-Identifier: GPL-2.0-only
"""Native profiles share live input. USB maintenance is explicit and cable-only."""
import time

from PySide6.QtCore import QObject, Property, QTimer, QThreadPool, Signal, Slot

import g7_access
import g7_client
import g7_fields
from desktop_plan import TARGET
import g7_device as device
from g7_protocol import ProfileError

TEXT = {
    'shift': ('Shift ist aktiv. Verlasse die Shift-Ebene und wähle „Neu lesen“.',
              'Shift is active. Leave Shift mode and choose Read again.'),
    'paused': ('Zum Bearbeiten den GameSir-Treiber über „Fortsetzen“ aktivieren.',
               'Choose Resume to activate the GameSir driver for editing.'),
    'busy': ('Der Treiber ist beschäftigt. Bitte das Profil später erneut lesen.',
             'The driver is busy. Read the profile again later.'),
    'service': ('Der Profildienst ist nicht erreichbar. Bitte den Treiberstatus prüfen.',
                'The profile service is unavailable. Check the driver status.'),
    'access': ('Der Profilzugriff fehlt. Repariere den Treiber, um den Zugriff einzurichten.',
               'Profile access is missing. Repair the driver to set up access.'),
    'unsupported': ('Für diese USB-Kennung sind keine geprüften Profileinstellungen verfügbar.',
                    'No verified profile settings are available for this USB ID.'),
    'multiple': ('Nur einen GameSir per Kabel oder Empfänger anschließen.',
                 'Connect one GameSir using either the cable or the receiver.'),
    'absent': ('Einen unterstützten G7 Pro über ein USB-Datenkabel anschließen.',
               'Connect a supported G7 Pro with a USB data cable.'),
    'offline': ('Controller einschalten und vom Dock nehmen. Dann das Profil erneut lesen.',
                'Turn the controller on and lift it off the dock. Then read the profile again.'),
    'layout': ('USB-Schnittstelle nicht erkannt. Einstellungen bleiben gesperrt.',
               'Unrecognized USB interface. Settings are locked.'),
    'owner': ('USB-Übergabe noch nicht bestätigt. Andere Controller-Apps schließen und Status prüfen.',
              'USB handoff not confirmed. Close other controller apps and check status.'),
    'permission': ('Kein Zugriff. Bitte die App als normaler Benutzer starten und die Systemfreigabe prüfen.',
                   'Access denied. Start the app as a regular user and check system authorization.'),
    'cancelled': ('Systemfreigabe abgebrochen.', 'System authorization cancelled.'),
    'protocol': ('Antwort nicht erkannt. Einstellungen bleiben gesperrt.',
                 'Unrecognized response. Settings are locked.'),
    'timeout': ('Keine Antwort. Bitte das Profil erneut lesen.', 'No response. Please read the profile again.'),
    'invalid': ('Werte prüfen. Die Abfragerate einzeln ändern.', 'Check the values. Change polling rate separately.'),
    'replaced': ('Verbindung geändert. Schließe die Einstellungen und öffne sie erneut.',
                 'Connection changed. Close and reopen settings.'),
    'changed': ('Verbindung oder Profil geändert. Bitte das Profil erneut lesen.',
                'Connection or profile changed. Read the profile again.'),
    'backup': ('Sicherung fehlgeschlagen. Keine Änderungen.', 'Backup failed. Nothing changed.'),
    'uncertain': ('Speichern nicht bestätigt. Einige Werte können geändert sein. Vor weiteren Änderungen neu lesen.',
                  'Save unconfirmed. Some values may have changed. Read the profile again before editing.'),
    'handoff': ('USB-Rückgabe unbestätigt. Bei ausbleibender Eingabe USB neu verbinden und das Profil prüfen.',
                'USB return unconfirmed. If input is missing, reconnect USB and check the profile.'),
}


def wired_hint(rows):
    if len(rows) == 1 and isinstance(rows[0], str):
        line = rows[0]
        if line.startswith('3537:') and line[5:9] in device.CABLE and 'IF0=ff/47/d0' in line:
            return line[5:9]
    return ''


class Profiles(QObject):
    changed = Signal()

    def __init__(self, panel, native):
        super().__init__(panel)
        self.panel, self.native = panel, native
        self.visible = self.busy = False
        self.section, self.choice = '', 0
        self.navigation = None
        self.info = self.settings = self.snapshot = {}
        self.note = ''
        self.settle = 0.
        self.timer = QTimer(self)
        self.timer.setInterval(750)
        self.timer.timeout.connect(self.poll)
        # Background reads never reserve the desktop, stop the live reader or
        # queue behind the installation, update and calibration workers.
        self.pool = QThreadPool(self)
        self.pool.setMaxThreadCount(1)
        self.work = None
        self.epoch = 0

    def shutdown(self):
        self.timer.stop()
        self.pool.waitForDone()

    def target(self):
        panel = self.panel
        data, sample = panel.setup.snapshot, panel.sample
        pid = sample.get('pid')
        instance = sample.get('instance')
        if (self.native is not None and panel.panel() and data.get('installed') == TARGET
                and data['state'] in ('active', 'ready', 'waiting')
                and panel.manager_phase() == 'active' and panel.session_matches()
                and pid in g7_client.PIDS and sample.get('connected') and not sample.get('error')
                and type(instance) is str and g7_client.TOKEN.fullmatch(instance)
                and not data.get('unknown_usb') and not panel.live.blocked):
            return dict(pid=pid, instance=instance, kind='native')
        return {}

    def observe(self):
        """One automatic attempt per verified live connection. No polling of profiles."""
        if self.visible and self.info.get('kind') != 'native':
            return
        target = self.target()
        if self.info != target:
            self.epoch += 1
            self.snapshot, self.settings = {}, {}
            self.info = {} if self.visible else target
            self.note = ('uncertain' if self.note == 'saving' else 'replaced') if self.visible else ''
            self.changed.emit()
            if self.visible:
                return  # Never follow a replacement inside the open editor.
        if (target and not self.work and not self.note and not self.panel.setup.job
                and not self.panel.task and self.panel.dialog in ('', 'settings')):
            self.start(0, None, automatic=True)

    def begin(self, section='', number=0):
        main = self.panel.view
        self.observe()
        self.visible = True
        if self.info.get('kind') == 'native':
            self.section, self.choice = section, number
            self.changed.emit()
            return
        self.settle = 0.
        pid = main['pid'] or (self.panel.setup.snapshot.get('manager') or {}).get('pid', '')
        self.info = dict(pid=pid, kind='receiver' if pid else '')
        if main['wiredConfig'] or (main['paused'] and not pid):
            try:
                info = device.candidate()
                device.require(info['kind'] == 'wired' and
                               device.matches_status(info, self.panel.setup.snapshot.get('manager') or {}))
                self.info = info
                self.note = ''
                self.timer.start()
            except ProfileError as exc:
                self.note = str(exc)
            except (OSError, ValueError):
                self.note = 'changed'
        elif main['paused']:
            self.note = 'paused'
        elif main.get('error') == 'multiple' or main['unknownUSB']:
            self.note = 'multiple'
        elif pid and pid not in g7_client.PIDS:
            self.note = 'unsupported'
        elif not main['connected']:
            self.note = 'offline'
        else:
            self.note = 'service'
        self.changed.emit()

    def close(self):
        self.timer.stop()
        self.visible = False
        self.section, self.choice = '', 0
        if self.info.get('kind') != 'native':
            self.info, self.settings, self.snapshot = {}, {}, {}
            self.note = ''
        self.changed.emit()

    def poll(self):
        if not self.busy and self.visible and time.monotonic() >= self.settle:
            try:
                device.require(device.candidate() == self.info)
            except (ProfileError, OSError, ValueError):
                self.timer.stop()
                self.settings, self.snapshot = {}, {}
                if self.note not in ('uncertain', 'handoff'):
                    self.note = 'changed'
                self.changed.emit()

    @Slot(int)
    def load(self, bank):
        native = self.info.get('kind') == 'native'
        if self.view['canRead'] and (1 <= bank <= 4 or (native and bank == 0)):
            self.start(bank, None)

    @Slot('QVariantMap')
    def save(self, changes):
        if self.view['canSave'] and changes:
            self.start(self.snapshot['bank'], dict(changes))

    def start(self, bank, changes, automatic=False):
        from compact import Task
        info, previous = self.info.copy(), self.snapshot.copy()
        operation = self.native if info.get('kind') == 'native' else g7_access.execute
        epoch = self.epoch

        def run():
            try:
                result, settings = operation(info, bank, previous, changes)
                return epoch, result, settings, 'saved' if changes else 'loaded'
            except ProfileError as exc:
                return epoch, {}, {}, str(exc)
            except Exception:
                return epoch, {}, {}, 'uncertain' if changes else 'changed'

        self.busy = True
        self.note = 'saving' if changes else 'reading'
        self.work = Task(run, self.done)
        if not automatic:
            self.panel.task = self.work
            self.panel.changed.emit()
        self.changed.emit()
        self.pool.start(self.work)

    @Slot(object)
    def done(self, value):
        if not self.work or self.sender() is not self.work.signals:
            return
        if self.panel.task is self.work:
            self.panel.task = None
        self.work = None
        self.busy = False
        if self.panel.setup.closed:
            return
        epoch, snapshot, settings, note = value or (self.epoch, {}, {}, 'uncertain')
        if self.epoch == epoch:
            if note == 'busy' and self.info.get('kind') == 'native':
                snapshot, settings = self.snapshot, self.settings
            self.snapshot, self.settings, self.note = snapshot, settings, note
            if self.info.get('kind') == 'native':
                if self.note == 'permission':
                    self.note = 'access'
            else:
                self.settle = time.monotonic() + 2.5
                if self.note in ('changed', 'handoff', 'owner'):
                    self.timer.stop()
        self.panel.changed.emit()
        self.changed.emit()
        if not self.panel.reserved() and not self.panel.setup.timer.isActive():
            self.panel.setup.schedule()

    @Slot()
    def refresh(self):
        # Do not rebuild QML fields on every changing stick or gyro sample.
        p = self.panel
        sample = p.sample
        data = p.setup.snapshot
        state = (p.panel(), p.manager_phase(), p.session_matches(), p.dialog, bool(p.task), p.setup.busy(),
                 p.setup.code, data.get('state'), data.get('tmr'), data.get('installed'), bool(data.get('unknown_usb')),
                 p.live.blocked, p.live.inUse, sample.get('connected'), sample.get('pid'),
                 sample.get('instance'), sample.get('error'), sample.get('selection_available'))
        if state != self.navigation:
            self.navigation = state
            self.changed.emit()

    def tools(self, main):
        """Only explicit clicks can launch these independently guarded tools."""
        p = self.panel
        if (self.busy or not p.panel() or p.setup.busy() or p.live.blocked or p.live.inUse or p.task
                or p.dialog not in ('', 'settings') or main['unknownOnly'] or main['checkOnly']):
            return {}
        tools = {}
        if main['canTest'] and main['connected']:
            tools.update(gyro='gyro', triggers='inputs', sticks='inputs', paddles='paddles')
        if p.allow_calibration(from_settings=True):
            tools['sticks'] = 'calibrate'
        if p.allow_trigger_calibration(from_settings=True):
            tools['triggers'] = 'calibrateTriggers'
        if main['canVibrate']:
            tools['vibration'] = 'vibration'
        return tools

    def groups(self):
        """Only decoded settings, never defaults for missing fields."""
        keys = self.settings.keys()
        groups = []
        if 'stick_bits' in keys or any(k.startswith(('left_', 'right_')) for k in keys):
            groups.append('sticks')
        if any(k.startswith(('lt_', 'rt_')) for k in keys):
            groups.append('triggers')
        if keys & (g7_fields.PADDLES.keys() | {'dpad_swap', 'dpad_lock', 'x_as_a'}):
            groups.append('paddles')
        if any(k.startswith('vib_') for k in keys):
            groups.append('vibration')
        if keys & {'dock_brightness', 'dock_auto', 'sleep'}:
            groups.append('dock')
        if keys & {'gyro', 'aim_invert_y', 'aim_invert_yaw', 'tilt_invert_x'}:
            groups.append('gyro')
        return groups

    @Property('QVariantMap', notify=changed)
    def view(self):
        de = self.panel.setup.code == 'de'
        def tr(ger, eng):
            return ger if de else eng
        native = self.info.get('kind') == 'native'
        main = self.panel.view
        available = (not self.panel.task and not self.busy and not self.panel.setup.busy()
                     and not self.panel.setup.closed and not self.panel.live.blocked)
        ready = native and self.target() == self.info
        can = (available and self.visible and self.panel.dialog == 'settings'
               and (ready if native else self.timer.isActive()))
        dashboard = bool(ready and available and main['canSettings'] and not self.visible
                         and not self.panel.reserved())
        save = dashboard and bool(self.snapshot)
        tools = self.tools(main)
        groups = self.groups() if save else []
        status = {
            'reading': tr('Profil wird gelesen …', 'Reading profile …'),
            'saving': tr('Änderungen werden geprüft …', 'Verifying changes …'),
            'saved': tr('Gespeichert und geprüft', 'Saved and verified'),
            'loaded': tr('Profil gelesen', 'Profile loaded'),
            '': tr('Bereit zum Lesen', 'Ready to read'),
        }.get(self.note, tr('Hinweis', 'Notice'))
        if self.note in TEXT:
            hint = tr(*TEXT[self.note])
        elif native:
            hint = tr('Die Eingaben bleiben live. Bestätige Änderungen vor dem Speichern.',
                      'Input stays live. Confirm changes before saving.')
        else:
            hint = tr('Kabelbetrieb · Spiele und andere Controller-Apps schließen.',
                      'Wired access · Close games and other controller apps.')
        fw = self.snapshot.get('firmware') if (ready or not native) else None
        firmware = ''
        if fw:
            firmware = 'Firmware · Controller ' + fw['controller']
            if 'receiver' in fw:
                firmware += tr(' · Empfänger ', ' · Receiver ') + fw['receiver']
        return dict(de=de, firmware=firmware, visible=self.visible, busy=self.busy, canRead=can, canSave=can and bool(self.snapshot),
                    dashboardRead=dashboard, dashboardSave=save, tools=tools, profileSections=groups,
                    availableSections=sorted(set(groups).union(tools)), problem=self.note in TEXT,
                    section=self.section, choice=self.choice,
                    status=status, hint=hint, pid=self.info.get('pid', ''), kind=self.info.get('kind', ''),
                    instance=self.info.get('instance', ''), bank=self.snapshot.get('bank', 0),
                    current=self.snapshot.get('current', 0), settings=self.settings)
