#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Exercise the actual driver logic in a synthetic kernel. No USB, input or GUI access."""
from pathlib import Path
import re
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent


def harness():
    hid = (HERE / 'gs8_hid.h').read_text()
    fixture = (HERE / 'motion.c.in').read_text()
    ids = re.findall(r'HID_USB_DEVICE\(GS8_VENDOR, (0x[0-9a-f]{4})\)', hid)
    products = list(zip(ids[::2], ids[1::2], strict=True))
    assert len(products) == 7 and all('{' + a + ',' + b + '}' in fixture for a, b in products)
    bodies = []
    for name in ('gs8_vendor', 'gs8_heartbeat', 'gs8_raw', 'gs8_refresh',
                 'gs8_unlink', 'gs8_link', 'gs8_hid_pm'):
        body, = re.findall(r'^static [^\n]*?\b' + name + r'\(.*?^\}', hid, re.M | re.S)
        bodies.append(body)
    return fixture.replace('/* IMPLEMENTATION */', '\n\n'.join(bodies))


def main():
    with tempfile.TemporaryDirectory(prefix='gs8-motion-') as name:
        tmp = Path(name)
        (tmp / 'linux').mkdir()
        for header in ['unaligned', 'workqueue']:
            (tmp / 'linux' / (header + '.h')).touch()
        (tmp / 'motion.c').write_text(harness())
        for cc in ['gcc', 'clang']:
            subprocess.run([cc, '-Wall', '-Wextra', '-Werror', '-std=gnu11', '-O1', '-g',
                            '-fsanitize=address,undefined', '-fno-sanitize-recover=all',
                            '-fno-omit-frame-pointer', '-I', tmp, '-I', HERE,
                            'motion.c', '-o', 'check'], cwd=tmp, check=True, timeout=60)
            subprocess.run([tmp / 'check'], cwd=tmp, check=True, timeout=60)


if __name__ == '__main__':
    main()
