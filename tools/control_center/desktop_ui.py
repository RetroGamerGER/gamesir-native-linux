# SPDX-License-Identifier: GPL-2.0-only
"""Desktop driver setup. One passive read or one confirmed operation at a time."""
from pathlib import Path
import re
import threading

from PySide6.QtCore import (QCoreApplication, QObject, Property, QLocale, QRunnable, QSettings, QStandardPaths,
                            QThreadPool, QTimer, QUrl, Signal, Slot)
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import QQuickWindow

from i18n import RELEASE_STAGE, choose_language
from desktop_client import MANAGED, MUTABLE, direct_pause, recoverable
from desktop_plan import PLATFORMS, PREDECESSORS, TARGET


# Headline, instruction. Only 'ready' represents confirmed fresh input.
SCREENS = {
    'checking': (('System wird geprüft', 'Checking your system'),
                 ('Wir prüfen die Voraussetzungen und den aktuellen Treiber.',
                  'Checking the requirements and your current driver.')),
    'available': (('GameSir G7 Pro', 'GameSir G7 Pro'),
                  ('Der Treiber wird installiert und startet künftig automatisch. '
                   'Du kannst ihn hier wieder entfernen.',
                   'The driver will be installed and start automatically at boot. '
                   'You can remove it here.')),
    'ready': (('Spielbereit', 'Ready to play'),
              ('Dein Controller sendet Eingaben. Du kannst die App jetzt schließen.',
               'Your controller is sending input. You can close the app.')),
    'waiting': (('Controller einschalten', 'Turn on your controller'),
                ('Der Empfänger wartet auf die Funkverbindung. Der Status aktualisiert sich automatisch.',
                 'The receiver is waiting for a wireless connection. This screen updates automatically.')),
    'missing': (('Empfänger einstecken', 'Plug in your receiver'),
                ('Schließe den USB-Empfänger an und schalte den Controller ein. Wir prüfen die Verbindung automatisch.',
                 'Connect the USB receiver and turn on the controller. We will check the connection automatically.')),
    'active': (('Treiber aktiv', 'Driver active'),
               ('Der Dienst läuft. Die App konnte noch keine aktuellen Eingaben bestätigen.',
                'The service is running. The app has not confirmed recent controller input yet.')),
    'paused': (('Treiber pausiert', 'Driver paused'),
               ('Die bestehende Pause bleibt erhalten. Prüfe, ob ein anderes Programm den Controller verwendet.',
                'The driver remains paused. Check whether another application is using the controller.')),
    'repair': (('Reparatur empfohlen', 'Repair recommended'),
               ('Die Einrichtung ist unvollständig. Prüfe die Reparaturvorschau, bevor du fortfährst.',
                'Setup is incomplete. Review the repair plan before continuing.')),
    'newer': (('Neuere Version vorhanden', 'Newer version detected'),
              ('Die lokale Treiberversion bleibt erhalten. Für Änderungen brauchst du eine passende App-Version.',
               'Your newer driver is preserved. Use a matching app version to make changes.')),
    'blocked': (('Einrichtung nicht möglich', 'Setup unavailable'),
                ('Prüfe die Systemdetails und aktualisiere den Status.', 'Check the system details and refresh.')),
    'busy': (('Andere Installation läuft', 'Another installation is running'),
             ('Wir warten, bis die Paketverwaltung frei ist, und prüfen dann erneut.',
              'The app will check again when the package manager is free.')),
    'removed': (('Treiber entfernt', 'Driver removed'),
                ('Deine persönlichen Einstellungen bleiben erhalten.', 'Your personal preferences are preserved.')),
    'cancelled': (('Freigabe abgebrochen', 'Authorization cancelled'),
                  ('Prüfe den aktuellen Status, wenn du fortfahren möchtest.',
                   'Refresh the current status when you want to continue.')),
    'failed': (('Vorgang fehlgeschlagen', 'Operation failed'),
               ('Prüfe den aktuellen Zustand, bevor du fortfährst.',
                'Check the current state before continuing.')),
    'uncertain': (('Ergebnis unklar', 'Result unknown'),
                  ('Es kann bereits Änderungen geben. Aktualisiere zuerst den Status. Der Vorgang wird nicht wiederholt.',
                   'Changes may already have occurred. Refresh the status first. The operation will not be repeated.')),
    'scheduled': (('Update vorbereitet', 'Update scheduled'),
                  ('Lass den USB-Empfänger eingesteckt. Beim nächsten Neustart prüft die App den Kernel '
                   'und installiert das passende Update automatisch. '
                   'Du kannst die App jetzt schließen.',
                   'Leave the USB receiver plugged in. At the next restart the app will check the kernel '
                   'and install the compatible update automatically. You can close the app now.')),
    'restart': (('Neustart erforderlich', 'Restart required'),
                ('Speichere deine Arbeit, starte das System neu und öffne die App erneut.',
                 'Save your work, restart your computer and open the app again.')),
}

