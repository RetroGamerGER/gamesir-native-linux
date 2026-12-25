# SPDX-License-Identifier: GPL-2.0-only
"""Unprivileged signed AppImage updates. No package selection or system commands."""
from contextlib import suppress
import os
from pathlib import Path
import select
import subprocess
import sys
import threading
import time

from artifacts import BackendError
import compact_catalog as feed
import compact_launcher as launcher
from compact_store import UpdateStore, checkpoint
from desktop_plan import REVIEW
from desktop_steam import _environment
from release_download import ReleaseDownloader

HANDOFF = 'GAMESIR_CONTROL_CENTER_HANDOFF'
# Alpha27's parent only prunes cached downloads. It cannot update a menu.
PARENT_CLEANUP = 'GAMESIR_CONTROL_CENTER_PARENT_MENU'
READY = b'GameSir-ready-v1 '
ACK = b'continue\n'


def identity(version, tag, driver, size, digest):
    return READY + f'{version} {tag} {driver} {size} {digest}\n'.encode('ascii')


def accept_handoff():
    """Called after the bundled payload and GUI load, before any probe or prompt."""
    message = identity(feed.APP_VERSION, feed.TAG, REVIEW.version, REVIEW.size, REVIEW.digest)
    try:
        sys.stdout.buffer.write(message)
        sys.stdout.buffer.flush()
        return (bool(select.select([sys.stdin.buffer], [], [], 20)[0])
                and sys.stdin.buffer.readline(len(ACK) + 1) == ACK)
    except (OSError, ValueError):
        return False


