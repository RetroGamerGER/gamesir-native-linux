#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Create an offline source archive or unprivileged DESTDIR. Never install/load."""
import argparse
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import tarfile

ROOT = Path(__file__).resolve().parents[1]
SYSTEM_ROOTS = ('/usr', '/etc', '/var', '/opt', '/bin', '/sbin', '/lib', '/lib64',
                '/boot', '/dev', '/proc', '/sys', '/run')
LICENSE_FILES = ('COPYING', 'LICENSES/exceptions/Linux-syscall-note')
ALPM_HOOKS = ('60-gamesir-native-release.hook', '60-gamesir-native-upgrade.hook',
              '99-gamesir-native-first-install.hook')
DKMS_SOURCE_FILES = (
    'kernel/gs8_motion.c', 'experimental/gs8_motion/gs8_motion.c',
    'experimental/gs8_motion/gs8_motion.h', 'experimental/gs8_motion/gs8_feed.h',
    'experimental/gs8_motion/gs8_hid.h',
    'kernel/Kbuild', 'kernel/gs_native_usb.c', 'kernel/gs_hid.c', 'kernel/gs_hid.h',
    'kernel/gs_protocol.c', 'kernel/gs_sensor.c', 'kernel/gs_runtime.c', 'kernel/gs_startup.c',
    'src/gs_protocol.c', 'src/gs_protocol.h', 'src/gs_g7_receivers.h', 'src/gs_sensor.c', 'src/gs_sensor.h',
    'src/gs_runtime.c', 'src/gs_runtime.h', 'src/gs_startup.c', 'src/gs_startup.h',
    'src/gs_tmr.h', 'include/uapi/gs_native.h',
)
MOTION_FILES = {
    'manage.py': 'usr/lib/gamesir-native/gs8_manage.py',
    'gamesir-8k-motion@.service': 'usr/lib/systemd/system/gamesir-8k-motion@.service',
    '70-gamesir-8k-motion.rules': 'usr/lib/udev/rules.d/70-gamesir-8k-motion.rules',
}
PROFILE_FILES = ('g7_protocol.py', 'g7_fields.py')
PROFILE_MODULES = ('profile_native.py', 'profile_service.py')
NOTICE = 'tools/control_center/Deadband-MIT.txt'
DOCUMENT_FILES = (
    'docs/G7_PRO_SETTINGS.md', 'docs/G7_PRO_8K.md',
    'README.md', 'README.de.md', 'AGENTS.md', 'docs/COMPACT_UPDATES.md', 'docs/COMPACT_REBUILD.md',
    'MAINTENANCE.md', 'docs/RELEASE_ALPHA_1.md', 'docs/SHOWCASE.md',
    'docs/RELEASE_ALPHA_4.md', 'docs/RELEASE_ALPHA_3.md',
    'docs/images/gamesir-alpha3-dashboard.png', 'docs/images/gamesir-alpha3-gyro.png',
    'docs/images/gamesir-alpha3-sticks.png', 'docs/images/gamesir-alpha3-inputs.png',
    'docs/RELEASE_ALPHA_2.md', 'docs/COMPACT_ALPHA37.md',
    'docs/images/gamesir-alpha2-dashboard.png', 'docs/images/gamesir-alpha2-gyro.png',
    'docs/images/gamesir-alpha2-sticks.png', 'docs/images/gamesir-alpha2-inputs.png',
    'docs/images/gamesir-alpha1-dashboard.png', 'docs/images/gamesir-alpha1-gyro.png',
    'docs/images/gamesir-alpha1-calibration.png', 'docs/images/gamesir-alpha1-inputs.png',
    'docs/CONTROL_CENTER_TMR_PERMISSION.md',
    'docs/CONTROL_CENTER_NORMAL_CALIBRATION.md',
    'docs/TMR_SETUP.md', 'docs/RELEASE_PRE_ALPHA_4.md', 'docs/CONTROL_CENTER_ALPHA2_RELEASE.md',
    'docs/TMR_DISPLAY_POLLING_FIX.md',
    'docs/evidence/TMR_DISPLAY_POLLING_20261022.json',
    'docs/evidence/TMR_DISPLAY_UPDATE_20261022.json',
    'docs/evidence/TMR_FIRST_LIVE_CALIBRATION_20261022.json',
    'docs/evidence/TMR_ZZZ_CALIBRATION_20261022.json',
    'docs/evidence/CONTROL_CENTER_TMR_PERMISSION_20261022.json',
    'docs/evidence/TMR_MAINRIG_INSTALL_20261022.json',
    'docs/evidence/TMR_MAINRIG_ACTIVATION_20261022.json',
    'docs/images/control-center.png',
    'docs/LICENSING.md',
    'docs/INSTALLATION.md', 'docs/RELEASE_AUDIT.md', 'docs/PUBLIC_RELEASE_CHECK.md',
    'tools/offline/docs/source-map.json',
    'docs/ALPHA_INSTALLATION.md', 'docs/ALPHA_RUNTIME.md', 'docs/106B_RETURN_COMPARISON.md',
    'docs/ALPHA_INSTALL_AUDIT.md',
    'docs/MANAGER_CONFLICT_FIX.md',
    'docs/MANAGER_RECONNECT_FIX.md',
    'docs/STANDALONE_STARTUP.md',
    'docs/ACQUISITION_AUTOPROBE_FIX.md',
    'docs/REVISION13_FIRST_START.md', 'docs/DUALSENSE_STARTUP_GAMESCOPE.md',
    'docs/RECEIVER_WAIT_KERNEL.md', 'docs/RECEIVER_WAIT_UPDATE.md',
    'docs/RELEASE_PRE_ALPHA_5.md', 'docs/RELEASE_PRE_ALPHA_6.md',
    'docs/evidence/PRE_ALPHA6_PUBLICATION_20261221.json',
    'docs/RELEASE_PRE_ALPHA_3.md', 'docs/FUNCTIONAL_INTEGRATION_AUDIT.md',
    'docs/evidence/RECEIVER_WAIT_INSTALL_20261020.json',
    'docs/evidence/RECEIVER_WAIT_CHECK_20261020.json',
    'docs/evidence/RECEIVER_WAIT_LATE_ON_20261020.json',
    'docs/evidence/RECEIVER_WAIT_OFFLINE_20261020.json',
    'docs/RF_PID_TRANSITION_COMPARISON.md',
    'docs/evidence/RF_PID_TRANSITIONS_20261020.json',
    'docs/RF_LINK_CONNECTION_WITNESS.md', 'docs/STARTUP_TIMELINE_PROTOTYPE.md',
    'docs/evidence/RF_LINK_100A_RETURN_ATTEMPT_20261020.json',
    'docs/evidence/RF_LINK_WITNESS_20261020.json',
    'docs/evidence/XPAD_START_QUERY_REVIEW_20261019.json',
    'docs/BOOTSTRAP_CACHYOS_FIX.md',
    'docs/evidence/CACHYOS_BOOTSTRAP_20261015.json',
    'docs/DUALSENSE_SENSOR_COMPARISON.md',
    'docs/SDL_EDEN_GYRO.md', 'docs/sdl-eden-gyro-validation.json',
    'docs/ZZZ_GYRO_EXTENSION.md', 'docs/evidence/ZZZ_GYRO_OFFLINE_20261021.json',
    'docs/STEAM_ACCEL_EXTENSION.md', 'docs/steam-accel-extension-validation.json',
    'docs/evidence/STEAM_ACCEL_INSTALL_20261019.json',
    'docs/evidence/STEAM_ACCEL_ACTIVATION_20261019.json',
    'docs/steam-accel-held-pose-evidence.json', 'docs/STEAM_GYRO_DOWNSTREAM.md',
    'docs/steam-gyro-downstream-offline.json', 'docs/steam-gyro-notification-gates-offline.json',
    'docs/steam-gyro-observation-live-001.json', 'docs/STEAM_GYRO_FEASIBILITY.md',
    'docs/STEAM_GYRO_HOTPLUG.md', 'docs/steam-gyro-hotplug-offline.json',
    'docs/STEAM_GUIDE_GYRO.md', 'docs/steam-guide-gyro-offline.json',
    'docs/steam-gyro-ssh-offline.json',
    'docs/gamescope-identity-offline.json',
    'docs/input-publication-offline.json',
    'docs/evidence/INPUT_PUBLICATION_INSTALL_20261019.json',
    'docs/EXPERIMENTAL_GYRO_TEST.md', 'docs/experimental-gyro-validation.json',
    'docs/COHERENT_IMU_CALIBRATION.md', 'docs/coherent-imu-validation.json',
    'docs/COHERENT_IMU_UPDATE.md', 'docs/evidence/COHERENT_IMU_INSTALL_20261016.json',
    'docs/GYRO_AXIS_TEST.md', 'docs/IIO_SCAN_SELECTION_FIX.md',
    'docs/experimental-gyro-live-001.json',
    'docs/experimental-gyro-live-002.json',
    'docs/GAMESIR_NEXUS_RESEARCH.md', 'docs/NEXUS_SENSOR_DATAFLOW.md',
    'docs/NEXUS_MAINTENANCE_RESEARCH.md',
    'docs/evidence/NEXUS_MAINTENANCE_20261021.json',
    'docs/NEXUS_STICK_CALIBRATION_FLOW.md',
    'docs/NEXUS_STICK_FIRMWARE.md',
    'docs/evidence/NEXUS_STICK_FIRMWARE_20261021.json',
    'docs/NEXUS_STICK_STORAGE.md',
    'docs/evidence/NEXUS_STICK_STORAGE_20261021.json',
    'docs/evidence/NEXUS_STICK_FLOW_20261021.json',
    'docs/DESKTOP_SETUP.md', 'docs/evidence/PRE_ALPHA4_PUBLICATION_20261022.json',
    'docs/ROADMAP.md', 'docs/CONTROL_CENTER.md', 'docs/CONTROL_CENTER_APPIMAGE.md',
    'docs/CONTROL_CENTER_STICK_CALIBRATION.md',
    'docs/CONTROL_CENTER_CALIBRATION_ADAPTER.md',
    'docs/TMR_NATIVE_INTERFACE.md',
    'docs/TMR_USB_FRAMING.md',
    'docs/evidence/TMR_USB_FRAMING_20261022.json',
    'docs/evidence/TMR_NATIVE_INTERFACE_20261022.json',
    'docs/evidence/ZZZ_GYRO_ACCEPTANCE_20261021.json',
    'docs/evidence/ZZZ_GYRO_INSTALLATION_20261021.json',
    'docs/CONTROL_CENTER_AUTHORIZATION.md',
    'docs/CONTROL_CENTER_PACKAGES.md',
    'docs/CONTROL_CENTER_DEPLOYMENT_REVIEW.md',
    'docs/CONTROL_CENTER_APPIMAGE_PACKAGES.md',
    'docs/CONTROL_CENTER_FIRST_RUN.md',
    'docs/CONTROL_CENTER_GITHUB_PACKAGES.md', 'docs/RELEASE_PACKAGE_SCHEMA.md',
    'docs/CONTROL_CENTER_DISTRIBUTION.md',
    'docs/CONTROL_CENTER_RELEASE_UPDATES.md',
    'docs/evidence/CONTROL_CENTER_SIGNED_UPDATES_20261021.json',
    'docs/SDL-SENSOR-ERGEBNIS.rst', 'docs/SDL-SKALIERUNG-UND-ACHSEN.rst',
    'docs/imu-calibration-analysis.json', 'docs/sdl-source-manifest.json',
    'docs/ARCHITECTURE.md', 'docs/G7_PRO_VARIANTS.md', 'docs/FOUR_MOTOR_KERNEL.md',
    'docs/GIT_SETUP_VALIDATION.md', 'docs/HAPTICS_API.md',
    'docs/TRIGGER_BRIDGE.md', 'docs/TRIGGER_BRIDGE_PROVENANCE.md',
    'docs/STEAM_PROTON_TRIGGER_BRIDGE.md',
    'docs/HARDWARE_TEST_001.md', 'docs/HARDWARE_TEST_002.md',
    'docs/HARDWARE_TEST_002_OFFLINE_CHECK.md', 'docs/HARDWARE_TEST_002_PROGRESS.md',
    'docs/HARDWARE_TEST_003.md', 'docs/HARDWARE_TEST_PLAN.md',
    'docs/KERNEL_PROTOTYPE.md', 'docs/MOTOR_COMPARISON_PLAN.md',
    'docs/MOTOR_COMPARISON_RESULTS.md', 'docs/NATIVE_INSTALLATION_READINESS.md',
    'docs/NATIVE_MOTOR_COMPARISON.md', 'docs/NATIVE_MOTOR_COMPARISON_RESULTS.md',
    'docs/NATIVE_STARTUP_KERNEL.md', 'docs/NATIVE_STARTUP_OFFLINE.md',
    'docs/PROJECT_STATE.md', 'docs/PROJECT_STRUCTURE.md', 'docs/PROTOCOL.md',
    'docs/SDL_EXTRA_BUTTONS.md', 'docs/STEAM_PROTON_BUTTONS.md',
    'docs/STEAM_ELITE_PADDLES.md', 'docs/STEAM_INTEGRATION.md', 'docs/STEAM_GAMESCOPE.md',
    'docs/SYSTEM_FREEZE_20261014.md',
    'docs/FF_LIFETIME_FIX.md', 'docs/TESTING.md',
    'docs/sdl-sensor-calibration.json',
)


