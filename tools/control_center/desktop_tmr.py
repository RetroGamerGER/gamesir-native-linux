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
    'tmr.pkg.tar.gz': (TMR, '0.1.0.alpha1-10', 23308,
                       'd6a5fdd7bad7f4c50392ae078bc12114390d9a495bd2271f82d99a40239dfec9'),
    'steam.pkg.tar.zst': (STEAM, '0.1.0.alpha3-3', 23018,
                          'a072177f969eb19969e735125374c7a0e8f069284162c074fbcedce953643030'),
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
        'bcaf650f34f75821bf85c6d4fa10475db0325a7b1027cba90874489a09e83ded',
    '/usr/lib/gamesir-control-center/tmr-maintenance/calibration_protocol.py':
        'b123f8c955cbb288b5ba1ce1c89a9e2c45432fc6aa759678d81e3f6c4a6afcc5',
    '/usr/lib/gamesir-control-center/tmr-maintenance/execute':
        '7c1e41630ccf76643395973b2735d62965683be39d5a53bb25742547e3a86a26',
    '/usr/lib/gamesir-control-center/tmr-maintenance/g7_family.py':
        'f2843da06f508de246bf0756ad329a4a4ce2ce90f3810b0b290fb2fb4eaf989b',
    '/usr/lib/gamesir-control-center/tmr-maintenance/stick_calibration.py':
        'e40d00ff2e2b85a59b77f45b870156c471c357ce5dc96eb82ad2ed2b8da6ea91',
    '/usr/lib/gamesir-control-center/tmr-maintenance/tmr_channel.py':
        '79474edb163575373f097a7763227fc7ffc301c1c709e93956662762d5b75fc4',
    '/usr/lib/gamesir-control-center/tmr-maintenance/tmr_helper.py':
        'f9c20b74a6c0f25dbd054b96eead2ec350f3fc292fe76bee289f8431ef622286',
    '/usr/lib/gamesir-control-center/tmr-maintenance/tmr_wire.py':
        'e2350046fc72b2a7fd370162af8722698f32dcf75c86674d77182f33a4bdbbd2',
    '/usr/share/polkit-1/actions/io.github.RetroGamerGER.gamesir_native.control_center.tmr.policy':
        '56ef1b50987d4c673de58e82b27d55487650f2c3a06efc887ad63ebc461beba4',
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
    if inventory.get(TMR) != VERSIONS[TMR]:
        return False
    try:
        # Allow the same option with or without the license comment.
        if (read(protected(CONFIG), 1024) not in
                (OPTION, '# SPDX-License-Identifier: GPL-2.0-only\n' + OPTION) or override_enabled() is False):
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
