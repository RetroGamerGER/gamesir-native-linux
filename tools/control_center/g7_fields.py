# SPDX-License-Identifier: GPL-2.0-only
"""Regular G7 Pro GIP settings. Pure decoding and bounded write planning.

Register map, enum encodings and presets adapted from broroeror/deadband
v0.9.1 (controller_profile.py, bridge.py, vendors/gamesir/config.py and
vendors/gamesir/models/g7pro/protocol.py). Copyright (c) 2026 broroeror,
MIT, see Deadband-MIT.txt. The 8K's HID layout is incompatible.

The caller supplies complete, freshly verified images. A plan contains only
logical fields. The protocol preserves adjacent bytes on long-form writes.
"""
from g7_protocol import ProfileError


RATES = (250, 500, 1000)
PADDLES = {'l4': 0xB2, 'l5': 0xB9, 'r4': 0xC0, 'r5': 0xC7}
# Zero means unbound. Never convert a keyboard or mouse code into a gamepad code.
_TARGETS = (*range(1, 21), 31, 32)
_HAIR = (0, 0x81, 0x82)
# Linear, concave, S-curve at full strength. All four axes use the same
# three-point encoding. The third is the generated preset at intensity 100.
CURVES = tuple(bytes.fromhex(value) for value in (
    '00 64 00 00 28 29 80 80 d7 d6', '01 64 00 00 5e 17 b0 4f e8 a1',
    '02 64 00 00 28 09 80 80 d7 f6'))
_AXES = {'left': (0x13F, 0x144), 'right': (0x15F, 0x164),
         'lt': (0xCF, 0xDC), 'rt': (0xEB, 0xF8)}
_DOCK = 0x20
_AIM, _TARGET, _TILT = 0x19C, 0x1B7, 0x1BE
_PERCENT = range(101)
# Field -> (offset, allowed logical values)
_PROFILE_FIELDS = {
    'vib_left': (0x20, _PERCENT), 'vib_right': (0x21, _PERCENT),
    'vib_lt': (0x22, _PERCENT), 'vib_rt': (0x23, _PERCENT),
    'rate': (0x30, RATES), 'left_bits': (0x32, range(8, 13)), 'right_bits': (0x52, range(8, 13)),
    'left_invert_x': (0x151, (0, 1)), 'left_invert_y': (0x152, (0, 1)),
    'right_invert_x': (0x171, (0, 1)), 'right_invert_y': (0x172, (0, 1)),
    'left_sensitivity': (0x153, _PERCENT), 'right_sensitivity': (0x173, _PERCENT),
    'lt_hair': (0xD8, range(3)), 'rt_hair': (0xF4, range(3)),
}
_DOCK_FIELDS = {'dock_auto': (0x1F6, (0, 1)), 'sleep': (0x1F7, range(1, 256)),
                'dock_brightness': (0x1F9, _PERCENT)}
_DOCK_WIDTH = {a: 1 for a, _ in _DOCK_FIELDS.values()}
_PROFILE_WIDTH = {a: 1 for a, _ in _PROFILE_FIELDS.values()}
_PROFILE_WIDTH.update(dict.fromkeys(PADDLES.values(), 2))
_PROFILE_WIDTH.update({_AIM: 1, _TARGET: 1})
for _zone, _curve in _AXES.values():
    _PROFILE_WIDTH.update(dict.fromkeys(range(_zone, _zone + 4), 1))
    _PROFILE_WIDTH[_curve] = 10


def writable(bank, address, length):
    """Match exact field boundaries, never an arbitrary subrange or raw page."""
    return (all(type(v) is int for v in (bank, address, length))
            and bank in (1, 2, 3, 4, _DOCK)
            and (_DOCK_WIDTH if bank == _DOCK else _PROFILE_WIDTH).get(address) == length)


def valid_curve(block):
    """Only existing presets with a readable three-point shape are editable."""
    return (type(block) in (bytes, bytearray) and len(block) == 10 and block[0] < 3
            and block[1] <= 100 and block[2:4] == bytes(2) and 0 < block[4] < block[6] < block[8] < 255)


def _values(blob, fields, out):
    for key, (address, choices) in fields.items():
        raw = blob[address]
        if key == 'rate':
            if raw >= len(RATES):
                continue
            raw = RATES[raw]
        elif key.endswith('_bits'):
            raw = 12 - raw
        elif key.endswith('_hair'):
            if raw not in _HAIR:
                continue
            raw = _HAIR.index(raw)
        if raw in choices:
            out[key] = raw


def _simple_aim(blob):
    # A blank Aim section ignores isolated writes. Do not initialize a whole
    # block or replace a Tilt, button-activated or mouse configuration.
    return (blob[_AIM] in (0, 3) and blob[_TARGET] in (1, 2) and blob[_TILT] == 0
            and blob[0x19E] in (1, 3) and blob[0x1A0] < blob[0x1A1] <= 100
            and valid_curve(blob[0x1A5:0x1AF]) and blob[0x1B5] <= 100)


