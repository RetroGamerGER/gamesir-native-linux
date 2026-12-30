# SPDX-License-Identifier: GPL-2.0-only
"""In-memory profile socket. No real process, device or service connection."""
import json
from pathlib import Path
import socket
import stat
import struct
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from test_g7_access import snap
import g7_client as client
from g7_protocol import ProfileError


def wire(value):
    return json.dumps(value).encode() + b'\n'


def reply(bank=4):
    return dict(snap(bank), generation='f'*64)


class NativeClient(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.enterContext(patch.object(Path, 'home', return_value=self.root))
        self.info = dict(kind='native', pid='109c', instance='a'*64)
        self.status = self.enterContext(patch.object(client.g7_device, '_status',
            return_value=dict(phase='active', remaining=0, paused=False, pid='109c',
                              driver='gs_native', daemon=1234)))
        self.checked = self.enterContext(patch.object(client, '_check_path'))
        self.usb = self.enterContext(patch.object(client.g7_access, 'execute', side_effect=AssertionError))
        self.pkexec = self.enterContext(patch.object(client.g7_access, 'authorize', side_effect=AssertionError))
        self.factory = self.enterContext(patch.object(socket, 'socket'))
        self.sock = self.factory.return_value.__enter__.return_value
        self.sock.getsockopt.return_value = struct.pack('=iII', 1234, 0, 0)
        self.sock.recv.return_value = wire(reply())
        self.before = dict(reply(), daemon=1234)

    def tearDown(self):
        self.usb.assert_not_called()
        self.pkexec.assert_not_called()

    def read(self, bank=0):
        return client.execute(self.info, bank, {}, None)

    def write(self, changes=None):
        return client.execute(self.info, 4, self.before, changes or dict(vib_left=55))

    def test_each_verified_family_member_uses_same_active_profile_api(self):
        self.assertEqual(client.PIDS, {'109c','106b','105e','1004','10bb','10a8'})
        for pid in sorted(client.PIDS):
            self.info.update(pid=pid)
            self.status.return_value.update(pid=pid)
            snapshot, settings = self.read()
            self.assertEqual(snapshot, self.before)
            self.assertEqual(settings['rate'], 1000)
            expected = dict(version=1, instance='a'*64, pid=pid, daemon=1234, bank=0, firmware=True)
            packet, = self.sock.sendall.call_args.args
            self.assertEqual(json.loads(packet), expected)
            self.assertTrue(packet.endswith(b'\n'))
            self.assertEqual(packet.count(b'\n'), 1)
        self.factory.assert_called_with(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.connect.assert_called_with('/run/gamesir-native-profiles/control.sock')
        self.assertEqual(self.sock.sendall.call_count, 6)
        self.assertFalse(list(self.root.iterdir()))

    def test_bank_does_not_change_physical_profile(self):
        data = wire(reply(2))
        self.sock.recv.side_effect = [data[:14], data[14:]]
        snapshot, _ = self.read(2)
        self.assertEqual((snapshot['current'], snapshot['bank']), (4,2))
        self.assertEqual(json.loads(self.sock.sendall.call_args.args[0])['bank'], 2)

    def test_old_read_schema_only_negotiated_on_invalid_without_write_replay(self):
        self.sock.recv.side_effect = [wire(dict(error='invalid')), wire(reply()), wire(dict(error='invalid'))]
        self.assertEqual(self.read()[0], self.before)
        first, legacy = [json.loads(c.args[0]) for c in self.sock.sendall.call_args_list]
        self.assertIs(first.pop('firmware'), True)
        self.assertEqual(first, legacy)
        with self.assertRaisesRegex(ProfileError, 'invalid'):
            self.write()
        self.assertEqual(self.sock.sendall.call_count, 3)
        self.assertNotIn('firmware', json.loads(self.sock.sendall.call_args.args[0]))

    def test_wrong_service_or_daemon_before_send(self):
        for uid, pid in ((1000,1234),(0,2345)):
            self.sock.getsockopt.return_value = struct.pack('=iII', pid, uid, 0)
            with self.assertRaisesRegex(ProfileError,'service'):
                self.read()
        self.sock.sendall.assert_not_called()

    def test_access_denied_or_closed(self):
        for exc in (PermissionError, ConnectionResetError, BrokenPipeError):
            self.sock.recv.side_effect = exc
            with self.assertRaisesRegex(ProfileError,'permission'):
                self.read()
        self.sock.recv.side_effect = None
        self.sock.recv.return_value = b''
        with self.assertRaisesRegex(ProfileError,'permission'):
            self.read()

    def test_bad_ownership_no_send(self):
        for overrides in (dict(phase='paused'), dict(phase='receiver_wait'), dict(remaining=1),
                          dict(pid='106b'), dict(paused=True), dict(driver='xpad')):
            with patch.dict(self.status.return_value, overrides), self.assertRaises(ProfileError):
                self.read()
        for overrides in (dict(kind='wired'), dict(pid='0924'), dict(instance=''), dict(instance='Z'*64)):
            with patch.dict(self.info, overrides), self.assertRaises(ProfileError):
                self.read()
        self.factory.assert_not_called()

    def test_reject_stale_generation_before_save(self):
        for overrides in (dict(daemon=5), dict(generation='0'), dict(bank=1)):
            with patch.dict(self.before, overrides), self.assertRaises(ProfileError):
                self.write()
        self.factory.assert_not_called()
        self.assertFalse(list(self.root.iterdir()))

    def test_reject_invalid_wire_data(self):
        for data in (b'junk\n', b'[]\n', b'{"a":1,"a":1}\n', b'0'*8193, wire(reply())*2, wire({}),
                     wire(reply(2)), wire(dict(reply(),current=1)), wire(dict(reply(),generation=None)),
                     wire(dict(reply(),original=['00','00'])), wire(dict(reply(),bank=True))):
            self.sock.recv.return_value = data
            with self.assertRaises(ProfileError):
                self.read()

    def test_stale_daemon_after_read_rejected(self):
        initial=self.status.return_value
        self.status.side_effect=[initial,dict(initial,daemon=222)]
        with self.assertRaisesRegex(ProfileError,'changed'):
            self.read()

    def test_tampering_and_unavailable_service(self):
        self.checked.side_effect = FileNotFoundError
        with self.assertRaisesRegex(ProfileError,'service'):
            self.read()
        self.factory.assert_not_called()
        self.checked.side_effect = None
        for code in ('busy','offline','changed','multiple','unsupported','permission','shift'):
            self.sock.recv.return_value = wire(dict(error=code))
            with self.assertRaisesRegex(ProfileError,code):
                self.read()
        self.sock.recv.return_value = wire(dict(error='private names'))
        with self.assertRaisesRegex(ProfileError,'^protocol$'):
            self.read()

    def test_confirmed_changes_backup_before_send(self):
        old = self.before
        path = self.root/'.local/state/gamesir-native/g7-pro/last-109c-p4.json'
        def send(data):
            self.assertEqual(json.loads(path.read_bytes())['original'], old['original'])
            sent = json.loads(data)
            self.assertEqual(sent['changes'], {'vib_left':55})
            self.assertIs(type(sent['changes']['vib_left']), int)
            for key in ('generation','current','original','bank','daemon'):
                self.assertEqual(sent[key], old[key])
        self.sock.sendall.side_effect=send
        result = dict(reply(),generation='b'*64)
        profile = bytearray.fromhex(result['original'][0])
        profile[0x20]=55
        result['original'][0]=profile.hex()
        self.sock.recv.return_value=wire(result)
        snapshot,settings=self.write(dict(vib_left=55.))
        self.assertEqual(settings['vib_left'],55)
        self.assertEqual(snapshot['generation'],'b'*64)
        self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
        self.sock.sendall.assert_called_once()

    def test_never_retry_on_timeout_partial_save_or_bad_readback(self):
        for exc in (TimeoutError,ConnectionResetError):
            self.sock.recv.side_effect = exc
            with self.assertRaisesRegex(ProfileError,'uncertain'):
                self.write()
        self.sock.recv.side_effect = None
        for data in (wire(reply()), b'', b'junk\n', wire(dict(error='unverified'))):
            self.sock.recv.return_value = data
            with self.assertRaisesRegex(ProfileError,'uncertain'):
                self.write()
        self.assertEqual(self.sock.sendall.call_count, 6)

    def test_invalid_changes_and_backup_failure_do_not_connect(self):
        for changes in (dict(offset=1), dict(rate=8000), dict(rate=250, vib_left=55)):
            with self.assertRaises(ProfileError):
                self.write(changes)
        with patch.object(client.g7_access, 'backup', side_effect=ProfileError('backup')):
            with self.assertRaisesRegex(ProfileError,'backup'):
                self.write()
        self.factory.assert_not_called()


class PathCheck(unittest.TestCase):
    def test_socket_metadata(self):
        folder = dict(st_uid=0,st_gid=0,st_mode=stat.S_IFDIR|0o711)
        node = dict(st_uid=0,st_gid=0,st_mode=stat.S_IFSOCK|0o666)
        def run(directory, sock):
            with patch.object(Path,'lstat',side_effect=[SimpleNamespace(**directory),SimpleNamespace(**sock)]):
                client._check_path()
        run(folder,node)
        for changes in (dict(st_uid=1), dict(st_gid=1), dict(st_mode=stat.S_IFLNK|0o777)):
            with self.assertRaises(ProfileError):
                run(folder|changes,node)
            with self.assertRaises(ProfileError):
                run(folder,node|changes)


if __name__ == '__main__':
    unittest.main()
