# SPDX-License-Identifier: GPL-2.0-only
"""Regular G7 USB packets against a serial, clocked in-memory peer only."""
from collections import deque
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools/control_center'))
import g7_fields
from g7_protocol import exchange, firmware_versions
from test_g7_fields import sample_blobs
from g7_protocol import Protocol, ProfileError


def vendor(body):
    # The incoming stream has its own sequence. A matching address, category
    # and declared length, not a reflected outbound sequence, identify a reply.
    return (bytes.fromhex('10 00 9a 3c') + bytes(body)).ljust(64, b'\x00')


PAD = vendor((0xe0, 128, 128, 128, 128))
XINPUT = bytes.fromhex('00 14') + bytes(18)


class Link:
    def __init__(self):
        self.now = 0.
        self.tx = []
        self.queue = deque()
        self.reg = {n: bytearray((i + n) % 256 for i in range(511 if n == 32 else 480))
                    for n in (1, 2, 3, 4, 32)}
        self.current = 3
        self.firmware = '0639'.encode('utf-16-le')
        self.telemetry = PAD
        self.reply = self.respond

    def advance(self, delta):
        self.now += delta

    def write(self, packet):
        assert packet[:2] == b'\x0f\x00' and packet[2] != 0
        assert len(packet) == 64 or packet[3:] == b'\x01\x09'
        self.tx.append((self.now, packet))
        return self.reply(packet)

    def respond(self, packet):
        if packet[3:] == b'\x01\x09':
            if self.firmware is not None:
                self.queue.append(vendor(b'\x0a' + self.firmware))
            return 5
        if packet[3] == 2:
            assert packet[4:] == b'\xf2' + bytes(59)
            return
        if packet[3] == 1:
            assert packet[4:] == b'\x0b' + bytes(59)
            self.queue.append(vendor((12, self.current)))
            return
        bank, high, low, n = packet[5:9]
        addr = high * 256 + low
        assert 1 <= n <= 55 and addr + n <= len(self.reg[bank])
        if packet[3:5] == b'\x05\x04':
            assert not any(packet[9:])
            self.queue.append(vendor(bytes((5,)) + packet[5:9] + self.reg[bank][addr:addr + n]))
        else:
            assert packet[3:5] == b'\x3c\x03'
            assert low + n <= 256 and not any(packet[9+n:])
            if addr in g7_fields.PADDLES.values() and packet[9] == 0:
                assert n == 2 and packet[10] == 0
                n = 1  # firmware can leave the old target in place
            self.reg[bank][addr:addr + n] = packet[9:9+n]
            self.queue.append(vendor((6, 0)))

    def read(self, timeout_ms):
        assert type(timeout_ms) is int and 1 <= timeout_ms <= 250
        if self.queue:
            self.advance(.0001)
            return self.queue.popleft()
        if self.telemetry is not None:
            self.advance(min(.005, timeout_ms / 1000))
            return self.telemetry
        self.advance(timeout_ms / 1000)
        return b''

    def commands(self, code):
        return [p for t, p in self.tx if p[3] == code]


