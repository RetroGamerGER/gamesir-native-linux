#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Build the local desktop calibration package, without installation."""
import argparse
import hashlib
import os
from pathlib import Path
import subprocess
import tempfile

from desktop_driver import sanitize
from package_tmr_helper import source
from package_control_center import safe_output


# Reproduce the original helper independently of later DKMS build dates.
EPOCH = 1797752400


def build(destination):
    directory = safe_output(destination)
    with tempfile.TemporaryDirectory(prefix='gs-companion-', dir='/tmp') as tmp:
        pkg = source(Path(tmp) / 'pkg')
        recipe = pkg / 'PKGBUILD'
        template = recipe.read_text()
        place = '    cp -a usr "$pkgdir/"'
        if template.count('pkgrel=2\n') != 1 or template.count(place) != 1:
            raise ValueError('Unexpected helper build recipe')
        recipe.write_text(template.replace('pkgrel=2\n', 'pkgrel=3\n').replace(place, place + """
    install -d "$pkgdir/usr/lib/modprobe.d"
    printf '%s\\n' 'options gs_native experimental_tmr=1' > "$pkgdir/usr/lib/modprobe.d/92-gamesir-native-tmr.conf"
"""))
        env = dict(os.environ, SOURCE_DATE_EPOCH=str(EPOCH), PACKAGER='GameSir local test build <build@local.invalid>',
                   BUILDDIR=str(pkg), PKGDEST=str(pkg), SRCDEST=str(pkg), LOGDEST=str(pkg), LC_ALL='C.UTF-8')
        subprocess.run(['/usr/bin/makepkg', '--cleanbuild', '--nosign', '--nodeps'], cwd=pkg, env=env,
                       stdin=subprocess.DEVNULL, timeout=120, check=True)
        data = sanitize((pkg / 'gamesir-native-tmr-helper-0.1.0.alpha1-3-any.pkg.tar.zst').read_bytes())
        directory.mkdir(parents=True, exist_ok=True)
        with (directory / 'tmr.pkg.tar.gz').open('xb') as f:
            f.write(data)
        print(hashlib.sha256(data).hexdigest(), len(data))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dest', required=True)
    build(parser.parse_args().dest)
