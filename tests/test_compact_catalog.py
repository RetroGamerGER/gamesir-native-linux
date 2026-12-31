#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Offline compact metadata and draft checks. No signatures generated."""
import base64
import copy
from dataclasses import replace
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tools/control_center'), str(ROOT / 'scripts')]
from artifacts import BackendError
import compact_catalog as feed
from desktop_plan import REVIEW
from package_wire import encode
from release_download import COMPACT_URL, ReleaseDownloader
import prepare_compact_catalog as prepare
from test_control_center_release_download import Client, Reply

ASSETS = ROOT / 'packaging/control-center'
NOW = 1797878000


def example():
    names = feed.filenames(feed.APP_VERSION, REVIEW.version)
    return dict(schema=1, repository=feed.REPOSITORY, channel='compact', revision=18,
                tag=feed.TAG, source_commit='a' * 40, issued_at=NOW, expires_at=NOW + 3600,
                app=dict(filename=names['app'], version=feed.APP_VERSION, size=10, sha256='1' * 64),
                sources=dict(filename=names['sources'], size=20, sha256='2' * 64),
                driver=dict(filename=names['driver'], version=REVIEW.version,
                            size=REVIEW.size, sha256=REVIEW.digest))


def invalid_envelope(payload):
    return encode(dict(schema=1, algorithm='ed25519', key_id=feed.KEY_ID,
                       payload=base64.b64encode(payload).decode(), signature='00' * 64))


