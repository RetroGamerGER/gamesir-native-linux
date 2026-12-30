#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Replay 10b8 driver callbacks against a mock USB endpoint and clock."""
import ast
from pathlib import Path
import re
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
EXPECTED = ('98660523bfa80c1f97c8dac159b69dbd58c3edec7b2c2ebc4d567452747ca0df',
            '2dd0865b1f3b93b5861a59f25f9b3c4ee30ad04551e768824a633d2717f9b09e')


def harness():
    motion = (HERE / 'gs8_motion.c').read_text()
    feed = (HERE / 'gs8_feed.h').read_text()
    fixture = (HERE / 'receiver.c.in').read_text()
    manager = ast.parse((HERE / 'manage.py').read_text())
    hashes, = [ast.literal_eval(node.value) for node in manager.body
               if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name)
               and node.targets[0].id == 'DIRECT_HASHES']
    if hashes != EXPECTED:
        raise ValueError('Unexpected 10b8 descriptor digests')
    digests = ', '.join('{' + ','.join(map(str, bytes.fromhex(h))) + '}' for h in hashes)

    def definition(src, pattern):
        body, = re.findall('^' + pattern, src, re.M | re.S)
        return body

    source = [definition(motion, r'#define GS8_DIRECT_PID [^\n]+'),
              definition(feed, r'struct gs8_sample \{.*?^\};'),
              definition(feed, r'static const unsigned int gs8_extra_keys\[\] = \{.*?^\};'),
              definition(motion, r'static const unsigned int gs8_keys\[\] = \{.*?^\};'),
              '#include "gs8_direct.h"']
    for name in ('gs8_report', 'gs8_neutral', 'gs8_rx_start'):
        source.append(definition(motion, r'static [^\n]*?\b' + name + r'\(.*?^\}'))
    return (fixture.replace('/* ACTUAL DRIVER */', '\n\n'.join(source))
            .replace('/* DIGESTS */', digests))


def main():
    with tempfile.TemporaryDirectory(prefix='gs8-receiver-') as name:
        tmp = Path(name)
        (tmp / 'receiver.c').write_text(harness())
        for cc in ('clang', 'gcc'):
            subprocess.run([cc, '-std=gnu11', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
                            '-fsanitize=address,undefined', '-fno-sanitize-recover=all',
                            '-fno-omit-frame-pointer', '-I', HERE, 'receiver.c', '-o', 'receiver'],
                           cwd=tmp, check=True, timeout=60)
            subprocess.run([tmp / 'receiver'], cwd=tmp, check=True, timeout=30)
            print(f'{cc}: 10b8 receiver callback tests passed under ASan and UBSan', flush=True)


if __name__ == '__main__':
    main()
