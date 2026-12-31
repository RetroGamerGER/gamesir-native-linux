#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Isolated update lifecycle. No live network, signing or executable launches."""
import copy
import hashlib
import io
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

import test_compact_catalog as catalog
from test_compact_store import DATA
from test_control_center_release_download import Client, Reply
import compact_updater as u
from artifacts import BackendError
from package_wire import encode
from release_download import COMPACT_URL, PREFIX, ReleaseDownloader


def future(n=48, same_driver=False):
    item = catalog.example()
    # Local-only builds never consume a signed catalog revision.
    local = (29, 30, 34, 35, 36, 38, 39, 40, 41, 42, 43, 44, 45)
    assert n not in local
    item['revision'] = n - 16 - sum(version < n for version in local)
    item['tag'] = 'v0.1.0-pre-alpha.' + str(item['revision'] + 1)
    item['app'].update(version=f'0.1.0.alpha{n}', size=len(DATA), sha256=hashlib.sha256(DATA).hexdigest())
    prior_driver = {25: 31, 26: 32, 27: 32, 28: 32, 31: 35, 32: 36, 33: 37, 37: 38}.get(n)
    if prior_driver:
        item['driver'].update(version=f'0.1.0.alpha3-{prior_driver}', sha256='4' * 64)
    elif n > 47 and not same_driver:
        item['driver'].update(version=f'0.1.0.alpha3-{n + 2}', sha256='5' * 64)
    for k, name in u.feed.filenames(item['app']['version'], item['driver']['version']).items():
        item[k]['filename'] = name
    return item