def launch(path, record, commit, cancelled, *, parent_cleanup=True):
    """The child waits for ACK before the ordinary, locally guarded setup can run."""
    driver = record['driver']
    expected = identity(record['app']['version'], record['tag'], driver['version'],
                        driver['size'], driver['sha256'])
    env = _environment()
    for key in ('TARGET_APPIMAGE', 'GAMESIR_CONTROL_CENTER_PARENT_CLEANUP', PARENT_CLEANUP):
        env.pop(key, None)
    if parent_cleanup:
        env[PARENT_CLEANUP] = '1'
    env.update({HANDOFF: '1', 'APPIMAGE_EXTRACT_AND_RUN': '1'})
    # All arguments and environment come from the local application. The
    # signed path is under our own private directory. No shell, sudo or pkexec.
    checkpoint(cancelled)
    child = subprocess.Popen([str(path)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                             stderr=subprocess.DEVNULL, env=env, cwd='/', start_new_session=True)
    ready = False
    try:
        deadline = time.monotonic() + 20
        line = bytearray()
        while len(line) < len(expected):
            checkpoint(cancelled)
            if time.monotonic() >= deadline:
                raise BackendError('update_start_failed')
            if not select.select([child.stdout], [], [], .1)[0]:
                continue
            block = os.read(child.stdout.fileno(), 512)
            if not block or not expected.startswith(line + block):
                raise BackendError('update_start_failed')
            line.extend(block)
        checkpoint(cancelled)
        if child.poll() is not None:
            raise BackendError('update_start_failed')
        commit()
        child.stdin.write(ACK)
        child.stdin.flush()
        ready = True
    finally:
        # EOF without ACK tells an incompatible/failed candidate to exit.
        with suppress(OSError):
            child.stdin.close()
        with suppress(OSError):
            child.stdout.close()
        if not ready:
            try:
                child.wait(timeout=2)
            except subprocess.TimeoutExpired:
                pass  # The child has a separate bounded handshake timeout.


def newer(record):
    return (feed.version_number(record['app']['version'], '0.1.0.alpha') >
            feed.version_number(feed.APP_VERSION, '0.1.0.alpha'))


def preference(raw):
    if raw is None:
        return None
    if type(raw) is not str or not 0 < len(raw) <= 32768:
        raise BackendError('invalid_compact_history')
    return bytes.fromhex(raw)


class AppUpdater:
    """One startup check, or a handoff after an explicit signed metadata check."""
    def __init__(self, base, directory=None, *, transport=ReleaseDownloader, start=launch, clock=time.time):
        self.base = Path(base)
        self.store = UpdateStore(directory if directory is not None else launcher.default_store())
        self.transport, self.start, self.clock = transport, start, clock

    def _read(self, raw, *, previous=None, historical=False):
        trust = feed.policy((self.base / feed.POLICY_NAME).read_bytes())
        return feed.validate(feed.verified_envelope(raw, trust), now=self.clock(),
                             previous=previous, historical=historical)

    def accept(self):
        """Older starters wait for READY with the previous receipt still in place."""
        os.environ.pop('GAMESIR_CONTROL_CENTER_PARENT_CLEANUP', None)
        legacy = os.environ.pop(PARENT_CLEANUP, None) != '1'
        if legacy:
            try:
                previous = self.store.before_handoff()
            except (OSError, ValueError):
                legacy = False
        if not accept_handoff():
            return False
        if legacy or self.store.directory == launcher.default_store():
            # The launcher releases its lock just after sending ACK. Keep the
            # GUI responsive and use a separate descriptor from manual checks.
            with suppress(RuntimeError, OSError):
                worker = AppUpdater(self.base, self.store.directory)
                # Alpha28–32 migrate the menu themselves but keep old comments.
                args = (previous,) if legacy else (None, True)
                threading.Thread(target=worker._legacy_cleanup, args=args, daemon=False).start()
        return True

    def _legacy_cleanup(self, previous, comments_only=False):
        # Alpha27 may still be hashing both downloads while holding its lock.
        for _ in range(200):
            try:
                with self.store.locked():
                    raw = self.store.installed()
                    if raw is None:
                        return
                    current = self._read(raw, historical=True)
                    if (current['app']['version'] != feed.APP_VERSION or current['tag'] != feed.TAG
                            or current['driver']['version'] != REVIEW.version):
                        return
                    path = self.store.directory / (current['app']['sha256'] + '.AppImage')
                    if Path(os.environ.get('APPIMAGE', '')) != path:
                        return
                    if comments_only:
                        launcher.refresh_comments(self.store, current, raw)
                    elif raw == previous:
                        self._retry_menu(current, raw)
                    else:
                        self._cleanup(current, raw, previous)
                    return
            except BackendError as error:
                if error.code != 'update_store_busy':
                    return
                time.sleep(.025)
            except (OSError, ValueError, subprocess.SubprocessError):
                return

    def _retry_menu(self, current, raw):
        """Retry only an acknowledged, unfinished promotion of this exact image."""
        if self.store.directory != launcher.default_store():
            return
        with suppress(OSError, ValueError, subprocess.SubprocessError):
            marker = self.store.pending_menu(current)
            if marker is not None:
                self._cleanup(current, raw, launcher.pending_previous(marker))
            else:
                launcher.refresh_comments(self.store, current, raw)

    def _cleanup(self, current, raw, previous):
        """Run under the store lock, strictly after a successful new launch.

        history.json may describe a failed update. Only the pre-commit
        installed receipt identifies the last working download.
        """
        if previous == raw or self.store.installed() != raw:
            return
        keep = {current['app']['sha256']}
        old = self._read(previous, historical=True) if previous is not None else None
        if (old and old['app']['sha256'] in keep) or self._read(
                raw, previous=old, historical=True) != current or self.store.find(current) is None:
            return
        self.store.track(current, raw)
        try:
            fallback = launcher.promote(self, current, raw, previous)
        except (OSError, ValueError, subprocess.SubprocessError):
            # Portable or custom starters keep the normal download policy.
            # A pending migration must preserve its verified rollback file.
            if self.store.pending_menu(current) is not None:
                return
            fallback = None
        if fallback is not None:
            with suppress(OSError, ValueError):
                launcher.refresh_comments(self.store, current, raw)
            old = self._read(fallback, historical=True)
            previous = fallback
        if old is not None:
            if self.store.find(old) is None:
                return
            keep.add(old['app']['sha256'])
            self.store.track(old, previous)
        for digest in self.store.downloads():
            if digest in keep or Path(os.environ.get('APPIMAGE', '')).name == digest + '.AppImage':
                continue
            with suppress(OSError, ValueError, subprocess.SubprocessError):
                evidence = self.store.download_receipt(digest)
                if evidence is None:
                    continue
                candidate = self._read(evidence, historical=True)
                if (candidate['app']['sha256'] != digest or candidate['revision'] >= current['revision']):
                    continue
                self._read(raw, previous=candidate, historical=True)
                self.store.discard(candidate, evidence, raw)

    def _history(self, preference_bytes):
        # Both the older desktop preferences and newer store are untrusted
        # input. Enforce monotonicity even when a different starter is used.
        receipts = []
        for raw in (preference_bytes, self.store.history(), self.store.installed()):
            if raw is not None:
                receipts.append((self._read(raw, historical=True)['revision'], raw))
        before = None
        for _, raw in sorted(receipts):
            before = self._read(raw, previous=before, historical=True)
        return before

    def _fetch(self, before, cancelled, *, display=False):
        raw = self.transport(deadline=5).fetch_compact_catalog(cancelled=cancelled)
        try:
            record = self._read(raw, previous=before)
        except BackendError as error:
            if not display or error.code != 'compact_catalog_rollback':
                raise
            # A local test release can be ahead of the published channel.
            # Only display a signed, timely predecessor consistent with the
            # verified history. Never cache or pass it to the installer.
            item = self._read(raw, previous=before, historical=True)
            if (item['issued_at'] - 300 <= self.clock() < item['expires_at']
                    and not newer(item) and item['app']['version'] != feed.APP_VERSION
                    and feed.version_number(item['driver']['version'], '0.1.0.alpha3-') <=
                    feed.version_number(REVIEW.version, '0.1.0.alpha3-')
                    and feed.version_number(item['tag'], 'v0.1.0-pre-alpha.') <
                    feed.version_number(feed.TAG, 'v0.1.0-pre-alpha.')):
                checkpoint(cancelled)
                return item, None
            raise
        checkpoint(cancelled)
        self.store.remember(raw)
        return record, raw

    def check(self, cancelled, *, previous=None):
        """Manual comparison. The actual handoff verifies these bytes again."""
        with self.store.locked():
            return self._fetch(self._history(previous), cancelled, display=True)

    def _active(self):
        raw = self.store.installed()
        if raw is None:
            return None
        # Expiration prevents new installs. It does not revoke a version
        # already activated after a successful signed update.
        record = self._read(raw, historical=True)
        if not newer(record):
            return None
        if (feed.version_number(record['driver']['version'], '0.1.0.alpha3-') <
                feed.version_number(REVIEW.version, '0.1.0.alpha3-')
                or feed.version_number(record['tag'], 'v0.1.0-pre-alpha.') <=
                feed.version_number(feed.TAG, 'v0.1.0-pre-alpha.')):
            raise BackendError('compact_catalog_rollback')
        return record, raw

    def run(self, *, previous, automatic, manual, cancelled, progress):
        try:
            with self.store.locked():
                return self._run(preference(previous), automatic, manual, cancelled, progress)
        except (OSError, ValueError, subprocess.SubprocessError):
            return 'cancelled' if cancelled() else 'failed'

    def _run(self, previous, automatic, manual, cancelled, progress):
        checkpoint(cancelled)
        active = self._active()
        if active is None and self.store.directory == launcher.default_store():
            raw = self.store.installed()
            if raw is not None:
                current = self._read(raw, historical=True)
                if current['app']['version'] == feed.APP_VERSION and current['tag'] == feed.TAG:
                    self._retry_menu(current, raw)
        candidate = None
        if manual is not None:
            record = self._read(manual, previous=self._history(previous))
            if not newer(record):
                return 'local'
            self.store.remember(manual)
            candidate = record, manual
        elif automatic:
            # Offline, an expired catalog, or a public release older than a
            # local test build must not prevent use of an installed version.
            before = self._history(previous)
            try:
                record, raw = self._fetch(before, cancelled)
            except (OSError, BackendError):
                checkpoint(cancelled)
            else:
                if newer(record):
                    candidate = record, raw
        checkpoint(cancelled)
        if candidate is None and active is None:
            return 'local'
        if candidate is not None:
            try:
                return self._open(*candidate, True, cancelled, progress)
            except (OSError, ValueError, subprocess.SubprocessError):
                checkpoint(cancelled)
                if active is None or candidate[0]['app'] == active[0]['app']:
                    raise
                # A starter can be several versions older than the last good
                # app. Retry only that verified installation, never a download.
        return self._open(*active, False, cancelled, progress)

    def _open(self, record, raw, installing, cancelled, progress):
        version, driver = record['app']['version'], record['driver']['version']

        def show(phase, percent=-1):
            progress(phase, version, driver, percent)

        show('verifying')
        path = self.store.find(record)
        if path is None:
            if not installing:
                raise BackendError('update_image_missing')
            def write(stream):
                last = -1
                def notify(done, total):
                    nonlocal last
                    value = done * 100 // total
                    if value != last:
                        show('downloading', value)
                        last = value
                self.transport().fetch_compact_image(record, stream, cancelled=cancelled, progress=notify)
                show('verifying')
                self._read(raw, previous=record)
            show('downloading', 0)
            path = self.store.install(record, write, cancelled=cancelled)
        checkpoint(cancelled)
        if installing:
            self._read(raw, previous=record)
        show('starting')
        previous = self.store.installed()
        if installing and previous != raw:
            # A complete but unsuccessful candidate may be reused on retry or
            # retired later. Recording its provenance never changes activation.
            with suppress(OSError, ValueError):
                self.store.track(record, raw)

        def commit():
            checkpoint(cancelled)
            if installing:
                self._read(raw, previous=record)
                if previous != raw:
                    self.store.activate(raw)
        try:
            # A fresh starter cannot contain its own signed release receipt.
            # The incoming app has it in its archived launcher receipts.
            if self.start is launch and (previous is None or previous == raw or not installing):
                launch(path, record, commit, cancelled, parent_cleanup=False)
            else:
                self.start(path, record, commit, cancelled)
        except (OSError, ValueError, subprocess.SubprocessError):
            if installing and previous != raw and self.store.installed() == raw:
                self.store.undo_activation(raw, previous)
            raise
        if installing and previous != raw and (previous is not None or self.start is not launch):
            # Never translate a maintenance problem into a failed handoff.
            with suppress(OSError, ValueError, subprocess.SubprocessError):
                self._cleanup(record, raw, previous)
        return 'launched'
