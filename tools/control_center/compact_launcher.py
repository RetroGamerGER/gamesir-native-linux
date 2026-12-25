# SPDX-License-Identifier: GPL-2.0-only
"""Promote a confirmed download to the user's existing GameSir menu entry."""
from contextlib import contextmanager, suppress
import hashlib
import os
from pathlib import Path
import re
import secrets
import shutil
import stat

from compact_store import image_identity, owned_directory, require, verify
from compact_catalog import version_number
from package_wire import decode, encode

ENTRY = 'gamesir-control-center.desktop'
STABLE = 'GameSir-Control-Center.AppImage'
PATH_KEYS = ('Exec', 'TryExec', 'X-CachyOS-PI-AppImage')
OLD_COMMENTS = frozenset((
    'Comment=Set up, repair and remove the GameSir driver (PRE-ALPHA)',
    'Comment[de]=GameSir-Treiber einrichten, reparieren und entfernen (PRE-ALPHA)',
    'Comment=Review GameSir package installation and removal (PRE-ALPHA)',
    'Comment[de]=GameSir-Pakete prüfen, installieren und entfernen (PRE-ALPHA)',
    'Comment=Launch GameSir Control Center (PRE-ALPHA)',
    'Comment[de]=GameSir Control Center starten (PRE-ALPHA)',
))


def default_store():
    return Path.home() / '.local/share/GameSirNativeLinux/ControlCenter/updates'


def same(a, b):
    return a and b and os.path.samestat(a, b) and a.st_ctime_ns == b.st_ctime_ns


class Folder:
    """Pin one desktop directory and recheck names before publishing changes."""
    def __init__(self, path):
        self.path = path

    def __enter__(self):
        self.fd = owned_directory(self.path, desktop=True)
        return self

    def __exit__(self, *exc):
        os.close(self.fd)

    def info(self, name):
        require(name and Path(name).name == name and name not in ('.', '..'))
        check = owned_directory(self.path, desktop=True)
        try:
            require(os.path.samestat(os.fstat(self.fd), os.fstat(check)))
        finally:
            os.close(check)
        try:
            info = os.stat(name, dir_fd=self.fd, follow_symlinks=False)
        except FileNotFoundError:
            return None
        require(stat.S_ISREG(info.st_mode) and info.st_uid == os.geteuid() and info.st_nlink == 1
                and stat.S_IMODE(info.st_mode) in (0o600, 0o644, 0o700, 0o750, 0o755))
        return info

    @contextmanager
    def read(self, name, info):
        require(same(info, self.info(name)))
        fd = os.open(name, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW, dir_fd=self.fd)
        with os.fdopen(fd, 'rb') as f:
            require(same(info, os.fstat(fd)))
            yield f
        require(same(info, self.info(name)))

    @contextmanager
    def stage(self):
        name = '.gamesir-' + secrets.token_hex(16)
        flags = os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
        fd = os.open(name, flags, 0o600, dir_fd=self.fd)
        with os.fdopen(fd, 'w+b') as f:
            try:
                yield name, f
            finally:
                with suppress(FileNotFoundError):
                    if os.path.samestat(os.fstat(fd), os.stat(name, dir_fd=self.fd, follow_symlinks=False)):
                        os.unlink(name, dir_fd=self.fd)

    def image(self, name, record):
        info = self.info(name)
        require(info and info.st_mode & stat.S_IXUSR)
        with self.read(name, info) as f:
            require(verify(f, *image_identity(record)[1:], lambda: False))
        return info


def menu(data, apps):
    """Only direct local launches. Do not interpret arguments or desktop actions."""
    require(re.fullmatch(r'/[A-Za-z0-9._/+\-]+', str(apps)))
    lines = data.decode('utf-8').splitlines(keepends=True)
    values = {}
    for line in lines:
        text = line.rstrip('\r\n')
        if not text or text.startswith('#'):
            continue
        if not values:
            require(text == '[Desktop Entry]')
            values['section'] = True
            continue
        key, sep, value = text.partition('=')
        require(sep and key == key.strip() and key not in values and not key.startswith('['))
        values[key] = value
    require(values.get('Type') == 'Application' and values.get('Name') in
            ('GameSir Control Center', 'GameSir Control Center (without FUSE)', 'GameSir Native Linux')
            and 'Actions' not in values
            and values.get('DBusActivatable', 'false') == 'false')
    command = values.get('Exec', '')
    # The project's own packaged desktop shortcut has one of two fixed forms.
    wrapped = re.fullmatch(r'/usr/bin/env -- (?:APPIMAGE_EXTRACT_AND_RUN=1 )?"([^"]+)"', command)
    target = wrapped[1] if wrapped else command
    name = Path(target).name
    require(target == str(apps / name) and all(values.get(key, target) == target for key in PATH_KEYS[1:]))
    if name != STABLE:
        match = re.fullmatch(
            r'GameSir-Control-Center-(PRE-ALPHA|ALPHA)-0\.1\.0\.alpha([1-9][0-9]{0,7})-x86_64\.AppImage', name)
        require(match and (match[1] == 'PRE-ALPHA' or int(match[2]) >= 33))
    updated = ''.join(line.replace(target, str(apps / STABLE)) if line.partition('=')[0] in PATH_KEYS
                      else line for line in lines)
    return name, updated.encode('utf-8')


