# SPDX-License-Identifier: GPL-2.0-only
"""8K active profile and global lighting. Called on one serialized HID worker.

Protocol offsets, presets and code values adapted from Deadband v0.9.1
(controller_profile.py, bridge.py, vendors/gamesir/{config,macro,motion,models/g7_8k/led}.py),
Copyright (c) 2026 broroeror, MIT. See the accompanying Deadband license.
No writes on discovery, no user-supplied addresses, no replay from disk.
"""
import json
import os
from pathlib import Path
import tempfile

from eight_hid import EightError, PHANTOM, RECEIVERS, WIRED
from eight_motion import REVISIONS


RATES = (250, 500, 1000, 2000, 4000, 8000)
_PERCENT = range(101)
_GLOBAL = 0x20
# Scalar value sets are intentionally conservative. Unknown bytes are not defaults.
_PROFILE = {0x20: ('vib_left', _PERCENT), 0x21: ('vib_right', _PERCENT),
            0x2e: ('rate', RATES), 0x30: ('bits', range(8, 13))}
_LIGHTS = {0: ('mode', (0, 1, 4, 3)), 1: ('brightness', _PERCENT),
           0xa1: ('sleep', (0, 1, 5, 10, 20)), 0xa2: ('dock_mode', (0, 1)),
           0xa3: ('dock_brightness', _PERCENT)}
_AXES = {'left': (0x397, 0x3a0), 'right': (0x3bb, 0x3c4),
         'lt': (0x357, 0x368), 'rt': (0x377, 0x388)}
# Restoring the default rebind uses the paddle's own code on this family.
_PADDLES = {'l4': (0xb2, 0x11), 'r4': (0x15b, 0x12),
            'l5': (0x204, 0x1f), 'r5': (0x2ad, 0x20)}
_TARGETS = (*range(13), 19, 20, 255)
# Linear, concave and S. Five points for sticks, three with padding for triggers.
_STICK_CURVES = tuple(bytes.fromhex(s) for s in (
    '00 64 12 13 41 43 80 80 be bc ed ec', '01 64 40 0a 7a 26 b0 4f d9 85 f5 bf',
    '02 64 12 36 42 5e 80 80 bd a1 ed c9'))
_TRIGGER_CURVES = tuple(bytes.fromhex(s) for s in (
    '00 64 00 00 28 29 80 80 d7 d6', '01 64 00 00 5e 17 b0 4f e8 a1',
    '02 64 00 00 28 09 80 80 d7 f6'))
# Complete records observed on the Phantom. Only these two controls
# had full preset changes in both the cable and radio captures. Code 3
# alone does not describe the points of a fourth preset.
_PHANTOM_CURVES = {
    'left': tuple(bytes.fromhex(s) for s in (
        '00 64 13 12 43 42 81 80 bc bd ec ed', '01 64 40 0a 7b 26 ae 4f d9 85 f4 bf',
        '02 64 13 36 43 5e 81 80 bc a1 ec c9')),
    'rt': (*_TRIGGER_CURVES[:2], bytes.fromhex('02 64 00 00 28 4d 80 80 d7 b3')),
}
_FACTORY_TRIGGER = bytes.fromhex('00 64 00 00 39 40 80 80 c6 bf')
_AIM, _MAP_ENABLE, _OUTPUT = 0x3dc, 0x3f7, 0x3fd
_RING = (0x0c, 0x10, 0x14, 0x18)
_PROFILE_WIDTH = dict.fromkeys((*_PROFILE, _AIM, _MAP_ENABLE, _OUTPUT), 1)
_PROFILE_WIDTH.update({address: 4 for address, _ in _PADDLES.values()})
for _side, (_zone, _curve) in _AXES.items():
    _PROFILE_WIDTH[_zone] = _PROFILE_WIDTH[_zone + 2] = 2
    _PROFILE_WIDTH[_curve] = 10 if _side in ('lt', 'rt') else 12
_GLOBAL_WIDTH = {**dict.fromkeys(_LIGHTS, 1), **dict.fromkeys(_RING, 3)}
# An enabled macro overrides the paddle mapping. Its flag is READ ONLY here.
_PROFILE_READ = {**_PROFILE_WIDTH, **{a + 5: 1 for a, _ in _PADDLES.values()}}


