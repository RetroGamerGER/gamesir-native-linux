# SPDX-License-Identifier: GPL-2.0-only
"""Compact G7 Pro control center and device-free packaged checks."""
from pathlib import Path
import tempfile
import time

from desktop_client import DesktopController, Payload, read_manager_status


def load_payload(base):
    from desktop_pins import LOADER, PAYLOAD
    return Payload(base, PAYLOAD, LOADER)


def run(app, base):
    import os
    from compact_updater import AppUpdater, HANDOFF
    from PySide6.QtCore import QCoreApplication, QEvent
    from main import calibration_factory
    from desktop_ui import create_desktop
    from desktop_inputs import LiveReader, unrecognized_usb
    from desktop_vibration import pulse
    import g7_client
    from compact import CompactModel
    from eight_model import EightModel, inventory

    try:
        payload = load_payload(base)
        calibration = calibration_factory(base, required=True)
        from desktop_tmr import HELPER_FILES
        from tmr_client import load_pins
        if HELPER_FILES != load_pins(base / 'tmr-helper.json'):
            raise ValueError('Companion mismatch')
    except Exception:
        payload = calibration = None

    forwarded = os.environ.pop(HANDOFF, None) == '1'
    updater = AppUpdater(base) if payload is not None else None

    def dashboard(model):
        return CompactModel(model, LiveReader(), calibration, vibrate=pulse,
                            profile_client=g7_client.execute if payload else None,
                            update=updater.check if updater else None)

    controller = DesktopController(payload, status_reader=read_manager_status, usb_reader=unrecognized_usb,
                                   eight_reader=inventory if payload else None)
    engine = create_desktop(controller, compact_factory=dashboard, auto_install=True, updater=updater,
                            forwarded=forwarded, eight_factory=EightModel)
    try:
        if forwarded and (not updater or engine.qml_errors or not updater.accept()):
            return 2
        return app.exec()
    finally:
        engine.desktop_model.shutdown()
        engine.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


