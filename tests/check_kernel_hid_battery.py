#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Execute the actual HID-mode battery functions against a fake HID/power-supply core."""
import json
import re
import subprocess
from project_paths import PROJECT, BUILD, RESULTS

source = (PROJECT / 'kernel/gs_hid.c').read_text()
names = ['gsh_live', 'gsh_raw_event', 'gsh_stale', 'gsh_battery_get', 'gsh_has_battery']
blocks = []
for name in names:
    match = re.search(r'^static [^;{}]*\b' + name + r'\([^;{}]*\)\n\{', source, re.M)
    assert match, name
    blocks.append(source[match.start():source.index('\n}', match.end()) + 2])
pieces = []
for marker in ('#define GSH_', 'struct gsh_device {',
               'static const enum power_supply_property gsh_battery_props[]'):
    start = source.index(marker)
    end = source.index('\n\n', start) if marker.startswith('#') else source.index('\n};', start) + 3
    pieces.append(source[start:end])
out = BUILD / 'kernel-hid-battery'
out.mkdir(parents=True, exist_ok=True)
(out / 'hid-battery-functions.h').write_text('\n\n'.join(
    pieces + [b[:b.index('\n{')] + ';' for b in blocks] + blocks) + '\n')
command = ['clang', '-std=gnu11', '-Wall', '-Wextra', '-Werror', '-Wno-unused-parameter',
           '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-g',
           '-I', str(out), str(PROJECT / 'tests/kernel_hid_battery_fake.c'),
           str(PROJECT / 'src/gs_protocol.c'), '-o', str(out / 'test')]
subprocess.run(command, check=True)
result = subprocess.run([str(out / 'test')], check=True, text=True, capture_output=True)
RESULTS.mkdir(parents=True, exist_ok=True)
(RESULTS / 'kernel-hid-battery.json').write_text(json.dumps({
    'passed': True, 'hardware_access': False, 'functions': names,
    'coverage': result.stdout.strip(), 'sanitizers': ['address', 'undefined'],
    'limits': 'Fake HID/power-supply boundary; does not execute the Linux HID core, USB, '
              'uevents, probe/remove or PM. Report 0x10 layout rests on one 1022 capture.'},
    indent=2) + '\n')
print(result.stdout.strip())
