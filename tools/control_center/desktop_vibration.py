# SPDX-License-Identifier: GPL-2.0-only
"""Explicit one-channel test through the unprivileged haptics broker only."""
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time

from desktop_inputs import LiveReader, PAD, NATIVE_PIDS

# A running desktop cannot inherit a newly added supplementary group. Only the
# short-lived test process changes its primary group. The command is constant;
# device identity and channel travel as data, never as shell syntax.
NEWGRP = '/usr/bin/newgrp'
MODULES = ('desktop_vibration.py', 'desktop_inputs.py', 'gamesir_haptics.py', 'g7_family.py')
COMMAND = """exec /usr/bin/python3 -I -S -B -c 'import json,os,sys,time
uid,gid,deadline,sample,motor = json.loads(sys.stdin.buffer.read(16384))
if not (0 < uid == os.getuid() == os.geteuid() and 0 < gid == os.getgid() == os.getegid()):
    sys.exit(1)
sys.path.insert(0,os.getcwd())
from desktop_vibration import pulse
if time.monotonic() > deadline:
    sys.exit(1)
print(pulse(sample,motor,_renew=False))'"""


def _session_pulse(sample, motor):
    """Only for an already enrolled local account whose login predates setup."""
    from desktop_haptics import GROUP, local_identity
    from package_host import ENV, checked_executable

    try:
        uid = os.getuid()
        name, _, gid, members, _ = local_identity(uid)
        if (uid != os.geteuid() or name not in members or gid == os.getegid()
                or gid in os.getgroups()):
            return 'permission'
    except (OSError, KeyError, ValueError, OverflowError):
        return 'permission'
    try:
        device = {k: sample[k] for k in ('connected', 'instance', 'port', 'pid')}
        data = json.dumps([uid, gid, time.monotonic() + 2, device, motor]).encode('ascii')
        # FUSE denies access to the AppImage with a different primary GID.
        # Copy only the user-side modules into a private, ephemeral
        # directory. The child never runs the GUI or the authorized worker.
        with tempfile.TemporaryDirectory(prefix='gamesir-pulse-', dir='/tmp') as tmp:
            for module in MODULES:
                Path(tmp, module).write_bytes(Path(__file__).with_name(module).read_bytes())
            child = subprocess.run([NEWGRP, GROUP, '-c', COMMAND], executable=checked_executable(NEWGRP),
                                   cwd=tmp, env={**ENV, 'HOME': tmp}, start_new_session=True,
                                   input=data, capture_output=True, timeout=5, umask=0o077)
        answer = child.stdout.strip()
        if not child.returncode and answer in (b'ok', b'changed', b'error', b'unavailable', b'permission'):
            return answer.decode('ascii')
    except (OSError, KeyError, TypeError, ValueError, subprocess.SubprocessError):
        pass
    return 'relogin'


def pulse(sample, motor, *, _renew=True):
    """Run on a worker. 'ok' means accepted by the broker, not a physical sensor."""
    if os.geteuid() == 0:
        return 'permission'
    if type(motor) is not int or not 0 <= motor <= 3:
        return 'error'
    if (type(sample) is not dict or sample.get('connected') is not True
            or sample.get('pid') not in NATIVE_PIDS):
        return 'unavailable'
    instance = sample.get('instance')
    if type(instance) is not str or not re.fullmatch(r'[0-9a-f]{64}', instance):
        return 'unavailable'
    try:
        # The AppImage bundles the same client as tools/haptics.
        from gamesir_haptics import Client
        try:
            connection = Client()
        except PermissionError:
            # Only a denied connection can take this path. Never retry a motor
            # request or a stop after an ambiguous reply.
            return _session_pulse(sample, motor) if _renew else 'permission'
        with connection as client:
            devices = client.devices()
            if type(devices) is not list or len(devices) != 1 or type(devices[0]) is not dict:
                return 'changed'
            target = devices[0]
            if (target.get('instance') != instance or target.get('port') != sample.get('port')
                    or target.get('name') != PAD):
                return 'changed'
            if target.get('busy') is not False:
                return 'unavailable'
            # Never migrate a click to a different device, even on the same USB port.
            reader = LiveReader()
            try:
                current = reader.sample()
            finally:
                reader.close()
            if current['error'] == 'permission':
                return 'permission'
            if not current['connected'] or any(current[k] != sample.get(k) for k in ('instance', 'port', 'pid')):
                return 'changed'
            reply = client.set_motor(instance, motor, 40, 350)
            try:
                if reply.get('accepted') is not True:
                    return 'error'
                time.sleep(.35)
            finally:
                stopped = client.stop(instance, mask=1 << motor)
            return 'ok' if stopped.get('accepted') is True else 'error'
    except PermissionError:
        return 'permission'
    except (ImportError, FileNotFoundError, ConnectionRefusedError):
        return 'unavailable'
    except (OSError, ValueError, RuntimeError, KeyError, TypeError, AttributeError):
        return 'error'