def smoke(base):
    """Run both desktop flows in memory. Probe the sealed payload as a desktop user."""
    import os
    from PySide6.QtCore import QCoreApplication, QEvent, QObject
    from PySide6.QtGui import QGuiApplication
    from compact import CompactModel, EMPTY
    from desktop_client import _validate_status, with_manager
    from desktop_plan import TARGET, PREDECESSORS, CORE, PLATFORMS, plan, require_action
    from desktop_tmr import TMR, VERSIONS, HELPER_FILES
    from desktop_ui import create_desktop
    from stick_calibration import Calibration
    from tmr_client import load_pins
    from eight_model import Channel, EightModel
    from eight_access import RULE
    from g7_access import sources
    sources()  # Check the profile worker pins without invoking a helper.
    from desktop_pins import EIGHT_ACCESS, EIGHT_USB
    import hashlib
    if hashlib.sha256(Path(__file__).with_name('eight_access.py').read_bytes()).hexdigest() != EIGHT_ACCESS:
        raise RuntimeError('Invalid packaged 8K access pin')
    if hashlib.sha256(Path(__file__).with_name('eight_usb.py').read_bytes()).hexdigest() != EIGHT_USB:
        raise RuntimeError('Invalid packaged 8K startup pin')
    if b'0927|0928' not in RULE or not Path(__file__).with_name('Deadband-MIT.txt').is_file():
        raise RuntimeError('Missing 8K profiles or notices')
    # Ensure all adapters are included without opening devices or a real session.
    import gamesir_haptics
    import desktop_inputs
    import desktop_vibration
    from g7_family import EDITIONS, EXPERIMENTAL_PIDS, SAME_INSTANCE_PIDS

    os.environ['QT_QPA_PLATFORM'] = 'offscreen'
    app = QGuiApplication([])
    app.setQuitOnLastWindowClosed(False)
    payload = load_payload(base)
    payload.probe()
    if HELPER_FILES != load_pins(base / 'tmr-helper.json'):
        raise RuntimeError('Invalid packaged calibration pins')

    class Synthetic:
        def __init__(self, distro, previous, pid):
            self.calls = []
            self.pulses = []
            self.pid = pid
            initial = {CORE: previous, TMR: VERSIONS[TMR]} if previous else {}
            self.host = dict(distribution=distro, kernel='7.3.9-2-' + distro, inventory=initial, restricted=False)

        def inspect(self):
            installed = CORE in self.host['inventory']
            previous = self.host['inventory'].get(CORE) in PREDECESSORS
            return plan(self.host, {'state': 'ready', 'token': 'simulated', 'receiver': 'connected', 'unit': installed},
                        {'dependencies': [], 'install_error': '', 'remove_error': '', 'helper': installed,
                         'verified_previous': previous, 'remove': [TMR, CORE] if installed else [],
                         'reinstall': not installed or previous, 'token': 'local'})

        def execute(self, action, fingerprint, progress):
            require_action(self.inspect(), action, fingerprint)
            self.calls.append(action)
            progress('verifying')
            self.host['inventory'] = {} if action == 'remove' else {CORE: TARGET, TMR: VERSIONS[TMR]}
            return self.inspect()

        def sample(self):
            return dict(EMPTY, connected=True, pid=self.pid, lx=-.25, ly=.37, battery=82, error='',
                        buttons=['L4'], gyro=[0., 90., 0.])

        def vibrate(self, sample, channel):
            self.pulses.append((sample['pid'], channel))
            return 'ok'

        def close(self):
            pass

    class Session:
        def __init__(self, cancelled):
            self.sample = Calibration().snapshot()

        def call(self, operation, **fields):
            calls.append(operation)
            if operation == 'list':
                return {'targets': [{'pid': int(controller.pid, 16), 'port': '1-1'}]}
            if operation == 'select':
                if fields['target']['pid'] != int(controller.pid, 16):
                    raise RuntimeError('Unexpected calibration target')
                self.sample.update(phase='ready', running=True, canStart=True)
            elif operation == 'prepare':
                self.sample.update(phase='measuring', canStart=False)
            elif operation == 'poll':
                self.sample.update(phase='ready_to_finish', canFinish=True)
            elif operation == 'finish':
                self.sample.update(phase='completed', canFinish=False, running=False)
            else:
                raise RuntimeError('Unexpected calibration command')
            return {'view': dict(self.sample)}

        def close(self):
            pass

    def wait(check, phase):
        deadline = time.monotonic() + 6
        while time.monotonic() < deadline:
            app.processEvents()
            if check():
                return
            time.sleep(.005)
        raise RuntimeError('Desktop self-test timed out at ' + phase)

    with tempfile.TemporaryDirectory() as temp:
        # Exercise the real packaged 8K panel without accessing USB or system rules.
        class Eight(Synthetic):
            def inspect(self):
                return dict(super().inspect(), eight=device)

            def profile(self):
                return 1

            def read(self, bank, addr, width):
                if bank == 1 and addr in (0x399, 0x3bd, 0x359, 0x379):
                    return bytes.fromhex('03e8')
                if bank == 1 and addr == 46:
                    return bytes([2])
                return bytes(width)

            @staticmethod
            def installed():
                return False

            @staticmethod
            def usb_status():
                return 'missing'

        for distro, pid, kind in ((d, p, k) for d in PLATFORMS
                                  for p, k in (('0927', 'wired'), ('0928', 'receiver'))):
            device = dict(pid=pid, kind=kind, port='2-1', instance='simulated', name='Phantom Blade Zero')
            fake = Eight(distro, None, pid)
            fake.info = device
            channel = Channel(lambda: device, lambda info: fake, fake)
            engine = create_desktop(fake, Path(temp) / 'preview.ini', auto_install=True,
                                    compact_factory=lambda setup: CompactModel(setup, fake, None),
                                    eight_factory=lambda setup: EightModel(setup, channel))
            model = engine.desktop_model
            try:
                wait(lambda: model.eight.visible, '8K identification')
                model.eight.reload()
                wait(lambda: model.eight.view['connected'], '8K live preview')
                if (not model.eight.view['canSave'] or model.eight.settings.get('rate') != 1000
                        or not model.eight.view['canSetup'] or fake.calls or engine.qml_errors
                        or not engine.window.findChild(QObject, 'eightDashboard')
                        or engine.window.grabWindow().isNull()):
                    raise RuntimeError('Invalid packaged 8K preview')
            finally:
                model.shutdown()
                engine.window.close()
                engine.deleteLater()
                QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        # All native editions share the same explicit calibration and motor actions.
        cases = [(None, pid) for pid in EDITIONS]
        cases.extend((previous, '109c') for previous in PREDECESSORS)
        cases.extend((PREDECESSORS[-1], pid) for pid in EDITIONS if pid != '109c')
        for distro, (previous, pid) in ((d, case) for d in PLATFORMS for case in cases):
            controller = Synthetic(distro, previous, pid)
            calls = []
            first = 'repair' if previous else 'install'
            engine = create_desktop(controller, Path(temp) / (distro + '.ini'), auto_install=True,
                                    compact_factory=lambda model: CompactModel(model, controller, Session,
                                                                                vibrate=controller.vibrate))
            model = engine.desktop_model
            panel = model.compact
            bridge = panel.calibration
            try:
                wait(lambda: not model.job and panel.view['canCalibrate'], 'first install')
                if (controller.calls != [first] or calls or panel.view['lx'] != -.25
                        or panel.view['edition'] != EDITIONS[pid]
                        or panel.view['experimental'] != (pid in EXPERIMENTAL_PIDS)
                        or model.snapshot['installed'] != TARGET):
                    raise RuntimeError('Unexpected initial state')
                if (not engine.window.findChild(QObject, 'compactInputs')
                        or panel.profiles.view['tools'].get('sticks') != 'calibrate'
                        or engine.window.grabWindow().isNull()):
                    raise RuntimeError('Dashboard missing')
                if previous == PREDECESSORS[-1]:
                    returns = [('paused', 'xpad', pid, 'xpad')]
                    if pid in ('109c', '106b'):
                        returns.extend((
                            ('blocked', 'recoverable', pid, 'gs_native'),
                            ('blocked', 'native', pid, 'gs_native'), ('blocked', 'failed', pid, 'xpad'),
                            ('paused', 'absent', '', ''), ('paused', 'native', pid, 'free'),
                            ('paused', 'stock', '100a', 'xpad')))
                    for phase, result, observed, owner in returns:
                        data = dict(schema=2, daemon=123, stamp=1000, pid=observed, driver=owner, phase=phase,
                                    paused=True, remaining=0, return_state=result)
                        manager = _validate_status(data, {'MainPID': '123'}, 2000)
                        model.receive(with_manager(controller.inspect(), manager))
                        app.processEvents()
                        view = panel.view
                        if (view['returnState'] != result or view['managerPhase'] != phase
                                or view['checkOnly'] != (phase == 'blocked') or not view['hint']
                                or view['canPause'] != (phase == 'paused') or view['connected']
                                or result == 'xpad' and (view['canTest'] or view['canCalibrate']
                                    or view['canVibrate'] or f'{pid} · xpad' not in view['receiverDetail']
                                    or model.view['canRemove'] != (pid in SAME_INSTANCE_PIDS))
                                or view['canRecover'] != (result == 'recoverable')
                                or engine.window.findChild(QObject, 'compactRecover').isVisible() != view['canRecover']
                                or controller.calls != [first] or engine.qml_errors):
                            raise RuntimeError('Unexpected packaged return status ' + result)
                    for phase, paused, owner in (('receiver_wait', False, 'gs_native'),
                                                 ('returning', True, 'gs_native'),
                                                 ('blocked', True, 'xpad'), ('paused', True, ''),
                                                 ('unknown', False, ''), ('active', False, 'gs_native')):
                        data = dict(schema=1, daemon=123, stamp=1000, pid=pid if owner else '',
                                    driver=owner, phase=phase, paused=paused, remaining=0)
                        manager = _validate_status(data, {'MainPID': '123'}, 2000)
                        model.receive(with_manager(controller.inspect(), manager))
                        app.processEvents()
                        view = panel.view
                        if (view['managerPhase'] != phase or view['paused'] != (phase == 'paused')
                                or view['checkOnly'] != (phase in ('returning', 'blocked', 'unknown'))
                                or (phase == 'blocked' and (model.snapshot['actions']
                                    or f'{pid} · xpad' not in view['receiverDetail']))
                                or (phase != 'active' and (view['canTest'] or view['canCalibrate']
                                    or view['canVibrate'])) or controller.calls != [first] or engine.qml_errors):
                            raise RuntimeError('Unexpected packaged receiver status ' + phase)
                    wait(lambda: panel.view['canCalibrate'], 'active after simulated status sequence')
                if not previous:
                    panel.action('gyro')
                    wait(lambda: len(panel.gyroAxes) == 9 and panel.gyroAxes[6] > .01, 'gyro rotation')
                    cube = engine.window.findChild(QObject, 'gyroCube')
                    if not cube or not cube.isVisible() or engine.window.grabWindow().isNull():
                        raise RuntimeError('Gyro cube missing')
                    panel.centerGyro()
                    if panel.gyroAxes[6] != 0:
                        raise RuntimeError('Gyro center failed')
                    engine.window.findChild(QObject, 'compactDialog').close()
                    wait(lambda: not panel.reserved() and not panel.gyroAxes, 'gyro cleanup')
                panel.action('calibrate')
                wait(lambda: bridge.view['phase'] == 'selecting', 'calibration selection')
                model.request('remove')
                if model.review:
                    raise RuntimeError('Overlapping calibration and package actions')
                bridge.select(0)
                wait(lambda: bridge.view['canStart'], 'start')
                bridge.start()
                wait(lambda: bridge.view['canFinish'], 'readiness')
                bridge.finish()
                wait(lambda: not bridge.inUse and bridge.view['phase'] == 'completed', 'finish')
                if calls.count('prepare') != 1 or calls.count('finish') != 1:
                    raise RuntimeError('Repeated calibration')
                popup = engine.window.findChild(QObject, 'calibrationDialog')
                if not popup or not popup.property('visible') or engine.qml_errors:
                    raise RuntimeError('Calibration interface: ' + str(engine.qml_errors[:6]))
                popup.close()
                wait(lambda: not panel.reserved(), 'cleanup')
                wait(lambda: panel.view['canVibrate'], 'vibration available')
                if pid == '106b' and 'Dragon’s Dogma 2' not in panel.view['hint']:
                    raise RuntimeError('Missing DD2 hardware test notice')
                if pid == '0924' and ('Sunset BLVD' not in panel.view['hint'] or not panel.view['hasM1']):
                    raise RuntimeError('Missing Sunset BLVD controls')
                panel.action('vibration')
                for channel in range(4):
                    panel.motor(channel)
                    wait(lambda: not panel.task and panel.result == 'ok', 'simulated motor pulse')
                if controller.pulses != [(pid, channel) for channel in range(4)]:
                    raise RuntimeError('Unexpected motor request')
                engine.window.findChild(QObject, 'compactDialog').close()
                wait(lambda: not panel.reserved(), 'vibration cleanup')
                for action in ('repair', 'remove'):
                    model.request(action)
                    if model.review != action:
                        raise RuntimeError('Missing confirmation')
                    model.confirm()
                    wait(lambda: not model.job, action)
                if controller.calls != [first, 'repair', 'remove'] or model.snapshot['installed']:
                    raise RuntimeError('Invalid packaged desktop transaction sequence')
            finally:
                model.shutdown()
                engine.window.close()
                engine.deleteLater()
                QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    print(f'PASS: 8K preview without package actions, CachyOS and Garuda auto-install, upgrades from {PREDECESSORS} to {TARGET}, '
          'receiver status and pause, native/failed/absent/stock return, explicit recovery button, '
          f'live sticks, calibration and vibration on all {len(EDITIONS)} G7 Pro receivers, repair and removal '
          '(synthetic), isolated payload probe, 0 system changes')
    return 0
