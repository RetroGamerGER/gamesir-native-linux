# SPDX-License-Identifier: GPL-2.0-only
"""Pinned local desktop components and passive calibration prerequisites.

The option enables the maintenance interface on normal module load only.
Opening a controller and starting calibration belong to the separate,
explicitly authorized calibration flow.
"""
import hashlib
import os
from pathlib import Path

from artifacts import BackendError
from package_host import protected, read


TMR = 'gamesir-native-tmr-helper'
STEAM = 'gamesir-native-steam'
GAMESCOPE = 'gamesir-native-steam-gamescope'
ARCHIVES = {
    'tmr.pkg.tar.gz': (TMR, '0.1.0.alpha1-7', 21280,
                       '3b935a2c46d62fc5edda08af4316bf5b6104a534bd155b294b2dfa0783ba87e0'),
    'steam.pkg.tar.zst': (STEAM, '0.1.0.alpha3-2', 22627,
                          'ba8156fd3c84015734e442f626a1968f12c51473e3b969f4cd12b65ff46139a1'),
    'gamescope.pkg.tar.zst': (GAMESCOPE, '0.1.0.alpha1-1', 41295,
                              '33a77a04c46c74220e42a5c84e777c4f3316fdf53f61387f0fde3d019b9f3058'),
}
VERSIONS = {row[0]: row[1] for row in ARCHIVES.values()}
INTEGRATIONS = {'steam_on': STEAM, 'steam_off': STEAM,
                'gamescope_on': GAMESCOPE, 'gamescope_off': GAMESCOPE}
CONFIG = Path('/usr/lib/modprobe.d/92-gamesir-native-tmr.conf')
OPTION = 'options gs_native experimental_tmr=1'
OVERRIDES = tuple(Path(base, 'modprobe.d', CONFIG.name) for base in ('/etc', '/run', '/usr/local/lib'))
HELPER_FILES = {
    '/usr/lib/gamesir-control-center/tmr-maintenance/calibration_controller.py':
        '597beb7a4b24354a33953fe4017d2b2612ba08821ae03dc7f63b32f7aaa31fec',
    '/usr/lib/gamesir-control-center/tmr-maintenance/calibration_protocol.py':
        '0f44ffa3ab10ec421977b4ced29478e6dc697888776f8cdcab3931d3bc47ca14',
    '/usr/lib/gamesir-control-center/tmr-maintenance/execute':
        '7c1e41630ccf76643395973b2735d62965683be39d5a53bb25742547e3a86a26',
    '/usr/lib/gamesir-control-center/tmr-maintenance/stick_calibration.py':
        '51af2c28138d36e2992be49e7d7257ca79455165604a0ffd96df7357aaa3be89',
    '/usr/lib/gamesir-control-center/tmr-maintenance/tmr_channel.py':
        '26cb984935abeb7aac0f09f4d9eef2a4408dc7b614c9af1c168c9b9594663c82',
    '/usr/lib/gamesir-control-center/tmr-maintenance/tmr_helper.py':
        'e7aa0310a75f09e8880241af78fd905c250ba82823556b209196445b55d93a77',
    '/usr/lib/gamesir-control-center/tmr-maintenance/tmr_wire.py':
        '58f6b3cf653edce0ae439a2b7e849df6df3298ce13fd20bd0f40e0a1d67cc670',
    '/usr/share/polkit-1/actions/io.github.RetroGamerGER.gamesir_native.control_center.tmr.policy':
        '9b9684c68e56214398147f88b6658bb3b137e8e1440d05a0668aa813e8029341',
}


def check_archive(filename, data):
    if filename not in ARCHIVES or type(data) is not bytes:
        raise BackendError('invalid_payload')
    _, _, size, sha = ARCHIVES[filename]
    if len(data) != size or hashlib.sha256(data).hexdigest() != sha:
        raise BackendError('invalid_payload')


def archive_bytes(name):
    """Use only the exact filenames in the worker's sealed local bundle."""
    for filename, record in ARCHIVES.items():
        if record[0] == name:
            data = Path(__file__).with_name(filename).read_bytes()
            check_archive(filename, data)
            return filename, data
    raise BackendError('invalid_payload')


def override_enabled():
    """Never overwrite or silently bypass an administrator's modprobe override."""
    for file in OVERRIDES:
        if os.path.lexists(file):
            try:
                lines = read(protected(file), 16384).splitlines()
            except (OSError, ValueError):
                return False
            settings = [item.split('=', 1)[1] for line in lines
                        if (fields := line.partition('#')[0].split())[:2] == ['options', 'gs_native']
                        for item in fields[2:] if item.startswith('experimental_tmr=')]
            return bool(settings) and settings[-1].lower() in ('1', 'y', 'yes', 'true', 'on')
    return None


def helper_installed(inventory):
    """Report opt-in files only. The live option is private to the manager."""
    version = inventory.get(TMR)
    if version not in ('0.1.0.alpha1-6', VERSIONS[TMR]):
        return False
    try:
        override = override_enabled()
        if version == VERSIONS[TMR]:
            # Allow the same option with or without the license comment.
            if (read(protected(CONFIG), 1024) not in
                    (OPTION, '# SPDX-License-Identifier: GPL-2.0-only\n' + OPTION) or override is False):
                return False
        elif override is not True:
            return False
        for path, digest in HELPER_FILES.items():
            source = protected(path)
            if (source.stat().st_size > 1024 * 1024 or
                    hashlib.sha256(source.read_bytes()).hexdigest() != digest or
                    path.endswith('/execute') and not source.stat().st_mode & 0o111):
                return False
        return True
    except (OSError, ValueError):
        return False
