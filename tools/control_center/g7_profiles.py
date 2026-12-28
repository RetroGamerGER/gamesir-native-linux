# SPDX-License-Identifier: GPL-2.0-only
"""Isolated controller settings. No USB transfer until a confirmed read or edit."""
import time

from PySide6.QtCore import QObject, Property, QTimer, Signal, Slot

import g7_access
import g7_device as device
from g7_protocol import ProfileError

TEXT = {
    'pause': ('Zum Bearbeiten zuerst pausieren. Danach die Controller-Einstellungen erneut öffnen.',
              'Pause first, then reopen Controller Settings.'),
    'cable': ('Für diese Edition den Empfänger entfernen und den Controller per USB-Datenkabel verbinden.',
              'For this edition, unplug the receiver and connect the controller with a USB data cable.'),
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
    'changed': ('Verbindung oder Profil geändert. Bitte schließen und neu einlesen.',
                'Connection or profile changed. Close and read the profile again.'),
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

    def __init__(self, panel):
        super().__init__(panel)
        self.panel = panel
        self.visible = self.busy = False
        self.info = self.settings = self.snapshot = {}
        self.note = ''
        self.settle = 0.
        self.timer = QTimer(self)
        self.timer.setInterval(750)
        self.timer.timeout.connect(self.poll)

    def begin(self):
        main = self.panel.view
        self.visible = True
        self.info, self.settings, self.snapshot = {}, {}, {}
        self.settle = 0.
        pid = main['pid']
        self.info = dict(pid=pid, kind='receiver' if pid else '')
        if pid in device.CABLE_ONLY:
            self.note = 'cable'
        elif pid and pid not in device.RECEIVER:
            self.note = 'unsupported'
        elif self.panel.manager_phase() == 'active':
            self.note = 'pause' if main['canPause'] and pid in device.RECEIVER else 'owner'
        else:
            self.note = ''
            try:
                info = device.candidate()
                device.require(device.matches_status(info, self.panel.setup.snapshot.get('manager') or {}))
                self.info = info
                self.timer.start()
            except ProfileError as exc:
                self.note = str(exc)
            except (OSError, ValueError):
                self.note = 'changed'
        self.changed.emit()

    def close(self):
        self.timer.stop()
        self.visible = False
        self.info, self.settings, self.snapshot = {}, {}, {}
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

    @Slot()
    def pause(self):
        if self.view['canPause']:
            # Reuse the regular authenticated pause. It has no read or
            # configuration side effects, even if a different device appears.
            self.panel.dismiss()
            self.panel.setup.auxiliary('pause')

    @Slot(int)
    def load(self, bank):
        if self.view['canRead'] and 1 <= bank <= 4:
            self.start(bank, None)

    @Slot('QVariantMap')
    def save(self, changes):
        if self.view['canSave'] and changes:
            self.start(self.snapshot['bank'], dict(changes))

    def start(self, bank, changes):
        from compact import Task
        info, previous = self.info.copy(), self.snapshot.copy()

        def run():
            try:
                result, settings = g7_access.execute(info, bank, previous, changes)
                return result, settings, 'saved' if changes else 'loaded'
            except ProfileError as exc:
                return {}, {}, str(exc)
            except Exception:
                return {}, {}, 'uncertain' if changes else 'changed'

        self.busy = True
        self.note = 'saving' if changes else 'reading'
        self.panel.task = Task(run, self.done)
        self.panel.changed.emit()
        self.changed.emit()
        self.panel.jobs.start(self.panel.task)

    @Slot(object)
    def done(self, value):
        if not self.panel.task or self.sender() is not self.panel.task.signals:
            return
        self.panel.task = None
        self.busy = False
        if not self.visible or self.panel.setup.closed:
            return
        self.snapshot, self.settings, self.note = value or ({}, {}, 'uncertain')
        # After reattachment the manager needs a stable xpad observation.
        # All new operations re-attest the owner independently of this timer.
        self.settle = time.monotonic() + 2.5
        if self.note in ('changed', 'handoff', 'owner'):
            self.timer.stop()
        self.panel.changed.emit()
        self.changed.emit()

    @Property('QVariantMap', notify=changed)
    def view(self):
        de = self.panel.setup.code == 'de'
        def tr(ger, eng):
            return ger if de else eng
        available = (self.visible and self.panel.dialog == 'settings' and not self.panel.task
                     and not self.panel.setup.job and not self.panel.setup.closed and not self.panel.live.blocked)
        can = available and self.timer.isActive()
        status = {
            'reading': tr('Profil wird gelesen …', 'Reading profile …'),
            'saving': tr('Änderungen werden geprüft …', 'Verifying changes …'),
            'saved': tr('Gespeichert und geprüft', 'Saved and verified'),
            'loaded': tr('Profil gelesen', 'Profile loaded'),
            'pause': tr('Treiber aktiv', 'Driver active'),
            '': tr('Bereit zum Lesen', 'Ready to read'),
        }.get(self.note, tr('Hinweis', 'Notice'))
        hint = (tr(*TEXT[self.note]) if self.note in TEXT else
                tr('Testphase · Spiele und andere Controller-Apps schließen. Nach dem Bearbeiten ggf. Fortsetzen wählen.',
                   'Experimental · Close games and other controller apps. Select Resume after editing if paused.'))
        return dict(de=de, visible=self.visible, busy=self.busy, canPause=available and self.note == 'pause',
                    canRead=can, canSave=can and bool(self.snapshot), status=status, hint=hint,
                    pid=self.info.get('pid', ''), kind=self.info.get('kind', ''), instance=self.info.get('instance', ''),
                    bank=self.snapshot.get('bank', 0), current=self.snapshot.get('current', 0), settings=self.settings)