def version(root=ROOT):
    value = (root / 'packaging/VERSION').read_text().strip()
    if not re.fullmatch(r'[0-9]+(?:\.[0-9A-Za-z]+)+', value):
        raise ValueError('Invalid package version')
    return value


def source_files(root=ROOT):
    """Explicit allowlist; never sweep captures, build outputs or local settings."""
    paths = [NOTICE, *(f'tools/control_center/{name}' for name in PROFILE_FILES),
             *(f'tools/service/{name}' for name in PROFILE_MODULES),
             *DOCUMENT_FILES, *LICENSE_FILES, *DKMS_SOURCE_FILES,
             *(f'experimental/gs8_motion/{name}' for name in MOTION_FILES),
             'scripts/package_alpha.py', 'scripts/kernel_toolchain.py',
             'tools/native/gsnative-ctl.c',
             'tools/service/gamesir_native.py', 'tools/service/haptics_broker.py',
             'tools/service/g7_family.py', 'tools/service/tmr_maintenance.py', 'tools/service/tmr_native.py',
             'tools/service/input_readiness.py', 'tools/sdl/input_pair_readiness.py',
             'tools/haptics/gamesir_haptics.py', 'tools/sdl/gamesir_mapping.py']
    packaging = ('VERSION', 'dkms.conf.in', 'prepare_remove.py', 'activate_first_install.py',
                 'bin/gamesir-native', 'systemd/gamesir-native.service',
                 'sysusers/gamesir-native.conf', 'udev/70-gamesir-native-sensors.rules',
                 'modprobe.d/91-gamesir-native-receiver-wait.conf', 'arch/PKGBUILD.in',
                 *(f'arch/{name}' for name in ALPM_HOOKS))
    paths.extend(f'packaging/{name}' for name in packaging)
    unique = sorted(set(paths))
    for path in unique:
        item = root / path
        if item.is_symlink() or not item.is_file():
            raise ValueError(f'Required regular source missing: {path}')
    return unique