def alpha_name(item):
    """Local download name for the same bytes as the signed schema 1 asset."""
    app = item['app']
    if version_number(app['version'], '0.1.0.alpha') >= 33:
        return app['filename'].replace('-PRE-ALPHA-', '-ALPHA-', 1)
    return None


def original(updater, apps, name, previous):
    # A launcher installed manually can predate the first updater receipt.
    # Never authorize an overwrite by name, by size or by history.json alone.
    info = apps.info(name)
    require(info and info.st_mode & stat.S_IXUSR)
    def receipts():
        if previous is not None:
            yield previous
        for path in sorted((updater.base / 'launcher-receipts').glob('*.json')):
            yield path.read_bytes()
    for raw in receipts():
        item = updater._read(raw, historical=True)
        if name not in (STABLE, item['app']['filename'], alpha_name(item)) or item['app']['size'] != info.st_size:
            continue
        with apps.read(name, info) as f:
            if verify(f, *image_identity(item)[1:], lambda: False):
                return info, item, raw
    raise ValueError('Unknown GameSir launcher')


def replace_menu(entries, before, content, recheck):
    with entries.stage() as (name, f):
        f.write(content)
        f.flush()
        os.fchmod(f.fileno(), stat.S_IMODE(before.st_mode))
        os.fsync(f.fileno())
        recheck()
        require(same(os.fstat(f.fileno()), entries.info(name)) and same(before, entries.info(ENTRY)))
        os.replace(name, ENTRY, src_dir_fd=entries.fd, dst_dir_fd=entries.fd)
    os.fsync(entries.fd)


def refresh_comments(store, current, raw):
    """After promotion, update only known translations of a verified starter.

    Older parents do their own promotion. Never disturb their pending marker,
    whose hash covers the entire desktop file, including its comments.
    """
    home = Path.home()
    data = home / '.local/share'
    stable = home / 'Applications' / STABLE
    if (store.directory != default_store() or not alpha_name(current)
            or 'TARGET_APPIMAGE' in os.environ or Path(os.environ.get('XDG_DATA_HOME') or data) != data
            or Path(os.environ.get('APPIMAGE', '')) not in (stable, store.directory / image_identity(current)[0])
            or store.installed() != raw or store.pending_menu(current) is not None):
        return
    with Folder(data / 'applications') as entries, Folder(stable.parent) as apps:
        before = entries.info(ENTRY)
        if before is None:
            return
        with entries.read(ENTRY, before) as f:
            require(0 < before.st_size <= 32768)
            content = f.read(32769)
        name, _ = menu(content, apps.path)
        if name != STABLE:
            return
        lines = content.decode('utf-8').splitlines(keepends=True)
        updated = ''.join(line.replace('(PRE-ALPHA)', '(ALPHA)') if line.rstrip('\r\n') in OLD_COMMENTS
                          else line for line in lines).encode('utf-8')
        if updated == content:
            return
        target = apps.image(STABLE, current)

        def recheck():
            require(store.installed() == raw and same(target, apps.info(STABLE))
                    and store.pending_menu(current) is None)

        replace_menu(entries, before, updated, recheck)


def pending_previous(marker):
    fields = decode(marker)
    require(type(fields) is dict and type(fields.get('previous')) is str)
    return bytes.fromhex(fields['previous'])


def file_id(info):
    return [info.st_dev, info.st_ino, info.st_ctime_ns]


def publish_image(store, apps, current, mode, first, unchanged):
    # Stage on the destination filesystem, including across subvolumes.
    with apps.stage() as (temp, out):
        with store.read_image(current) as f:
            require(f is not None)
            shutil.copyfileobj(f, out)
        out.flush()
        require(verify(out, *image_identity(current)[1:], lambda: False))
        os.fchmod(out.fileno(), mode)
        os.fsync(out.fileno())
        unchanged()
        require(same(os.fstat(out.fileno()), apps.info(temp)))
        if first:
            # Never replace a concurrent or unrelated stable launcher.
            os.link(temp, STABLE, src_dir_fd=apps.fd, dst_dir_fd=apps.fd, follow_symlinks=False)
        else:
            os.replace(temp, STABLE, src_dir_fd=apps.fd, dst_dir_fd=apps.fd)
    os.fsync(apps.fd)
    return apps.image(STABLE, current)


