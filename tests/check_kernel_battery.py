#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Execute the actual battery adapter against a fake power-supply core only."""
import json
import re
import subprocess
from project_paths import PROJECT, BUILD, RESULTS

source = (PROJECT / 'kernel/gs_native_usb.c').read_text()
names = ['gsn_stop', 'gsn_check_idle', 'gsn_battery_live', 'gsn_battery',
         'gsn_battery_get', 'gsn_battery_register']
blocks = []
for name in names:
    match = re.search(r'^static [^;{}]*\b' + name + r'\([^;{}]*\)\n\{', source, re.M)
    assert match, name
    blocks.append(source[match.start():source.index('\n}', match.end()) + 2])
start = source.index('static const enum power_supply_property gsn_battery_props[]')
properties = source[start:source.index('\n};', start) + 3]
out = BUILD / 'kernel-battery'
out.mkdir(parents=True, exist_ok=True)
(out / 'battery-functions.h').write_text('\n\n'.join(
    [b[:b.index('\n{')] + ';' for b in blocks] + [properties] + blocks) + '\n')
command = ['clang', '-std=gnu11', '-Wall', '-Wextra', '-Werror', '-Wno-unused-parameter',
           '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-g',
           '-I', str(out), str(PROJECT / 'tests/kernel_battery_fake.c'),
           str(PROJECT / 'src/gs_runtime.c'), str(PROJECT / 'src/gs_protocol.c'),
           '-o', str(out / 'test')]
subprocess.run(command, check=True)
result = subprocess.run([str(out / 'test')], check=True, text=True, capture_output=True)
RESULTS.mkdir(parents=True, exist_ok=True)
(RESULTS / 'kernel-battery.json').write_text(json.dumps({
    'passed': True, 'hardware_access': False, 'functions': names,
    'coverage': result.stdout.strip(), 'sanitizers': ['address', 'undefined'],
    'limits': 'Fake power-supply boundary; does not execute the Linux power-supply core, '
              'USB, uevents or PM. Field meaning rests on one 105e hardware observation.'},
    indent=2) + '\n')
print(result.stdout.strip())
