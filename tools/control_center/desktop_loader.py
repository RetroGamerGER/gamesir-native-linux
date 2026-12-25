# SPDX-License-Identifier: GPL-2.0-only
"""One-shot bootstrap executed by the isolated system Python, never a setuid file.

The exact program and bundle hash are fixed in the locally built AppImage.
No persistent polkit rule, password input, mount path or privilege delegation.
"""
import hashlib
import io
import os
from pathlib import Path
import re
import sys
import tempfile
import zipfile


def launch():
    if len(sys.argv) != 4 or not sys.flags.isolated or not sys.flags.no_site:
        return 2
    digest, action, fingerprint = sys.argv[1:]
    probe = action == 'probe'
    if probe:
        if os.geteuid() == 0:
            return 2
    elif (os.getuid() != 0 or os.geteuid() != 0 or action not in (
            'install', 'repair', 'remove', 'steam_on', 'steam_off', 'gamescope_on', 'gamescope_off',
            'pause', 'resume', 'recover')
          or not re.fullmatch('[1-9][0-9]{0,9}', os.environ.get('PKEXEC_UID', ''))
          or not re.fullmatch('[0-9a-f]{64}', fingerprint)):
        return 2
    uid = os.getuid() if probe else int(os.environ['PKEXEC_UID'])
    os.umask(0o077)
    os.chdir('/')
    os.environ.clear()
    os.environ.update(PATH='/usr/bin:/bin', LC_ALL='C.UTF-8', HOME='/' if probe else '/root')
    data = sys.stdin.buffer.read(8 * 1024 * 1024 + 1)
    if len(data) > 8 * 1024 * 1024 or hashlib.sha256(data).hexdigest() != digest:
        return 2
    names = {'artifacts.py', 'backend.py', 'package_alpm.py', 'package_host.py',
             'desktop_plan.py', 'desktop_worker.py', 'desktop_runtime.py', 'desktop_packages.py', 'desktop_receiver.py',
             'desktop_tmr.py', 'g7_family.py', 'desktop_haptics.py', 'steam.pkg.tar.zst', 'gamescope.pkg.tar.zst', 'tmr.pkg.tar.gz',
             'alpm_bridge.so', 'core.pkg.tar.gz'}
    with tempfile.TemporaryDirectory(prefix='.gamesir-', dir='/tmp' if probe else '/var/lib') as tmp:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            if len(archive.namelist()) != len(names) or set(archive.namelist()) != names:
                return 2
            for item in archive.infolist():
                if item.compress_type != zipfile.ZIP_STORED or item.file_size > len(data):
                    return 2
                with (Path(tmp) / item.filename).open('xb') as f:
                    f.write(archive.read(item))
        sys.path.insert(0, tmp)
        from desktop_tmr import ARCHIVES, check_archive
        for filename in ARCHIVES:
            check_archive(filename, (Path(tmp) / filename).read_bytes())
        import desktop_worker
        if probe:
            import ctypes
            import desktop_runtime
            import desktop_packages
            ctypes.CDLL(str(Path(tmp) / 'alpm_bridge.so'))
            desktop_worker.check_core((Path(tmp) / 'core.pkg.tar.gz').read_bytes())
            print('desktop-payload-ok')
            return 0
        # Keep the payload private. Package hooks and DKMS expect the normal
        # system umask when creating directories and public module files.
        os.umask(0o022)
        try:
            return desktop_worker.run(action, fingerprint, uid)
        finally:
            os.umask(0o077)


if __name__ == '__main__':
    raise SystemExit(launch())