def writable(bank, address, length):
    """Only these exact byte spans can be written, including during rollback."""
    return (all(type(v) is int for v in (bank, address, length))
            and bank in (1, 2, 3, 4, _GLOBAL)
            and (_GLOBAL_WIDTH if bank == _GLOBAL else _PROFILE_WIDTH).get(address) == length)


def _identity(info):
    pid, kind = info.get('pid'), info.get('kind')
    if not ((kind == 'receiver' and pid in RECEIVERS) or (kind == 'wired' and pid in WIRED)):
        raise EightError('unverified')
    if not info.get('port') or not info.get('instance'):
        raise EightError('changed')
    return pid, kind, info['port'], info['instance']


def _profile(session):
    number = session.profile()
    if type(number) is int and number == 5 and session.info['pid'] in PHANTOM:
        # Shift is a layer, never a regular bank or a request to select 1.
        raise EightError('shift')
    if type(number) is not int or number not in range(1, 5):
        raise EightError('protocol')
    return number


class _Snapshot(dict):
    """Keep the original byte spans private, including fractions hidden by the UI."""

    def __init__(self, session):
        self.owner = session
        self.identity = _identity(session.info)
        self.revision = session.info.get('motionRevision')
        self.phantom = self.revision in REVISIONS.get(self.identity[0], ())
        self.bank = _profile(session)
        self.raw = {}
        super().__init__(profile=self.bank)

    def verify(self, session):
        if (session is not self.owner or _identity(session.info) != self.identity
                or session.info.get('motionRevision') != self.revision
                or _profile(session) != self.bank):
            raise EightError('changed')


def _read(session, bank, address, width):
    raw = session.read(bank, address, width)
    if type(raw) is not bytes or len(raw) != width:
        raise EightError('protocol')
    return raw


def _curve_records(side, phantom):
    if phantom and side in _PHANTOM_CURVES:
        return _PHANTOM_CURVES[side]
    return _TRIGGER_CURVES if side in ('lt', 'rt') else _STICK_CURVES


def _decode(values, bank, phantom):
    data = {'profile': bank}
    for b, fields in ((bank, _PROFILE), (_GLOBAL, _LIGHTS)):
        for address, (name, domain) in fields.items():
            n = values[b, address][0]
            if name == 'rate':
                n = RATES[n] if n < len(RATES) else -1
            if name == 'bits':
                n = 12 - n
            data[name] = n if n in domain else -1
    for side, (zone, curve) in _AXES.items():
        lo, hi = (int.from_bytes(values[bank, a], 'big') for a in (zone, zone + 2))
        # Collapsed ranges appear transiently during a profile switch.
        if not 0 <= lo < hi <= 1000:
            raise EightError('protocol')
        data[side + '_min'], data[side + '_max'] = lo / 10, hi / 10
        block = values[bank, curve]
        # A preset number can coexist with custom or uninitialised points.
        # Never offer to overwrite an unrecognised curve as a known preset.
        known = block in _curve_records(side, phantom) or block in _curve_records(side, False)
        if phantom:
            factory = _FACTORY_TRIGGER if side in ('lt', 'rt') else _PHANTOM_CURVES['left'][0]
            known |= block == factory
        data[side + '_curve'] = block[0] if known else -1
    for key, (address, default) in _PADDLES.items():
        record = values[bank, address]
        if values[bank, address + 5][0]:
            data[key] = -1
        elif record == bytes(4):
            data[key] = 0
        elif record[0] == 1 and not any(record[2:]) and record[1] in (*_TARGETS, default):
            data[key] = 0 if record[1] == default else record[1]
        else:
            data[key] = -1  # Do not destroy a key combo, macro or unfamiliar binding.
    for i, address in enumerate(_RING, 1):
        block = values[_GLOBAL, address]
        hue, sat = int.from_bytes(block[:2], 'big'), block[2]
        data[f'hue{i}'], data[f'sat{i}'] = (hue, sat) if hue <= 359 and sat <= 100 else (-1, -1)
    method, enabled, output = (values[bank, a][0] for a in (_AIM, _MAP_ENABLE, _OUTPUT))
    data['gyro'] = -1
    if method in (0, 3) and enabled in (0, 1) and output in (1, 2):
        data['gyro'] = 0 if method == 0 else output if enabled else 1
    return data


