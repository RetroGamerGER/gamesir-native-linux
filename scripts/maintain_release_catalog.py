#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Check the public catalog's expiry or prepare an unsigned renewal of the same assets."""
import argparse
from datetime import datetime, timezone
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools/control_center'))

from artifacts import BackendError
from package_catalog import CATALOG_LIMIT, verified_catalog_payload
from package_wire import decode, encode

DAY = 86400
NOTICE = 7 * DAY
VALIDITY = 30 * DAY
FEED = ROOT / 'updates/pre-alpha.json'
POLICY = ROOT / 'packaging/control-center/release-signing-policy.json'


def check_window(header, now):
    if now < header['issued_at'] - 300:
        raise BackendError('release_clock_invalid')
    remaining = header['expires_at'] - now
    if remaining <= 0:
        raise BackendError('release_catalog_expired')
    if remaining <= NOTICE:
        raise BackendError('release_catalog_renewal_due')


def renewal(header, now):
    if now < header['issued_at'] or header['revision'] >= 2**53 - 1:
        raise BackendError('release_catalog_rollback')
    return {**header, 'revision': header['revision'] + 1, 'issued_at': now,
            'expires_at': now + VALIDITY}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prepare', metavar='NEW_PAYLOAD', type=Path,
                        help='write a new, unsigned 30-day payload for publisher review')
    args = parser.parse_args(argv)
    try:
        with FEED.open('rb') as stream:
            data = stream.read(CATALOG_LIMIT + 1)
        _, header = verified_catalog_payload(data, decode(POLICY.read_bytes()))
        now = int(time.time())
        expiry = datetime.fromtimestamp(header['expires_at'], timezone.utc)
        print(f"Verified catalog revision {header['revision']}, expires {expiry.isoformat()}")
        if args.prepare is None:
            check_window(header, now)
        else:
            candidate = renewal(header, now)
            with args.prepare.open('xb') as stream:
                stream.write(encode(candidate) + b'\n')
            print(f"Prepared unsigned revision {candidate['revision']} in {args.prepare}")
        return 0
    except (BackendError, OSError, ValueError, OverflowError) as error:
        print(str(error), file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