def real_effective_uid():
    # makepkg's fakeroot intentionally reports euid 0 via libc. The kernel
    # process record distinguishes it from an actual privileged build.
    for line in Path('/proc/self/status').read_text().splitlines():
        if line.startswith('Uid:'):
            fields = line.split()[1:]
            if len(fields) == 4 and all(field.isdecimal() for field in fields):
                return int(fields[1])
    raise ValueError('Cannot verify unprivileged packaging process')


def safe_destination(path):
    if real_effective_uid() == 0:
        raise ValueError('Packaging runs unprivileged; no root build or live installation')
    path = Path(path).resolve()
    if path == Path('/') or any(path == Path(p) or Path(p) in path.parents for p in SYSTEM_ROOTS):
        raise ValueError('System destinations are forbidden; use an offline staging directory')
    if path.exists() and (not path.is_dir() or any(path.iterdir())):
        raise ValueError('Destination must be absent or empty; existing files are preserved')
    return path


def source_archive(dest, root=ROOT):
    dest = safe_destination(dest)
    files = source_files(root)
    ver = version(root)
    epoch = int(os.environ.get('SOURCE_DATE_EPOCH', '0'))
    if epoch < 0:
        raise ValueError('SOURCE_DATE_EPOCH must not be negative')
    stream = io.BytesIO()
    with gzip.GzipFile(filename='', mode='wb', fileobj=stream, mtime=epoch) as zipped:
        with tarfile.open(fileobj=zipped, mode='w', format=tarfile.PAX_FORMAT) as archive:
            for path in files:
                data = (root / path).read_bytes()
                info = tarfile.TarInfo(f'gamesir-native-{ver}/{path}')
                info.size, info.mtime, info.mode = len(data), epoch, 0o644
                info.uid = info.gid = 0
                info.uname = info.gname = 'root'
                archive.addfile(info, io.BytesIO(data))
    data = stream.getvalue()
    digest = hashlib.sha256(data).hexdigest()
    pkgbuild = (root / 'packaging/arch/PKGBUILD.in').read_text().replace(
        '@VERSION@', ver).replace('@SOURCE_SHA256@', digest)
    dest.mkdir(parents=True, exist_ok=True)
    name = f'gamesir-native-{ver}.tar.gz'
    (dest / name).write_bytes(data)
    (dest / 'PKGBUILD').write_text(pkgbuild)
    (dest / 'SHA256SUMS').write_text(
        f'{digest}  {name}\n{hashlib.sha256(pkgbuild.encode()).hexdigest()}  PKGBUILD\n')
    return {'version': ver, 'archive': str(dest / name), 'sha256': digest,
            'source_files': len(files), 'installed': False}