class Update(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name) / 'updates'
        self.client = Client([])
        self.launched, self.events = [], []
        self.now = catalog.NOW
        self.stop = False
        self.updater = u.AppUpdater(catalog.ASSETS, self.directory, clock=lambda: self.now,
                                    transport=lambda **kw: ReleaseDownloader(self.client, **kw),
                                    start=self.start)
        self.store = self.updater.store
        self.item = future()
        self.raw = encode(self.item)
        # No production key or signatures. Real signed history is checked in a separate test.
        self.verify = self.enterContext(patch.object(u.feed, 'verified_envelope',
                                                     side_effect=lambda raw, policy: raw))

    def start(self, path, item, commit, cancelled):
        self.assertEqual(path.parent, self.directory)
        self.assertEqual(path.read_bytes(), DATA)
        self.assertFalse(cancelled())
        commit()
        self.launched.append(item)

    def simulate(self, *replies, previous=None, manual=None, automatic=True):
        self.client.replies.extend(replies)
        result = self.updater.run(previous=previous, automatic=automatic, manual=manual,
                                  cancelled=lambda: self.stop,
                                  progress=lambda *args: self.events.append(args))
        self.assertFalse(self.client.replies)
        return result

    def test_auto_check_image_download_and_offline_reopen_of_activated_build(self):
        self.assertEqual(self.simulate(Reply(self.raw), Reply(DATA)), 'launched')
        self.assertEqual([url for url, _ in self.client.calls],
                         [COMPACT_URL, PREFIX + self.item['tag'] + '/' + self.item['app']['filename']])
        self.assertLessEqual(self.client.calls[0][1], 5)
        self.assertEqual(self.launched, [self.item])
        self.assertIn(('downloading', '0.1.0.alpha48', '0.1.0.alpha3-50', 100), self.events)
        self.assertEqual([e[0] for e in self.events[-2:]], ['verifying', 'starting'])
        self.assertEqual(self.simulate(Reply(self.raw)), 'launched')  # No repeat image download.
        self.now += 4000
        self.assertEqual(self.simulate(OSError('offline')), 'launched')
        self.assertEqual(self.simulate(automatic=False), 'launched')
        self.assertEqual(len(self.client.calls), 4)
        self.assertEqual(self.launched, [self.item] * 4)

    def test_alpha33_starter_can_skip_directly_to_alpha47(self):
        self.assert_upgrade_from(15, 33)

    def test_alpha37_starter_downloads_alpha47_with_driver_upgrade(self):
        self.assert_upgrade_from(16, 37)

    def test_latest_public_starter_downloads_alpha47_with_unchanged_driver(self):
        self.assert_upgrade_from(17, 46, same_driver=True)

    def assert_upgrade_from(self, revision, version, *, same_driver=False):
        # The candidate is synthetic. Validate the real publisher's previous
        # receipt, then simulate the old client with its original driver pin.
        from dataclasses import replace
        from package_catalog import verified_envelope
        raw = (catalog.ROOT / f'tests/fixtures/compact-rev{revision}.json').read_bytes()
        policy = u.feed.policy((catalog.ASSETS / u.feed.POLICY_NAME).read_bytes())
        payload = verified_envelope(raw, policy)
        prev = u.feed.validate(payload, now=self.now, historical=True)
        driver = prev['driver']
        prior = replace(u.REVIEW, version=driver['version'], size=driver['size'], digest=driver['sha256'])
        self.now = prev['issued_at'] + 1
        target = dict(future(47), issued_at=self.now, expires_at=self.now + 3600)
        self.assertEqual(prev['app']['version'], f'0.1.0.alpha{version}')
        if same_driver:
            self.assertEqual(target['driver'], driver)
        else:
            self.assertNotEqual(target['driver'], driver)
        candidate = encode(target)
        self.verify.side_effect = lambda value, trust: candidate if value == candidate else verified_envelope(value, trust)
        with (patch.object(u.feed, 'APP_VERSION', prev['app']['version']),
              patch.object(u.feed, 'TAG', prev['tag']), patch.object(u.feed, 'REVIEW', prior),
              patch.object(u, 'REVIEW', prior)):
            self.assertEqual(self.simulate(Reply(candidate), Reply(DATA), previous=raw.hex()), 'launched')
        self.assertEqual(self.launched, [target])
        self.assertEqual([url for url, _ in self.client.calls],
                         [COMPACT_URL, PREFIX + u.feed.TAG + '/' + target['app']['filename']])
        with self.store.locked():
            self.assertEqual(self.store.installed(), candidate)
        self.assertEqual(self.simulate(automatic=False), 'local')
        self.assertEqual(self.launched, [target])

    def test_local_alpha36_rejects_different_app_under_its_own_draft_tag(self):
        self.assert_local_draft_rejected(36, 37)

    def test_local_alpha38_rejects_different_app_under_its_own_draft_tag(self):
        self.assert_local_draft_rejected(38, 46)

    def test_local_alpha39_rejects_different_app_under_its_own_draft_tag(self):
        self.assert_local_draft_rejected(39, 46)

    def test_local_alpha40_rejects_different_app_under_its_own_draft_tag(self):
        self.assert_local_draft_rejected(40, 46)

    def test_local_alpha41_rejects_different_app_under_its_own_draft_tag(self):
        self.assert_local_draft_rejected(41, 46)

    def test_local_alpha42_rejects_different_app_under_its_own_draft_tag(self):
        self.assert_local_draft_rejected(42, 46)

    def test_local_alpha43_rejects_different_app_under_its_own_draft_tag(self):
        self.assert_local_draft_rejected(43, 46)

    def test_local_alpha44_rejects_different_app_under_its_own_draft_tag(self):
        self.assert_local_draft_rejected(44, 46)

    def test_local_alpha45_rejects_different_app_under_its_own_draft_tag(self):
        self.assert_local_draft_rejected(45, 46)

    def assert_local_draft_rejected(self, local, following):
        # A local build shares the next public release's draft tag. The
        # channel must never replace a different app under the same tag.
        candidate = future(following)
        target = encode(candidate)
        with (patch.object(u.feed, 'APP_VERSION', f'0.1.0.alpha{local}'),
              patch.object(u.feed, 'TAG', candidate['tag'])):
            self.assertEqual(self.simulate(Reply(target)), 'local')
            self.assertEqual(self.simulate(automatic=False, manual=target), 'failed')
        self.assertEqual([url for url, _ in self.client.calls], [COMPACT_URL])
        self.assertFalse(self.launched)
        with self.store.locked():
            self.assertIsNone(self.store.history())
            self.assertIsNone(self.store.installed())

    def test_manual_check_rechecks_signed_bytes_and_can_upgrade_only_app(self):
        self.assertEqual(self.simulate(automatic=False), 'local')
        item = future(same_driver=True)
        self.client.replies.append(Reply(encode(item)))
        record, raw = self.updater.check(lambda: False)
        self.assertEqual(record['driver']['version'], u.REVIEW.version)
        self.assertEqual(self.simulate(Reply(DATA), automatic=False, manual=raw), 'launched')
        self.assertEqual(self.launched, [item])
        self.assertGreater(self.verify.call_count, 2)

    def test_disabled_no_metadata_no_download_and_current_no_second_process(self):
        self.assertEqual(self.simulate(automatic=False), 'local')
        self.assertFalse(self.client.calls)
        self.assertEqual(self.simulate(Reply(encode(catalog.example()))), 'local')
        self.assertEqual(self.simulate(OSError('offline')), 'local')
        self.assertFalse(self.launched)

    def test_published_signed_predecessor_cannot_downgrade_and_tamper_fails(self):
        raw = (catalog.ROOT / 'tests/fixtures/compact-rev8.json').read_bytes()
        # Restore actual signature verification for this test.
        from package_catalog import verified_envelope
        self.verify.side_effect = verified_envelope
        self.now = 1798662858
        prior = (catalog.ROOT / 'tests/fixtures/compact-rev14.json').read_bytes()
        alpha37 = (catalog.ROOT / 'tests/fixtures/compact-rev16.json').read_bytes()
        latest = (catalog.ROOT / 'tests/fixtures/compact-rev17.json').read_bytes()
        for data in (raw, prior, alpha37, latest, catalog.invalid_envelope(self.raw), self.raw):
            self.assertEqual(self.simulate(Reply(data)), 'local')
        self.assertFalse(self.launched)
        self.assertTrue(all(call[0] == COMPACT_URL for call in self.client.calls))
        with self.store.locked():
            self.assertIsNone(self.store.installed())
            self.assertIsNone(self.store.history())

    def test_manual_display_of_real_signed_older_version_is_never_an_install_request(self):
        from package_catalog import verified_envelope
        self.verify.side_effect = verified_envelope
        for revision, version in ((8, 23), (13, 31), (14, 32), (15, 33), (16, 37), (17, 46)):
            with self.subTest(revision=revision):
                raw = (catalog.ROOT / f'tests/fixtures/compact-rev{revision}.json').read_bytes()
                self.now = 1798662858
                self.client.replies.append(Reply(raw))
                item, handoff = self.updater.check(lambda: False, previous=raw)
                self.assertEqual(item['app']['version'], f'0.1.0.alpha{version}')
                self.assertIsNone(handoff)
                with self.store.locked():
                    self.assertIsNone(self.store.history())
                    self.assertIsNone(self.store.installed())
                self.now = item['expires_at']
                self.client.replies.append(Reply(raw))
                with self.assertRaisesRegex(BackendError, 'compact_catalog_time'):
                    self.updater.check(lambda: False)

    def test_previous_preference_and_downloaded_history_enforce_rollback(self):
        self.assertEqual(self.simulate(Reply(self.raw), previous=encode(future(49)).hex()), 'local')
        self.assertEqual(self.simulate(Reply(self.raw), Reply(DATA[:-1] + b'X')), 'failed')
        self.assertEqual(self.simulate(Reply(encode(catalog.example()))), 'local')
        self.assertEqual(self.simulate(manual=encode(catalog.example())), 'failed')
        self.assertFalse(self.launched)
        self.assertFalse(list(self.directory.glob('*.AppImage')))
        with self.store.locked():
            self.assertEqual(self.store.history(), self.raw)
            self.assertIsNone(self.store.installed())

    def test_no_automatic_replay_with_changed_driver_or_signed_name(self):
        for field, value in (('version', '0.1.0.alpha3-30'), ('filename', '../unsafe')):
            item = copy.deepcopy(self.item)
            item['driver'][field] = value
            self.assertEqual(self.simulate(Reply(encode(item))), 'local')
        self.assertFalse(self.launched)

    def test_cancel_during_stream_does_not_activate_partial_asset(self):
        def cancel():
            self.stop = True
        self.assertEqual(self.simulate(Reply(self.raw), Reply(DATA, on_read=cancel)), 'cancelled')
        self.assertFalse(self.launched)
        self.assertEqual([p.name for p in self.directory.iterdir()], ['history.json'])

    def test_expiry_during_transfer_or_before_activation_never_starts_setup(self):
        def expire():
            self.now += 4000
        self.assertEqual(self.simulate(Reply(self.raw), Reply(DATA, on_read=expire)), 'failed')
        self.assertFalse(self.launched)
        self.now = catalog.NOW
        def delayed(*args):
            expire()
            self.start(*args)
        self.updater.start = delayed
        self.assertEqual(self.simulate(Reply(self.raw), Reply(DATA)), 'failed')
        self.assertFalse(self.launched)
        with self.store.locked():
            self.assertIsNone(self.store.installed())

    def test_failed_launch_preserves_prior_activation_and_detects_local_corruption(self):
        self.assertEqual(self.simulate(Reply(self.raw), Reply(DATA)), 'launched')
        self.updater.start = Mock(side_effect=OSError('noexec'))
        self.assertEqual(self.simulate(Reply(encode(future(49)))), 'failed')
        with self.store.locked():
            self.assertEqual(self.store.installed(), self.raw)
            self.store.find(self.item).write_bytes(b'changed')
        self.assertEqual(self.simulate(automatic=False), 'failed')
        self.assertEqual(self.updater.start.call_count, 2)

    def test_bad_next_download_opens_last_working_version_not_obsolete_starter(self):
        self.assertEqual(self.simulate(Reply(self.raw), Reply(DATA)), 'launched')
        next_app = future(49)
        next_app['app']['sha256'] = '8' * 64
        self.assertEqual(self.simulate(Reply(encode(next_app)), Reply(DATA)), 'launched')
        self.assertEqual(self.launched, [self.item, self.item])
        with self.store.locked():
            self.assertEqual(self.store.history(), encode(next_app))
            self.assertEqual(self.store.installed(), self.raw)

    def test_child_dying_between_ready_and_ack_rolls_back_first_or_subsequent_receipt(self):
        def dead(path, record, commit, cancelled):
            commit()
            raise BrokenPipeError()
        self.updater.start = dead
        self.assertEqual(self.simulate(Reply(self.raw), Reply(DATA)), 'failed')
        with self.store.locked():
            self.assertIsNone(self.store.installed())
        self.updater.start = self.start
        self.assertEqual(self.simulate(Reply(self.raw)), 'launched')
        self.updater.start = dead
        self.assertEqual(self.simulate(Reply(encode(future(49)))), 'failed')
        with self.store.locked():
            self.assertEqual(self.store.installed(), self.raw)
            self.assertEqual(self.store.history(), encode(future(49)))

    def test_changed_metadata_rejected_in_gap_before_manual_activation(self):
        self.assertEqual(self.simulate(Reply(encode(future(49))), Reply(status=404)), 'failed')
        self.assertEqual(self.simulate(manual=self.raw), 'failed')
        self.assertFalse(self.launched)

    def test_concurrent_instances_do_not_overlap_transactions(self):
        with self.store.locked():
            self.assertEqual(self.simulate(), 'failed')
        self.assertFalse(self.launched or self.client.calls)


