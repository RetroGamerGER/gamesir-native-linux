#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Prepare or recheck an unsigned compact release payload. Never sign, upload or install."""
import argparse
import hashlib
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools/control_center'))
from compact_catalog import (APP_VERSION, POLICY_NAME, REPOSITORY, TAG,
                             filenames, policy, validate)
from desktop_plan import REVIEW
from package_wire import encode


RELEASE_REVISION = 10


def measure(path):
    if path.resolve() != path.absolute() or not path.is_file():
        raise ValueError('Regular release file required')
    with path.open('rb') as stream:
        return {'filename': path.name, 'size': path.stat().st_size,
                'sha256': hashlib.file_digest(stream, 'sha256').hexdigest()}


def build(directory, source_commit, issued_at, revision=RELEASE_REVISION):
    policy((ROOT / 'packaging/control-center' / POLICY_NAME).read_bytes())
    rows = {name: measure(directory / filename)
            for name, filename in filenames(APP_VERSION, REVIEW.version).items()}
    rows['app']['version'] = APP_VERSION
    rows['driver']['version'] = REVIEW.version
    payload = encode(dict(schema=1, channel='compact', repository=REPOSITORY, tag=TAG,
                          revision=revision, issued_at=issued_at, expires_at=issued_at + 30 * 86400,
                          source_commit=source_commit, **rows))
    validate(payload, now=issued_at)
    return payload


def verify_files(directory, payload, *, now):
    item = validate(payload, now=now)
    expected = build(directory, item['source_commit'], item['issued_at'], item['revision'])
    if expected != payload:
        raise ValueError('Draft does not match local artifacts')
    return item


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, required=True)
    parser.add_argument('--source-commit', help='full reviewed Git commit, required for preparation')
    parser.add_argument('--issued-at', type=int, help='UTC Unix time, defaults to now')
    parser.add_argument('--revision', type=int, default=RELEASE_REVISION)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument('--prepare', type=Path, help='new file ending in .payload.json')
    action.add_argument('--verify', type=Path, help='check unsigned payload and all three artifacts')
    args = parser.parse_args()
    now = int(time.time())
    try:
        if args.prepare:
            if not args.source_commit or not args.prepare.name.endswith('.payload.json'):
                parser.error('Specify --source-commit and a distinct .payload.json output')
            data = build(args.assets, args.source_commit, now if args.issued_at is None else args.issued_at,
                         args.revision)
            item = validate(data, now=now)
            with args.prepare.open('xb') as stream:
                stream.write(data)
        else:
            with args.verify.open('rb') as stream:
                data = stream.read(8193)
            item = verify_files(args.assets, data, now=now)
            if args.source_commit is not None and args.source_commit != item['source_commit']:
                raise ValueError('Source commit differs')
        print(f"UNSIGNED compact revision {item['revision']} for {item['tag']}, expires {item['expires_at']}")
        print('Payload SHA-256', hashlib.sha256(data).hexdigest())
    except (OSError, ValueError, OverflowError) as error:
        parser.error(str(error))


if __name__ == '__main__':
    main()