ERRORS = {
    'unsupported_platform': ('Diese Einrichtung unterstützt CachyOS und Garuda auf 64-Bit-PCs (x86_64).',
                             'This setup supports CachyOS and Garuda on 64-bit PCs (x86_64).'),
    'unsupported_runtime': ('Die Systemwerkzeuge für die Einrichtung fehlen oder sind inkompatibel. '
                             'Prüfe Python, Polkit und die Paketverwaltung.',
                             'Setup tools are missing or incompatible. Check Python, Polkit and the package manager.'),
    'unsupported_desktop': ('Öffne die App direkt auf deinem Desktop (Wayland oder X11) außerhalb des Spielmodus.',
                            'Open the app on your local desktop (Wayland or X11) outside gaming mode.'),
    'missing_headers': ('Passende Kernel-Header fehlen. Aktualisiere dein System und starte es neu.',
                        'Matching kernel headers are missing. Update your system and restart.'),
    'system_update_required': ('Aktualisiere zuerst dein System und starte es neu. Öffne dann die App erneut.',
                               'Update your system and restart before opening the app again.'),
    'missing_dependencies': ('Benötigte Systempakete fehlen. Prüfe die Paketquellen und aktualisiere den Status.',
                             'Required system packages are missing. Check the package sources and refresh.'),
    'unsupported_version': ('Diese Treiberversion wird hier nicht verwaltet. Verwende eine passende App-Version.',
                            'Use a matching app version to manage this driver.'),
    'package_changed': ('Die installierten Dateien oder Pakete haben sich geändert. Prüfe die Systemdetails.',
                        'Installed files or packages have changed. Check the system details.'),
    'verification_failed': ('Die Paketprüfung ist fehlgeschlagen. Verwende ein geprüftes Paket für dein System.',
                            'Package verification failed. Use a verified package for your system.'),
    'package_failed': ('Der Paketvorgang konnte nicht abgeschlossen werden. Prüfe den aktuellen Zustand.',
                       'The package operation could not finish. Check the current state.'),
    'receiver_blocked': ('Die Rückgabe ist nicht bestätigt. Prüfe den Status erneut. '
                         'Eine gespeicherte Pause bleibt auch nach einem Neustart bestehen.',
                         'Receiver return is unconfirmed. Check the status again. '
                         'A saved pause persists across restarts.'),
    'receiver_xpad': ('Wähle für Updates und Reparaturen „Fortsetzen“. Warte zum Deinstallieren '
                      'auf den Xbox-Modus oder ziehe den GameSir-Empfänger ab und prüfe den Status erneut.',
                      'Choose Resume before updating or repairing. To uninstall, wait for Xbox mode '
                      'or unplug the GameSir receiver and check the status again.'),
    'receiver_update_failed': ('Die App konnte die Vorbereitung für den nächsten Neustart nicht bestätigen. '
                               'Wähle „Aktualisieren“, um den Status zu prüfen.',
                               'The app could not confirm that the update is scheduled for your next restart. '
                               'Select Refresh to check the status.'),
    'activation_failed': ('Der Treiber konnte nicht gestartet werden. Aktualisiere den Status und prüfe die Reparatur.',
                          'The driver could not start. Refresh the status and check the repair options.'),
    'haptics_setup_failed': ('Zugriff auf Vibration oder Profile fehlt. Wähle „Aktualisieren“ und dann „Reparieren“.',
                             'Vibration or profile access is missing. Select Refresh, then Repair.'),
    'removal_failed': ('Die Entfernung ist unvollständig. Schließe Spiele und Controller-Programme. Aktualisiere dann den Status.',
                       'Removal is incomplete. Close games and controller apps, then refresh.'),
    'authorization_failed': ('Die Systemfreigabe fehlt. Prüfe die Berechtigungen deines Benutzerkontos.',
                             'System authorization is missing. Check your user account permissions.'),
    'host_changed': ('Dein System hat sich seit der Prüfung geändert. Aktualisiere den Status.',
                     'Your system has changed since the last check. Refresh the status.'),
    'invalid_payload': ('Die App oder das Treiberpaket konnte nicht geprüft werden. Lade eine geprüfte Kopie herunter.',
                        'The app or driver package could not be verified. Download a verified copy.'),
    'runtime_conflict': ('Ein anderer Treiber oder ein laufendes Programm verhindert die Einrichtung. '
                         'Schließe Controller-Programme und prüfe den Status erneut.',
                         'Another driver or running app prevents setup. Close controller apps and check again.'),
    'secure_boot': ('Secure Boot benötigt eine passende Modulsignatur. Prüfe die Signaturvorgaben deiner Distribution.',
                    'Secure Boot requires an appropriate module signature. Check your distribution’s signing requirements.'),
    'offline': ('Prüfe deine Internetverbindung. Für die fehlenden Pakete wird ein Download benötigt.',
                'Check your internet connection. Missing packages need to be downloaded.'),
    'unknown_state': ('Der Systemzustand konnte nicht bestimmt werden. Aktualisiere den Status.',
                      'The system state could not be determined. Refresh the status.'),
    'package_database_locked': ('Die Paketverwaltung ist belegt. Aktualisiere den Status, sobald sie frei ist.',
                                'The package manager is busy. Refresh the status when it is available.'),
    'busy': ('Eine andere Aktion läuft. Aktualisiere den Status, sobald sie abgeschlossen ist.',
             'Another operation is in progress. Refresh the status when it has finished.'),
}