def promote(updater, current, raw, previous):
    """Called under the update lock after ACK. Keep the download until durable."""
    store = updater.store
    home = Path.home()
    if store.directory != default_store() or not os.environ.get('APPIMAGE') or 'TARGET_APPIMAGE' in os.environ:
        return None
    data = home / '.local/share'
    if Path(os.environ.get('XDG_DATA_HOME') or data) != data:
        return None
    with Folder(data / 'applications') as entries, Folder(home / 'Applications') as apps:
        before = entries.info(ENTRY)
        if before is None:
            return None
        with entries.read(ENTRY, before) as f:
            require(0 < before.st_size <= 32768)
            name, content = menu(f.read(32769), apps.path)
        paths = {store.directory / image_identity(current)[0], apps.path / name}
        if previous is not None:
            # A running child retains its initial path even after promotion.
            paths.add(store.directory / image_identity(updater._read(previous, historical=True))[0])
        require(Path(os.environ['APPIMAGE']) in paths)
        for filename in {name, STABLE}:
            for suffix in ('.home', '.config'):
                require(apps.info(filename + suffix) is None)
        first = name != STABLE
        marker = store.pending_menu(current)
        menu_hash = hashlib.sha256(content).hexdigest()
        if marker is not None:
            # Recovery data cannot select paths. Derive the only possible old
            # name from a signed catalog, then verify the exact original inode.
            require(pending_previous(marker) == previous)
            fields = decode(marker)
            require(type(fields.get('starter')) is str and type(fields.get('versioned')) is bool
                    and fields.get('menu') == menu_hash)
            evidence = bytes.fromhex(fields['starter'])
            starter = updater._read(evidence, historical=True)
            original_name = starter['app']['filename'] if fields['versioned'] else STABLE
            if 'alpha_name' in fields:
                require(fields['alpha_name'] is True and fields['versioned'] and alpha_name(starter))
                original_name = alpha_name(starter)
            require(name in (original_name, STABLE))
            original_id = fields.get('original')
        else:
            if first:
                require(apps.info(STABLE) is None)
            source, starter, evidence = original(updater, apps, name, previous)
            original_name = name
            original_id = file_id(source)
            prior = updater._read(previous, historical=True) if previous is not None else None
            if prior is None:
                previous = evidence
            elif starter['revision'] > prior['revision']:
                # A manually replaced launcher may be newer than installed.json.
                # Only a fully verified, newer signed starter can supersede it.
                updater._read(evidence, previous=prior, historical=True)
                previous = evidence
        old = updater._read(previous, previous=starter, historical=True)
        require(updater._read(raw, previous=old, historical=True) == current
                and old['app']['sha256'] != current['app']['sha256'])
        require(store.installed() == raw and store.download_receipt(current['app']['sha256']) == raw)
        source = apps.info(original_name)
        switched = not first and (original_name != STABLE or not source or file_id(source) != original_id)
        if not switched or original_name != STABLE and source is not None:
            require(source and file_id(source) == original_id
                    and same(source, apps.image(original_name, starter)))
        target = None
        if switched or (first and apps.info(STABLE) is not None):
            require(marker is not None)
            target = apps.image(STABLE, current)
        if marker is None:
            fields = dict(previous=previous.hex(), starter=evidence.hex(), original=original_id,
                          versioned=first, menu=menu_hash)
            if name == alpha_name(starter):
                fields['alpha_name'] = True
            marker = encode(fields)
            require(store.pending_menu(current, marker) == marker)
        store.track(old, previous)
        require(store.download_receipt(old['app']['sha256']) == previous)
        # A promoted launcher can be the only copy of the previous image.
        if store.find(old) is None:
            require(not switched and old['app'] == starter['app']
                    and store._stat(image_identity(old)[0], 0o700) is None)
            with apps.read(name, source) as f:
                store.install(old, lambda out: shutil.copyfileobj(f, out), cancelled=lambda: False)
        require(store.find(old) is not None)

        def unchanged():
            require(store.installed() == raw and same(source, apps.info(name))
                    and same(before, entries.info(ENTRY)))

        if target is None:
            target = publish_image(store, apps, current, stat.S_IMODE(source.st_mode), first, unchanged)
        if first:
            def ready():
                unchanged()
                require(same(target, apps.info(STABLE)))
            try:
                replace_menu(entries, before, content, ready)
            except (OSError, ValueError):
                if same(before, entries.info(ENTRY)) and same(target, apps.info(STABLE)):
                    os.unlink(STABLE, dir_fd=apps.fd)
                raise

        def destination():
            info = entries.info(ENTRY)
            with entries.read(ENTRY, info) as f:
                require(f.read(32769) == content)
            require(same(target, apps.info(STABLE)) and store.installed() == raw
                    and store.pending_menu(current) == marker)

        # A failed directory sync or unlink can be retried after a restart.
        os.fsync(apps.fd)
        os.fsync(entries.fd)
        require(store.find(old) is not None)
        destination()
        if original_name != STABLE and source is not None:
            require(same(source, apps.info(original_name)))
            os.unlink(original_name, dir_fd=apps.fd)
            os.fsync(apps.fd)
        require(store.find(old) is not None)
        store.retire_duplicate(current, raw, destination)
        store.finish_menu(current, marker)
        return previous
