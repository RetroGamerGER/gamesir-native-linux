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


def future(n=26, same_driver=False):
    item = catalog.example()
    item['revision'] += n - 25
    item['tag'] = 'v0.1.0-pre-alpha.' + str(n - 15)
    item['app'].update(version=f'0.1.0.alpha{n}', size=len(DATA), sha256=hashlib.sha256(DATA).hexdigest())
    if not same_driver:
        item['driver'].update(version=f'0.1.0.alpha3-{n + 6}', sha256='5' * 64)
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
        self.assertIn(('downloading', '0.1.0.alpha26', '0.1.0.alpha3-32', 100), self.events)
        self.assertEqual([e[0] for e in self.events[-2:]], ['verifying', 'starting'])
        self.assertEqual(self.simulate(Reply(self.raw)), 'launched')  # No repeat image download.
        self.now += 4000
        self.assertEqual(self.simulate(OSError('offline')), 'launched')
        self.assertEqual(self.simulate(automatic=False), 'launched')
        self.assertEqual(len(self.client.calls), 4)
        self.assertEqual(self.launched, [self.item] * 4)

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
        self.now = 1798200000
        for data in (raw, catalog.invalid_envelope(self.raw), self.raw):
            self.assertEqual(self.simulate(Reply(data)), 'local')
        self.assertFalse(self.launched)
        self.assertTrue(all(call[0] == COMPACT_URL for call in self.client.calls))
        with self.store.locked():
            self.assertIsNone(self.store.installed())
            self.assertIsNone(self.store.history())

    def test_manual_display_of_real_signed_older_version_is_never_an_install_request(self):
        from package_catalog import verified_envelope
        self.verify.side_effect = verified_envelope
        raw = (catalog.ROOT / 'tests/fixtures/compact-rev8.json').read_bytes()
        self.now = 1798200000
        self.client.replies.append(Reply(raw))
        item, handoff = self.updater.check(lambda: False, previous=raw)
        self.assertEqual(item['app']['version'], '0.1.0.alpha23')
        self.assertIsNone(handoff)
        with self.store.locked():
            self.assertIsNone(self.store.history())
            self.assertIsNone(self.store.installed())
        self.now = item['expires_at']
        self.client.replies.append(Reply(raw))
        with self.assertRaisesRegex(BackendError, 'compact_catalog_time'):
            self.updater.check(lambda: False)

    def test_previous_preference_and_downloaded_history_enforce_rollback(self):
        self.assertEqual(self.simulate(Reply(self.raw), previous=encode(future(27)).hex()), 'local')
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
        self.assertEqual(self.simulate(Reply(encode(future(27)))), 'failed')
        with self.store.locked():
            self.assertEqual(self.store.installed(), self.raw)
            self.store.find(self.item).write_bytes(b'changed')
        self.assertEqual(self.simulate(automatic=False), 'failed')
        self.assertEqual(self.updater.start.call_count, 2)

    def test_bad_next_download_opens_last_working_version_not_obsolete_starter(self):
        self.assertEqual(self.simulate(Reply(self.raw), Reply(DATA)), 'launched')
        next_app = future(27)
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
        self.assertEqual(self.simulate(Reply(encode(future(27)))), 'failed')
        with self.store.locked():
            self.assertEqual(self.store.installed(), self.raw)
            self.assertEqual(self.store.history(), encode(future(27)))

    def test_changed_metadata_rejected_in_gap_before_manual_activation(self):
        self.assertEqual(self.simulate(Reply(encode(future(27))), Reply(status=404)), 'failed')
        self.assertEqual(self.simulate(manual=self.raw), 'failed')
        self.assertFalse(self.launched)

    def test_concurrent_instances_do_not_overlap_transactions(self):
        with self.store.locked():
            self.assertEqual(self.simulate(), 'failed')
        self.assertFalse(self.launched or self.client.calls)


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