STEPS = {
    'authorizing': ('Systemfreigabe abwarten', 'Waiting for authorization'),
    'checking': ('System und Pakete prüfen', 'Checking system and packages'),
    'receiver_handover': ('USB-Empfänger an den neuen Treiber übergeben',
                          'Transferring the USB receiver to the new driver'),
    'receiver_update': ('Die App bereitet das Update für den nächsten Neustart vor',
                        'Preparing the driver update for your next restart'),
    'dependencies': ('Benötigte Pakete installieren', 'Installing required packages'),
    'installing': ('Treiber installieren', 'Installing the driver'),
    'repairing': ('Treiber reparieren', 'Repairing the driver'),
    'building': ('Treiber für den Kernel bauen', 'Building the kernel module'),
    'activating': ('Treiber starten', 'Starting the driver'),
    'verifying': ('Ergebnis prüfen', 'Verifying the result'),
    'removing': ('Treiber entfernen', 'Removing the driver'),
}

RECEIVER = {
    'missing': ('Nicht verbunden', 'Not connected'),
    'waiting': ('Wartet auf Controller', 'Waiting for controller'),
    'connected': ('Erkannt', 'Detected'),
    'unknown': ('Unbekannt', 'Unknown'),
}

ACTIONS = {
    'steam_on': ('Steam Input aktivieren', 'Enable Steam Input'),
    'steam_off': ('Steam Input deaktivieren', 'Disable Steam Input'),
    'gamescope_on': ('Gamescope aktivieren', 'Enable Gamescope'),
    'gamescope_off': ('Gamescope deaktivieren', 'Disable Gamescope'),
    'pause': ('Treiber pausieren', 'Pause driver'),
    'resume': ('Treiber fortsetzen', 'Resume driver'),
    'recover': ('GameSir wieder verbinden', 'Reconnect GameSir'),
    'install': ('Treiber einrichten', 'Set up driver'),
    'repair': ('Reparieren', 'Repair'),
    'remove': ('Deinstallieren', 'Uninstall'),
}

POLL = {'busy': 3000, 'active': 5000, 'ready': 5000, 'missing': 3500, 'waiting': 3500}
LOCKED = frozenset(('checking', 'busy', 'cancelled', 'failed', 'uncertain', 'scheduled', 'restart', 'newer'))
TOKEN = re.compile(r'[A-Za-z0-9._+@:-]{1,160}')


def manager_allows(data, action=''):
    if action == 'recover':
        return isinstance(data.get('manager'), dict) and recoverable(data, data['manager'])
    if 'manager' not in data:
        return True
    manager = data['manager']
    if not isinstance(manager, dict) or manager.get('phase') not in MUTABLE:
        return False
    paused = manager['phase'] == 'paused'
    return (manager.get('paused') is paused and (action != 'resume' or paused)
            and (action != 'pause' or not paused))


def token(value):
    return value if isinstance(value, str) and TOKEN.fullmatch(value) else ''


def _dashboard_plan(data):
    # execute() omits the optional USB diagnostics added by inspect().
    # A nonempty device hint still invalidates the click. The 8K access
    # rule by itself has no bearing on the regular controller.
    return {key: value for key, value in data.items()
            if key != 'eight_rule' and (key not in ('eight', 'unknown_usb') or value)}


def packages(values):
    if not isinstance(values, (tuple, list)) or not all(token(name) for name in values):
        return ''
    return ', '.join(values)


class JobSignals(QObject):
    finished = Signal(object)
    step = Signal(str)