def stage(dest, client, root=ROOT):
    dest = safe_destination(dest)
    ver = version(root)
    source_files(root)  # Validate the complete input before creating output.
    client = Path(client).resolve()
    if not client.is_file() or client.read_bytes()[:4] != b'\x7fELF':
        raise ValueError('Expected the locally built ELF gsnative-ctl')
    dest.mkdir(parents=True, exist_ok=True)

    def copy(source, target, mode=0o644):
        out = dest / target
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, out)
        out.chmod(mode)

    source_prefix = f'usr/src/gamesir-native-{ver}'
    for relative in source_files(root):
        if (relative in DKMS_SOURCE_FILES or
                relative == 'scripts/kernel_toolchain.py' or relative in LICENSE_FILES):
            copy(root / relative, f'{source_prefix}/{relative}')
    dkms = dest / source_prefix / 'dkms.conf'
    dkms.write_text((root / 'packaging/dkms.conf.in').read_text().replace('@VERSION@', ver))
    copy(client, 'usr/lib/gamesir-native/gsnative-ctl', 0o755)
    copy(root / 'tools/service/gamesir_native.py', 'usr/lib/gamesir-native/gamesir_native.py')
    for name in ('g7_family.py', 'tmr_maintenance.py', 'tmr_native.py', *PROFILE_MODULES):
        copy(root / 'tools/service' / name, 'usr/lib/gamesir-native/' + name)
    for name in PROFILE_FILES:
        copy(root / 'tools/control_center' / name, 'usr/lib/gamesir-native/' + name)
    copy(root / NOTICE, 'usr/share/licenses/gamesir-native-dkms/Deadband-MIT.txt')
    copy(root / NOTICE, 'usr/share/doc/gamesir-native/' + NOTICE)
    copy(root / 'tools/service/haptics_broker.py', 'usr/lib/gamesir-native/haptics_broker.py')
    copy(root / 'tools/service/input_readiness.py', 'usr/lib/gamesir-native/input_readiness.py')
    copy(root / 'tools/sdl/input_pair_readiness.py', 'usr/lib/gamesir-native/input_pair_readiness.py')
    copy(root / 'tools/haptics/gamesir_haptics.py', 'usr/lib/gamesir-native/gamesir_haptics.py')
    copy(root / 'tools/sdl/gamesir_mapping.py', 'usr/lib/gamesir-native/gamesir_mapping.py')
    copy(root / 'packaging/prepare_remove.py', 'usr/lib/gamesir-native/prepare_remove.py')
    activation = dest / 'usr/lib/gamesir-native/activate_first_install.py'
    activation.write_text((root / 'packaging/activate_first_install.py').read_text().replace(
        '@VERSION@', ver))
    activation.chmod(0o644)
    copy(root / 'packaging/bin/gamesir-native', 'usr/bin/gamesir-native', 0o755)
    copy(root / 'packaging/systemd/gamesir-native.service',
         'usr/lib/systemd/system/gamesir-native.service')
    for name, target in MOTION_FILES.items():
        copy(root / 'experimental/gs8_motion' / name, target)
    copy(root / 'packaging/sysusers/gamesir-native.conf',
         'usr/lib/sysusers.d/gamesir-native.conf')
    copy(root / 'packaging/modprobe.d/91-gamesir-native-receiver-wait.conf',
         'usr/lib/modprobe.d/91-gamesir-native-receiver-wait.conf')
    copy(root / 'packaging/udev/70-gamesir-native-sensors.rules',
         'usr/lib/udev/rules.d/70-gamesir-native-sensors.rules')
    for name in ALPM_HOOKS:
        copy(root / 'packaging/arch' / name, f'usr/share/libalpm/hooks/{name}')
    for doc in DOCUMENT_FILES:
        copy(root / doc, f'usr/share/doc/gamesir-native/{doc}')
    # Retain the source-relative paths for license links in the documentation
    # and DKMS tree; Arch's standard license directory also carries both texts.
    for relative in LICENSE_FILES:
        copy(root / relative, f'usr/share/doc/gamesir-native/{relative}')
        copy(root / relative,
             f'usr/share/licenses/gamesir-native-dkms/{Path(relative).name}')
    return {'version': ver, 'staged': str(dest),
            'files': sum(p.is_file() for p in dest.rglob('*')), 'installed': False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='action', required=True)
    archive = sub.add_parser('source')
    archive.add_argument('--dest', required=True)
    staged = sub.add_parser('stage')
    staged.add_argument('--dest', required=True)
    staged.add_argument('--client', default=str(ROOT / 'build/gsnative-ctl'))
    args = parser.parse_args()
    result = source_archive(args.dest) if args.action == 'source' else stage(args.dest, args.client)
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