class Retention(unittest.TestCase):
    """Use different bytes per release. No network, real signer or privilege prompts."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name) / 'updates'
        self.client = Client([])
        self.events = []
        self.updater = u.AppUpdater(catalog.ASSETS, self.directory, clock=lambda: catalog.NOW,
                                    transport=lambda **kw: ReleaseDownloader(self.client, **kw),
                                    start=self.start)
        self.store = self.updater.store
        self.enterContext(patch.object(u.feed, 'verified_envelope', side_effect=lambda raw, policy: raw))
        self.enterContext(patch.dict(os.environ, {'APPIMAGE': '/outside/starter.AppImage'}))

    def asset(self, n):
        data = DATA[:100] + str(n).encode()
        record = future(n, same_driver=True)
        record['app'].update(sha256=hashlib.sha256(data).hexdigest(), size=len(data))
        return record, encode(record), data

    def path(self, n):
        return self.directory / (self.asset(n)[0]['app']['sha256'] + '.AppImage')

    def start(self, path, item, commit, cancelled):
        self.events.append(item['app']['version'])
        commit()

    def update(self, n, *, manual=False, data=None, cancelled=lambda: False):
        item, raw, original = self.asset(n)
        if not manual:
            self.client.replies.append(Reply(raw))
        if not self.path(n).exists():
            self.client.replies.append(Reply(original if data is None else data))
        result = self.updater.run(previous=None, automatic=not manual, manual=raw if manual else None,
                                  cancelled=cancelled, progress=lambda *args: None)
        self.assertFalse(self.client.replies)
        return result

    def seed(self, n):
        item, raw, data = self.asset(n)
        with self.store.locked():
            self.store.install(item, lambda s: s.write(data), cancelled=lambda: False)
            self.store.track(item, raw)
            self.store.activate(raw)
        return raw

    def pair(self):
        for n in (48, 49):
            self.assertEqual(self.update(n), 'launched')

    def assert_images(self, *versions):
        self.assertEqual(set(self.directory.glob('*.AppImage')), {self.path(n) for n in versions})
        for n in versions:
            self.assertEqual(self.path(n).read_bytes(), self.asset(n)[2])

    def test_rotate_only_after_ready_commit_and_ack_not_mtime(self):
        self.pair()
        os.utime(self.path(48), (2100000000, 2100000000))
        def ready(path, record, commit, cancelled):
            self.assert_images(48, 49, 50)
            commit()
            self.assert_images(48, 49, 50)
        self.updater.start = ready
        self.assertEqual(self.update(50, manual=True), 'launched')
        self.assert_images(49, 50)
        self.updater.start = self.start
        self.assertEqual(self.update(51), 'launched')
        self.assert_images(50, 51)
        with self.store.locked():
            self.assertEqual(self.store.installed(), self.asset(51)[1])
            self.assertEqual(set(self.store.downloads()), {self.path(n).stem for n in (50, 51)})

    def test_broken_ack_rolls_back_no_pruning_during_fallback_and_next_update_recovers(self):
        self.pair()
        def fail(path, record, commit, cancelled):
            commit()
            if path == self.path(50):
                raise BrokenPipeError()
        self.updater.start = fail
        self.assertEqual(self.update(50), 'launched')
        self.assert_images(48, 49, 50)
        with self.store.locked():
            self.assertEqual(self.store.installed(), self.asset(49)[1])
            self.assertEqual(self.store.history(), self.asset(50)[1])
        self.assertEqual(self.update(51), 'launched')
        self.assert_images(49, 51)

    def test_corrupt_download_and_launcher_failure_preserve_pair(self):
        self.pair()
        self.assertEqual(self.update(50, data=b'bad'), 'launched')
        self.assertEqual(self.events[-1], self.asset(49)[0]['app']['version'])
        self.assert_images(48, 49)
        self.updater.start = Mock(side_effect=OSError('noexec'))
        self.assertEqual(self.update(50), 'failed')
        self.assert_images(48, 49, 50)
        self.updater.start = self.start
        self.assertEqual(self.update(50), 'launched')
        self.assert_images(49, 50)

    def test_cancel_after_download_never_rotates(self):
        self.pair()
        self.updater.start = Mock(side_effect=BackendError('release_download_cancelled'))
        self.assertEqual(self.update(50, cancelled=lambda: self.updater.start.called), 'cancelled')
        self.assert_images(48, 49, 50)
        with self.store.locked():
            self.assertEqual(self.store.installed(), self.asset(49)[1])

    def test_renewal_offline_and_same_version_do_not_rotate(self):
        self.pair()
        renewal = encode(dict(self.asset(49)[0], revision=99))
        with patch.object(self.store, 'discard', side_effect=AssertionError):
            for manual in (renewal, None):
                self.assertEqual(self.updater.run(previous=None, automatic=False, manual=manual,
                                                   cancelled=lambda: False, progress=lambda *a: None), 'launched')
                self.assert_images(48, 49)

    def test_untracked_modified_and_mismatched_images_survive(self):
        self.pair()
        self.path(48).write_bytes(b'changed')
        stray = self.path(21)
        stray.write_bytes(self.asset(21)[2])
        stray.chmod(0o700)
        self.assertEqual(self.update(50), 'launched')
        receipt = self.directory / ('download-' + self.path(49).stem + '.json')
        receipt.write_bytes(self.asset(22)[1])
        self.assertEqual(self.update(51), 'launched')
        self.assertEqual(self.path(48).read_bytes(), b'changed')
        self.assertTrue(stray.exists())
        self.assertTrue(self.path(49).exists())

    def test_cleanup_error_never_undoes_a_confirmed_activation(self):
        self.pair()
        with patch('compact_store.os.unlink', side_effect=PermissionError()):
            self.assertEqual(self.update(50), 'launched')
        self.assert_images(48, 49, 50)
        with self.store.locked():
            self.assertEqual(self.store.installed(), self.asset(50)[1])
        self.assertEqual(self.update(51), 'launched')
        self.assert_images(50, 51)

    def test_legacy_ack_and_original_launcher_without_new_protocol(self):
        self.seed(25)
        before = self.seed(26)
        worker = u.AppUpdater(catalog.ASSETS, self.directory)
        with self.store.locked():
            self.assertEqual(worker.store.before_handoff(), before)
            self.assert_images(25, 26)
        self.seed(47)
        with patch.dict(os.environ, {'APPIMAGE': str(self.path(47))}):
            worker._legacy_cleanup(before)
        self.assert_images(26, 47)

    def test_legacy_wrong_receipt_wrong_path_or_repeat_no_deletion(self):
        self.seed(25)
        before = self.seed(26)
        active = self.seed(47)
        self.updater._legacy_cleanup(before)  # Different APPIMAGE path.
        with patch.dict(os.environ, {'APPIMAGE': str(self.path(47))}):
            self.updater._legacy_cleanup(active)
            self.updater._legacy_cleanup(b'invalid')
            self.seed(48)  # Another starter advanced before our cleanup could run.
            self.updater._legacy_cleanup(before)
        self.assert_images(25, 26, 47, 48)

    def test_legacy_handshake_schedules_only_after_ack_and_only_for_legacy(self):
        prior = self.seed(26)
        other = u.AppUpdater(catalog.ASSETS, self.directory)
        with self.store.locked(), patch.object(u, 'accept_handoff', return_value=False) as ack, \
                patch.object(u.threading, 'Thread') as thread:
            os.environ.pop(u.PARENT_CLEANUP, None)
            self.assertFalse(other.accept())
            thread.assert_not_called()
            ack.return_value = True
            with patch.dict(os.environ, {u.PARENT_CLEANUP: '1'}):
                self.assertTrue(other.accept())
                thread.assert_not_called()
            self.assertTrue(other.accept())
            self.assertEqual(thread.call_args.kwargs['args'], (prior,))
            thread.return_value.start.assert_called_once_with()


class Handoff(unittest.TestCase):
    def fake_child(self, data):
        child = Mock()
        source, sink = os.pipe()
        with os.fdopen(sink, 'wb') as stream:
            stream.write(data)
        child.stdout = os.fdopen(source, 'rb')
        self.addCleanup(child.stdout.close)
        child.poll.return_value = None
        child.stdin = Mock()
        return child

    def test_no_ack_when_new_app_reports_unexpected_payload_or_never_starts(self):
        for data in (b'', b'OK\n', b'GameSir-ready-v1 invalid\n'):
            child = self.fake_child(data)
            commit = Mock()
            with patch.object(u.subprocess, 'Popen', return_value=child), self.assertRaises(BackendError):
                u.launch('/private/test', future(), commit, lambda: False)
            commit.assert_not_called()
            child.stdin.write.assert_not_called()

    def test_commit_and_ack_only_after_exact_match_and_clean_environment(self):
        row = future()
        d = row['driver']
        child = self.fake_child(u.identity(row['app']['version'], row['tag'], d['version'], d['size'], d['sha256']))
        commit = Mock(side_effect=lambda: child.stdin.write.assert_not_called())
        with patch.dict(os.environ, {'APPIMAGE': 'old', 'QT_PLUGIN_PATH': 'x', 'LD_PRELOAD': 'y'}), \
                patch.object(u.subprocess, 'Popen', return_value=child) as popen:
            u.launch('/private/image', row, commit, lambda: False)
        commit.assert_called_once()
        child.stdin.write.assert_called_once_with(u.ACK)
        self.assertEqual(popen.call_args.args[0], ['/private/image'])
        env = popen.call_args.kwargs['env']
        self.assertEqual(env[u.HANDOFF], '1')
        self.assertFalse({'APPIMAGE', 'QT_PLUGIN_PATH', 'LD_PRELOAD'} & env.keys())

    def test_no_driver_setup_without_parent_acknowledgement(self):
        for data, accepted in ((b'', False), (b'yes\n', False), (u.ACK, True)):
            output = io.BytesIO()
            with patch.object(u.sys, 'stdin', Mock(buffer=io.BytesIO(data))), \
                    patch.object(u.sys, 'stdout', Mock(buffer=output)), \
                    patch.object(u.select, 'select', return_value=([1], [], [])):
                self.assertEqual(u.accept_handoff(), accepted)
            self.assertIn(u.REVIEW.digest.encode(), output.getvalue())


if __name__ == '__main__':
    unittest.main()