class DesktopJob(QRunnable):
    def __init__(self, controller, action, fingerprint):
        super().__init__()
        self.controller = controller
        self.action = action
        self.fingerprint = fingerprint
        self.pending = None
        self.signals = JobSignals()

    def run(self):
        try:
            if self.action:
                result = self.controller.execute(self.action, self.fingerprint, self.signals.step.emit)
            else:
                result = self.controller.inspect()
            if not isinstance(result, dict) or result.get('state') not in SCREENS:
                raise ValueError('Unrecognized setup state')
        except Exception:
            # Do not log addresses, command output or paths supplied by the backend.
            result = ({'state': 'uncertain'} if self.action else
                      {'state': 'blocked', 'error': 'unknown_state'})
        self.signals.finished.emit(result)


class UpdateSignals(QObject):
    progress = Signal(str, str, str, int)
    finished = Signal(str)


class UpdateJob(QRunnable):
    """No QSettings or GUI objects in the network and file worker."""
    def __init__(self, updater, previous, automatic, manual):
        super().__init__()
        self.updater, self.previous = updater, previous
        self.automatic, self.manual = automatic, manual
        self.cancel = threading.Event()
        self.signals = UpdateSignals()

    def run(self):
        try:
            result = self.updater.run(previous=self.previous, automatic=self.automatic,
                                      manual=self.manual, cancelled=self.cancel.is_set,
                                      progress=self.signals.progress.emit)
        except Exception:
            result = 'failed'
        self.signals.finished.emit(result)


