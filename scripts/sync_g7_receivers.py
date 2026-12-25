#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Keep separately installed, isolated components in sync with the service."""
import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
SERVICE = ROOT / 'tools/service'
sys.path.insert(0, str(SERVICE))
from g7_family import EDITIONS, EXPERIMENTAL_PIDS


def generated():
    # The AppImage also runs without an installed driver. Its privileged
    # helpers run with isolated imports and no access to the project tree.
    yield ROOT / 'tools/control_center/g7_family.py', (SERVICE / 'g7_family.py').read_bytes()
    header = """/* SPDX-License-Identifier: GPL-2.0-only */
/* Intentionally included repeatedly. Experimental G7 Pro 2.4 GHz receivers,
 * never cable PIDs or targets of the 100a transition. The four hex digits
 * are both the private sysfs suffix and the number following 0x.
 */
"""
    for pid in EDITIONS:
        if pid in EXPERIMENTAL_PIDS:
            header += f'GS_G7_EXPERIMENTAL({pid})\n'
    yield ROOT / 'src/gs_g7_receivers.h', header.encode('ascii')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true', help='refresh the two generated sources')
    args = parser.parse_args()
    for path, data in generated():
        if path.is_symlink():
            raise SystemExit(f'Unexpected symlink {path}')
        if args.write:
            path.write_bytes(data)
        elif not path.is_file() or path.read_bytes() != data:
            raise SystemExit(f'Outdated G7 receiver data in {path}. Run {parser.prog} --write.')


if __name__ == '__main__':
    main()