def load(session):
    """Read the selected pad's active bank and ring. Never switch profiles here."""
    confirm = getattr(session, 'confirm_rate', None)
    try:
        snap = _Snapshot(session)
        for bank, widths in ((snap.bank, _PROFILE_READ), (_GLOBAL, _GLOBAL_WIDTH)):
            for address, width in widths.items():
                snap.raw[bank, address] = _read(session, bank, address, width)
        snap.verify(session)
        snap.update(_decode(snap.raw, snap.bank, snap.phantom))
    except EightError:
        if confirm:
            confirm(None)
        raise
    if confirm:
        confirm(snap['rate'] if snap.phantom and snap['rate'] in RATES else None)
    return snap


def _plan(snap, changes):
    """Prepare whole small records, preserving untouched components exactly."""
    old, bank = snap.raw, snap.bank
    shown = _decode(old, bank, snap.phantom)
    if shown != snap or not isinstance(changes, dict) or not changes:
        raise EightError('invalid')
    pending = {}
    for key, n in changes.items():
        if type(key) is not str or key == 'profile' or shown.get(key, -1) == -1:
            raise EightError('invalid')
        # Qt can deliver an integer slider step as a double. Reject other
        # fractional values except for the tenth-percent deadzone controls.
        if type(n) is float and n.is_integer():
            n = int(n)
        if type(n) is not int and not (key.endswith(('_min', '_max')) and type(n) is float
                                       and 0 <= n <= 100 and round(n * 10) == n * 10):
            raise EightError('invalid')
        if shown[key] != n:
            pending[key] = n
    if not pending or ('rate' in pending and len(pending) != 1):
        raise EightError('invalid')
    target = shown | pending
    changeset = {}

    def stage(b, address, raw):
        if not writable(b, address, len(raw)):
            raise EightError('invalid')
        if raw != old[b, address]:
            changeset[b, address] = raw

    for b, fields in ((bank, _PROFILE), (_GLOBAL, _LIGHTS)):
        for a, (name, domain) in fields.items():
            if name in pending:
                n = pending[name]
                if n not in domain:
                    raise EightError('invalid')
                stage(b, a, bytes([RATES.index(n) if name == 'rate' else 12 - n if name == 'bits' else n]))
    for side, (zone, curve) in _AXES.items():
        if side + '_min' in pending or side + '_max' in pending:
            lo, hi = target[side + '_min'], target[side + '_max']
            if not 0 <= lo < hi <= 100:
                raise EightError('invalid')
            # Keep each intermediate range playable, also in reverse on rollback.
            limits = ((zone, lo), (zone + 2, hi))
            if lo >= shown[side + '_max']:
                limits = limits[::-1]
            for address, pct in limits:
                stage(bank, address, round(pct * 10).to_bytes(2, 'big'))
        if side + '_curve' in pending:
            choice = target[side + '_curve']
            if choice not in (0, 1, 2):
                raise EightError('invalid')
            stage(bank, curve, _curve_records(side, snap.phantom)[choice])
    for key, (a, default) in _PADDLES.items():
        if key in pending:
            if pending[key] not in _TARGETS:
                raise EightError('invalid')
            stage(bank, a, bytes([1, pending[key] or default, 0, 0]))
    for i, address in enumerate(_RING, 1):
        hue, sat = target[f'hue{i}'], target[f'sat{i}']
        if f'hue{i}' in pending or f'sat{i}' in pending:
            if not (0 <= hue < 360 and 0 <= sat <= 100):
                raise EightError('invalid')
            # Leave each quadrant's fourth byte (intensity) untouched.
            stage(_GLOBAL, address, hue.to_bytes(2, 'big') + bytes([sat]))
    if 'gyro' in pending:
        output = pending['gyro']
        if output not in (0, 1, 2):
            raise EightError('invalid')
        if output:
            stage(bank, _OUTPUT, bytes([output]))
            stage(bank, _MAP_ENABLE, b'\x01')
        stage(bank, _AIM, bytes([3 if output else 0]))
    if _decode(old | changeset, bank, snap.phantom) != target:
        raise EightError('invalid')
    return changeset