class DesktopModel(QObject):
    changed = Signal()
    reviewChanged = Signal()
    updateChanged = Signal()

    def __init__(self, controller, settings, open_center=None, updater=None):
        super().__init__()
        self.controller, self.settings, self.open_center = controller, settings, open_center
        default = 'en' if QLocale.system().language() == QLocale.Language.English else 'de'
        self.code = choose_language(settings.value('language', None), default)
        self.snapshot = {'state': 'checking'}
        self.job = None
        self.review = ''
        self.step = ''
        self.closed = False
        self.auto_install = False
        self.updater = updater
        self.update_job = None
        self.update_phase = ''
        self.update_version = self.update_driver = ''
        self.update_percent = -1
        self.automatic = settings.value('compact/automatic', True, type=bool)
        self.integration_changed = False
        self.compact = self.eight = None
        self.pool = QThreadPool(self)
        self.pool.setMaxThreadCount(1)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.refresh)

    @Property('QVariantMap', notify=updateChanged)
    def updateView(self):
        return dict(active=bool(self.update_phase), available=self.updater is not None, automatic=self.automatic,
                    phase=self.update_phase, version=self.update_version, driver=self.update_driver,
                    percent=self.update_percent, canSkip=self.update_phase in
                    ('checking', 'downloading', 'verifying', 'failed', 'current', 'offline')
                    and not (self.update_job and self.update_job.cancel.is_set()))

    @Slot(bool)
    def setAutomaticUpdates(self, enabled):
        if self.updater is not None and not self.closed and not self.update_phase:
            self.automatic = enabled
            self.settings.setValue('compact/automatic', enabled)
            self.settings.sync()
            self.updateChanged.emit()

    def start_update(self, manual=None):
        if (self.updater is None or self.closed or self.update_phase or self.job or self.review
                or (self.eight and self.eight.action)
                or (self.compact and self.compact.reserved() and self.compact.dialog != 'updates')):
            return
        self.timer.stop()
        if self.eight and self.eight.visible:
            self.eight.stop()
        if self.compact:
            self.compact.stop_reader()
        self.update_phase = 'checking'
        self.update_version = self.update_driver = ''
        self.update_percent = -1
        self.update_job = UpdateJob(self.updater, self.settings.value('compact/catalog', None),
                                    self.automatic, manual)
        self.update_job.signals.progress.connect(self.update_progress)
        self.update_job.signals.finished.connect(self.update_finished)
        self.updateChanged.emit()
        self.changed.emit()
        self.pool.start(self.update_job)

    @Slot(str, str, str, int)
    def update_progress(self, phase, version, driver, percent):
        if self.update_job and not self.closed:
            self.update_phase, self.update_version, self.update_driver = phase, version, driver
            self.update_percent = percent
            self.updateChanged.emit()

    @Slot(str)
    def update_finished(self, result):
        self.update_job = None
        if self.closed:
            return
        if result == 'launched':
            self.stopPolling()
            QCoreApplication.exit(0)
            return
        if result != 'local':
            # Don't immediately prompt for an older driver after a failed or
            # cancelled application update. Local explicit actions still work.
            self.auto_install = False
        if result not in ('local', 'cancelled'):
            self.update_phase = 'failed'
            self.updateChanged.emit()
            return
        self.resume_local()

    def resume_local(self):
        self.update_phase = ''
        self.updateChanged.emit()
        self.changed.emit()
        self.refresh()

    @Slot()
    def skipUpdate(self):
        if not self.closed and self.updateView['canSkip']:
            if self.update_job:
                self.update_job.cancel.set()
                self.updateChanged.emit()
            else:
                self.resume_local()

    @Slot()
    def stopPolling(self):
        self.closed = True
        if self.update_job:
            self.update_job.cancel.set()
        self.timer.stop()

    def shutdown(self):
        self.stopPolling()
        # Never kill a running package manager or a privileged helper on exit.
        if self.eight:
            self.eight.stop()
        if self.compact:
            self.compact.shutdown()
        self.pool.waitForDone()

    @Property(str, notify=changed)
    def language(self):
        return self.code

    @Property(str, constant=True)
    def releaseStage(self):
        return RELEASE_STAGE

    @Slot(str)
    def setLanguage(self, code):
        if code in ('de', 'en'):
            self.code = code
            self.settings.setValue('language', code)
            self.settings.sync()
            self.changed.emit()

    def reserved(self):
        return bool(self.update_phase or self.eight and self.eight.visible
                    or self.compact and self.compact.reserved())

    def busy(self):
        # A passive dashboard poll is not a transaction. Keep first-run checks,
        # authorizations and an already accepted click exclusive.
        return bool(self.job and (self.job.action or self.job.pending or self.auto_install
                                  or not self.compact or not self.compact.panel()))

    def defer(self, callback, *args):
        """Serialize a single dashboard click behind an inspection, never a write."""
        if not self.job:
            return False
        if not self.busy():
            self.job.pending = (self.compact.connection_epoch, callback, args)
            self.changed.emit()
        return True

    def auxiliary(self, action):
        if (self.closed or self.job or self.review or self.reserved()
                or action not in ACTIONS or action in ('install', 'repair', 'remove')
                or not manager_allows(self.snapshot, action) or action not in self.snapshot.get('actions', ())
                or self.snapshot['state'] in LOCKED | {'blocked', 'repair'}
                or not re.fullmatch('[0-9a-f]{64}', token(self.snapshot.get('fingerprint')))):
            return
        self.begin(action)

    def actions(self):
        data = self.snapshot
        if (self.closed or self.eight and self.eight.visible or data['state'] in LOCKED or not manager_allows(data)
                or direct_pause(data.get('manager', {}))
                or not re.fullmatch('[0-9a-f]{64}', token(data.get('fingerprint')))):
            return ()
        offered = data.get('actions', ())
        if not isinstance(offered, (list, tuple)):
            return ()
        allowed = []
        installed = token(data.get('installed'))
        if 'remove' in offered and installed and packages(data.get('remove')):
            allowed.append('remove')
        if (data['state'] != 'blocked' and token(data.get('version'))
                and (not data.get('dependencies') or packages(data.get('dependencies')))):
            if 'install' in offered and data['state'] in ('available', 'removed') and not data.get('installed'):
                allowed.append('install')
            if 'repair' in offered and installed:
                allowed.append('repair')
        return allowed

    def begin(self, action=''):
        self.timer.stop()
        if action and self.compact:
            self.compact.stop_reader()
        self.step = 'authorizing' if action else ''
        self.job = DesktopJob(self.controller, action, self.snapshot.get('fingerprint', ''))
        self.job.signals.finished.connect(self.receive)
        self.job.signals.step.connect(self.progress)
        self.pool.start(self.job)
        self.changed.emit()

    @Slot()
    def refresh(self):
        if not self.closed and not self.job and not self.review and not self.reserved():
            self.begin()

    @Slot(str)
    def progress(self, step):
        if not self.closed and self.job and self.job.action:
            self.step = step
            self.changed.emit()

    def schedule(self):
        state = self.snapshot['state']
        delay = POLL.get(state)
        if 'manager' in self.snapshot and state not in LOCKED:
            if not manager_allows(self.snapshot):
                delay = 1000
            elif state == 'paused' or direct_pause(self.snapshot['manager']):
                delay = 3500
        if delay and not self.closed and not self.reserved() and not self.job and not self.review:
            self.timer.start(delay)

    @Slot(object)
    def receive(self, result):
        action = self.job.action if self.job else ''
        pending = self.job.pending if self.job and not action else None
        unchanged = pending and _dashboard_plan(self.snapshot) == _dashboard_plan(result)
        if ((action in ('steam_on', 'steam_off', 'gamescope_on', 'gamescope_off')
             or action == 'repair' and self.snapshot.get('upgrade_steam'))
                and result.get('state') in ('active', 'ready', 'missing', 'waiting', 'paused')):
            self.integration_changed = True
        self.job = None
        self.step = ''
        if self.closed:
            return
        # Consume this once, even on a failed or locked initial inspection.
        # Neither status polling nor cancellation/removal may open another prompt.
        first, self.auto_install = self.auto_install, False
        self.snapshot = result
        if self.eight and not action:
            self.eight.offer(result)
        if (first and not action and not result.get('eight') and not self.reserved() and not self.review
                and not result.get('error') and result.get('distribution') in PLATFORMS
                and result.get('version') == TARGET):
            if result['state'] == 'available' and 'install' in self.actions():
                self.request('install')
                return
            # The worker rechecks the exact scope (driver or Steam only) and
            # the installed versions against the one-shot plan fingerprint.
            driver = result['state'] == 'repair' and result.get('installed') in PREDECESSORS
            steam = (result.get('steam_only') is True and result['state'] in MANAGED
                     and result.get('installed') == TARGET and result.get('tmr')
                     and result.get('steam') and result.get('upgrade_steam'))
            if (driver or steam) and result.get('auto_update') is True and 'repair' in self.actions():
                self.begin('repair')
                return
        self.changed.emit()
        # Re-enter the original guarded slot, not the backend. A different
        # plan, a reconnect or a competing operation invalidates the click.
        if unchanged and not self.job and not self.reserved() and self.compact.panel():
            epoch, callback, args = pending
            if epoch == self.compact.connection_epoch:
                callback(*args)
        self.schedule()

    @Slot(str)
    def request(self, action):
        if (self.review or self.reserved() or action not in self.actions()
                or self.defer(self.request, action)):
            return
        if action == 'install':
            # The first page itself displays the complete first-install plan.
            self.begin(action)
        else:
            self.timer.stop()
            self.review = action
            self.changed.emit()
            self.reviewChanged.emit()

    @Slot()
    def confirm(self):
        if not self.job and not self.reserved() and self.review and self.review in self.actions():
            action, self.review = self.review, ''
            self.begin(action)
            self.reviewChanged.emit()

    @Slot()
    def cancel(self):
        if self.review:
            self.review = ''
            self.changed.emit()
            self.reviewChanged.emit()
            self.schedule()

    @Slot()
    def openCenter(self):
        if not self.closed and not self.job and not self.review and self.open_center is not None:
            self.open_center()

    @Property('QVariantMap', notify=changed)
    def view(self):
        data = self.snapshot
        state = data['state']
        allowed = self.actions()
        review = self.review
        working = bool(self.job and self.job.action)
        action = self.job.action if working else review
        language = int(self.code == 'en')

        def tr(de, en):
            return (de, en)[language]

        error = token(data.get('error'))
        title, body = (v[language] for v in SCREENS[state])
        status = 'GameSir G7 Pro'
        note = ''
        warning = state in ('blocked', 'busy', 'failed', 'uncertain', 'restart', 'paused', 'repair', 'newer')
        if error and state not in ('uncertain', 'cancelled', 'restart', 'newer', 'busy'):
            body = ERRORS.get(error, SCREENS[state][1])[language]
        if state == 'uncertain' and error in ERRORS:
            note = ERRORS[error][language]
        if state == 'available':
            status = tr('Bereit zur Einrichtung', 'Ready to set up')
        elif state == 'scheduled':
            note = tr('Du entscheidest, wann du den PC neu startest.', 'You decide when to restart your PC.')
        if review:
            if review == 'remove':
                title = tr('Treiber deinstallieren?', 'Uninstall the driver?')
                body = tr('Die Verbindung zum Controller wird getrennt. Die aufgeführten Pakete werden entfernt. '
                          'Persönliche Einstellungen bleiben erhalten.',
                          'The controller will disconnect. The listed packages will be removed. '
                          'Your personal settings will be kept.')
            else:
                title = tr('Treiber reparieren?', 'Repair the driver?')
                body = tr('Die Reparatur kann den Treiber neu installieren und die Verbindung kurz unterbrechen.',
                          'Repair may reinstall the driver and briefly interrupt the connection.')
            note = tr('Schließe vorher Spiele und Controller-Programme.',
                      'Close games and controller apps before continuing.')
            warning = True
        elif working:
            title = STEPS.get(self.step, ACTIONS[self.job.action])[language]
            status = tr('Vorgang läuft', 'In progress')
            if self.step == 'authorizing':
                body = tr('Bestätige die Freigabe nur im Systemdialog. Die App führt die weiteren Schritte automatisch aus.',
                          'Approve only in the system dialog. The app will complete the remaining steps automatically.')
            elif action == 'recover' and self.step in ('activating', 'verifying'):
                title = tr('GameSir wird verbunden', 'Reconnecting GameSir')
                body = tr('Lass den Empfänger eingesteckt. Die App prüft die Verbindung zum GameSir-Treiber.',
                          'Leave the receiver plugged in. The app is checking the GameSir driver connection.')
            elif action == 'pause' and self.step in ('activating', 'verifying'):
                title = tr('Rückgabe läuft', 'Returning receiver')
                body = tr('Lass den Empfänger eingesteckt. Der Dienst prüft, ob der Xbox-Treiber '
                          'xpad übernimmt. Das kann bis zu 30 Sekunden dauern.',
                          'Keep the receiver plugged in. The service checks whether the Xbox '
                          'driver xpad takes over. This can take up to 30 seconds.')
            elif self.step in ('receiver_update', 'receiver_handover'):
                body = tr('Lass den USB-Empfänger eingesteckt und die App geöffnet.',
                          'Leave the USB receiver plugged in and keep the app open.')
            else:
                body = tr('Das kann einige Minuten dauern. Lass die App geöffnet, bis die Prüfung abgeschlossen ist.',
                          'This may take a few minutes. Keep the app open until verification is complete.')
            warning = False
        elif 'install' in allowed or state == 'available':
            note = tr('Experimenteller Treiber. Schließe vorher Spiele und Controller-Programme. '
                      'Bestätige die Installation im Systemdialog.',
                      'Experimental driver. Close games and controller apps first. Confirm in the system dialog.')

        if self.compact and (review == 'repair' or ('install' in allowed and not working)):
            note = tr('Schließe Spiele und Controller-Programme. Die App kalibriert keine Sticks automatisch.',
                      'Close games and controller apps. The app does not calibrate sticks automatically.')
        steam_only = action == 'repair' and data.get('steam_only')
        if steam_only:
            if review:
                title = tr('Steam-Integration aktualisieren?', 'Update Steam integration?')
            elif self.step == 'repairing':
                title = tr('Steam-Integration aktualisieren', 'Updating Steam integration')
            body = tr('Nur die vorhandene Steam-Integration wird aktualisiert. Der Treiber bleibt unverändert.',
                      'Only the existing Steam integration will be updated. The driver stays unchanged.')
            note = tr('Melde dich danach einmal ab und wieder an.', 'Sign out and back in afterwards.')
        elif action == 'repair' and data.get('upgrade_steam'):
            note = (note + ' ' + tr('Die App aktualisiert auch die vorhandene Steam-Integration.',
                                    'The app also updates your existing Steam integration.')).strip()
        if not steam_only and (action in ('install', 'repair') or 'install' in allowed):
            motors = tr('Apps deines Kontos dürfen künftig Vibrationsmotoren steuern und Controller-Profile lesen und ändern.',
                        'Apps on your account will be able to control vibration motors and read and change controller profiles.')
            note = (note + ' ' + motors).strip()

        unknown = RECEIVER['unknown'][language]
        installed = token(data.get('installed'))
        version = token(data.get('version'))
        upgrading = bool(working and self.job.action == 'repair' and installed and installed != version)
        if upgrading and self.step == 'repairing':
            title = tr('Treiber aktualisieren', 'Updating driver')
        distro = {'cachyos': 'CachyOS', 'garuda': 'Garuda Linux'}.get(token(data.get('distribution')), unknown)
        driver = installed or (tr('Nicht installiert', 'Not installed') if state in ('available', 'removed')
                               else unknown)
        if 'install' in allowed and version:
            driver += '  →  ' + version
        if 'repair' in allowed and installed != version and review != 'remove' and not working:
            if review == 'repair':
                title = tr('Treiber aktualisieren?', 'Update driver?')
                if installed in PREDECESSORS and data.get('auto_update') is True:
                    body = tr('Lass den USB-Empfänger eingesteckt. Bei Bedarf installiert die App das Update erst beim nächsten Neustart.',
                              'Leave the USB receiver plugged in. If needed, the app will install the update on your next restart.')
                else:
                    body = tr('Die Reparatur ersetzt die bisherige Version durch den mitgelieferten Treiber. '
                              'Die Verbindung kann kurz aussetzen.',
                              'Repair will replace the installed version with the bundled driver. '
                              'The controller may briefly disconnect.')
            else:
                title = tr('Update verfügbar', 'Update available')
                body = tr('Die Reparatur aktualisiert auch den Treiber. Du kannst die Änderungen vorher prüfen.',
                          'Repair will also update the driver. You can review the changes first.')
            driver += '  →  ' + version
        facts = [
            {'name': tr('System', 'System'), 'value': distro},
            {'name': tr('USB-Empfänger', 'USB receiver'),
             'value': RECEIVER.get(token(data.get('receiver')), RECEIVER['unknown'])[language]},
            {'name': tr('Treiber', 'Driver'), 'value': driver},
        ]
        if state == 'scheduled':
            facts = [facts[0], {'name': tr('Installiert', 'Installed'), 'value': installed or unknown},
                     {'name': tr('Vorbereitet', 'Scheduled'), 'value': version or unknown}]
        elif working:
            operation = tr('Steam-Integration', 'Steam integration') if steam_only else ACTIONS[action][language]
            facts = [facts[0], {'name': tr('Vorgang', 'Operation'), 'value': operation},
                     {'name': 'Kernel', 'value': token(data.get('kernel')) or unknown}]
        if action == 'remove':
            facts.append({'name': tr('Entfernen', 'Remove'), 'value': '\n'.join(data['remove'])})
        elif (action == 'repair' or 'install' in allowed) and packages(data.get('dependencies')):
            facts.append({'name': tr('Zusätzlich installieren', 'Also install'),
                          'value': packages(data['dependencies'])})
        diagnostics = [tr('Kernel', 'Kernel') + '  ·  ' + (token(data.get('kernel')) or unknown)]
        if version:
            diagnostics.append(tr('Mitgelieferter Treiber', 'Bundled driver') + '  ·  ' + version)
        if error:
            diagnostics.append(tr('Hinweiscode', 'Reference code') + '  ·  ' + error)
            if token(data.get('step')) in STEPS:
                diagnostics.append(STEPS[data['step']][language])
        return {
            'upgrading': upgrading, 'fromVersion': installed, 'toVersion': version,
            'state': state, 'step': self.step, 'busy': self.busy(), 'working': working, 'review': review,
            'warning': warning, 'title': title, 'body': body, 'status': status, 'note': note,
            'facts': facts, 'details': '  ·  '.join(diagnostics),
            'canInstall': 'install' in allowed, 'canRepair': 'repair' in allowed,
            'canRemove': 'remove' in allowed, 'hasCenter': self.open_center is not None,
            'install': ACTIONS['install'][language], 'repair': ACTIONS['repair'][language],
            'remove': ACTIONS['remove'][language],
            'confirm': (tr('Jetzt deinstallieren', 'Uninstall now') if review == 'remove' else
                        tr('Update bestätigen', 'Confirm update') if installed != version or steam_only else
                        tr('Jetzt reparieren', 'Repair now')),
            'cancel': tr('Abbrechen', 'Cancel'), 'refresh': tr('Aktualisieren', 'Refresh'),
            'more': tr('Systemübersicht', 'System overview'),
            'info': tr('Details', 'Details'), 'progress': tr('Wird geprüft …', 'Checking …'),
        }


