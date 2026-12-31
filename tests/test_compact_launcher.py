#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Isolated transitions with synthetic images. Never touch the real menu or network."""
from contextlib import nullcontext
import errno
import hashlib
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from test_compact_updater import DATA, catalog, encode, future, u
import compact_launcher as menu


class Launcher(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.enterContext(patch.dict(os.environ, {'HOME': tmp.name}, clear=True))
        self.base = self.home / 'bundle'
        self.receipts = self.base / 'launcher-receipts'
        self.receipts.mkdir(parents=True)
        policy = u.feed.POLICY_NAME
        (self.base / policy).write_bytes((catalog.ASSETS / policy).read_bytes())
        self.enterContext(patch.object(u.feed, 'verified_envelope', side_effect=lambda raw, policy: raw))
        self.app = u.AppUpdater(self.base, clock=lambda: catalog.NOW)
        self.store = self.enterContext(self.app.store.locked())
        self.apps = self.home / 'Applications'
        self.apps.mkdir()
        self.stable = self.apps / menu.STABLE
        self.entry = self.home / '.local/share/applications' / menu.ENTRY
        self.entry.parent.mkdir()
        self.versions, self.raw, self.data, self.paths = {}, {}, {}, {}
        for n in (25, 26, 27, 28, 31, 32, 33, 37, 46, 47):
            item = future(n, same_driver=True)
            data = DATA[:100] + str(n).encode()
            sha = hashlib.sha256(data).hexdigest()
            item['app'].update(sha256=sha, size=len(data))
            self.versions[n], self.raw[n], self.data[n] = item, encode(item), data
            self.paths[n] = self.store.directory / (sha + '.AppImage')
            if n < 33:
                (self.receipts / f'{n}.json').write_bytes(self.raw[n])

    def download(self, n):
        self.store.install(self.versions[n], lambda f: f.write(self.data[n]), cancelled=lambda: False)
        self.store.track(self.versions[n], self.raw[n])

    def setup_menu(self, *, versioned=True, previous=27, starter=26, target=28):
        self.start = self.apps / self.versions[starter]['app']['filename'] if versioned else self.stable
        self.start.write_bytes(self.data[starter])
        self.start.chmod(0o755)
        self.text = ('[Desktop Entry]\nType=Application\nName=GameSir Control Center\n'
                     f'Exec={self.start}\nTryExec={self.start}\nX-CachyOS-PI-AppImage={self.start}\n'
                     'Icon=gamesir\nComment[de]=Controller einrichten\n')
        self.entry.write_text(self.text)
        self.entry.chmod(0o644)
        if previous is not None:
            self.download(previous)
        self.download(target)
        self.store.activate(self.raw[target])
        os.environ['APPIMAGE'] = str(self.paths[target])

    def promote(self, n=28, prior=27):
        self.app._cleanup(self.versions[n], self.raw[n], self.raw[prior] if prior else None)

    def direct(self):
        menu.promote(self.app, self.versions[28], self.raw[28], self.raw[27])

    def verify_pair(self, n, prior):
        self.assertEqual(self.stable.read_bytes(), self.data[n])
        self.assertFalse(self.stable.is_symlink())
        self.assertTrue(os.access(self.stable, os.X_OK))
        self.assertEqual(self.entry.read_text(), self.text.replace(str(self.start), str(self.stable)))
        self.assertEqual(self.store.installed(), self.raw[n])
        self.assertEqual(self.store.find(self.versions[prior]), self.paths[prior])
        self.assertEqual(set(self.home.rglob('*.AppImage')), {self.stable, self.paths[prior]})
        self.assertEqual(self.paths[prior].read_bytes(), self.data[prior])
        self.assertFalse(list(self.home.rglob('.gamesir-*')))
        self.assertFalse(list(self.store.directory.glob('menu-*.json')))

    def test_versioned_migration_and_two_more_updates(self):
        self.setup_menu()
        self.promote()
        self.verify_pair(28, 27)
        os.environ['APPIMAGE'] = str(self.stable)
        inode = self.entry.stat().st_ino
        for n, prior in ((31, 28), (32, 31), (33, 32)):
            self.download(n)
            self.store.activate(self.raw[n])
            self.promote(n, prior)
            self.verify_pair(n, prior)
            self.assertEqual(inode, self.entry.stat().st_ino)

    def test_stable_name_keeps_entry_intact(self):
        self.setup_menu(versioned=False)
        old = self.entry.stat()
        self.promote()
        self.verify_pair(28, 27)
        self.assertTrue(os.path.samestat(old, self.entry.stat()))

    def test_first_upgrade_preserves_verified_original_without_receipt(self):
        self.setup_menu(previous=None)
        self.promote(prior=None)
        self.verify_pair(28, 26)

    def test_alpha31_menu_without_stored_history_requires_bundled_receipt(self):
        self.setup_menu(starter=31, previous=None, target=32)
        receipt = self.receipts / '31.json'
        receipt.unlink()
        self.promote(32, None)
        self.assertEqual(self.start.read_bytes(), self.data[31])
        self.assertEqual(self.entry.read_text(), self.text)
        self.assertFalse(self.stable.exists())
        receipt.write_bytes(self.raw[31])
        self.promote(32, None)
        self.verify_pair(32, 31)

    def test_alpha25_stable_starter_skips_straight_to_alpha33(self):
        self.setup_menu(versioned=False, starter=25, previous=None, target=33)
        self.promote(33, None)
        self.verify_pair(33, 25)

    def test_alpha_comments_after_legacy_promotion(self):
        self.setup_menu(versioned=False, starter=32, previous=None, target=33)
        old = 'Comment=Set up, repair and remove the GameSir driver (PRE-ALPHA)\r\n'
        custom = 'Comment[fr]=Mon projet (PRE-ALPHA)\r\n'
        self.entry.write_bytes((self.text + old + custom).encode())
        self.promote(33, None)
        self.assertEqual(self.entry.read_bytes(), (self.text + old.replace('PRE-ALPHA', 'ALPHA') + custom).encode())
        inode = self.entry.stat().st_ino
        self.app._retry_menu(self.versions[33], self.raw[33])
        self.assertEqual(inode, self.entry.stat().st_ino)

    def after_parent(self):
        # The fixture already holds the update lock for this entire test.
        with patch.object(self.store, 'locked', return_value=nullcontext(self.store)):
            self.app._legacy_cleanup(None, True)

    def test_alpha_comments_after_pre_alpha_parent_handles_promotion(self):
        self.setup_menu(versioned=False, starter=32, previous=None, target=47)
        old = 'Comment[de]=GameSir-Treiber einrichten, reparieren und entfernen (PRE-ALPHA)'
        self.text = self.text.replace('Comment[de]=Controller einrichten', old)
        self.entry.write_text(self.text)
        self.after_parent()  # Wrong starter bytes, do not edit.
        self.assertEqual(self.entry.read_text(), self.text)
        with patch.object(menu, 'refresh_comments'):
            self.promote(47, None)  # Simulate the old parent's original comments.
        self.assertEqual(self.entry.read_text(), self.text)
        self.after_parent()
        self.text = self.text.replace('(PRE-ALPHA)', '(ALPHA)')
        self.verify_pair(47, 32)

    def test_alpha_comments_wait_for_complete_promotion_and_retry_safely(self):
        self.setup_menu(versioned=False, starter=32, previous=None, target=33)
        self.text += 'Comment=Set up, repair and remove the GameSir driver (PRE-ALPHA)\n'
        self.entry.write_text(self.text)
        with patch.object(self.store, 'retire_duplicate', side_effect=PermissionError()):
            self.promote(33, None)
        self.after_parent()
        self.assertEqual(self.entry.read_text(), self.text)
        os.environ['APPIMAGE'] = str(self.stable)
        with patch.object(menu, 'replace_menu', side_effect=PermissionError()):
            self.app._retry_menu(self.versions[33], self.raw[33])
        self.verify_pair(33, 32)
        self.app._retry_menu(self.versions[33], self.raw[33])
        self.text = self.text.replace('(PRE-ALPHA)', '(ALPHA)')
        self.verify_pair(33, 32)

    def alpha_starter(self, starter=33, previous=32, target=37):
        self.setup_menu(starter=starter, previous=previous, target=target)
        alias = self.apps / menu.alpha_name(self.versions[starter])
        self.start.rename(alias)
        self.text = self.text.replace(str(self.start), str(alias))
        self.start = alias
        self.entry.write_text(self.text)

    def test_alpha_name_needs_exact_receipt_before_promotion(self):
        self.alpha_starter()
        self.promote(37, 32)
        self.assertFalse(self.stable.exists())
        self.assertEqual(self.start.read_bytes(), self.data[33])
        (self.receipts / '33.json').write_bytes(self.raw[33])
        self.start.write_bytes(self.data[32])
        self.promote(37, 32)
        self.assertFalse(self.stable.exists())
        self.start.write_bytes(self.data[33])
        self.promote(37, 32)
        self.verify_pair(37, 33)

    def test_alpha37_download_name_migrates_to_alpha46_with_only_one_fallback(self):
        self.alpha_starter(starter=37, previous=33, target=46)
        (self.receipts / 'compact-rev16.json').write_bytes(self.raw[37])
        self.promote(46, 33)
        self.verify_pair(46, 37)

    def test_alpha46_download_name_migrates_to_alpha47_with_only_one_fallback(self):
        self.alpha_starter(starter=46, previous=37, target=47)
        self.promote(47, 37)
        self.assertFalse(self.stable.exists())
        self.assertEqual(self.start.read_bytes(), self.data[46])
        (self.receipts / 'compact-rev17.json').write_bytes(self.raw[46])
        self.promote(47, 37)
        self.verify_pair(47, 46)

    def test_alpha_marker_retains_exact_name_on_retry(self):
        self.alpha_starter()
        (self.receipts / '33.json').write_bytes(self.raw[33])
        real = menu.replace_menu
        def stop(*args):
            real(*args)
            raise OSError('interrupted')
        with patch.object(menu, 'replace_menu', side_effect=stop):
            self.promote(37, 32)
        self.assertTrue(self.start.exists())
        os.environ['APPIMAGE'] = str(self.stable)
        self.app._retry_menu(self.versions[37], self.raw[37])
        self.verify_pair(37, 33)

    def test_no_alias_for_older_or_guessed_release(self):
        self.setup_menu(starter=32, previous=None, target=33)
        self.assertIsNone(menu.alpha_name(self.versions[32]))
        for label in ('ALPHA', 'BETA', 'PRE-ALPHA-ALPHA'):
            with self.assertRaises(ValueError):
                menu.menu(self.text.replace('PRE-ALPHA', label).encode(), self.apps)

    def test_direct_skip_then_next_alpha(self):
        self.setup_menu(starter=25, previous=None, target=33)
        self.promote(33, None)
        self.verify_pair(33, 25)
        os.environ['APPIMAGE'] = str(self.stable)
        for n, prior in ((37, 33), (46, 37), (47, 46)):
            self.download(n)
            self.store.activate(self.raw[n])
            self.promote(n, prior)
            self.verify_pair(n, prior)

    def test_damaged_download_never_replaces_menu(self):
        self.setup_menu()
        self.paths[28].write_bytes(b'wrong')
        self.promote()
        self.assertEqual(self.entry.read_text(), self.text)
        self.assertFalse(self.stable.exists())

    def test_changed_original_and_foreign_stable_destination(self):
        self.setup_menu()
        self.stable.write_bytes(b'personal')
        with self.assertRaises(ValueError):
            self.direct()
        self.assertEqual(self.stable.read_bytes(), b'personal')
        self.stable.unlink()
        self.start.write_bytes(self.data[25])
        with self.assertRaises(ValueError):
            self.direct()
        self.assertEqual(self.start.read_bytes(), self.data[25])
        self.assertFalse(self.stable.exists())

    def test_modified_entry_ambiguous_path_and_desktop_actions(self):
        self.setup_menu()
        for value in (self.text + 'Exec=/bin/true\n', self.text + 'DBusActivatable=true\n',
                      self.text.replace('Exec=', 'Exec=env X=1 ', 1), self.text + '[Desktop Action A]\n',
                      self.text.replace('TryExec=', 'TryExec=/other'), self.text.replace('Type=', 'Hidden='),
                      self.text.replace(str(self.start), '/tmp/' + self.start.name)):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.entry.write_text(value)
                self.direct()
            self.assertEqual(self.entry.read_text(), value)
            self.assertFalse(self.stable.exists())
        self.assertEqual(self.start.read_bytes(), self.data[26])

    def test_foreign_launcher_and_portable_installation(self):
        self.setup_menu()
        for k, v in (('APPIMAGE', '/other'), ('XDG_DATA_HOME', '/elsewhere'), ('TARGET_APPIMAGE', 'x')):
            with patch.dict(os.environ, {k: v}):
                try:
                    self.promote()
                except ValueError:
                    pass
                self.assertFalse(self.stable.exists())
        Path(str(self.start) + '.home').mkdir()
        with self.assertRaises(ValueError):
            self.direct()

    def test_symlink_hardlink_and_unsafe_permissions_refused(self):
        self.setup_menu()
        for path in (self.start, self.entry):
            original = self.home / 'external'
            path.rename(original)
            for link in (path.symlink_to, path.hardlink_to):
                link(original)
                with self.assertRaises(ValueError):
                    self.direct()
                path.unlink()
            original.rename(path)
            bits = path.stat().st_mode
            path.chmod(0o777)
            with self.assertRaises(ValueError):
                self.direct()
            path.chmod(bits)
        self.assertFalse(self.stable.exists())

    def test_wrong_directory_owner_or_write_access(self):
        self.setup_menu()
        for path in (self.apps, self.entry.parent):
            path.chmod(0o777)
            with self.assertRaises(ValueError):
                self.direct()
            path.chmod(0o755)
        self.assertFalse(self.stable.exists())

    def test_failed_menu_rewrite_then_retry_without_another_download(self):
        self.setup_menu()
        with patch.object(menu, 'replace_menu', side_effect=OSError(errno.ENOSPC, 'disk full')):
            with self.assertRaises(OSError):
                self.direct()
        self.assertEqual(self.entry.read_text(), self.text)
        self.assertEqual(self.start.read_bytes(), self.data[26])
        self.assertFalse(self.stable.exists())
        self.assertEqual(self.store.installed(), self.raw[28])
        self.assertEqual(self.paths[27].read_bytes(), self.data[27])
        self.app._retry_menu(self.versions[28], self.raw[28])
        self.verify_pair(28, 27)

    def test_staging_disk_full_preserves_both_old_versions(self):
        self.setup_menu(versioned=False)
        with patch.object(menu.shutil, 'copyfileobj', side_effect=OSError(errno.ENOSPC, 'disk full')):
            with self.assertRaisesRegex(u.BackendError, 'update_store_unavailable'):
                self.direct()
        self.assertEqual(self.stable.read_bytes(), self.data[26])
        self.assertEqual(self.paths[27].read_bytes(), self.data[27])
        self.assertFalse(list(self.apps.glob('.gamesir-*')))
        self.app._retry_menu(self.versions[28], self.raw[28])
        self.verify_pair(28, 27)

    def test_partial_write_detected_before_replacement(self):
        self.setup_menu()
        with patch.object(menu.shutil, 'copyfileobj', side_effect=lambda f, out: out.write(b'bad')):
            with self.assertRaises(ValueError):
                self.direct()
        self.assertFalse(self.stable.exists())
        self.assertEqual(self.start.read_bytes(), self.data[26])
        self.assertEqual(self.entry.read_text(), self.text)

    def test_concurrent_desktop_change_stops_switch(self):
        self.setup_menu()
        original = menu.replace_menu
        def change(*args):
            self.entry.write_text('replacement')
            original(*args)
        with patch.object(menu, 'replace_menu', side_effect=change), self.assertRaises(ValueError):
            self.direct()
        self.assertEqual(self.entry.read_text(), 'replacement')
        self.assertEqual(self.start.read_bytes(), self.data[26])
        self.assertEqual(self.paths[27].read_bytes(), self.data[27])

    def test_newer_installation_wins(self):
        self.setup_menu()
        self.store.activate(self.raw[31])
        self.promote()
        self.assertFalse(self.stable.exists())
        self.assertEqual(self.store.installed(), self.raw[31])

    def test_broken_ack_never_switches_menu(self):
        self.setup_menu(starter=28, previous=None, target=31)
        self.download(47)
        def broken(path, record, commit, cancelled):
            commit()
            raise BrokenPipeError()
        self.app.start = broken
        with self.assertRaises(BrokenPipeError):
            self.app._open(self.versions[47], self.raw[47], True, lambda: False, lambda *args: None)
        self.assertEqual(self.store.installed(), self.raw[31])
        self.assertEqual(self.paths[31].read_bytes(), self.data[31])
        self.assertEqual(self.start.read_bytes(), self.data[28])
        self.assertFalse(self.stable.exists())
        self.assertIsNone(self.store.pending_menu(self.versions[47]))

    def retry_stable(self):
        os.environ['APPIMAGE'] = str(self.stable)
        self.app._retry_menu(self.versions[28], self.raw[28])
        self.verify_pair(28, 27)

    def test_interruption_after_image_publish(self):
        self.setup_menu()
        publish = menu.publish_image
        def interrupted(*args):
            publish(*args)
            raise OSError('sync')
        with patch.object(menu, 'publish_image', side_effect=interrupted):
            self.promote()
        self.assertEqual(self.stable.read_bytes(), self.data[28])
        self.assertEqual(self.entry.read_text(), self.text)
        self.assertEqual(self.start.read_bytes(), self.data[26])
        self.app._retry_menu(self.versions[28], self.raw[28])
        self.verify_pair(28, 27)

    def test_interruption_after_menu_replace(self):
        self.setup_menu()
        replace = menu.replace_menu
        def interrupted(*args):
            replace(*args)
            raise OSError('sync')
        with patch.object(menu, 'replace_menu', side_effect=interrupted):
            self.promote()
        self.assertEqual(self.start.read_bytes(), self.data[26])
        self.assertEqual(self.stable.read_bytes(), self.data[28])
        self.assertIn('Exec=' + str(self.stable), self.entry.read_text())
        self.retry_stable()

    def test_failed_unlink_after_migration(self):
        self.setup_menu()
        unlink = os.unlink
        def interrupted(name, *args, **kwargs):
            if name == self.start.name:
                raise PermissionError()
            return unlink(name, *args, **kwargs)
        with patch.object(menu.os, 'unlink', side_effect=interrupted):
            self.promote()
        self.assertIn('Exec=' + str(self.stable), self.entry.read_text())
        self.assertEqual(self.start.read_bytes(), self.data[26])
        self.assertEqual(self.paths[27].read_bytes(), self.data[27])
        self.assertEqual(self.paths[28].read_bytes(), self.data[28])
        self.retry_stable()

    def test_failed_cleanup_after_stable_replacement(self):
        self.setup_menu(versioned=False)
        with patch.object(self.store, 'retire_duplicate', side_effect=PermissionError()):
            self.promote()
        self.assertEqual(self.stable.read_bytes(), self.data[28])
        self.assertEqual(self.paths[27].read_bytes(), self.data[27])
        self.assertEqual(self.paths[28].read_bytes(), self.data[28])
        self.retry_stable()

    def test_next_update_in_same_window(self):
        self.setup_menu()
        self.promote()
        self.verify_pair(28, 27)
        self.download(31)
        self.store.activate(self.raw[31])
        self.promote(31, 28)
        self.verify_pair(31, 28)

    def test_packaged_extraction_wrapper(self):
        self.setup_menu()
        self.text = self.text.replace('Exec=' + str(self.start),
                                      'Exec=/usr/bin/env -- APPIMAGE_EXTRACT_AND_RUN=1 "' + str(self.start) + '"', 1)
        self.entry.write_text(self.text)
        self.promote()
        self.verify_pair(28, 27)


if __name__ == '__main__':
    unittest.main()
