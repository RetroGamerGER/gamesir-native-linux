# SPDX-License-Identifier: GPL-2.0-only
"""8K register simulation. No attached devices or package tools needed."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools/control_center'))
import eight_settings as cfg
from eight_hid import EightError, Session


class Pad:
    """Independent register image. Writes to an unknown span fail the test."""
    def __init__(self, pid='1035', kind='receiver', profile=1):
        self.info = dict(pid=pid, kind=kind, instance='first', port='2-1')
        self.active = profile
        self.reads, self.writes = [], []
        self.table = {}
        for bank in (1, 2, 3, 4):
            self.table[bank, 32] = bytes([bank * 10])
            self.table[bank, 33] = bytes([75])
            self.table[bank, 46] = bytes([2])
            self.table[bank, 48] = bytes([1])
            for zone in (0x357, 0x377, 0x397, 0x3bb):
                self.table[bank, zone] = bytes.fromhex('00 37')
                self.table[bank, zone + 2] = bytes.fromhex('03 e8')
            for addr in (0x3a0, 0x3c4):
                self.table[bank, addr] = bytes.fromhex('00 64 12 13 41 43 80 80 be bc ed ec')
            for addr in (0x368, 0x388):
                self.table[bank, addr] = bytes.fromhex('00 64 00 00 28 29 80 80 d7 d6')
            for addr, code in ((0xb2, 17), (0x15b, 18), (0x204, 31), (0x2ad, 32)):
                self.table[bank, addr] = bytes([1, code, 0, 0])
                self.table[bank, addr + 5] = bytes(1)
            self.table[bank, 0x3dc] = bytes([0])
            self.table[bank, 0x3f7] = bytes([0])
            self.table[bank, 0x3fd] = bytes([1])
        for a, code in ((0, 4), (1, 75), (0xa1, 5), (0xa2, 0), (0xa3, 100)):
            self.table[32, a] = bytes([code])
        for a in range(12, 25, 4):
            self.table[32, a] = bytes([1, 44, 75])
        self.on_read = self.on_write = None

    def profile(self):
        return self.active

    def read(self, bank, addr, width):
        self.reads.append((bank, addr))
        if self.on_read:
            self.on_read(self, bank, addr)
        raw = self.table[bank, addr]
        assert len(raw) == width
        return raw

    def write(self, bank, addr, value):
        assert bank in (self.active, 32)
        assert len(value) == len(self.table[bank, addr])
        self.writes.append((bank, addr, value))
        if self.on_write and self.on_write(self, bank, addr, value):
            return True
        self.table[bank, addr] = value
        return True


class Settings(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name) / 'test'
        self.pad = Pad()
        self.snap = cfg.load(self.pad)

    def save(self, **edits):
        return cfg.apply(self.pad, self.pad.info, self.snap, edits, self.directory)

    def test_seven_pairs_all_profiles_and_global_settings(self):
        for cable, dongle in (('10c7','10c8'), ('10c5','10c6'), ('1032','1033'),
                              ('10b7','10b9'), ('1034','1035'), ('0913','0914'), ('0927','0928')):
            for kind, pid in (('wired', cable), ('receiver', dongle)):
                for bank in range(1, 5):
                    with self.subTest(pid=pid, bank=bank):
                        pad = Pad(pid, kind, bank)
                        snap = cfg.load(pad)
                        self.assertEqual((snap['profile'], snap['vib_left']), (bank, 10 * bank))
                        self.assertEqual((snap['rate'], snap['bits']), (1000, 11))
                        self.assertEqual((snap['mode'], snap['hue1']), (4, 300))
                        self.assertEqual((snap['right_min'], snap['lt_max']), (5.5, 100))
                        self.assertEqual((snap['l5'], snap['r5'], snap['gyro']), (0, 0, 0))
                        self.assertEqual({b for b, _ in pad.reads}, {bank, 32})
                        self.assertFalse(pad.writes)

    def test_unknown_preview_idle_fallback_and_mismatched_are_never_probed(self):
        for pid, kind in (('0575','idle'), ('10b8','fallback'), ('10cc','receiver'),
                          ('109c','receiver'), ('1035','wired'), ('0928','preview'),
                          ('0928','wired'), ('0927','receiver')):
            pad = Pad(pid, kind)
            with self.assertRaisesRegex(EightError, 'unverified'):
                cfg.load(pad)
            self.assertFalse(pad.reads or pad.writes)

    def test_changed_profile_while_loading(self):
        self.pad.on_read = lambda p, b, a: setattr(p, 'active', 2)
        with self.assertRaisesRegex(EightError, 'changed'):
            cfg.load(self.pad)

    def test_phantom_shift_never_becomes_a_writable_profile(self):
        for pid, link, rev in (('0927', 'wired', '0242'), ('0928', 'receiver', '0142')):
            pad = Pad(pid, link)
            pad.info['motionRevision'] = rev
            rates = []
            pad.confirm_rate = rates.append
            pad.table[1, 46] = b'\x05'
            first = cfg.load(pad)
            self.assertEqual(rates, [8000])
            pad.active = 5
            pad.reads.clear()
            with self.assertRaisesRegex(EightError, 'shift'):
                cfg.load(pad)
            self.assertEqual(rates, [8000, None])
            with self.assertRaisesRegex(EightError, 'shift'):
                cfg.apply(pad, pad.info, first, {'vib_left': 40}, self.directory)
            self.assertFalse(pad.reads or pad.writes or self.directory.exists())
            self.assertFalse(cfg.writable(5, 0x20, 1))

    def test_confirmed_rate_requires_stable_identity_and_complete_profile(self):
        pad = Pad('0928')
        pad.info['motionRevision'] = '0137'
        rates = []
        pad.confirm_rate = rates.append
        pad.table[1, 46] = b'\x05'
        pad.on_read = lambda p, b, a: p.info.update(motionRevision='0142')
        with self.assertRaisesRegex(EightError, 'changed'):
            cfg.load(pad)
        self.assertEqual(rates, [None])
        pad.on_read = None
        cfg.load(pad)
        self.assertEqual(rates[-1], 8000)
        pad.table[1, 46] = b'\xff'
        cfg.load(pad)
        self.assertIsNone(rates[-1])
        self.assertFalse(pad.writes)

    def test_only_confirmed_curve_records_change_and_backup_keeps_original_points(self):
        for pid, kind, rev in (('0927', 'wired', '0242'), ('0928', 'receiver', '0142')):
            self.pad = Pad(pid, kind)
            self.pad.info.update(motionRevision=rev)
            self.pad.table[1, 0x3a0] = bytes.fromhex('0064131243428180bcbdeced')
            self.pad.table[1, 0x388] = bytes.fromhex('0064000039408080c6bf')
            before = self.pad.table.copy()
            self.snap = cfg.load(self.pad)
            self.assertEqual((self.snap['left_curve'], self.snap['rt_curve']), (0, 0))
            self.assertFalse(self.pad.writes)
            self.save(left_curve=2, rt_curve=2)
            self.assertEqual(self.pad.table, before | {
                (1, 0x3a0): bytes.fromhex('02641336435e8180bca1ecc9'),
                (1, 0x388): bytes.fromhex('02640000284d8080d7b3')})
            saved = json.loads((self.directory / f'last-{pid}-p1.json').read_text())
            self.assertEqual(saved['previous'], [dict(bank=1, address=a, data=before[1,a].hex())
                                                 for a in (0x3a0, 0x388)])

    def test_custom_points_preserved_even_if_preset_number_looks_familiar(self):
        for raw in ('0064131243428180bcbdeceb', '0364131243428180bcbdeced', '00' * 12):
            self.pad = Pad('0928')
            self.pad.info.update(motionRevision='0142')
            self.pad.table[1, 0x3a0] = bytes.fromhex(raw)
            self.snap = cfg.load(self.pad)
            self.assertEqual(self.snap['left_curve'], -1)
            with self.assertRaisesRegex(EightError, 'invalid'):
                self.save(left_curve=1)
            self.save(vib_left=20)
            self.assertEqual(self.pad.writes, [(1, 32, b'\x14')])
            self.assertEqual(self.pad.table[1, 0x3a0].hex(), raw)

    def test_curve_and_deadzone_cannot_race_each_other(self):
        self.pad.table[1, 0x3a0] = bytes(12)
        with self.assertRaisesRegex(EightError, 'changed'):
            self.save(left_min=2)
        self.assertFalse(self.pad.writes or self.directory.exists())

    def test_bad_snapshot_fields(self):
        for n in (False, 0, 5, None):
            self.pad.active = n
            with self.assertRaisesRegex(EightError, 'protocol'):
                cfg.load(self.pad)
        self.pad.active = 1
        self.pad.table[1, 0x399] = bytes(2)
        with self.assertRaisesRegex(EightError, 'protocol'):
            cfg.load(self.pad)
        with patch.object(self.pad, 'read', return_value=b''):
            with self.assertRaisesRegex(EightError, 'protocol'):
                cfg.load(self.pad)

    def test_calculated_bytes_and_readback(self):
        edits = dict(bits=8, vib_right=0, left_min=7.1, right_max=98, lt_max=92, rt_min=5,
                     left_curve=2, right_curve=1, lt_curve=1, rt_curve=2,
                     l4=9, r4=10, l5=255, r5=20, brightness=50, dock_brightness=75,
                     mode=1, hue1=359, sat2=50, hue3=1, sat3=0, sleep=20, dock_mode=1)
        self.assertEqual(self.save(**edits), 'saved')
        data = self.pad.table
        self.assertEqual(data[1, 48], b'\x04')
        self.assertEqual(data[1, 0x397], bytes.fromhex('0047'))
        self.assertEqual(data[1, 0x3bd], bytes.fromhex('03d4'))
        self.assertEqual(data[1, 0x359], bytes.fromhex('0398'))
        self.assertEqual(data[1, 0x377], bytes.fromhex('0032'))
        self.assertEqual(data[1, 0x3a0], bytes.fromhex('02641236425e8080bda1edc9'))
        self.assertEqual(data[1, 0x388], bytes.fromhex('0264000028098080d7f6'))
        self.assertEqual(data[32, 12], bytes.fromhex('01674b'))
        self.assertEqual(data[32, 16], bytes.fromhex('012c32'))
        self.assertEqual(data[32, 20], bytes.fromhex('000100'))
        self.assertEqual(data[1, 0x204], bytes.fromhex('01ff0000'))
        self.snap = cfg.load(self.pad)
        self.assertEqual(self.snap, dict(self.snap) | edits)
        self.assertEqual(self.save(l5=0), 'saved')
        self.assertEqual(data[1, 0x204], bytes.fromhex('011f0000'))

    def test_gyro_output_switch_precedes_activation(self):
        self.save(gyro=2)
        self.assertEqual(self.pad.writes, [(1, 0x3fd, b'\x02'), (1, 0x3f7, b'\1'),
                                           (1, 0x3dc, b'\3')])
        self.snap = cfg.load(self.pad)
        self.assertEqual(self.snap['gyro'], 2)
        self.save(gyro=0)
        self.assertEqual(self.pad.writes[-1], (1, 0x3dc, bytes([0])))

    def test_limit_writes_are_ordered_and_guard_the_other_end_of_the_range(self):
        self.save(left_min=10, left_max=30)
        self.snap = cfg.load(self.pad)
        self.pad.writes.clear()
        self.save(left_min=40, left_max=80)
        self.assertEqual([a for _, a, _ in self.pad.writes], [0x399, 0x397])
        self.snap = cfg.load(self.pad)
        self.save(left_min=0, left_max=10)
        self.assertEqual([a for _, a, _ in self.pad.writes[-2:]], [0x397, 0x399])
        self.snap = cfg.load(self.pad)
        self.pad.table[1, 0x399] = bytes.fromhex('000a')
        with self.assertRaisesRegex(EightError, 'changed'):
            self.save(left_min=2.5)

    def test_private_backups_are_bounded_and_only_for_touched_fields(self):
        self.assertFalse(self.directory.exists())
        for value in (1, 2, 3):
            self.save(vib_left=value)
            self.snap = cfg.load(self.pad)
        backup, = list(self.directory.iterdir())
        self.assertEqual(backup.stat().st_mode & 0o777, 0o600)
        self.assertEqual(json.loads(backup.read_text()),
                         dict(schema=1, pid='1035', profile=1, previous=[dict(bank=1, address=32, data='02')]))

    def test_disk_failure_prevents_writes(self):
        with patch.object(cfg.os, 'fsync', side_effect=OSError):
            with self.assertRaisesRegex(EightError, 'backup'):
                self.save(vib_right=12)
        self.assertFalse(self.pad.writes or list(self.directory.iterdir()))
        self.directory.chmod(0o777)
        with self.assertRaisesRegex(EightError, 'backup'):
            self.save(vib_left=0)
        self.assertFalse(self.pad.writes)

    def test_rate_sent_once_and_no_followup_io(self):
        for index, hz in enumerate((250, 500, 1000, 2000, 4000, 8000)):
            self.pad.table[1, 46] = bytes([(index + 1) % 6])
            self.snap = cfg.load(self.pad)
            self.pad.writes.clear()
            self.pad.on_read = lambda p, b, a: self.assertFalse(p.writes)
            self.assertEqual(self.save(rate=hz), 'reconnect')
            self.pad.on_read = None
            self.assertEqual(self.pad.writes, [(1, 46, bytes([index]))])

    def test_rate_disconnect_never_replays(self):
        def detach(p, *_):
            raise EightError('absent')
        self.pad.on_write = detach
        with self.assertRaisesRegex(EightError, 'uncertain'):
            self.save(rate=8000)
        self.assertEqual(len(self.pad.writes), 1)

    def test_reject_input_before_backup_or_writes(self):
        for bad in ({}, {'rate': 125}, {'rate': 8000, 'bits': 10}, {'vib_left': True},
                    {'profile': 2}, {'bit': 9}, {'bits': 13}, {'bits': 8.1}, {'left_curve': 3},
                    {'left_max': 5}, {'lt_min': -1}, {'right_min': 7.61}, {'right_min': float('nan')},
                    {'gyro': 3}, {'rt_max': 101}, {'l4': 42}, {'sleep': 2}, {'mode': 2},
                    {'hue1': 360}, {'sat2': 101}, {'vib_right': '50'}, {'address': 0x234}):
            with self.subTest(edits=bad):
                with self.assertRaisesRegex(EightError, 'invalid'):
                    self.save(**bad)
        self.assertFalse(self.pad.writes or self.directory.exists())

    def test_qml_whole_slider_steps_and_fractional_deadzones(self):
        edits = dict(vib_left=0.0, left_min=3.1, bits=8.0, dock_brightness=70.0, hue4=359.0)
        self.assertEqual(self.save(**edits), 'saved')
        reloaded = cfg.load(self.pad)
        self.assertEqual({key: reloaded[key] for key in edits}, edits)

    def test_hid_packet_roundtrip_with_memory_backed_transport(self):
        # Real profile, read, write, and allowlist. No fd/sysfs, no USB device.
        controller = Session(self.pad.info)
        def request(cmd, header):
            if cmd == bytes([15, 11]):
                self.assertEqual(header, bytes([16, 12]))
                return header + bytes([1])
            self.assertEqual(cmd[:2], bytes([15, 4]))
            self.assertEqual(header, bytes([16, 5]) + cmd[2:])
            return header + self.pad.read(cmd[2], int.from_bytes(cmd[3:5], 'big'), cmd[5])
        def send(cmd):
            self.assertEqual(cmd[:2], bytes([15, 3]))
            self.assertEqual(len(cmd), 6 + cmd[5])
            self.pad.write(cmd[2], int.from_bytes(cmd[3:5], 'big'), cmd[6:])
        with patch.object(controller, '_request', request), patch.object(controller, '_send', send), \
                patch.object(controller, '_ready'), patch.object(controller, '_open', side_effect=AssertionError):
            snap = cfg.load(controller)
            changes = {'left_min': 7.5, 'hue4': 45, 'l4': 10, 'gyro': 2}
            status = cfg.apply(controller, self.pad.info, snap, changes, self.directory)
            self.assertEqual(status, 'saved')
            self.assertEqual(cfg.load(controller), dict(snap) | changes)

    def test_unknown_settings_preserved(self):
        self.pad.table[1, 0xb2] = bytes.fromhex('01746881')
        self.pad.table[1, 0x3a0] = b'\3' + bytes(11)
        self.pad.table[1, 0x3fd] = b'\4'
        self.pad.table[1, 48] = b'\5'
        self.pad.table[32, 0] = b'\2'
        self.snap = cfg.load(self.pad)
        for field in ('l4', 'left_curve', 'gyro', 'bits', 'mode'):
            self.assertEqual(self.snap[field], -1)
            with self.assertRaisesRegex(EightError, 'invalid'):
                self.save(**{field: 1})
        self.save(brightness=80)
        self.assertEqual(self.pad.writes, [(32, 1, bytes([80]))])

    def test_paddle_macro_active_or_enabled_after_load(self):
        self.pad.table[1, 0xb7] = b'\x01'
        with self.assertRaisesRegex(EightError, 'changed'):
            self.save(l4=9)
        self.snap = cfg.load(self.pad)
        self.assertEqual(self.snap['l4'], -1)
        self.assertFalse(cfg.writable(1, 0xb7, 1))
        with self.assertRaisesRegex(EightError, 'invalid'):
            self.save(l4=9)
        self.save(r4=9)
        self.assertEqual(self.pad.writes, [(1, 0x15b, bytes.fromhex('01090000'))])

    def test_guard_different_session_instance_profile_and_edit(self):
        for other in (Pad(), dict(self.snap), None):
            with self.assertRaisesRegex(EightError, 'changed'):
                cfg.apply(self.pad, self.pad.info, other, dict(bits=10), self.directory)
        with self.assertRaisesRegex(EightError, 'changed'):
            cfg.apply(Pad(), self.pad.info, self.snap, dict(bits=10), self.directory)
        self.pad.info['instance'] = 'another'
        with self.assertRaisesRegex(EightError, 'changed'):
            self.save(bits=8)
        self.pad.info['instance'] = 'first'
        self.pad.active = 4
        with self.assertRaisesRegex(EightError, 'changed'):
            self.save(mode=1)
        self.pad.active = 1
        self.pad.table[32, 12] = bytes([0, 90, 75])
        with self.assertRaisesRegex(EightError, 'changed'):
            self.save(vib_left=30, sat1=90)
        self.assertFalse(self.pad.writes or self.directory.exists())

    def test_dropped_write_rolls_back_only_prior_edits(self):
        before = dict(self.pad.table)
        self.pad.on_write = lambda p, b, a, value: len(p.writes) == 2
        with self.assertRaisesRegex(EightError, 'rolled_back'):
            self.save(vib_left=44, bits=8)
        self.assertEqual(self.pad.table, before)
        self.assertEqual(len(self.pad.writes), 3)

    def test_partial_gyro_activation_undoes_in_reverse_order(self):
        before = dict(self.pad.table)
        self.pad.on_write = lambda p, b, a, value: len(p.writes) == 3
        with self.assertRaisesRegex(EightError, 'rolled_back'):
            self.save(gyro=2)
        self.assertEqual(self.pad.table, before)
        self.assertEqual([a for _, a, _ in self.pad.writes], [0x3fd, 0x3f7, 0x3dc, 0x3f7, 0x3fd])

    def test_no_inverted_deadzone_when_foreign_edit_prevents_rollback(self):
        # A concurrent editor reduced the upper bound. Replaying our old
        # minimum of 5.5 would create an unusable range.
        def intervene(p, b, a, data):
            p.table[b, 0x399] = bytes.fromhex('0028')
        self.pad.on_write = intervene
        with self.assertRaisesRegex(EightError, 'uncertain'):
            self.save(left_min=1)
        self.assertEqual(self.pad.writes, [(1, 0x397, bytes.fromhex('000a'))])

    def test_no_rollback_write_after_replacement_or_foreign_edit(self):
        for replacement in (True, False):
            pad = self.pad = Pad()
            self.snap = cfg.load(pad)
            def injected(p, b, a, value):
                if replacement:
                    p.info['instance'] = 'different'
                    raise EightError('changed')
                p.table[b, a] = bytes([85])
                return True
            pad.on_write = injected
            with self.assertRaisesRegex(EightError, 'uncertain'):
                self.save(vib_left=15)
            self.assertEqual(len(pad.writes), 1)

    def test_write_guard_exact_ranges_only(self):
        for where in ((0, 46, 1), (32, 46, 1), (1, 0x3a0, 10), (1, 0x3a1, 12),
                      (1, 0xb2, 5), (True, 46, 1), (32, 0x0c, 4), (1, 0xa2, 1), (1, 0x3dd, 1)):
            self.assertFalse(cfg.writable(*where))
        for where in ((4, 0x2e, 1), (3, 0x030, 1), (32, 0x14, 3), (2, 0x368, 10)):
            self.assertTrue(cfg.writable(*where))


if __name__ == '__main__':
    unittest.main()
