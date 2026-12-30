# SPDX-License-Identifier: GPL-2.0-only
"""Regular G7 Pro bank images only. No driver, USB or external process."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools/control_center'))
import g7_fields as fields
from g7_protocol import ProfileError


def sample_blobs():
    """Distinct synthetic data with nonzero unrelated bytes to catch clobbering."""
    profile, dock = bytearray([0xCC] * 480), bytearray([0xEE] * 511)
    profile[0x20:0x26] = bytes([21, 22, 23, 24, 2, 1])
    profile[0x30], profile[0x32], profile[0x52] = 2, 1, 0
    profile[0x151:0x154] = bytes([1, 0, 60])
    profile[0x171:0x174] = bytes([0, 1, 40])
    for zone, curve in ((0x13F, 0x144), (0x15F, 0x164), (0xCF, 0xDC), (0xEB, 0xF8)):
        profile[zone:zone+4] = bytes([5, 95, 1, 99])
        profile[curve:curve+10] = bytes.fromhex('00 64 00 00 28 29 80 80 d7 d6')
    profile[0xD8], profile[0xF4] = 0x81, 0x82
    for a, code in ((0xB2, 17), (0xB9, 31), (0xC0, 18), (0xC7, 32)):
        profile[a:a+2] = bytes((1, code))
    profile[0x19C:0x19F] = bytes([0, 255, 3])
    profile[0x1A0:0x1A4] = bytes([0, 100, 0, 100])
    profile[0x1A5:0x1AF] = bytes.fromhex('00 64 00 00 29 29 80 80 d6 d6')
    profile[0x1B5], profile[0x1B7], profile[0x1BE] = 50, 1, 0
    dock[0x1F6], dock[0x1F7], dock[0x1F9] = 1, 10, 65
    return profile, dock


class Fields(unittest.TestCase):
    def setUp(self):
        self.p, self.d = sample_blobs()

    def plan(self, **edits):
        return fields.plan(3, self.p, self.d, edits)

    def test_decodes_all_known_fields_with_native_encodings(self):
        expected = dict(rate=1000, vib_left=21, vib_right=22, vib_lt=23, vib_rt=24,
                        stick_bits=11, vib_lt_mode=2, vib_rt_mode=1, left_sensitivity=60, right_sensitivity=40,
                        left_invert_x=1, left_invert_y=0, right_invert_x=0, right_invert_y=1,
                        lt_hair=1, rt_hair=2, l4=17, l5=31, r4=18, r5=32, gyro=0,
                        dock_auto=1, sleep=10, dock_brightness=65)
        for side in ('left', 'right', 'lt', 'rt'):
            for key, n in (('min', 5), ('max', 95), ('anti_min', 1), ('anti_max', 99), ('curve', 0)):
                expected[f'{side}_{key}'] = n
        self.assertEqual(fields.decode(bytes(self.p), bytes(self.d)), expected)

    def test_distinct_banks_and_no_dock(self):
        for bank in (1, 2, 3, 4):
            self.assertEqual(fields.plan(bank, self.p, None, {'vib_left': 100}), [(bank, 32, b'd')])
        self.assertNotIn('sleep', fields.decode(self.p, None))
        with self.assertRaisesRegex(ProfileError, 'invalid'):
            fields.plan(1, self.p, None, {'sleep': 5})
        self.assertEqual(self.plan(dock_auto=0, sleep=25, dock_brightness=15),
                         [(32, 0x1F6, bytes(1)), (32, 0x1F7, bytes([25])), (32, 0x1F9, bytes([15]))])

    def test_intentional_whitelist(self):
        eligible = {0x20, 0x21, 0x22, 0x23, 0x30, 0x32, 36, 37, 45, 317, 349, 435, 436, 468, 0x151, 0x152, 0x153,
                    0x171, 0x172, 0x173, 0xD8, 0xF4, 0x19C, 0x1B7}
        for address in (0x13F, 0x15F, 0xCF, 0xEB):
            eligible.update(range(address, address+4))
        expected = {(addr, 1) for addr in eligible}
        expected.update((addr, 2) for addr in (43, 136, 0xB2, 0xB9, 0xC0, 0xC7))
        expected.update((addr, 10) for addr in (0xDC, 0xF8, 0x144, 0x164))
        for bank in (1, 2, 3, 4, 32):
            actual = {(addr, n) for addr in range(512) for n in (0, 1, 2, 4, 10, 12, 55)
                      if fields.writable(bank, addr, n)}
            self.assertEqual(actual, expected if bank != 32 else {(502, 1), (503, 1), (505, 1)})
        for bad in (0, -1, 5, 256, True, 1.0, None, '1'):
            self.assertFalse(fields.writable(bad, 0x20, 1))
            self.assertFalse(fields.writable(1, 0x20, bad))
            with self.assertRaisesRegex(ProfileError, 'invalid'):
                fields.plan(bad, self.p, self.d, dict(vib_left=55))

    def test_only_three_rates_and_no_mixed_rate_batch(self):
        for index, hz in enumerate((250, 500, 1000)):
            self.p[0x30] = (index+1) % 3
            self.assertEqual(self.plan(rate=hz), [(3, 0x30, bytes((index,)))])
        self.p[0x30] = 2
        for bad in (dict(rate=8000), dict(rate=2000), dict(rate=0),
                    dict(rate=500, sleep=30), dict(rate=250, l4=9)):
            with self.assertRaisesRegex(ProfileError, 'invalid'):
                self.plan(**bad)

    def test_analog_values_same_scale_on_all_axes(self):
        for side, base in (('left', 0x13F), ('right', 0x15F), ('lt', 0xCF), ('rt', 0xEB)):
            for prefix, address in ((side, base), (side + '_anti', base+2)):
                for previous, target in (((5, 40), (40, 100)), ((70, 99), (0, 60)), ((1, 90), (13, 61))):
                    self.p[address:address+2] = bytes(previous)
                    rows = self.plan(**{prefix+'_min': target[0], prefix+'_max': target[1]})
                    self.assertEqual(len(rows), 2)
                    for bank, addr, value in rows:
                        self.assertEqual((bank, len(value)), (3, 1))
                        self.assertIn(addr, (address, address+1))
                        self.p[addr] = value[0]
                        self.assertLess(self.p[address], self.p[address+1])
                    self.assertEqual(self.p[address:address+2], bytes(target))
                self.assertEqual(self.plan(**{prefix+'_max': 99}), [(3, address+1, bytes([99]))])

    def test_curve_presets_are_ten_bytes_for_sticks_and_triggers(self):
        expected = ('00 64 00 00 28 29 80 80 d7 d6', '01 64 00 00 5e 17 b0 4f e8 a1', '02 64 00 00 28 4c 80 80 d7 b2')
        for side, address in (('left', 0x144), ('right', 0x164), ('lt', 0xDC), ('rt', 0xF8)):
            for index in (1, 2, 0):
                rows = self.plan(**{side + '_curve': index})
                self.assertEqual(rows, [(3, address, bytes.fromhex(expected[index]))])
                self.p[address:address+10] = rows[0][2]
        self.assertEqual(self.p[0x102], 0xCC)

    def test_exact_linear_variant_and_legacy_s_roundtrip(self):
        for side, address in (('left', 324), ('right', 356), ('lt', 220), ('rt', 248)):
            key = side + '_curve'
            point = '39408080c6bf' if side in ('lt', 'rt') else '2a407180b8bf'
            for variant, data in ((3, '00640000' + point), (4, '0264000028098080d7f6')):
                self.p[address:address+10] = bytes.fromhex(data)
                before = bytes(self.p)
                self.assertEqual(fields.decode(self.p, self.d)[key], variant)
                for choice in (2, variant):
                    [(bank, offset, value)] = self.plan(**{key: choice})
                    self.assertEqual((bank, offset), (3, address))
                    self.p[offset:offset+10] = value
                self.assertEqual(self.p, before)
        self.assertFalse(fields.allowed_curve(220, bytes.fromhex('006400002a407180b8bf')))
        self.assertFalse(fields.allowed_curve(324, bytes.fromhex('0064000039408080c6bf')))

    def test_measured_flags_and_compound_fields(self):
        for name, addr, on in (('dpad_lock', 45, [1]), ('dpad_swap', 43, [1, 1]),
                               ('x_as_a', 136, [1, 9]), ('aim_invert_y', 435, [1]),
                               ('aim_invert_yaw', 436, [1]), ('tilt_invert_x', 468, [1]),
                               ('left_raw', 317, [1]), ('right_raw', 349, [1])):
            self.assertNotIn(name, fields.decode(self.p, self.d))
            with self.assertRaises(ProfileError):
                self.plan(**{name: 1})
            self.p[addr:addr+len(on)] = bytes(len(on))
            self.assertEqual(self.plan(**{name: 1}), [(3, addr, bytes(on))])
            with self.assertRaises(ProfileError):
                self.plan(**{name: 2})
            self.p[addr:addr+len(on)] = bytes(on)
            self.assertEqual(self.plan(**{name: 0}), [(3, addr, bytes(len(on)))])
        for name, addr in (('vib_lt_mode', 36), ('vib_rt_mode', 37)):
            for mode in range(3):
                self.p[addr] = (mode + 1) % 3
                self.assertEqual(self.plan(**{name: mode}), [(3, addr, bytes([mode]))])
            with self.assertRaises(ProfileError):
                self.plan(**{name: 3})

    def test_custom_blank_and_invalid_curve_are_not_overwritten(self):
        for raw in (bytes(10), bytes.fromhex('00 64 00 00 31 30 60 60 90 90'), bytes.fromhex('03 64 00 00 30 30 60 60 90 90'),
                    bytes.fromhex('00 64 00 00 80 30 60 60 90 90')):
            self.p[0xDC:0xE6] = raw
            self.assertNotIn('lt_curve', fields.decode(self.p, self.d))
            with self.assertRaisesRegex(ProfileError, 'invalid'):
                self.plan(lt_curve=1)
            self.assertEqual(self.plan(lt_min=4), [(3, 0xCF, bytes([4]))])

    def test_modes_resolutions_and_inversions(self):
        rows = self.plan(lt_hair=2, rt_hair=0, stick_bits=8,
                         left_invert_x=0, right_invert_y=0, left_sensitivity=10, right_sensitivity=90)
        self.assertEqual({a: v[0] for _, a, v in rows}, {
            0xD8: 0x82, 0xF4: 0, 0x32: 4, 0x151: 0, 0x172: 0, 0x153: 10, 0x173: 90})
        self.assertEqual(self.plan(rt_hair=1), [(3, 0xF4, bytes([0x81]))])

    def test_paddles_own_only_two_bytes(self):
        for key, offset in (('l4', 0xB2), ('l5', 0xB9), ('r4', 0xC0), ('r5', 0xC7)):
            for code in (1, 6, 9, 13, 16, 19, 20):
                self.assertEqual(self.plan(**{key: code}), [(3, offset, bytes([1, code]))])
            self.assertEqual(self.plan(**{key: 0}), [(3, offset, bytes(2))])
            self.p[offset] = 0  # Old target deliberately left in place.
            self.assertEqual(fields.decode(self.p, self.d)[key], 0)
            for record in ([1, 201], [2, 9], [1, 255]):
                self.p[offset:offset+2] = bytes(record)
                self.assertNotIn(key, fields.decode(self.p, self.d))
                with self.assertRaisesRegex(ProfileError, 'invalid'):
                    self.plan(**{key: 1})

    def test_gyro_output_precedes_enabling_and_disable_keeps_axis(self):
        self.assertEqual(self.plan(gyro=2), [(3, 0x1B7, bytes([2])), (3, 0x19C, bytes([3]))])
        self.assertEqual(self.plan(gyro=1), [(3, 0x19C, bytes([3]))])
        self.p[0x19C] = 3
        self.assertEqual(self.plan(gyro=2), [(3, 0x1B7, bytes([2]))])
        self.assertEqual(self.plan(gyro=0), [(3, 0x19C, bytes(1))])

    def test_complex_or_incomplete_gyro_mapping_is_not_replaced(self):
        for address, code in ((0x19C, 1), (0x19C, 2), (0x1BE, 3), (0x19E, 0),
                              (0x1B7, 3), (0x1B7, 4), (0x1A1, 0), (0x1B5, 255), (0x1A9, 0)):
            self.p, self.d = sample_blobs()
            self.p[address] = code
            self.assertNotIn('gyro', fields.decode(self.p, self.d))
            with self.assertRaisesRegex(ProfileError, 'invalid'):
                self.plan(gyro=2)

    def test_unknown_setting_is_omitted_instead_of_inventing_a_default(self):
        self.p[0x30] = 3
        self.p[0x32] = 5
        self.p[0x22] = 101
        self.p[0x13F] = 99
        self.p[0xF4] = 1
        self.p[0x171] = 255
        self.d[0x1F7] = 0
        data = fields.decode(self.p, self.d)
        for key in ('rate', 'stick_bits', 'vib_lt', 'left_min', 'left_max', 'rt_hair', 'right_invert_x', 'sleep'):
            self.assertNotIn(key, data)
            with self.assertRaisesRegex(ProfileError, 'invalid'):
                self.plan(**{key: 1})
        self.assertEqual(self.plan(vib_rt=0), [(3, 0x23, bytes(1))])

    def test_invalid_images_and_transient_collapse(self):
        for p, d in ((self.p[:-1], self.d), (self.p + bytes(1), self.d), (None, self.d),
                     (self.p, self.d[:-1]), (self.p, self.d + bytes(1)), (self.p, list(self.d))):
            with self.assertRaisesRegex(ProfileError, 'protocol'):
                fields.decode(p, d)
        for address in (0x140, 0x160, 0xD0, 0xEC):
            p = self.p.copy()
            p[address] = 0
            with self.assertRaisesRegex(ProfileError, 'protocol'):
                fields.plan(1, p, self.d, {'vib_lt': 50})

    def test_reject_invalid_ranges_unknown_fields_and_type_coercion(self):
        self.assertEqual(self.plan(vib_left=50.0), [(3, 0x20, b'2')])
        for value in (True, False, '75', None, [], {}, 0.1, float('nan'), float('inf'), -1, 101, 2**64):
            with self.assertRaisesRegex(ProfileError, 'invalid'):
                self.plan(vib_left=value)
        for args in ({}, {'gyro': 3}, {'profile': 2}, {'raw': b'a'}, {'l4': 21}, {'l5': 255},
                     {'left_min': 95}, {'right_max': 1}, {'lt_min': 5.2}, {'rt_max': 101}, {'rt_anti_max': 1},
                     {'rt_anti_min': -1}, {'stick_bits': 7}, {'stick_bits': 13}, {'left_bits': 8}, {'right_bits': 10}, {'left_invert_y': 2},
                     {'left_curve': 5}, {'right_curve': -1}, {'lt_hair': 0x81}, {'dock_auto': 2},
                     {'sleep': 0}, {'sleep': 256}, {'dock_brightness': 101}, {'vib_right': 22},
                     {1: 'not a field'}):
            with self.assertRaisesRegex(ProfileError, 'invalid'):
                fields.plan(3, self.p, self.d, args)

    def test_several_changes_do_not_modify_the_input_or_unselected_bytes(self):
        before = bytes(self.p), bytes(self.d)
        edits = dict(vib_left=30, vib_right=75, vib_lt=50, vib_rt=0, dock_brightness=100,
                     stick_bits=12, lt_min=10, lt_max=45, l4=9, r5=2, gyro=2, rt_curve=1)
        plan = self.plan(**edits)
        self.assertEqual(before, (bytes(self.p), bytes(self.d)))
        expected = fields.decode(*before) | edits
        for bank, addr, data in plan:
            self.assertTrue(fields.writable(bank, addr, len(data)))
            image = self.d if bank == 32 else self.p
            image[addr:addr+len(data)] = data
        self.assertEqual(fields.decode(self.p, self.d), expected)


if __name__ == '__main__':
    unittest.main()