def create_desktop(controller, settings_file=None, *, open_center=None, compact_factory=None, auto_install=False,
                   updater=None, forwarded=False, eight_factory=None):
    if settings_file is None:
        location = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppConfigLocation)
        settings_file = Path(location) / 'preferences.ini'
    settings = QSettings(str(settings_file), QSettings.Format.IniFormat)
    model = DesktopModel(controller, settings, open_center, updater)
    engine = QQmlApplicationEngine()
    engine.qml_errors = []
    warnings = engine.qml_errors
    engine.warnings.connect(lambda items: warnings.extend(str(item) for item in items[:32 - len(warnings)]))
    engine.desktop_model = model
    if compact_factory:
        model.compact = compact_factory(model)
        engine.rootContext().setContextProperty('compact', model.compact)
        model.auto_install = auto_install
        if eight_factory:
            model.eight = eight_factory(model)
            engine.rootContext().setContextProperty('eightModel', model.eight)
    engine.rootContext().setContextProperty('desktopModel', model)
    engine.load(QUrl.fromLocalFile(str(Path(__file__).with_name('qml') / 'Desktop.qml')))
    if not engine.rootObjects():
        raise RuntimeError('Desktop interface could not be loaded')
    engine.window: QQuickWindow = engine.rootObjects()[0]
    screen = engine.window.screen()
    if screen:
        area = screen.availableGeometry()
        width, height = (938, 604) if compact_factory else (682, 562)
        engine.window.resize(min(width, max(320, area.width() - 48)),
                             min(height, max(360, area.height() - 80)))
    if updater is not None and not forwarded:
        model.start_update()
    else:
        model.timer.start(0)
    return engine