def decode(profile_blob, dock_blob):
    """Return known logical settings. Never present an unknown enum as default."""
    if (type(profile_blob) not in (bytes, bytearray) or len(profile_blob) != 480
            or dock_blob is not None and (type(dock_blob) not in (bytes, bytearray) or len(dock_blob) != 511)):
        raise ProfileError('protocol')
    out = {}
    _values(profile_blob, _PROFILE_FIELDS, out)
    if dock_blob is not None:
        _values(dock_blob, _DOCK_FIELDS, out)
    for side, (zone, curve) in _AXES.items():
        # A zero maximum is characteristic of a torn read during a profile
        # switch. Reject the entire snapshot, as Deadband's bridge does.
        if profile_blob[zone + 1] == 0:
            raise ProfileError('protocol')
        for offset, prefix in ((zone, side), (zone + 2, side + '_anti')):
            low, high = profile_blob[offset:offset+2]
            if low < high <= 100:
                out[prefix + '_min'], out[prefix + '_max'] = low, high
        if valid_curve(profile_blob[curve:curve+10]):
            out[side + '_curve'] = profile_blob[curve]
    for key, address in PADDLES.items():
        kind, code = profile_blob[address:address+2]
        if kind == 0:
            # Unbinding clears only the first byte; a previous code can remain.
            out[key] = 0
        elif kind == 1 and code in _TARGETS:
            out[key] = code
    if _simple_aim(profile_blob):
        out['gyro'] = profile_blob[_TARGET] if profile_blob[_AIM] else 0
    return out


def _pending(shown, changes):
    if type(changes) is not dict or not changes:
        raise ProfileError('invalid')
    edits = {}
    for key, value in changes.items():
        if type(key) is not str or key not in shown:
            raise ProfileError('invalid')
        # QML sliders can send an integer as a double. Standard G7 Pro
        # deadzones use whole percentages, unlike the 8K's tenth steps.
        if type(value) is float and value.is_integer():
            value = int(value)
        if type(value) is not int:
            raise ProfileError('invalid')
        if value != shown[key]:
            edits[key] = value
    if not edits or 'rate' in edits and len(edits) > 1:
        raise ProfileError('invalid')
    return edits


def plan(bank, profile_blob, dock_blob, changes):
    """Order small verified records for one explicitly selected profile."""
    if type(bank) is not int or bank not in (1, 2, 3, 4):
        raise ProfileError('invalid')
    original = decode(profile_blob, dock_blob)
    edits = _pending(original, changes)
    expected = original | edits
    profile = bytearray(profile_blob)
    dock = bytearray(dock_blob) if dock_blob is not None else None
    commands = []

    def add(b, addr, data):
        if not writable(b, addr, len(data)):
            raise ProfileError('invalid')
        buf = dock if b == _DOCK else profile
        if buf is None:
            raise ProfileError('invalid')
        if buf[addr:addr+len(data)] != data:
            commands.append((b, addr, data))
            buf[addr:addr+len(data)] = data

    for b, fields in ((bank, _PROFILE_FIELDS), (_DOCK, _DOCK_FIELDS)):
        for key, (address, choices) in fields.items():
            if key not in edits:
                continue
            raw = edits[key]
            if raw not in choices:
                raise ProfileError('invalid')
            if key == 'rate':
                raw = RATES.index(raw)
            elif key.endswith('_bits'):
                raw = 12 - raw
            elif key.endswith('_hair'):
                raw = _HAIR[raw]
            add(b, address, bytes((raw,)))
    for side, (zone, curve) in _AXES.items():
        for offset, prefix in ((zone, side), (zone + 2, side + '_anti')):
            if prefix + '_min' not in edits and prefix + '_max' not in edits:
                continue
            low, high = expected[prefix + '_min'], expected[prefix + '_max']
            if not 0 <= low < high <= 100:
                raise ProfileError('invalid')
            endpoints = [(offset, low), (offset + 1, high)]
            if low >= original[prefix + '_max']:
                endpoints.reverse()  # Preserve a valid range even between writes.
            for addr, value in endpoints:
                add(bank, addr, bytes((value,)))
        key = side + '_curve'
        if key in edits:
            if edits[key] not in range(len(CURVES)):
                raise ProfileError('invalid')
            add(bank, curve, CURVES[edits[key]])
    for key, address in PADDLES.items():
        if key in edits:
            code = edits[key]
            if code != 0 and code not in _TARGETS:
                raise ProfileError('invalid')
            add(bank, address, bytes((1, code)) if code else bytes(2))
    if 'gyro' in edits:
        output = edits['gyro']
        if output not in (0, 1, 2):
            raise ProfileError('invalid')
        if output:
            add(bank, _TARGET, bytes((output,)))
        add(bank, _AIM, bytes((3 if output else 0,)))
    if not commands or decode(profile, dock) != expected:
        raise ProfileError('invalid')
    return commands