def _backup(snap, changes, directory):
    """One bounded private record per PID/profile. No serial or HID reports."""
    root = Path(directory) if directory is not None else Path.home() / '.local/state/gamesir-native/8k'
    pid = snap.identity[0]
    name = f'last-{pid}-p{snap.bank}.json'
    record = dict(schema=1, pid=pid, profile=snap.bank,
                  previous=[dict(bank=b, address=a, data=snap.raw[b, a].hex()) for b, a in changes])
    try:
        root.mkdir(mode=0o700, parents=True, exist_ok=True)
        if root.is_symlink() or root.stat().st_uid != os.getuid() or root.stat().st_mode & 0o022:
            raise EightError('backup')
        with tempfile.NamedTemporaryFile(mode='w', dir=root, delete=False) as temp:
            path = Path(temp.name)
            try:
                json.dump(record, temp, sort_keys=True)
                temp.flush()
                os.fsync(temp.fileno())
                path.replace(root / name)
            finally:
                path.unlink(missing_ok=True)
        fd = os.open(root, os.O_DIRECTORY | os.O_RDONLY | os.O_NOFOLLOW)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    except OSError as exc:
        raise EightError('backup') from exc


def _guard(session, snap, expected):
    snap.verify(session)
    for (bank, address), old in expected.items():
        if _read(session, bank, address, len(old)) != old:
            raise EightError('changed')


def _related(bank, address):
    """Values that must stay consistent even between two writes in one edit."""
    if bank != _GLOBAL:
        for zone, curve in _AXES.values():
            if address in (zone, zone + 2, curve):
                return ((bank, zone), (bank, zone + 2), (bank, curve))
        if address in (_AIM, _MAP_ENABLE, _OUTPUT):
            return ((bank, _AIM), (bank, _MAP_ENABLE), (bank, _OUTPUT))
        if any(address == a for a, _ in _PADDLES.values()):
            return ((bank, address), (bank, address + 5))
    return ((bank, address),)


def apply(session, info, original, changes, backup_dir=None):
    """Apply one confirmed edit. A rate request always needs a new, verified read."""
    snap = original
    if not isinstance(snap, _Snapshot) or _identity(info) != snap.identity:
        raise EightError('changed')
    plan = _plan(snap, changes)
    checked = {k: snap.raw[k] for where in plan for k in _related(*where)}
    _guard(session, snap, checked)
    _backup(snap, plan, backup_dir)
    attempted = []
    try:
        for where, data in plan.items():
            _guard(session, snap, {k: checked[k] for k in _related(*where)})
            attempted.append(where)
            if session.write(*where, data) is not True:
                raise EightError('protocol')
            if where == (snap.bank, 0x2e):
                # Changing USB link speed can detach the device immediately.
                # No further commands, retries or replay across that boundary.
                return 'reconnect'
            if _read(session, *where, len(data)) != data:
                raise EightError('protocol')
            checked[where] = data
        _guard(session, snap, checked)
    except Exception as exc:
        if not attempted:
            raise
        if (snap.bank, 0x2e) in attempted:
            raise EightError('uncertain') from exc
        try:
            for where in reversed(attempted):
                snap.verify(session)
                old = snap.raw[where]
                observed = _read(session, *where, len(old))
                if observed == old:
                    checked[where] = old
                    continue
                # Never overwrite a third value or a replacement controller.
                _guard(session, snap, {k: checked[k] for k in _related(*where) if k != where})
                if observed != plan[where] or session.write(*where, old) is not True:
                    raise EightError('uncertain')
                if _read(session, *where, len(old)) != old:
                    raise EightError('uncertain')
                checked[where] = old
            snap.verify(session)
        except Exception as recovery:
            raise EightError('uncertain') from recovery
        raise EightError('rolled_back') from exc
    return 'saved'
