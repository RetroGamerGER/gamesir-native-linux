#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Run the 8K adapter's C logic against in-memory fixtures, without any devices.

Run directly with Python 3. Requires Clang, GCC and their ASan/UBSan runtimes.
These tests do not model kernel locking, scheduling or real transfers.
"""
from pathlib import Path
import re
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
PROTOCOL = HERE.parents[1] / 'src' / 'gs_protocol.c'
FUNCTIONS = (
    'gs8_shape', 'gs8_matches', 'gs8_layout', 'gs8_report', 'gs8_neutral',
    'gs8_ff_gate', 'gs8_rx_start', 'gs8_complete', 'pad_state_show',
)
MARKER = '/* ADAPTER FUNCTIONS */'


def source():
    """Extract whole static definitions with a column-zero closing brace."""
    driver = (HERE / 'gs8_motion.c').read_text(encoding='utf-8')
    fixture = (HERE / 'adapter.c.in').read_text(encoding='utf-8')
    if fixture.count(MARKER) != 1:
        raise ValueError('Missing or ambiguous adapter insertion point')

    def unique(pattern):
        matches = re.findall(pattern, driver, flags=re.MULTILINE | re.DOTALL)
        if len(matches) != 1:
            raise ValueError(f'Expected exactly one adapter definition for {pattern}')
        return matches[0]

    parts = [unique(r'^static const unsigned int gs8_keys\[\] = \{.*?^\};')]
    for name in FUNCTIONS:
        parts.append(unique(r'^static [^\n]*?\b' + name + r'\(.*?^\}'))
    probe = unique(r'^static int gs8_probe\(.*?^\}')
    if 'wait_for_completion' in probe or 'gs8_rx_start(g)' not in probe:
        raise ValueError('An idle endpoint must be allowed to register before its first report')
    return fixture.replace(MARKER, '\n\n'.join(parts))


def main():
    with tempfile.TemporaryDirectory(prefix='gs8-adapter-') as tmp:
        fixture = Path(tmp) / 'adapter.c'
        fixture.write_text(source(), encoding='utf-8')
        for compiler in ('clang', 'gcc'):
            binary = Path(tmp) / f'adapter-{compiler}'
            args = [
                compiler, '-std=gnu11', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
                '-fno-omit-frame-pointer', '-fsanitize=address,undefined',
                '-fno-sanitize-recover=all', '-I', HERE, fixture, PROTOCOL, '-o', binary,
            ]
            subprocess.run(args, cwd=tmp, check=True, timeout=60)
            subprocess.run([binary], cwd=tmp, check=True, timeout=30)
            print(f'{compiler}: ASan and UBSan passed', flush=True)


if __name__ == '__main__':
    main()
