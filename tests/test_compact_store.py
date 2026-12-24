#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Only synthetic AppImage-like bytes in a private temporary directory."""
import hashlib
import os
from pathlib import Path
import stat
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools/control_center'))
from artifacts import BackendError
from compact_store import UpdateStore

DATA = b'\x7fELF\x02\x01\x01\x00AI\x02' + bytes(7) + b'\x3e\x00' + bytes(44) + b'fixture' * 200000


def record(data=DATA):
    return {'app': dict(size=len(data), sha256=hashlib.sha256(data).hexdigest(),
                        filename='../../untrusted.AppImage')}


class Store(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.directory = self.root / 'local/share/updates'
        self.store = UpdateStore(self.directory)

    def put(self, data=DATA, *, item=None):
        return self.store.install(item or record(), lambda s: s.write(data), cancelled=lambda: False)

    def tracked(self):
        image = self.put()
        self.store.track(record(), b'older')
        self.store.activate(b'current')
        receipt = self.directory / ('download-' + image.stem + '.json')
        return image, receipt

    def test_retention_requires_the_store_lock(self):
        item = record()
        for operation in (lambda: self.store.track(item, b'older'),
                          lambda: list(self.store.downloads()),
                          lambda: self.store.download_receipt(item['app']['sha256']),
                          lambda: self.store.discard(item, b'older', b'current')):
            with self.assertRaises(BackendError):
                operation()
        self.assertFalse(self.directory.exists())

    def test_discard_only_removes_the_tracked_pair(self):
        with self.store.locked() as store:
            image, receipt = self.tracked()
            store.remember(b'newest')
            self.assertEqual(stat.S_IMODE(receipt.stat().st_mode), 0o600)
            store.track(record(), b'same digest, different receipt')
            self.assertEqual(store.download_receipt(image.stem), b'older')
            guests = ['random.AppImage', 'b' * 64 + '.AppImage', '.download-temp',
                      'download-' + 'A' * 64 + '.json', 'download-' + image.stem + '.json.bak']
            for name in guests:
                (self.directory / name).write_bytes(b'keep')
            self.assertEqual(list(store.downloads()), [image.stem])
            with self.assertRaises(BackendError):
                store.download_receipt('../outside')
            store.discard(record(), b'older', b'current')
            self.assertFalse(image.exists() or receipt.exists())
            self.assertEqual(store.installed(), b'current')
            self.assertEqual(store.history(), b'newest')
            for name in guests:
                self.assertEqual((self.directory / name).read_bytes(), b'keep')

    def test_missing_or_damaged_evidence_never_discards_an_image(self):
        with self.store.locked() as store:
            image, receipt = self.tracked()
            for raw in (None, b'', b'other', b'x' * 16385):
                if raw is None:
                    receipt.unlink()
                else:
                    receipt.write_bytes(raw)
                    receipt.chmod(0o600)
                with self.subTest(length=raw and len(raw)), self.assertRaises(BackendError):
                    store.discard(record(), b'older', b'current')
                self.assertEqual(image.read_bytes(), DATA)
                self.assertEqual(receipt.read_bytes() if receipt.exists() else None, raw)
            receipt.write_bytes(b'older')
            for data in (DATA[:-1], DATA[:-1] + b'!', DATA + b'!'):
                image.write_bytes(data)
                with self.assertRaises(BackendError):
                    store.discard(record(), b'older', b'current')
                self.assertEqual(image.read_bytes(), data)
                self.assertEqual(receipt.read_bytes(), b'older')

    def test_discard_requires_a_distinct_unchanged_activation(self):
        with self.store.locked() as store:
            image, receipt = self.tracked()
            for actual, expected in ((b'current', b'other'), (b'older', b'older'), (None, None)):
                if actual is None:
                    (self.directory / 'installed.json').unlink()
                else:
                    store.activate(actual)
                with self.subTest(active=expected), self.assertRaises(BackendError):
                    store.discard(record(), b'older', expected)
                self.assertEqual(store.installed(), actual)
                self.assertEqual(image.read_bytes(), DATA)
                self.assertEqual(receipt.read_bytes(), b'older')

    def test_interrupted_removal_is_retryable_and_never_loses_activation(self):
        with self.store.locked() as store:
            image, receipt = self.tracked()
            unlink = os.unlink
            for path in (image, receipt):
                def interrupted(name, *, dir_fd):
                    if name == path.name:
                        raise OSError('interrupted')
                    unlink(name, dir_fd=dir_fd)
                with patch('compact_store.os.unlink', side_effect=interrupted), self.assertRaises(BackendError):
                    store.discard(record(), b'older', b'current')
                self.assertEqual(image.exists(), path == image)
                self.assertEqual(receipt.read_bytes(), b'older')
                self.assertEqual(store.installed(), b'current')
            store.discard(record(), b'older', b'current')
            self.assertFalse(image.exists() or receipt.exists())
            self.assertEqual(store.installed(), b'current')

    def test_discard_refuses_links_and_unsafe_permissions_even_for_matching_bytes(self):
        with self.store.locked() as store:
            image, receipt = self.tracked()
            for path in (image, receipt, self.directory / 'installed.json'):
                victim = self.root / 'outside'
                original = path.read_bytes()
                path.rename(victim)
                for link in (path.symlink_to, path.hardlink_to):
                    link(victim)
                    with self.subTest(path=path.name, link=link.__name__), self.assertRaises(BackendError):
                        store.discard(record(), b'older', b'current')
                    if path == receipt:
                        with self.assertRaises(BackendError):
                            store.track(record(), b'older')
                    self.assertEqual(victim.read_bytes(), original)
                    self.assertEqual(image.read_bytes(), DATA)
                    self.assertEqual(receipt.read_bytes(), b'older')
                    path.unlink()
                victim.rename(path)
                mode = stat.S_IMODE(path.stat().st_mode)
                path.chmod(mode | 0o040)
                with self.assertRaises(BackendError):
                    store.discard(record(), b'older', b'current')
                path.chmod(mode)

    def test_replaced_file_after_verification_is_preserved(self):
        with self.store.locked() as store:
            image, receipt = self.tracked()
            installed = store.installed
            for path in (image, receipt):
                def swap():
                    replacement = self.root / 'replacement'
                    replacement.write_bytes(path.read_bytes())
                    replacement.chmod(stat.S_IMODE(path.stat().st_mode))
                    replacement.replace(path)
                    return installed()
                with patch.object(store, 'installed', side_effect=swap), self.assertRaises(BackendError):
                    store.discard(record(), b'older', b'current')
                self.assertEqual(image.read_bytes(), DATA)
                self.assertEqual(receipt.read_bytes(), b'older')

    def test_receipt_replaced_after_removing_the_image_is_preserved(self):
        with self.store.locked() as store:
            image, receipt = self.tracked()
            unlink = os.unlink
            def swap(name, *, dir_fd):
                unlink(name, dir_fd=dir_fd)
                if name == image.name:
                    replacement = self.root / 'new'
                    replacement.write_bytes(b'changed')
                    replacement.chmod(0o600)
                    replacement.replace(receipt)
            with patch('compact_store.os.unlink', side_effect=swap), self.assertRaises(BackendError):
                store.discard(record(), b'older', b'current')
            self.assertFalse(image.exists())
            self.assertEqual(receipt.read_bytes(), b'changed')
            self.assertEqual(store.installed(), b'current')

    def test_discard_refuses_directory_swap(self):
        with self.store.locked() as store:
            image, receipt = self.tracked()
            renamed = self.root / 'renamed'
            self.directory.rename(renamed)
            self.directory.mkdir(mode=0o700)
            image.write_bytes(b'foreign image')
            receipt.write_bytes(b'foreign receipt')
            with self.assertRaises(BackendError):
                store.discard(record(), b'older', b'current')
            self.assertEqual((renamed / image.name).read_bytes(), DATA)
            self.assertEqual((renamed / receipt.name).read_bytes(), b'older')
            self.assertEqual(image.read_bytes(), b'foreign image')
            self.assertEqual(receipt.read_bytes(), b'foreign receipt')

    def test_before_handoff_only_reads_while_legacy_starter_holds_lock(self):
        child = UpdateStore(self.directory)
        with self.assertRaises(BackendError):
            child.before_handoff()
        self.assertFalse(self.directory.exists())
        with self.store.locked() as parent:
            self.assertIsNone(child.before_handoff())
            parent.activate(b'previous')
            parent.remember(b'next')
            self.assertEqual(child.before_handoff(), b'previous')
            with self.assertRaises(BackendError):
                child.installed()
            with self.assertRaises(BackendError):
                parent.before_handoff()
            self.assertEqual(parent.installed(), b'previous')
            self.assertEqual(parent.history(), b'next')
        with self.assertRaises(BackendError):
            child.before_handoff()
        with child.locked():
            self.assertEqual(child.installed(), b'previous')

    def test_legacy_handoff_rejects_replaced_receipt_and_releases_descriptor(self):
        child = UpdateStore(self.directory)
        with self.store.locked() as parent:
            parent.activate(b'previous')
            path = self.directory / 'installed.json'
            target = self.root / 'outside'
            path.rename(target)
            path.symlink_to(target)
            with self.assertRaises(BackendError):
                child.before_handoff()
            path.unlink()
            target.rename(path)
            self.assertEqual(child.before_handoff(), b'previous')

    def test_inert_outside_lock_and_never_root(self):
        for fn in (self.store.history, self.store.installed, self.put):
            with self.assertRaises(BackendError):
                fn()
        with patch('compact_store.os.geteuid', return_value=0), self.assertRaises(BackendError):
            with self.store.locked():
                self.fail('unexpected root access')
        self.assertFalse(self.directory.exists())

    def test_exclusive_and_released_after_exception(self):
        other = UpdateStore(self.directory)
        with self.assertRaisesRegex(RuntimeError, 'inside'):
            with self.store.locked():
                for same in (self.store, other):
                    with self.assertRaises(BackendError):
                        with same.locked():
                            self.fail('duplicate lock')
                self.store.remember(b'first')
                raise RuntimeError('inside')
        with other.locked():
            self.assertEqual(other.history(), b'first')

    def test_private_opaque_catalogs_have_separate_atomic_updates(self):
        with self.store.locked() as store:
            self.assertEqual(stat.S_IMODE(self.directory.stat().st_mode), 0o700)
            self.assertIsNone(store.history())
            self.assertIsNone(store.installed())
            store.remember(b'a' * 16384)
            store.activate(b'old')
            self.assertEqual(store.history(), b'a' * 16384)
            store.remember(b'new')
            self.assertEqual(store.history(), b'new')
            self.assertEqual(store.installed(), b'old')
            for name in ('history.json', 'installed.json'):
                self.assertEqual(stat.S_IMODE((self.directory / name).stat().st_mode), 0o600)
            for raw in (b'', 'wrong', b'b' * 16385):
                with self.assertRaises(BackendError):
                    store.remember(raw)
            self.assertEqual(store.history(), b'new')
            for raw in (b'', b'x' * 16385):
                (self.directory / 'history.json').write_bytes(raw)
                with self.assertRaises(BackendError):
                    store.history()

    def test_content_addressed_image_and_damage_recovery(self):
        def write(stream):
            self.assertEqual(stat.S_IMODE(os.fstat(stream.fileno()).st_mode), 0o600)
            stream.write(DATA)
        with self.store.locked() as store:
            self.assertIsNone(store.find(record()))
            path = store.install(record(), write, cancelled=lambda: False)
            self.assertEqual(path, self.directory / (record()['app']['sha256'] + '.AppImage'))
            self.assertEqual(store.find(record()), path)
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o700)
            for data in (DATA[:-1], DATA + b'!', DATA[:-1] + b'!'):
                path.write_bytes(data)
                self.assertIsNone(store.find(record()))
            self.assertEqual(self.put(), path)
            self.assertEqual(store.find(record()), path)
            newer = self.put(DATA + b'+', item=record(DATA + b'+'))
            self.assertNotEqual(path, newer)
            self.assertEqual(path.read_bytes(), DATA)
            self.assertIsNone(store.installed())

    def test_wrong_hash_size_or_elf_never_published(self):
        with self.store.locked():
            for content in (DATA[:-1], DATA + b'x', DATA[:-1] + b'!'):
                with self.assertRaises(BackendError):
                    self.put(content)
            for content in (b'X' + DATA[1:], DATA[:10] + b'\x01' + DATA[11:],
                            DATA[:18] + b'\x00\x00' + DATA[20:]):
                with self.assertRaises(BackendError):
                    self.put(content, item=record(content))
            self.assertFalse(list(self.directory.iterdir()))

    def test_untrusted_record_cannot_select_path_or_unbound_size(self):
        with self.store.locked():
            for delta in (dict(sha256='../unsafe'), dict(sha256='a' * 65), dict(size=True),
                          dict(size=1), dict(size=512 * 1024**2 + 1), dict(sha256='A' * 64)):
                item = record()
                item['app'].update(delta)
                with self.assertRaises(BackendError):
                    self.put(item=item)
                with self.assertRaises(BackendError):
                    self.store.find(item)
            self.assertFalse(list(self.directory.iterdir()))

    def test_cancel_before_write_during_verification_or_before_commit(self):
        with self.store.locked():
            for stop in (1, 2, 3, 4, 5):
                count = iter(range(1, 10))
                with self.assertRaisesRegex(BackendError, 'release_download_cancelled'):
                    self.store.install(record(), lambda s: s.write(DATA), cancelled=lambda: next(count) >= stop)
                self.assertFalse(list(self.directory.iterdir()))

    def test_failed_write_or_rename_never_discards_existing_files(self):
        def broken(stream):
            stream.write(b'partial')
            raise OSError('private pathname')
        with self.store.locked() as store:
            path = self.put()
            store.activate(b'activated')
            with self.assertRaisesRegex(BackendError, '^update_store_unavailable$'):
                store.install(record(), broken, cancelled=lambda: False)
            with patch('compact_store.os.replace', side_effect=OSError('private')):
                with self.assertRaises(BackendError):
                    store.activate(b'next')
                with self.assertRaises(BackendError):
                    self.put()
            self.assertEqual(store.installed(), b'activated')
            self.assertEqual(store.find(record()), path)
            self.assertEqual(set(self.directory.iterdir()), {path, self.directory / 'installed.json'})

    def test_symlink_or_shared_directories_refused(self):
        (self.root / 'alias').symlink_to(self.root, target_is_directory=True)
        shared = self.root / 'shared'
        shared.mkdir()
        shared.chmod(0o777)
        for directory in (Path('relative'), self.root / '..' / 'escape', shared,
                          shared / 'updates', self.root / 'alias' / 'updates'):
            with self.assertRaises(BackendError):
                with UpdateStore(directory).locked():
                    self.fail('unsafe directory opened')
        self.assertFalse((shared / 'updates').exists())
        self.assertFalse((self.root / 'updates').exists())

    def test_replaced_directory_invalidates_lock_and_preserves_outside_files(self):
        old = self.root / 'prior'
        def write(stream):
            stream.write(DATA)
            self.directory.rename(old)
            self.directory.mkdir(mode=0o700)
        with self.store.locked() as store:
            with self.assertRaises(BackendError):
                store.install(record(), write, cancelled=lambda: False)
            with self.assertRaises(BackendError):
                store.history()
        self.assertFalse(list(self.directory.iterdir()))
        self.assertFalse(list(old.iterdir()))

    def test_never_follows_unsafe_metadata_or_image(self):
        victim = self.root / 'outside'
        victim.write_bytes(b'old')
        with self.store.locked() as store:
            for name, read, write in (('history.json', store.history, lambda: store.remember(b'new')),
                                      (record()['app']['sha256'] + '.AppImage',
                                       lambda: store.find(record()), self.put)):
                path = self.directory / name
                def create_readable_file():
                    # A restrictive umask can turn touch(mode=0o644) into valid 0600 metadata.
                    path.touch(exist_ok=False)
                    path.chmod(0o644)

                for create in (lambda: path.symlink_to(victim), lambda: os.link(victim, path),
                               lambda: os.mkfifo(path), create_readable_file):
                    create()
                    for function in (read, write):
                        with self.assertRaises(BackendError):
                            function()
                    path.unlink()
                    self.assertEqual(victim.read_bytes(), b'old')


if __name__ == '__main__':
    unittest.main()