class ProtocolTests(unittest.TestCase):
    def setUp(self):
        self.link = Link()
        self.p = Protocol(self.link, clock=lambda: self.link.now, sleep=self.link.advance)

    def test_explicit_session_and_read_only_active_bank(self):
        for call in (self.p.profile, lambda: self.p.read(1, 0, 10), lambda: self.p.write(1, 32, b'\x01')):
            with self.assertRaisesRegex(ProfileError, 'changed'):
                call()
        self.assertFalse(self.link.tx)
        self.assertTrue(self.p.start())
        self.assertEqual(len(self.link.tx), 3)
        for i, (stamp, packet) in enumerate(self.link.tx):
            self.assertAlmostEqual(stamp, i * .05, delta=.002)
            self.assertEqual(packet, bytes((15, 0, i+1, 2, 242)) + bytes(59))
        self.assertEqual(self.p.profile(), 3)
        with self.assertRaisesRegex(ProfileError, 'unsupported'):
            self.p.select(2)
        self.assertEqual(self.p.read(2, 32, 1), b'\x22')
        self.assertEqual(self.link.current, 3)
        sent = len(self.link.tx)
        self.assertTrue(self.p.end())
        self.assertTrue(self.p.end())
        for call in (self.p.profile, self.p.start, self.p.keepalive):
            with self.assertRaisesRegex(ProfileError, 'changed'):
                call()
        self.assertEqual(len(self.link.tx), sent)

    def test_four_profiles_and_dock_match_byte_for_byte(self):
        self.p.start()
        for bank, image in self.link.reg.items():
            raw = self.p.read(bank, 0, len(image))
            self.assertIs(type(raw), bytes)
            self.assertEqual(raw, image)
        self.assertEqual(len(self.link.commands(5)), 46)
        self.assertGreater(len(self.link.commands(2)), 3)
        self.assertFalse(self.link.commands(60))

    def test_exact_firmware_query_and_decimal_encoding(self):
        self.p.start()
        self.assertEqual(self.p.firmware(), {'controller': '6.3.9'})
        self.assertEqual(self.link.commands(1), [bytes.fromhex('0f 00 04 01 09')])
        self.assertEqual(firmware_versions('06280607'.encode('utf-16-le')),
                         dict(controller='6.2.8', receiver='6.0.7'))
        self.assertEqual(firmware_versions('06390615'.encode('utf-16-le') + bytes(43)),
                         dict(controller='6.3.9', receiver='6.1.5'))
        for data in (b'', bytes(16), bytes(59), None, '0639'.encode('utf-16-le'),
                     b'0639' + bytes(12), b'0\x016\0' + bytes(12),
                     '063906x5'.encode('utf-16-le'), '06390615'.encode('utf-16-le') + bytes(42) + b'\x01'):
            self.assertIsNone(firmware_versions(data))

    def test_fixed_pair_writes_and_bounded_curve_presets(self):
        self.p.start()
        for addr, data in ((43, b'\x01'), (43, b'\x00\x01'), (43, b'\x02\x02'),
                           (45, b'\x02'), (136, b'\x01\x08'), (136, b'\x00\x09'),
                           (82, b'\x03'), (0x164, bytes.fromhex('0064000039408080c6bf')),
                           (0xf8, bytes.fromhex('006400002a407180b8bf')),
                           (0xf8, bytes.fromhex('02640000284c8080d7b3'))):
            with self.assertRaisesRegex(ProfileError, 'unsupported'):
                self.p.write(1, addr, data)
        self.assertFalse(self.link.commands(60))
        for addr, data in ((43, b'\x01\x01'), (136, b'\x01\x09'), (43, bytes(2)), (136, bytes(2))):
            self.p.write(1, addr, data)
            self.assertEqual(self.link.commands(60)[-1][5:11], bytes((1, 0, addr, 2)) + data)

    def test_only_live_vendor_input_admits_session(self):
        for sample in (None, vendor([0xe0]), vendor((6, 0)), XINPUT, b'\x12' + bytes(63)):
            with self.subTest(sample=sample):
                self.setUp()
                self.link.telemetry = sample
                with self.assertRaisesRegex(ProfileError, 'offline'):
                    self.p.start()
                self.assertLess(self.link.now, 2.2)
                self.assertEqual({p[3] for _, p in self.link.tx}, {2})

    def test_short_truncated_and_unrecognized_vendor_packets(self):
        for packet in (b'\x10', PAD[:-1], PAD + b'X', PAD[:3] + b'\x0b' + PAD[4:], b'\x10\x20' + PAD[2:]):
            with self.subTest(packet=packet):
                self.setUp()
                self.link.telemetry = packet
                with self.assertRaisesRegex(ProfileError, 'protocol'):
                    self.p.start()

    def test_invalid_profiles_are_not_defaulted(self):
        for n in (0, 5, 255):
            self.setUp()
            self.p.start()
            self.link.current = n
            with self.assertRaisesRegex(ProfileError, 'shift' if n == 5 else 'protocol'):
                self.p.profile()

    def test_stale_and_interleaved_replies(self):
        self.p.start()
        self.p.profile()
        self.link.queue.append(vendor([5, 1, 0, 32, 1, 88]))
        def respond(packet):
            self.link.queue.extend([XINPUT, PAD, vendor((6, 0)), vendor((12, 1)),
                                    vendor((5, 2, 0, 32, 1, 90)), vendor((5, 1, 1, 32, 1, 91)),
                                    vendor((5, 1, 0, 32, 2, 92, 0))])
            self.link.respond(packet)
        self.link.reply = respond
        self.assertEqual(self.p.read(1, 32, 1), b'!')
        self.assertEqual(self.link.commands(5)[0][:9], bytes.fromhex('0f 00 05 05 04 01 00 20 01'))

    def test_queued_late_reply_is_not_an_answer_to_next_request(self):
        self.p.start()
        self.assertEqual(self.p.read(1, 32, 1), b'!')
        self.link.advance(.08)
        self.link.queue.append(vendor([5, 1, 0, 32, 1, 88]))
        self.assertEqual(self.p.read(1, 32, 1), b'!')

    def test_no_unbounded_retries_after_dropped_reads(self):
        self.p.start()
        self.link.reply = lambda packet: None
        with self.assertRaisesRegex(ProfileError, 'timeout'):
            self.p.read(1, 32, 1)
        self.assertEqual(len(self.link.commands(5)), 2)
        with self.assertRaisesRegex(ProfileError, 'changed'):
            self.p.write(1, 32, b'\0')
        self.assertFalse(self.link.commands(60))

    def test_recover_one_lost_reply_and_roll_sequence(self):
        self.p.start()
        def drop(packet):
            self.link.reply = self.link.respond
        self.link.reply = drop
        for n in range(257):
            self.assertEqual(self.p.profile(), 3)
        self.assertEqual(len(self.link.commands(1)), 258)
        self.assertEqual([p[2] for _, p in self.link.tx], [i % 255 + 1 for i in range(len(self.link.tx))])

    def test_disappearance_blocks_writes(self):
        self.p.start()
        self.link.advance(2.1)
        with self.assertRaisesRegex(ProfileError, 'offline'):
            self.p.write(1, 32, b'\x28')
        self.assertFalse(self.link.commands(60))

    def test_silent_pad_with_responsive_receiver_cannot_change_settings(self):
        self.p.start()
        self.link.telemetry = None
        self.link.advance(.5)
        self.assertEqual(self.p.profile(), 3)
        with self.assertRaises(ProfileError):
            self.p.write(3, 32, b'!')
        self.assertFalse(self.link.commands(60))

    def test_reject_out_of_range_reads_and_unsupported_writes_before_io(self):
        self.p.start()
        for args in ((1, 480, 1), (32, 480, 32), (1, -1, 1), (1, 0, 0), (1, 0, -1),
                     (1, 0, 481), (True, 1, 1), (1, True, 1), (1, 0, 1.), (0, 1, 1), (5, 1, 1)):
            with self.assertRaisesRegex(ProfileError, 'unsupported'):
                self.p.read(*args)
        for args in ((1, 0x20, [23]), (1, 0x20, 1), (1, 0, b'xx'), (1, 0x20, b'\x00\x00'),
                     (32, 0x20, b'\x01'), (1, 0x1f6, b'x'), (1, 0x13f, b'\x01\x02'),
                     (1, 0xf8, b'\x03' + bytes(9)), (1, 0xb2, b'\x00')):
            with self.assertRaisesRegex(ProfileError, 'unsupported'):
                self.p.write(*args)
        self.assertEqual(len(self.link.tx), 3)

    def test_dock_and_profile_framing_is_distinct_from_hid(self):
        self.p.start()
        self.assertTrue(self.p.write(3, 0x30, b'\x02'))
        self.assertTrue(self.p.write(32, 0x1f9, b'\x32'))
        self.assertEqual([p[3:10] for p in self.link.commands(60)],
                         [bytes.fromhex('3c 03 03 00 30 01 02'), bytes.fromhex('3c 03 20 01 f9 01 32')])
        self.assertEqual([p[3] for _, p in self.link.tx[3:]], [2, 60, 2, 2, 60, 2])

    def test_all_deadzone_suffixes_fresh_and_unchanged(self):
        self.p.start()
        for start, suffix in ((0x13f, [13, 12, 12, 11]), (0x15f, [13, 12, 12, 11]),
                              (0xcf, [19, 20, 20, 19]), (0xeb, [19, 20, 20, 19])):
            for i, length in enumerate(suffix):
                addr = start + i
                self.link.reg[4][addr + 1] ^= 0x80
                expected = self.link.reg[4].copy()
                expected[addr] = 45
                self.assertTrue(self.p.write(4, addr, b'-'))
                header = self.link.commands(5)[-1]
                self.assertEqual(header[5:9], bytes([4]) + (addr+1).to_bytes(2, 'big') + bytes([length]))
                self.assertEqual(self.link.reg[4], expected)
        self.assertEqual(len(self.link.commands(5)), 16)

    def test_no_write_when_live_suffix_unavailable(self):
        self.p.start()
        self.link.reply = lambda packet: None
        with self.assertRaisesRegex(ProfileError, 'timeout'):
            self.p.write(1, 0x13f, b'\x0a')
        self.assertFalse(self.link.commands(60))

    def test_page_boundary_and_continuation_pacing(self):
        self.p.start()
        self.p.write(2, 0xf8, g7_fields.CURVES[1])
        tx = self.link.tx[3:]
        self.assertEqual([p[3] for _, p in tx], [2, 60, 2, 60, 2])
        self.assertTrue(all(b[0]-a[0] >= .0299 for a, b in zip(tx, tx[1:])))
        self.assertEqual(self.link.commands(60)[0][5:9], bytes.fromhex('02 00 f8 08'))
        self.assertEqual(self.link.commands(60)[1][5:9], bytes.fromhex('02 01 00 02'))
        self.assertEqual(self.link.reg[2][0xf8:0x102], g7_fields.CURVES[1])

    def test_unbind_is_single_logical_zero_and_old_code_is_not_replayed(self):
        self.p.start()
        for addr in g7_fields.PADDLES.values():
            self.p.write(4, addr, bytes((1, 17)))
            self.p.write(4, addr, bytes((0, 11)))
            self.assertEqual(self.link.commands(60)[-1][8:11], b'\x02\x00\x00')
            self.assertEqual(self.link.reg[4][addr:addr+2], b'\x00\x11')

    def test_rejection_never_triggers_a_write_retry(self):
        self.p.start()
        def refuse(packet):
            if packet[3] == 60:
                self.link.queue.append(vendor((6, 1)))
        self.link.reply = refuse
        with self.assertRaisesRegex(ProfileError, 'uncertain'):
            self.p.write(1, 32, b'\x10')
        with self.assertRaisesRegex(ProfileError, 'changed'):
            self.p.profile()
        self.assertEqual(len(self.link.commands(60)), 1)

    def test_interrupted_or_short_transfer_remains_unconfirmed(self):
        for error in ('short', 'gone', 'lost'):
            self.setUp()
            self.p.start()
            def fail(packet):
                if packet[3] == 60:
                    if error == 'gone':
                        raise ProfileError('changed')
                    if error == 'lost':
                        raise OSError('unplugged')
                    return 63
            self.link.reply = fail
            with self.assertRaisesRegex(ProfileError, 'uncertain'):
                self.p.write(2, 0xf8, g7_fields.CURVES[0])
            self.assertEqual(len(self.link.commands(60)), 1)


