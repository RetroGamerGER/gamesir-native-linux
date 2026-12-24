# SPDX-License-Identifier: GPL-2.0-only
"""Private per-user AppImages. The caller authenticates all catalog bytes.

Keep the starter and installed image intact during a download. Nothing in
this module contacts the network, launches a file or selects a release.
"""
from contextlib import contextmanager
import fcntl
import hashlib
import os
from pathlib import Path
import secrets
import stat

from artifacts import BackendError, HEX

CATALOG_LIMIT = 16384
DIRECTORY = os.O_DIRECTORY | os.O_RDONLY | os.O_NOFOLLOW
RECEIPT = 'download-'
MAGIC = b'\x7fELF\x02\x01\x01\x00AI\x02'


def require(valid):
    if not valid:
        raise BackendError('unsafe_update_store')


def checkpoint(cancelled):
    if cancelled():
        raise BackendError('release_download_cancelled')


@contextmanager
def local_io():
    try:
        yield
    except BackendError:
        raise
    except (OSError, ValueError):
        raise BackendError('update_store_unavailable') from None


def owned_directory(path, *, create=False, desktop=False):
    """Descend through trusted ancestors without following a symlink."""
    uid = os.geteuid()
    require(uid != 0 and uid == os.getuid() and path.anchor == '/'
            and len(path.parts) > 1 and '..' not in path.parts)
    fd = os.open('/', DIRECTORY)
    try:
        for name in path.parts[1:]:
            parent = os.fstat(fd)
            require(parent.st_uid in (0, uid))
            shared = bool(parent.st_mode & 0o022)
            # A private temporary test root can be inside sticky /tmp. Never
            # create the first component in a shared writable directory.
            require(not shared or parent.st_uid == 0 and parent.st_mode & stat.S_ISVTX)
            try:
                child = os.open(name, DIRECTORY, dir_fd=fd)
            except FileNotFoundError:
                require(create and not shared)
                try:
                    os.mkdir(name, 0o700, dir_fd=fd)
                except FileExistsError:
                    pass
                child = os.open(name, DIRECTORY, dir_fd=fd)
            os.close(fd)
            fd = child
        info = os.fstat(fd)
        require(info.st_uid == uid)
        mode = stat.S_IMODE(info.st_mode)
        require(mode in (0o700, 0o750, 0o755) if desktop else mode == 0o700)
        return fd
    except BaseException:
        os.close(fd)
        raise


def private_directory(path, *, create=False):
    return owned_directory(path, create=create)


def image_identity(record):
    require(type(record) is dict and type(record.get('app')) is dict)
    app = record['app']
    size, digest = app.get('size'), app.get('sha256')
    require(type(size) is int and 64 <= size <= 512 << 20 and type(digest) is str and HEX.fullmatch(digest))
    return digest + '.AppImage', size, digest


def verify(stream, size, digest, cancelled):
    """Check the file itself, independently of any transport-side checks."""
    before = os.fstat(stream.fileno())
    if before.st_size != size:
        return False
    stream.seek(0)
    header = stream.read(64)
    if len(header) != 64 or not header.startswith(MAGIC) or header[18:20] != b'\x3e\x00':
        return False
    sha = hashlib.sha256(header)
    left = size - len(header)
    while left:
        checkpoint(cancelled)
        block = stream.read(min(left, 1024 * 1024))
        if not block:
            return False
        sha.update(block)
        left -= len(block)
    after = os.fstat(stream.fileno())
    return (not stream.read(1) and before.st_ctime_ns == after.st_ctime_ns
            and after.st_size == size and sha.hexdigest() == digest)


