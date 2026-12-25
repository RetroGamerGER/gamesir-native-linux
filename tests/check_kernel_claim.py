#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Execute the actual persistent USB claim gate against fake kernel objects."""
import hashlib
import json
import re
import subprocess
from project_paths import PROJECT, BUILD, RESULTS

source = (PROJECT / 'kernel/gs_native_usb.c').read_text()
names = ['gsn_receiver_layout', 'gsn_describe', 'gsn_claim_parse', 'gsn_claim_identity', 'gsn_claim_find',
         'gsn_claim_consume', 'gsn_claim_store', 'claim_100a_store', 'claim_105e_store',
         'claim_0924_store', 'acquire_100a_store', 'acquire_105e_store', 'acquire_0924_store',
         'acquire_109c_store', 'acquire_106b_store',
         'gsn_probe_authorize',
         'gsn_return_interface', 'gsn_return_find', 'gsn_return_driver', 'gsn_return_store',
         'return_xpad_100a_store', 'return_xpad_105e_store', 'return_xpad_0924_store',
         'return_xpad_109c_store', 'return_xpad_106b_store', 'gsn_detach_quiesced',
         'gsn_root', 'gsn_boot_route',
         'gsn_boot_owned_route', 'gsn_upgrade_prepare', 'gsn_release_upgrade',
         'release_upgrade_109c_store', 'release_upgrade_106b_store']
blocks = []
for name in names:
    match = re.search(r'^static [^;{}]*\b' + name + r'\([^;{}]*\)\n\{', source, re.M)
    assert match, name
    blocks.append(source[match.start():source.index('\n}', match.end()) + 2])
start = source.index('struct gsn_claim {')
structure = source[start:source.index('\n};', start) + 3]
prototypes = [block[:block.index('\n{')] + ';' for block in blocks]
# Compile the production sysfs callbacks, attribute names and USB match table
# together. This covers token expansion for leading-zero and alphabetic IDs.
blocks.extend(re.findall(r"^static DRIVER_ATTR_WO\(.+?\);$", source, re.M))
blocks.append(source[source.index('#define GS_G7_EXPERIMENTAL(id)'):
                     source.index('ATTRIBUTE_GROUPS(gsn_driver);')])
blocks.append(source[source.index('static const struct usb_device_id gsn_ids[]'):
                     source.index('/* Deliberately no MODULE_DEVICE_TABLE')])
BUILD.mkdir(exist_ok=True)
RESULTS.mkdir(parents=True, exist_ok=True)
(BUILD / 'kernel-claim-functions.h').write_text('\n\n'.join([structure, *prototypes, *blocks]) + '\n')
args = ['clang', '-std=gnu11', '-Wall', '-Wextra', '-Werror', '-Wno-unused-parameter',
        '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-g', '-I', str(BUILD),
        str(PROJECT / 'tests/kernel_claim_fake.c'),
        *[str(PROJECT / 'src' / f'{name}.c') for name in ('gs_protocol', 'gs_runtime', 'gs_startup')],
        '-o', str(BUILD / 'test-kernel-claim')]
built = subprocess.run(args, capture_output=True, text=True, timeout=40)
(RESULTS / 'kernel-claim-build.log').write_text(built.stdout + built.stderr)
if built.returncode:
    raise SystemExit(built.stderr)
result = subprocess.run([str(BUILD / 'test-kernel-claim')], capture_output=True, text=True, timeout=30)
(RESULTS / 'kernel-claim-test.log').write_text(result.stdout + result.stderr)
if result.returncode:
    raise SystemExit(result.stdout + result.stderr)
# Also require the tested gate to precede allocation, identity publication and RX.
probe = source[source.index('static int gsn_probe('):]
assert probe.index('gsn_probe_authorize(intf, pid, &direct_native)') < probe.index('identity.instance =')
assert probe.index('gs_pid_experimental(pid)) && gsn_describe') < probe.index('g = kzalloc_obj')
for pid in ('105e', '0924'):
    assert f'USB_DEVICE_INTERFACE_NUMBER(0x3537, 0x{pid}, 0)' in source
    for action in ('claim', 'acquire', 'return_xpad'):
        assert f'&driver_attr_{action}_{pid}.attr,' in source
    assert f'release_upgrade_{pid}' not in source
for pid in ('109c', '106b'):
    assert f'USB_DEVICE_INTERFACE_NUMBER(0x3537, 0x{pid}, 0)' in source
    assert f'&driver_attr_acquire_{pid}.attr,' in source
    assert f'&driver_attr_release_upgrade_{pid}.attr,' in source
    assert f'&driver_attr_return_xpad_{pid}.attr,' in source
report = {'passed': True, 'hardware_access': False,
          'method': 'Actual extracted claim/parser/descriptor/probe gate C functions; fake USB core and locks',
          'functions': names, 'sanitizers': ['address', 'undefined'], 'coverage': result.stdout.strip(),
          'source_sha256': {name: hashlib.sha256((PROJECT / name).read_bytes()).hexdigest() for name in
                            ['kernel/gs_native_usb.c', 'src/gs_protocol.h', 'src/gs_g7_receivers.h',
                             'tests/g7_receiver_fixture.h', 'tests/kernel_claim_fake.c', 'tests/check_kernel_claim.py']},
          'limits': ['USB core attach, locks and kernfs inode objects are simulated; no real hotplug proof.',
                     'New acquire attributes validate/pin optional xpad release under the USB lock; competing attach still fails closed.',
                     'xpad return models parent locking, interface and module lifetime, USB matching and removal; no real driver-core execution.']}
(RESULTS / 'kernel-claim-test.json').write_text(json.dumps(report, indent=2) + '\n')
print(result.stdout.strip())