class TransactionTests(unittest.TestCase):
    def setUp(self):
        self.link = Link()
        self.link.reg[2], self.link.reg[32] = sample_blobs()
        self.link.current = 4
        self.loaded = self.exchange(dict(bank=2))
        self.assertEqual((self.loaded['bank'], self.loaded['current']), (2, 4))
        self.assertFalse(self.link.commands(60))
        self.assertLess(self.link.now, 1.1)

    def exchange(self, request):
        p = Protocol(self.link, clock=lambda: self.link.now, sleep=self.link.advance)
        try:
            return exchange(p, request)
        finally:
            p.end()

    def test_save_selected_bank_without_changing_active_profile(self):
        other = self.link.reg[4].copy()
        edits = dict(l4=0, r5=9, vib_rt=70, stick_bits=8, right_min=8, rt_curve=1,
                     rt_anti_max=97, gyro=2, sleep=25, dock_brightness=35)
        result = self.exchange(dict(self.loaded, changes=edits))
        self.assertEqual((result['current'], self.link.current), (4, 4))
        self.assertEqual(self.link.reg[4], other)
        self.assertEqual(result['original'], [self.link.reg[n].hex() for n in (2, 32)])
        fields = g7_fields.decode(self.link.reg[2], self.link.reg[32])
        self.assertEqual({k: fields[k] for k in edits}, edits)
        self.assertFalse(self.link.commands(7))
        self.assertLess(self.link.now, 6.)

    def test_firmware_is_last_optional_read_and_never_part_of_a_save(self):
        for data, expected in ((None, None), (b'bad', None), ('0628'.encode('utf-16-le'), {'controller': '6.2.8'})):
            self.link.firmware = data
            result = self.exchange(dict(bank=2, firmware=True))
            self.assertEqual(self.link.tx[-1][1][3:], b'\x01\x09')
            self.assertEqual(result.pop('firmware', None), expected)
            self.assertEqual(result, self.loaded)
        self.assertFalse(self.link.commands(60))
        self.exchange(dict(self.loaded, firmware=True, changes={'vib_lt_mode': 1}))
        self.assertEqual(len([p for p in self.link.commands(1) if p[4] == 9]), 3)

    def test_shift_blocks_save_without_bank_switch(self):
        self.link.current = 5
        with self.assertRaisesRegex(ProfileError, 'shift'):
            self.exchange(dict(self.loaded, changes={'vib_right': 98}))
        self.assertFalse(self.link.commands(60))
        self.assertFalse(self.link.commands(7))

    def test_report_rate_round_trip_uses_standard_encoding(self):
        result = self.exchange(dict(self.loaded, changes={'rate': 500}))
        self.assertEqual(self.link.commands(60)[0][5:10], bytes.fromhex('02 00 30 01 01'))
        self.assertEqual(len(self.link.commands(60)), 1)
        self.assertEqual(result['current'], 4)
        self.assertEqual(bytes.fromhex(result['original'][0])[0x30], 1)

    def test_changed_profile_before_submission_never_written(self):
        self.link.current = 3
        with self.assertRaisesRegex(ProfileError, 'changed'):
            self.exchange(dict(self.loaded, changes={'rate': 500}))
        self.assertFalse(self.link.commands(60))

    def test_changed_profile_after_submission_stops_batch(self):
        def switch(packet):
            self.link.respond(packet)
            if packet[3] == 60:
                self.link.current = 3
        self.link.reply = switch
        with self.assertRaisesRegex(ProfileError, 'uncertain'):
            self.exchange(dict(self.loaded, changes={'vib_left': 55, 'vib_right': 99}))
        self.assertEqual(len(self.link.commands(60)), 1)

    def test_collateral_change_detected_without_replaying(self):
        def clobber(packet):
            self.link.respond(packet)
            if packet[3] == 60:
                self.link.reg[2][0x153] ^= 1
        self.link.reply = clobber
        with self.assertRaisesRegex(ProfileError, 'uncertain'):
            self.exchange(dict(self.loaded, changes={'left_min': 7}))
        self.assertEqual(len(self.link.commands(60)), 1)


if __name__ == '__main__':
    unittest.main()
