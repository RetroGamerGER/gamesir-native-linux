# SPDX-License-Identifier: GPL-2.0-only
"""Compact AppImage release metadata. No package selection or executable downloads."""
import math
import re
import time

from artifacts import BackendError, HEX
from desktop_plan import REVIEW
from package_catalog import MAX_VALIDITY, REPOSITORY, parse_policy, verified_envelope
from package_wire import decode, encode

POLICY_NAME = 'compact-signing-policy.json'
KEY_ID = '8e636f45c6384da13039ff5a0df8fc2576a5935974331a122ae731995b067b80'
MIN_REVISION = 5
# Revision 5 remains the immutable start of the channel after a client upgrade.
FIRST_RELEASE = ('0.1.0.alpha18', '0.1.0.alpha3-25', 'v0.1.0-pre-alpha.6')
APP_VERSION = '0.1.0.alpha33'
# Schema 1 clients validate the tag, both asset names and the READY line
# literally. The public ALPHA label is independent of this wire identity.
TAG = 'v0.1.0-pre-alpha.16'
FIELDS = {'schema', 'channel', 'repository', 'revision', 'issued_at', 'expires_at',
          'tag', 'source_commit', 'app', 'driver', 'sources'}


def policy(data):
    value = parse_policy(decode(data))
    if (value['minimum_revision'] != MIN_REVISION
            or [key['id'] for key in value['keys']] != [KEY_ID]):
        raise BackendError('compact_policy_mismatch')
    return value


def filenames(app, driver):
    """Canonical download names, including for PRE-ALPHA updaters."""
    prefix = 'GameSir-Control-Center-PRE-ALPHA-' + app
    return {'app': prefix + '-x86_64.AppImage',
            'driver': 'gamesir-native-dkms-' + driver + '-x86_64.pkg.tar.gz',
            'sources': prefix + '-Corresponding-Sources.tar.zst'}


def require(condition):
    if not condition:
        raise BackendError('invalid_compact_catalog')


def version_number(version, prefix):
    require(type(version) is str and re.fullmatch(re.escape(prefix) + r'[1-9][0-9]{0,7}', version))
    return int(version[len(prefix):])


def validate(payload, *, now, previous=None, historical=False):
    """Check unsigned publisher input or previously authenticated release bytes."""
    require(type(payload) is bytes and 0 < len(payload) <= 8192)
    item = decode(payload)
    require(type(item) is dict and set(item) == FIELDS and encode(item) == payload
            and type(item['schema']) is int and item['schema'] == 1
            and item['channel'] == 'compact' and item['repository'] == REPOSITORY)
    for name in ('issued_at', 'expires_at', 'revision'):
        require(type(item[name]) is int and 1 <= item[name] <= 2**53 - 1)
    require(0 < item['expires_at'] - item['issued_at'] <= MAX_VALIDITY)
    require(type(now) in (int, float) and math.isfinite(now))
    if not historical and not item['issued_at'] - 300 <= now < item['expires_at']:
        raise BackendError('compact_catalog_time')
    require(type(item['source_commit']) is str and re.fullmatch('[a-f0-9]{40}', item['source_commit']))
    for name, limit in (('app', 512 << 20), ('sources', 2 << 30), ('driver', 64 << 20)):
        row = item[name]
        fields = {'filename', 'size', 'sha256'}
        if name != 'sources':
            fields.add('version')
        require(type(row) is dict and set(row) == fields
                and type(row['size']) is int and 0 < row['size'] <= limit
                and type(row['sha256']) is str and HEX.fullmatch(row['sha256']))
    app, driver = item['app']['version'], item['driver']['version']
    app_id = version_number(app, '0.1.0.alpha')
    driver_id = version_number(driver, '0.1.0.alpha3-')
    tag_id = version_number(item['tag'], 'v0.1.0-pre-alpha.')
    for name, value in filenames(app, driver).items():
        require(item[name]['filename'] == value)
    identity = (app, driver, item['tag'])
    if (item['revision'] < MIN_REVISION or app_id < 18 or driver_id < 25 or tag_id < 6
            or ((item['revision'] == MIN_REVISION or app_id == 18 or tag_id == 6)
                and identity != FIRST_RELEASE)):
        raise BackendError('compact_catalog_rollback')
    if not historical:
        if (app_id < version_number(APP_VERSION, '0.1.0.alpha')
                or driver_id < version_number(REVIEW.version, '0.1.0.alpha3-')
                or tag_id < version_number(TAG, 'v0.1.0-pre-alpha.')):
            raise BackendError('compact_catalog_rollback')
        if app == APP_VERSION or item['tag'] == TAG:
            require(identity == (APP_VERSION, REVIEW.version, TAG))
    if driver == REVIEW.version:
        require((item['driver']['size'], item['driver']['sha256']) == (REVIEW.size, REVIEW.digest))
    if previous:
        before = previous
        if (item['revision'] < before['revision'] or item['issued_at'] < before['issued_at']
                or item['revision'] == before['revision'] and item != before
                or app_id < version_number(before['app']['version'], '0.1.0.alpha')
                or driver_id < version_number(before['driver']['version'], '0.1.0.alpha3-')
                or tag_id < version_number(before['tag'], 'v0.1.0-pre-alpha.')
                or app != before['app']['version'] and item['tag'] == before['tag']
                or driver == before['driver']['version'] and item['driver'] != before['driver']
                or app == before['app']['version'] and any(item[k] != before[k]
                    for k in ('app', 'driver', 'sources', 'source_commit', 'tag'))):
            raise BackendError('compact_catalog_rollback')
    return item


def check(base, cancelled, *, previous=None, downloader=None, now=None):
    """Read only the dedicated endpoint. Neither local nor unsigned drafts confer trust."""
    from release_download import ReleaseDownloader
    trust = policy((base / POLICY_NAME).read_bytes())
    raw = (downloader or ReleaseDownloader()).fetch_compact_catalog(cancelled=cancelled)
    current_time = time.time() if now is None else now
    before = None
    if previous is not None:
        before = validate(verified_envelope(previous, trust), now=current_time, historical=True)
    data = validate(verified_envelope(raw, trust), now=current_time, previous=before)
    if cancelled():
        raise BackendError('release_download_cancelled')
    return data, raw
