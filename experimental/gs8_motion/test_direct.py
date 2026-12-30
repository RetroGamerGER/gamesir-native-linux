#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Compile and exercise the 10b8 decoder with synthetic in-memory reports."""
from pathlib import Path
import re
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent


def main():
    # Share the actual feed record without pulling in the kernel workqueue API.
    sample, = re.findall(r'^struct gs8_sample \{.*?^\};',
                         (HERE / 'gs8_feed.h').read_text(), re.M | re.S)
    fixture = (HERE / 'direct.c.in').read_text().replace('/* SAMPLE */', sample)
    with tempfile.TemporaryDirectory(prefix='gs8-direct-') as name:
        tmp = Path(name)
        (tmp / 'direct.c').write_text(fixture)
        for cc in ('clang', 'gcc'):
            subprocess.run([cc, '-std=gnu11', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
                            '-fsanitize=address,undefined', '-fno-sanitize-recover=all',
                            '-fno-omit-frame-pointer', '-I', HERE, 'direct.c', '-o', 'direct'],
                           cwd=tmp, check=True, timeout=60)
            subprocess.run([tmp / 'direct'], cwd=tmp, check=True, timeout=30)
            print(f'{cc}: 10b8 synthetic reports passed under ASan and UBSan', flush=True)


if __name__ == '__main__':
    main()