class UpdateStore:
    """Hold locked() across history checks, installation and receipt updates."""
    def __init__(self, directory):
        self.directory = Path(directory)
        self._fd = None

    def before_handoff(self):
        """Snapshot installed.json before READY while a legacy launcher owns the lock.

        Never wait for the parent here. It cannot release the lock until we reply.
        No directory is created and this read-only descriptor is closed before READY.
        """
        require(self._fd is None)
        with local_io():
            fd = private_directory(self.directory)
            try:
                try:
                    fcntl.flock(fd, fcntl.LOCK_SH | fcntl.LOCK_NB)
                except BlockingIOError:
                    self._fd = fd
                    return self.installed()
                raise BackendError('update_store_unavailable')
            finally:
                self._fd = None
                os.close(fd)

    @contextmanager
    def locked(self):
        require(self._fd is None)
        with local_io():
            fd = private_directory(self.directory, create=True)
        try:
            with local_io():
                try:
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    raise BackendError('update_store_busy') from None
            self._fd = fd
            try:
                yield self
            finally:
                self._fd = None
        finally:
            os.close(fd)

    def _stat(self, name, mode):
        require(self._fd is not None)
        # A lock pins the directory inode, not its name. Recheck the public
        # path before returning a cached image or committing a replacement.
        check = private_directory(self.directory)
        try:
            require(os.path.samestat(os.fstat(self._fd), os.fstat(check)))
        finally:
            os.close(check)
        try:
            info = os.stat(name, dir_fd=self._fd, follow_symlinks=False)
        except FileNotFoundError:
            return None
        require(stat.S_ISREG(info.st_mode) and info.st_uid == os.geteuid()
                and info.st_nlink == 1 and stat.S_IMODE(info.st_mode) == mode)
        return info

    @contextmanager
    def _read(self, name, mode):
        with local_io():
            info = self._stat(name, mode)
            if info is None:
                yield None
                return
            flags = os.O_NOFOLLOW | os.O_RDONLY | os.O_NONBLOCK
            with os.fdopen(os.open(name, flags, dir_fd=self._fd), 'rb') as stream:
                opened = os.fstat(stream.fileno())
                require(os.path.samestat(info, opened) and info.st_ctime_ns == opened.st_ctime_ns)
                yield stream
                current = self._stat(name, mode)
                require(current and os.path.samestat(opened, current) and opened.st_ctime_ns == current.st_ctime_ns)

    def _publish(self, name, mode, write, *, image=None, cancelled=lambda: False):
        with local_io():
            self._stat(name, mode)
            checkpoint(cancelled)
            part = '.download-' + secrets.token_hex(16)
            flags = os.O_CREAT | os.O_EXCL | os.O_RDWR | os.O_NOFOLLOW
            fd = os.open(part, flags, 0o600, dir_fd=self._fd)
            committed = False
            try:
                with os.fdopen(fd, 'w+b') as stream:
                    write(stream)
                    stream.flush()
                    checkpoint(cancelled)
                    os.fsync(fd)
                    if image is not None:
                        if not verify(stream, *image, cancelled):
                            raise BackendError('invalid_update_image')
                        os.fchmod(fd, mode)
                        os.fsync(fd)
                    info = self._stat(part, mode)
                    require(info and os.path.samestat(info, os.fstat(fd)))
                self._stat(name, mode)
                checkpoint(cancelled)
                os.replace(part, name, src_dir_fd=self._fd, dst_dir_fd=self._fd)
                committed = True
                os.fsync(self._fd)
            finally:
                if not committed:
                    try:
                        os.unlink(part, dir_fd=self._fd)
                    except FileNotFoundError:
                        pass

    def _catalog(self, name):
        with self._read(name, 0o600) as stream:
            if stream is None:
                return None
            data = stream.read(CATALOG_LIMIT + 1)
            require(0 < len(data) <= CATALOG_LIMIT)
            return data

    def _save(self, name, raw):
        require(type(raw) is bytes and 0 < len(raw) <= CATALOG_LIMIT)
        self._publish(name, 0o600, lambda stream: stream.write(raw))

    def history(self):
        return self._catalog('history.json')

    def remember(self, raw):
        self._save('history.json', raw)

    def installed(self):
        return self._catalog('installed.json')

    def activate(self, raw):
        self._save('installed.json', raw)

    def undo_activation(self, current, previous):
        """Undo only our own pending handoff, never another launcher's receipt."""
        require(self.installed() == current)
        if previous is not None:
            self.activate(previous)
        else:
            with local_io():
                os.unlink('installed.json', dir_fd=self._fd)
                os.fsync(self._fd)

    def find(self, record):
        name, size, digest = image_identity(record)
        with self._read(name, 0o700) as stream:
            if stream is not None and verify(stream, size, digest, lambda: False):
                return self.directory / name
        return None

    def install(self, record, write, *, cancelled):
        name, size, digest = image_identity(record)
        self._publish(name, 0o700, write, image=(size, digest), cancelled=cancelled)
        return self.directory / name

    def track(self, record, raw):
        """Retain the signed download evidence, never use it to authorize a launch."""
        _, _, digest = image_identity(record)
        name = RECEIPT + digest + '.json'
        if self._stat(name, 0o600) is None:
            self._save(name, raw)

    def pending_menu(self, record, previous=None):
        """A previous signed receipt for this one post-ACK maintenance retry."""
        name = 'menu-' + image_identity(record)[2] + '.json'
        if previous is not None:
            self._save(name, previous)
        return self._catalog(name)

    def finish_menu(self, record, previous):
        name = 'menu-' + image_identity(record)[2] + '.json'
        before = self._stat(name, 0o600)
        require(before and self.pending_menu(record) == previous)
        current = self._stat(name, 0o600)
        require(current and os.path.samestat(before, current) and before.st_ctime_ns == current.st_ctime_ns)
        os.unlink(name, dir_fd=self._fd)
        os.fsync(self._fd)

    def read_image(self, record):
        name, _, _ = image_identity(record)
        return self._read(name, 0o700)

    def retire_duplicate(self, record, raw, check_destination):
        """Only after the menu names an independently verified, durable copy."""
        name, size, digest = image_identity(record)
        with self._read(name, 0o700) as stream:
            require(stream is not None and verify(stream, size, digest, lambda: False))
            original = os.fstat(stream.fileno())
        check_destination()
        require(self.download_receipt(digest) == raw and self.installed() == raw)
        current = self._stat(name, 0o700)
        require(current and os.path.samestat(original, current)
                and original.st_ctime_ns == current.st_ctime_ns)
        os.unlink(name, dir_fd=self._fd)
        os.fsync(self._fd)

    def downloads(self):
        require(self._fd is not None)
        for name in os.listdir(self._fd):
            if name.startswith(RECEIPT) and name.endswith('.json'):
                digest = name[len(RECEIPT):-5]
                if HEX.fullmatch(digest):
                    yield digest

    def download_receipt(self, digest):
        require(HEX.fullmatch(digest))
        return self._catalog(RECEIPT + digest + '.json')

    def discard(self, record, raw, active):
        """Remove only an authenticated, unchanged pair of private files."""
        name, size, digest = image_identity(record)
        receipt = RECEIPT + digest + '.json'
        with local_io():
            old = self._stat(receipt, 0o600)
            require(old and self.download_receipt(digest) == raw)
            with self._read(name, 0o700) as stream:
                info = None
                if stream is not None:
                    info = os.fstat(stream.fileno())
                    require(verify(stream, size, digest, lambda: False))
            require(active is not None and active != raw and self.installed() == active)
            current = self._stat(receipt, 0o600)
            require(current and os.path.samestat(old, current) and old.st_ctime_ns == current.st_ctime_ns)
            if info is not None:
                current = self._stat(name, 0o700)
                require(current and os.path.samestat(info, current) and info.st_ctime_ns == current.st_ctime_ns)
                os.unlink(name, dir_fd=self._fd)
                current = self._stat(receipt, 0o600)
                require(current and os.path.samestat(old, current) and old.st_ctime_ns == current.st_ctime_ns)
            os.unlink(receipt, dir_fd=self._fd)
            os.fsync(self._fd)