class CompactMetadata(unittest.TestCase):
    def setUp(self):
        self.item = example()
        self.payload = encode(self.item)
        self.raw = invalid_envelope(self.payload)

    def check(self, data, **kwargs):
        self.client = Client([Reply(data)])
        return feed.check(ASSETS, lambda: False, downloader=ReleaseDownloader(self.client), now=NOW, **kwargs)

    def test_published_compact_catalog_matches_download_guide(self):
        self.assert_published_catalog((ROOT / 'updates/compact.json').read_bytes(), 18)

    def test_archived_signed_catalogs_still_match_their_guides(self):
        for revision in range(8, 18):
            with self.subTest(revision=revision):
                raw = (ROOT / f'tests/fixtures/compact-rev{revision}.json').read_bytes()
                self.assert_published_catalog(raw, revision)

    def assert_published_catalog(self, raw, expected_revision):
        policy = feed.policy((ASSETS / feed.POLICY_NAME).read_bytes())
        payload = feed.verified_envelope(raw, policy)
        # Verify the historical release at issue time, regardless of today's clock.
        issued_at = feed.decode(payload)['issued_at']
        item = feed.validate(payload, now=issued_at, historical=True)
        self.assertEqual(item['revision'], expected_revision)
        public31 = replace(REVIEW, version='0.1.0.alpha3-31', size=2048334,
                           digest='a73c16486a7de582364e87645a25e65310b037b3d200a48cdc673285f6f60fd7')
        public32 = replace(REVIEW, version='0.1.0.alpha3-32', size=2059278,
                           digest='8e2515827d57670eeaa2c9d9d3d70e8e5351a9d445f7af8df02366d25796e94b')
        public35 = replace(REVIEW, version='0.1.0.alpha3-35', size=2076870,
                           digest='acd1cd405cdc03d4d4800faf73823b48e9d1095275f2640054043459b2368f99')
        public36 = replace(REVIEW, version='0.1.0.alpha3-36', size=2084322,
                           digest='d8ec67a45569977d237eb14dddb599c48ebc0fb59ed4d8a695ba6cd84492f95e')
        public37 = replace(REVIEW, version='0.1.0.alpha3-37', size=2092308,
                           digest='85dcfa812356b0da5e5c5612a70e26a045c367c2115c403249c49035a271c4f6')
        public38 = replace(REVIEW, version='0.1.0.alpha3-38', size=2159738,
                           digest='cd9435c173dc110d30c51187a508c6f30ec900a033c17d94ec8084e43646fece')
        if item['revision'] == 5:
            # The tagged source kit still contains the prior published feed.
            self.assertEqual((item['app']['version'], item['driver']['version'], item['tag']),
                             feed.FIRST_RELEASE)
            with self.assertRaisesRegex(BackendError, 'rollback'):
                feed.validate(payload, now=issued_at)
            guide = ROOT / 'docs/RELEASE_PRE_ALPHA_6.md'
        elif item['revision'] == 6:
            self.assertEqual((item['app']['version'], item['driver']['version'], item['tag']),
                             ('0.1.0.alpha19', '0.1.0.alpha3-26', 'v0.1.0-pre-alpha.7'))
            with self.assertRaisesRegex(BackendError, 'rollback'):
                feed.validate(payload, now=issued_at)
            guide = ROOT / 'docs/RELEASE_PRE_ALPHA_7.md'
        elif item['revision'] == 7:
            self.assertEqual((item['app']['version'], item['driver']['version'], item['tag']),
                             ('0.1.0.alpha21', '0.1.0.alpha3-28', 'v0.1.0-pre-alpha.8'))
            with self.assertRaisesRegex(BackendError, 'rollback'):
                feed.validate(payload, now=issued_at)
            # The signed release still has to work with the public alpha21 client.
            public = replace(REVIEW, version='0.1.0.alpha3-28', size=2034434,
                             digest='a6905f2aa786fcb42fa9f08a47cc489ab4bf9def0ab5deddd31fb8d8844f9639')
            with (patch.object(feed, 'APP_VERSION', '0.1.0.alpha21'),
                  patch.object(feed, 'TAG', 'v0.1.0-pre-alpha.8'), patch.object(feed, 'REVIEW', public)):
                current, received = feed.check(ASSETS, lambda: False, now=issued_at,
                                               downloader=ReleaseDownloader(Client([Reply(raw)])))
            self.assertEqual((current, received), (item, raw))
            guide = ROOT / 'docs/RELEASE_PRE_ALPHA_8.md'
        elif item['revision'] == 8:
            self.assertEqual((item['app']['version'], item['driver']['version'], item['tag']),
                             ('0.1.0.alpha23', '0.1.0.alpha3-30', 'v0.1.0-pre-alpha.9'))
            with self.assertRaisesRegex(BackendError, 'rollback'):
                feed.validate(payload, now=issued_at)
            public = replace(REVIEW, version='0.1.0.alpha3-30', size=2040031,
                             digest='adaad8ae510a9ba01273fae42f0bd60690ba1d25c8a0d1dc6d7e81377a1b2aff')
            with (patch.object(feed, 'APP_VERSION', '0.1.0.alpha23'),
                  patch.object(feed, 'TAG', 'v0.1.0-pre-alpha.9'), patch.object(feed, 'REVIEW', public)):
                current, received = feed.check(ASSETS, lambda: False, now=issued_at,
                                               downloader=ReleaseDownloader(Client([Reply(raw)])))
            self.assertEqual((current, received), (item, raw))
            guide = ROOT / 'docs/RELEASE_PRE_ALPHA_9.md'
        elif item['revision'] == 9:
            self.assertEqual((item['app']['version'], item['driver']['version'], item['tag']),
                             ('0.1.0.alpha25', '0.1.0.alpha3-31', 'v0.1.0-pre-alpha.10'))
            with self.assertRaisesRegex(BackendError, 'rollback'):
                feed.validate(payload, now=issued_at)
            prior = (ROOT / 'tests/fixtures/compact-rev8.json').read_bytes()
            with (patch.object(feed, 'APP_VERSION', '0.1.0.alpha25'),
                  patch.object(feed, 'TAG', 'v0.1.0-pre-alpha.10'), patch.object(feed, 'REVIEW', public31)):
                for previous in (None, prior):
                    current, received = feed.check(ASSETS, lambda: False, now=issued_at, previous=previous,
                                                   downloader=ReleaseDownloader(Client([Reply(raw)])))
                    self.assertEqual((current, received), (item, raw))
            guide = ROOT / 'docs/RELEASE_PRE_ALPHA_10.md'
        elif item['revision'] == 10:
            self.assertEqual((item['revision'], item['tag'], item['driver']['version'], item['app']['version']),
                             (10, 'v0.1.0-pre-alpha.11', '0.1.0.alpha3-32', '0.1.0.alpha26'))
            with self.assertRaisesRegex(BackendError, 'rollback'):
                feed.validate(payload, now=issued_at)
            prior = (ROOT / 'tests/fixtures/compact-rev9.json').read_bytes()
            with (patch.object(feed, 'APP_VERSION', '0.1.0.alpha26'),
                  patch.object(feed, 'TAG', 'v0.1.0-pre-alpha.11'), patch.object(feed, 'REVIEW', public32)):
                for previous in (None, prior):
                    current, received = feed.check(ASSETS, lambda: False, now=issued_at, previous=previous,
                                                   downloader=ReleaseDownloader(Client([Reply(raw)])))
                    self.assertEqual((current, received), (item, raw))
                with self.assertRaisesRegex(BackendError, 'rollback'):
                    feed.check(ASSETS, lambda: False, now=issued_at, previous=raw,
                               downloader=ReleaseDownloader(Client([Reply(prior)])))
            guide = ROOT / 'docs/RELEASE_PRE_ALPHA_11.md'
        elif item['revision'] == 11:
            self.assertEqual((item['revision'], item['tag'], item['driver']['version'], item['app']['version']),
                             (11, 'v0.1.0-pre-alpha.12', '0.1.0.alpha3-32', '0.1.0.alpha27'))
            with self.assertRaisesRegex(BackendError, 'rollback'):
                feed.validate(payload, now=issued_at)
            prior = (ROOT / 'tests/fixtures/compact-rev10.json').read_bytes()
            old = feed.validate(feed.verified_envelope(prior, policy), now=issued_at, historical=True)
            self.assertEqual(old['revision'], 10)
            self.assertEqual(item['driver'], old['driver'])
            for version, tag in (('0.1.0.alpha26', 'v0.1.0-pre-alpha.11'),
                                 ('0.1.0.alpha27', 'v0.1.0-pre-alpha.12')):
                with (patch.object(feed, 'APP_VERSION', version), patch.object(feed, 'TAG', tag),
                      patch.object(feed, 'REVIEW', public32)):
                    for previous in (None, prior):
                        current, received = feed.check(ASSETS, lambda: False, now=issued_at, previous=previous,
                                                       downloader=ReleaseDownloader(Client([Reply(raw)])))
                        self.assertEqual((current, received), (item, raw))
                    with self.assertRaisesRegex(BackendError, 'rollback'):
                        feed.check(ASSETS, lambda: False, now=issued_at, previous=raw,
                                   downloader=ReleaseDownloader(Client([Reply(prior)])))
            guide = ROOT / 'docs/RELEASE_PRE_ALPHA_12.md'
        elif item['revision'] == 12:
            self.assertEqual((item['revision'], item['tag'], item['driver']['version'], item['app']['version']),
                             (12, 'v0.1.0-pre-alpha.13', '0.1.0.alpha3-32', '0.1.0.alpha28'))
            self.assertEqual(raw, (ROOT / 'tests/fixtures/compact-rev12.json').read_bytes())
            with self.assertRaisesRegex(BackendError, 'rollback'):
                feed.validate(payload, now=issued_at)
            with (patch.object(feed, 'APP_VERSION', '0.1.0.alpha28'), patch.object(feed, 'TAG', item['tag']),
                  patch.object(feed, 'REVIEW', public32)):
                self.assertEqual(feed.validate(payload, now=issued_at), item)
            guide = ROOT / 'docs/RELEASE_PRE_ALPHA_13.md'
        elif item['revision'] == 13:
            self.assertEqual((item['revision'], item['tag'], item['driver']['version'], item['app']['version']),
                             (13, 'v0.1.0-pre-alpha.14', '0.1.0.alpha3-35', '0.1.0.alpha31'))
            self.assertEqual(item['source_commit'], 'd49aa86f67a2e21f8dac0aa12d1d2d95d0eceb3d')
            self.assertEqual(raw, (ROOT / 'tests/fixtures/compact-rev13.json').read_bytes())
            with self.assertRaisesRegex(BackendError, 'rollback'):
                feed.validate(payload, now=issued_at)
            with (patch.object(feed, 'APP_VERSION', '0.1.0.alpha31'), patch.object(feed, 'TAG', item['tag']),
                  patch.object(feed, 'REVIEW', public35)):
                self.assertEqual(feed.validate(payload, now=issued_at), item)
            guide = ROOT / 'docs/RELEASE_PRE_ALPHA_14.md'
        elif item['revision'] == 14:
            self.assertEqual((item['revision'], item['tag'], item['driver']['version'], item['app']['version']),
                             (14, 'v0.1.0-pre-alpha.15', '0.1.0.alpha3-36', '0.1.0.alpha32'))
            self.assertEqual(item['source_commit'], '7faeb341492e0dd613ecfd81b4ef50e387ea6c27')
            self.assertEqual((item['issued_at'], item['expires_at']), (1798133850, 1800725850))
            self.assertEqual(raw, (ROOT / 'tests/fixtures/compact-rev14.json').read_bytes())
            with self.assertRaisesRegex(BackendError, 'rollback'):
                feed.validate(payload, now=issued_at)
            with (patch.object(feed, 'APP_VERSION', '0.1.0.alpha32'), patch.object(feed, 'TAG', item['tag']),
                  patch.object(feed, 'REVIEW', public36)):
                self.assertEqual(feed.validate(payload, now=issued_at), item)
            guide = ROOT / 'docs/RELEASE_PRE_ALPHA_15.md'
        elif item['revision'] == 15:
            self.assertEqual((item['revision'], item['tag'], item['driver']['version'], item['app']['version']),
                             (15, 'v0.1.0-pre-alpha.16', '0.1.0.alpha3-37', '0.1.0.alpha33'))
            self.assertEqual(item['source_commit'], '42e25b8d8d236ab2e249e522a544c816093798e1')
            self.assertEqual((item['issued_at'], item['expires_at']), (1798211567, 1800803567))
            self.assertEqual(item['app']['filename'], 'GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha33-x86_64.AppImage')
            self.assertEqual((item['app']['size'], item['app']['sha256']),
                             (73054712, '0fa6f6cf23d02415e40eec254d9ef86fd8af155c745d9410c3b1c5803949869e'))
            self.assertEqual((item['sources']['size'], item['sources']['sha256']),
                             (1150183917, '276e87f4d36f9ddcc6b4b4f87cc873e57c15c38871b7e2ff75da46b96f7fbdaa'))
            self.assertEqual((item['driver']['size'], item['driver']['sha256']), (public37.size, public37.digest))
            self.assertEqual(raw, (ROOT / 'tests/fixtures/compact-rev15.json').read_bytes())
            with self.assertRaisesRegex(BackendError, 'rollback'):
                feed.validate(payload, now=issued_at)
            with (patch.object(feed, 'APP_VERSION', item['app']['version']), patch.object(feed, 'TAG', item['tag']),
                  patch.object(feed, 'REVIEW', public37)):
                self.assertEqual(feed.validate(payload, now=issued_at), item)
            guide = ROOT / 'docs/RELEASE_ALPHA_1.md'
        elif item['revision'] == 16:
            self.assertEqual((item['revision'], item['tag'], item['driver']['version'], item['app']['version']),
                             (16, 'v0.1.0-pre-alpha.17', '0.1.0.alpha3-38', '0.1.0.alpha37'))
            self.assertEqual(item['source_commit'], 'bd4ce40cc1e08b8f8ed93bab28bc591cabdf7285')
            self.assertEqual((issued_at, item['expires_at']), (1798492156, 1801084156))
            self.assertEqual(item['app']['filename'], 'GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha37-x86_64.AppImage')
            self.assertEqual((item['app']['size'], item['app']['sha256']),
                             (73177592, '088ebd562db17ce431d533901ef37281c422ac450c4daebc7a563cb89dd535f0'))
            self.assertEqual((item['sources']['size'], item['sources']['sha256']),
                             (1151488340, 'f1f5e0f2db9de7e4f1b46925821864f2cc3cb06ef0a3f177399c44354615842e'))
            self.assertEqual((item['driver']['size'], item['driver']['sha256']), (public38.size, public38.digest))
            self.assertEqual(raw, (ROOT / 'tests/fixtures/compact-rev16.json').read_bytes())
            with self.assertRaisesRegex(BackendError, 'rollback'):
                feed.validate(payload, now=issued_at)
            with (patch.object(feed, 'APP_VERSION', item['app']['version']), patch.object(feed, 'TAG', item['tag']),
                  patch.object(feed, 'REVIEW', public38)):
                self.assertEqual(feed.validate(payload, now=issued_at), item)
            guide = ROOT / 'docs/RELEASE_ALPHA_2.md'
        elif item['revision'] == 17:
            self.assertEqual((item['revision'], item['tag'], item['driver']['version'], item['app']['version']),
                             (17, 'v0.1.0-pre-alpha.18', '0.1.0.alpha3-44', '0.1.0.alpha46'))
            self.assertEqual(item['source_commit'], '9a10cef7a621b0aae6bea8716f99c979d9fab1f0')
            self.assertEqual((issued_at, item['expires_at']), (1798662857, 1801254857))
            self.assertEqual(item['app']['filename'], 'GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha46-x86_64.AppImage')
            self.assertEqual((item['app']['size'], item['app']['sha256']),
                             (73583096, '6b33c51b40d16ce564851689b10844ab6b80e28ed1d8856f55db668a2f24130d'))
            self.assertEqual((item['sources']['size'], item['sources']['sha256']),
                             (1152876115, 'bf357f9a3c0f04523301ce495b3d29694efb2854ef61dd89c07837c4ee5900f1'))
            self.assertEqual((item['driver']['size'], item['driver']['sha256']), (REVIEW.size, REVIEW.digest))
            self.assertEqual(raw, (ROOT / 'tests/fixtures/compact-rev17.json').read_bytes())
            with self.assertRaisesRegex(BackendError, 'rollback'):
                feed.validate(payload, now=issued_at)
            with patch.object(feed, 'APP_VERSION', item['app']['version']), patch.object(feed, 'TAG', item['tag']):
                self.assertEqual(feed.validate(payload, now=issued_at), item)
            guide = ROOT / 'docs/RELEASE_ALPHA_3.md'
        else:
            self.assertEqual((item['revision'], item['tag'], item['driver']['version'], item['app']['version']),
                             (18, 'v0.1.0-pre-alpha.19', '0.1.0.alpha3-44', '0.1.0.alpha47'))
            self.assertEqual(item['source_commit'], 'e944c0b181618f7848e4730f9ebc08bb5439a5d1')
            self.assertEqual((issued_at, item['expires_at']), (1798724492, 1801316492))
            self.assertEqual(item['app']['filename'], 'GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha47-x86_64.AppImage')
            self.assertEqual((item['app']['size'], item['app']['sha256']),
                             (73587192, '57b89dca9b89e64b18a2776c38562e6dff59f4f6dbc6513302cc16349a170c9f'))
            self.assertEqual((item['sources']['size'], item['sources']['sha256']),
                             (1153174811, '0b653505bdd1a469434aa6698196f8d01744d046bc1e3ebd176875528bc0f6fc'))
            self.assertEqual((item['driver']['size'], item['driver']['sha256']), (REVIEW.size, REVIEW.digest))
            self.assertEqual(feed.validate(payload, now=issued_at), item)
            guide = ROOT / 'docs/RELEASE_ALPHA_4.md'
        if item['revision'] in (12, 13, 14, 15, 16, 17, 18):
            # Each updater can skip releases with or without its original catalog cached.
            starters = {9: ('0.1.0.alpha25', public31), 10: ('0.1.0.alpha26', public32),
                        11: ('0.1.0.alpha27', public32), 12: ('0.1.0.alpha28', public32),
                        13: ('0.1.0.alpha31', public35), 14: ('0.1.0.alpha32', public36),
                        15: ('0.1.0.alpha33', public37), 16: ('0.1.0.alpha37', public38),
                        17: ('0.1.0.alpha46', REVIEW)}
            for revision in range(9, item['revision']):
                version, public = starters[revision]
                with self.subTest(starter=version):
                    prior = (ROOT / f'tests/fixtures/compact-rev{revision}.json').read_bytes()
                    old = feed.validate(feed.verified_envelope(prior, policy), now=issued_at, historical=True)
                    self.assertEqual((old['revision'], old['app']['version']), (revision, version))
                    driver = old['driver']
                    self.assertEqual((driver['version'], driver['sha256'], driver['size']),
                                     (public.version, public.digest, public.size))
                    if (revision, item['revision']) == (17, 18):
                        self.assertEqual(driver, item['driver'])
                    elif item['revision'] in (13, 14, 15, 16, 17, 18):
                        self.assertNotEqual(driver['sha256'], item['driver']['sha256'])
                    with (patch.object(feed, 'APP_VERSION', version), patch.object(feed, 'TAG', old['tag']),
                          patch.object(feed, 'REVIEW', public)):
                        for previous in (None, prior):
                            current, received = feed.check(
                                ASSETS, lambda: False, now=issued_at, previous=previous,
                                downloader=ReleaseDownloader(Client([Reply(raw)])))
                            self.assertEqual((current, received), (item, raw))
                        with self.assertRaisesRegex(BackendError, 'rollback'):
                            feed.check(ASSETS, lambda: False, now=issued_at, previous=raw,
                                       downloader=ReleaseDownloader(Client([Reply(prior)])))
        guide = guide.read_text(encoding='utf-8')
        self.assertIn(item['source_commit'], guide)
        self.assertIn(item['app']['filename'], guide)
        for key in ('app', 'driver', 'sources'):
            self.assertIn(item[key]['sha256'], guide)
        with self.assertRaisesRegex(BackendError, 'compact_catalog_time'):
            feed.validate(payload, now=item['expires_at'])

    def test_local_draft_accepted_by_publisher_but_never_as_a_signed_feed(self):
        self.assertEqual(feed.validate(self.payload, now=NOW), self.item)
        with self.assertRaisesRegex(BackendError, 'invalid_release_envelope'):
            self.check(self.payload)
        self.assertEqual([url for url, _ in self.client.calls], [COMPACT_URL])
        self.assertEqual(COMPACT_URL, 'https://raw.githubusercontent.com/RetroGamerGER/gamesir-native-linux/main/updates/compact.json')

    def test_real_openssl_refuses_fabricated_signature(self):
        with self.assertRaisesRegex(BackendError, 'release_signature_invalid'):
            self.check(self.raw)

    def test_legacy_feed_and_key_are_never_a_fallback(self):
        with self.assertRaisesRegex(BackendError, 'release_key_untrusted'):
            self.check((ROOT / 'updates/pre-alpha.json').read_bytes())
        with self.assertRaisesRegex(BackendError, 'compact_policy_mismatch'):
            feed.policy((ASSETS / 'release-signing-policy.json').read_bytes())

    def test_alpha47_draft_follows_each_signed_launcher_without_weakening_signatures(self):
        policy = feed.policy((ASSETS / feed.POLICY_NAME).read_bytes())
        for revision, version in enumerate((25, 26, 27, 28, 31, 32, 33, 37, 46), start=9):
            raw = (ROOT / f'tests/fixtures/compact-rev{revision}.json').read_bytes()
            previous = feed.validate(feed.verified_envelope(raw, policy), now=NOW, historical=True)
            self.assertEqual((previous['revision'], previous['app']['version']), (revision, f'0.1.0.alpha{version}'))
            now = previous['issued_at'] + 10
            draft = dict(self.item, issued_at=now, expires_at=now + 3600)
            self.assertEqual(feed.validate(encode(draft), now=now, previous=previous), draft)
            if revision == 17:
                self.assertEqual(draft['driver'], previous['driver'])
            else:
                self.assertNotEqual(draft['driver'], previous['driver'])
            driver = previous['driver']
            public = replace(REVIEW, version=driver['version'], size=driver['size'], digest=driver['sha256'])
            with (patch.object(feed, 'APP_VERSION', previous['app']['version']),
                  patch.object(feed, 'TAG', previous['tag']), patch.object(feed, 'REVIEW', public)):
                for cached in (None, previous):
                    self.assertEqual(feed.validate(encode(draft), now=now, previous=cached), draft)
            with self.assertRaises(BackendError):
                feed.verified_envelope(encode(draft), policy)

    def test_strict_envelope_and_payload(self):
        for raw in (b'', b'{}', b'{"a":1,"a":2}', b' ' + self.payload, self.payload + b'\n',
                    self.payload.replace(b'"revision":18', b'"revision":18,"revision":18')):
            with self.subTest(length=len(raw)), self.assertRaises(ValueError):
                feed.validate(raw, now=NOW)
        with self.assertRaisesRegex(BackendError, 'invalid_package_json'):
            self.check(b'{"schema":1,"schema":1}')

    def test_reject_expired_future_or_wrong_target(self):
        for key, value in (('repository', 'foreign/repo'), ('channel', 'legacy'),
                           ('issued_at', NOW + 301), ('expires_at', NOW),
                           ('expires_at', NOW + 91 * 86400), ('source_commit', 'main'),
                           ('schema', True), ('revision', 4), ('revision', True),
                           ('tag', 'v0.1.0-pre-alpha.5'), ('extra', 'unexpected')):
            with self.subTest(key=key), self.assertRaises(ValueError):
                feed.validate(encode({**self.item, key: value}), now=NOW)
        for now in (float('nan'), float('inf'), True):
            with self.assertRaises(ValueError):
                feed.validate(self.payload, now=now)

    def test_reject_mixed_releases_or_unreviewed_urls(self):
        for row, key, value in (('driver', 'sha256', '3' * 64), ('driver', 'version', '0.1.0.alpha3-24'),
                                ('app', 'version', '0.1.0.alpha48'), ('app', 'filename', '../app'),
                                ('sources', 'filename', 'https://example.invalid/sources'),
                                ('driver', 'size', 1), ('sources', 'size', True),
                                ('app', 'sha256', '0' * 63), ('app', 'url', 'https://example.invalid')):
            item = copy.deepcopy(self.item)
            item[row][key] = value
            with self.subTest(row=row, key=key), self.assertRaises(ValueError):
                feed.validate(encode(item), now=NOW)

    def test_replay_changed_hash_and_same_revision_refused(self):
        old = self.item
        renewed = dict(old, revision=19, issued_at=NOW + 1, expires_at=NOW + 5000)
        self.assertEqual(feed.validate(encode(renewed), now=NOW + 1, previous=old), renewed)
        for before, current in ((renewed, old), (old, dict(renewed, revision=18)),
                                (old, dict(renewed, app=dict(old['app'], sha256='4' * 64)))):
            with self.assertRaisesRegex(BackendError, 'rollback'):
                feed.validate(encode(current), now=NOW + 2, previous=before)

    def test_only_authenticated_payloads_are_processed_and_previous_is_rechecked(self):
        with patch('package_catalog.ed25519_verify') as verifier:
            item, raw = self.check(self.raw, previous=self.raw)
            self.assertEqual((item, raw), (self.item, self.raw))
            self.assertEqual(verifier.call_count, 2)
            before = dict(self.item, revision=19)
            with self.assertRaisesRegex(BackendError, 'rollback'):
                self.check(self.raw, previous=invalid_envelope(encode(before)))

    def test_alpha_branding_does_not_change_schema_one_download_paths(self):
        item = self.item
        self.assertEqual(item['tag'], 'v0.1.0-pre-alpha.19')
        self.assertEqual(item['app']['filename'], 'GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha47-x86_64.AppImage')
        for field in ('app', 'sources', 'tag'):
            bad = copy.deepcopy(item)
            if field == 'tag':
                bad[field] = 'v0.1.0-alpha.1'
            else:
                bad[field]['filename'] = bad[field]['filename'].replace('-PRE-ALPHA-', '-ALPHA-')
            with self.subTest(field=field), self.assertRaises(BackendError):
                feed.validate(encode(bad), now=NOW)

    def test_future_app_only_update_and_invalid_downgrade(self):
        item = copy.deepcopy(self.item)
        item.update(revision=19, tag='v0.1.0-pre-alpha.20')
        item['app']['version'] = '0.1.0.alpha48'
        names = feed.filenames(item['app']['version'], REVIEW.version)
        for name in ('app', 'sources'):
            item[name].update(filename=names[name], sha256='5' * 64)
        self.assertEqual(feed.validate(encode(item), now=NOW, previous=self.item), item)
        with self.assertRaisesRegex(BackendError, 'rollback'):
            feed.validate(encode(dict(self.item, revision=20)), now=NOW, previous=item)

    def test_new_client_accepts_its_old_cache_only_as_history(self):
        with patch.object(feed, 'APP_VERSION', '0.1.0.alpha48'), patch.object(feed, 'TAG', 'v0.1.0-pre-alpha.20'):
            self.assertEqual(feed.validate(self.payload, now=NOW + 4000, historical=True), self.item)
            with self.assertRaisesRegex(BackendError, 'rollback'):
                feed.validate(self.payload, now=NOW)

    def test_fake_redirects_oversize_and_cancellation(self):
        replies = [Reply(status=302, headers=[('Location', 'https://objects.githubusercontent.com/github-production-release-asset/a')]),
                   Reply(b'x' * 16385), Reply(status=404)]
        for reply in replies:
            client = Client([reply])
            with self.assertRaises(BackendError):
                feed.check(ASSETS, lambda: False, downloader=ReleaseDownloader(client))
            self.assertEqual(len(client.calls), 1)
        client = Client([])
        with self.assertRaisesRegex(BackendError, 'cancelled'):
            feed.check(ASSETS, lambda: True, downloader=ReleaseDownloader(client))

    def test_unsigned_generator_pins_files_and_rejects_replaced_sources(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            for key in ('app', 'driver', 'sources'):
                (directory / self.item[key]['filename']).write_bytes(key.encode())
            with self.assertRaises(BackendError):
                prepare.build(directory, 'f' * 40, NOW)
            real_measure = prepare.measure
            def measured(path):
                return ({k: v for k, v in self.item['driver'].items() if k != 'version'}
                        if path.name == self.item['driver']['filename'] else real_measure(path))
            with patch.object(prepare, 'measure', measured):
                draft = prepare.build(directory, 'f' * 40, NOW)
                self.assertEqual(prepare.verify_files(directory, draft, now=NOW)['revision'], 18)
                (directory / self.item['sources']['filename']).write_bytes(b'replaced')
                with self.assertRaises(ValueError):
                    prepare.verify_files(directory, draft, now=NOW)


if __name__ == '__main__':
    unittest.main()
