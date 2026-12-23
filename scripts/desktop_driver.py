#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Build a local DKMS test package from the reviewed git tree, without installation."""
import argparse
import gzip
import hashlib
import io
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile

from package_alpha import safe_destination

ROOT = Path(__file__).resolve().parents[1]
SOURCE = 'dcdfc4ccb016a8d2f08bc87e227df2c93bf57213'
EPOCH = 1798018200
GLIBC = 'be03bd0d30cc6acd155a542bb4f8cf42f095903598ebacf683b0af939df5743e'
NAME = 'gamesir-native-dkms-0.1.0.alpha3-27-x86_64.pkg.tar'
INPUTS = {
    'gamesir-native-0.1.0.alpha3.tar.gz': '0d1593fec209af004bde8a61cabeb1957d6b34a913f23940dd2eef5c3e72d855',
    'PKGBUILD': '8d5516002706ebfe601f0f6a793e680471e30f0b5ccc6c56d05c84e27a903c55',
}


def sanitize(data):
    """Preserve payload and package identity. Remove builder paths and installed inventory."""
    def checksum(value):
        return hashlib.sha256(value).hexdigest().encode('ascii')

    output = io.BytesIO()
    with tarfile.open(fileobj=io.BytesIO(data), mode='r:*') as archive:
        original = archive.extractfile('.BUILDINFO').read()
        cleaned = re.sub(rb'^installed = .*\n', b'', original, flags=re.M)
        cleaned = re.sub(rb'^(builddir|startdir) = .*$', rb'\1 = /build', cleaned, flags=re.M)
        mtree = gzip.decompress(archive.extractfile('.MTREE').read())
        old = b'size=%d sha256digest=' % len(original) + checksum(original)
        if mtree.count(old) != 1:
            raise ValueError('Unrecognized build metadata')
        mtree = mtree.replace(old, b'size=%d sha256digest=' % len(cleaned) + checksum(cleaned))
        updates = {'.BUILDINFO': cleaned, '.MTREE': gzip.compress(mtree, mtime=0)}
        with gzip.GzipFile(fileobj=output, mode='wb', mtime=0) as compressed, \
                tarfile.open(fileobj=compressed, mode='w') as staged:
            for info in archive:
                if not (info.isfile() or info.isdir()):
                    raise ValueError('Unexpected entry in local package')
                if info.name in updates:
                    body = updates[info.name]
                    info.size = len(body)
                    staged.addfile(info, io.BytesIO(body))
                else:
                    staged.addfile(info, archive.extractfile(info) if info.isfile() else None)
    return output.getvalue()


def startup_objects(package, directory):
    # A CachyOS host may supply an ISA-v4 Scrt1.o even with -march=x86-64.
    # Select only the three generic startup objects. Do not install glibc.
    directory.mkdir()
    with Path(package).open('rb') as stream:
        if hashlib.file_digest(stream, 'sha256').hexdigest() != GLIBC:
            raise ValueError('Expected the pinned generic Arch glibc archive')
        stream.seek(0)
        with tarfile.open(fileobj=stream, mode='r|*') as archive:
            wanted = {'usr/lib/Scrt1.o', 'usr/lib/crtn.o', 'usr/lib/crti.o'}
            for entry in archive:
                if entry.name in wanted and entry.isfile():
                    (directory / Path(entry.name).name).write_bytes(archive.extractfile(entry).read())
                    wanted.remove(entry.name)
            if wanted:
                raise ValueError('Missing generic startup objects')


def check_client(data, directory):
    with tarfile.open(fileobj=io.BytesIO(data), mode='r:gz') as archive:
        client = directory / 'gsnative-ctl'
        client.write_bytes(archive.extractfile('usr/lib/gamesir-native/gsnative-ctl').read())
    report = subprocess.check_output(['/usr/bin/readelf', '-n', client], text=True, env={'LC_ALL': 'C'})
    if not re.search(r'ISA needed: x86-64-baseline$', report, re.M) or 'x86-64-v' in report:
        raise ValueError('Non-generic gsnative-ctl build: ' + report)
    print('gsnative-ctl requires x86-64-baseline')


def verified_sources(source, package):
    """Use only the original revision 27 inputs, also in a Git-free source kit."""
    package.mkdir()
    for name, digest in INPUTS.items():
        path = Path(source) / name
        if path.resolve() != path.absolute() or not path.is_file():
            raise ValueError('Expected regular driver sources')
        shutil.copyfile(path, package / name)
        if hashlib.sha256((package / name).read_bytes()).hexdigest() != digest:
            raise ValueError('Changed revision 27 build input')


def build(destination, glibc, *, sources=None):
    directory = safe_destination(destination)
    with tempfile.TemporaryDirectory(prefix='gs-driver-', dir='/tmp') as tmp:
        base = Path(tmp)
        startup_objects(glibc, base / 'crt')
        pkg = base / 'pkg'
        env = dict(os.environ, SOURCE_DATE_EPOCH=str(EPOCH), PACKAGER='GameSir local test build <build@local.invalid>',
                   BUILDDIR=str(pkg), PKGDEST=str(pkg), SRCDEST=str(pkg), LOGDEST=str(pkg), LC_ALL='C.UTF-8')
        if sources is None:
            source = subprocess.check_output(['git', 'archive', SOURCE], cwd=ROOT, timeout=30)
            with tarfile.open(fileobj=io.BytesIO(source)) as archive:
                archive.extractall(base / 'core', filter='data')
            subprocess.run(['sha256sum', '--quiet', '--strict', '-c', 'SHA256SUMS'],
                           cwd=base / 'core', timeout=60, check=True)
            sources = base / 'inputs'
            subprocess.run([sys.executable, '-B', 'scripts/package_alpha.py', 'source', '--dest', sources],
                           cwd=base / 'core', env=env, timeout=60, check=True)
        verified_sources(sources, pkg)
        # Change only the local compiler invocation. Keep source bytes and
        # the driver version unchanged. The recipe digest goes in BUILDINFO.
        recipe = pkg / 'PKGBUILD'
        original = recipe.read_text()
        if original.count('  cc -std=c11 ') != 1:
            raise ValueError('Unexpected driver build recipe')
        recipe.write_text(original.replace('  cc -std=c11 ',
                          '  cc -B"$startdir/../crt/" -march=x86-64 -mtune=generic -std=c11 '))
        subprocess.run(['/usr/bin/makepkg', '--cleanbuild', '--nosign'], cwd=pkg, env=env,
                       stdin=subprocess.DEVNULL, timeout=240, check=True)
        data = sanitize((pkg / (NAME + '.zst')).read_bytes())
        check_client(data, base)
        directory.mkdir(parents=True, exist_ok=True)
        with (directory / (NAME + '.gz')).open('xb') as f:
            f.write(data)
        print(hashlib.sha256(data).hexdigest(), NAME + '.gz')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dest', required=True)
    parser.add_argument('--glibc', required=True, help='pinned generic Arch glibc archive for startup objects')
    parser.add_argument('--sources', help='verified driver-27 directory from the matching source kit')
    args = parser.parse_args()
    build(args.dest, args.glibc, sources=args.sources)
