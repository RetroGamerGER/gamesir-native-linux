# SPDX-License-Identifier: GPL-2.0-only
"""No real device, authorisation, service, network or system file access."""
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from test_g7_fields import sample_blobs
import g7_access as a
from g7_protocol import ProfileError


def snap(bank=2):
    return dict(bank=bank, current=4, original=[x.hex() for x in sample_blobs()])


class Access(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.home = Path(d.name)
        self.enterContext(patch.object(Path, 'home', return_value=self.home))
        self.info = dict(kind='wired', pid='109b', instance='7'*64, daemon=123, node='/test/usb')
        self.candidate = self.enterContext(patch.object(a.device, 'candidate', return_value=self.info.copy()))
        self.status = self.enterContext(patch.object(a, 'read_manager_status', return_value=dict(
            phase='paused', paused=True, remaining=0, pid='', driver='', return_state='absent')))
        self.run = self.enterContext(patch.object(a.device, 'run', return_value=snap()))
        self.access = self.enterContext(patch.object(os, 'access', return_value=True))
        self.pins = {name: hashlib.sha256(Path(a.__file__).with_name(name+'.py').read_bytes()).hexdigest()
                     for name in a.SOURCES}
        self.enterContext(patch.dict(sys.modules, {'desktop_pins': SimpleNamespace(G7_PINS=self.pins)}))
        self.enterContext(patch.object(os, 'geteuid', return_value=os.getuid()))
        self.protected = self.enterContext(patch.object(a, 'protected', side_effect=Path))
        self.child = self.enterContext(patch.object(subprocess, 'run', return_value=SimpleNamespace(
            returncode=0, stdout=json.dumps(snap()).encode())))

    def test_firmware_is_optional_and_data_only(self):
        for fw in (dict(controller='6.3.9'), dict(controller='6.2.8', receiver='6.1.5'),
                   dict(controller='99.8.7', receiver='1.0.1')):
            self.assertEqual(a.decode(dict(snap(), firmware=fw)), a.decode(snap()))
        for fw in (None, {}, dict(controller='0.0.0'), dict(receiver='6.1.5'), 'text',
                   dict(controller='6.3.9', receiver=123), dict(controller='6.3.9', html='a'),
                   dict(controller='6.3.9 '), dict(controller='1.2.345')):
            with self.assertRaisesRegex(ProfileError, 'protocol'):
                a.decode(dict(snap(), firmware=fw))

    def test_explicit_read_without_prompt_when_access_already_available(self):
        result, values = a.execute(self.info, 2, None, None)
        self.assertEqual(result, snap())
        self.assertEqual(values['rate'], 1000)
        self.child.assert_not_called()
        self.run.assert_called_once_with(dict(instance='7'*64, daemon=123, bank=2))
        self.assertFalse(list(self.home.iterdir()))

    def test_single_operation_needs_no_privileged_file_paths(self):
        self.access.return_value = False
        a.execute(self.info, 2, None, None)
        self.run.assert_not_called()
        self.child.assert_called_once()
        cmd, = self.child.call_args.args
        self.assertEqual(cmd[:2], ['/usr/bin/pkexec', '--disable-internal-agent'])
        self.assertEqual(cmd[3:5], ['-ISB','-c'])
        boot, code = a.sources()
        self.assertEqual(cmd[5], boot)
        self.assertNotIn(self.info['node'], boot)
        self.assertNotIn(str(self.home), boot)
        raw = self.child.call_args.kwargs['input']
        self.assertEqual(raw[:len(code)], code)
        self.assertEqual(json.loads(raw[len(code):]), dict(instance='7'*64, daemon=123, bank=2))
        self.assertEqual(self.child.call_args.kwargs['env'], {'PATH':'/usr/bin:/bin'})
        self.assertEqual(self.child.call_args.kwargs['cwd'], '/')

    def test_bundled_helper_imports_and_rejects_corruption_without_a_device(self):
        boot, payload = a.sources()
        # Run only the import and verification prefix, never dispatch a request.
        prefix = boot.split('request=json.loads', 1)[0]
        self.assertNotIn('g7_device.run(', prefix)
        for data in (payload, payload[:-1], payload[:-1] + bytes([payload[-1] ^ 1])):
            namespace = {}
            with patch.dict(sys.modules), patch.object(sys, 'stdin', SimpleNamespace(buffer=io.BytesIO(data))):
                if data == payload:
                    exec(prefix, namespace)
                    self.assertTrue(callable(namespace['g7_device'].run))
                else:
                    with self.assertRaises(SystemExit):
                        exec(prefix, namespace)

    def test_bad_pins_and_bad_inputs_stop_before_prompt(self):
        self.access.return_value = False
        for name in a.SOURCES:
            with patch.dict(self.pins, {name: '0'*64}), self.assertRaises(ProfileError):
                a.execute(self.info, 2, None, None)
        for bank in (True, 0, 5, 2.0):
            with self.assertRaises(ProfileError):
                a.execute(self.info, bank, None, None)
        for changes in ({'rate': 8000}, {'offset': 1}, {'rate':250,'vib_left':10}, {}):
            with self.assertRaises(ProfileError):
                a.execute(self.info, 2, snap(), changes)
        self.child.assert_not_called()
        self.run.assert_not_called()
        self.assertFalse(list(self.home.iterdir()))

    def test_cancel_or_unconfirmed_has_no_fallback(self):
        self.access.return_value = False
        for status, error in ((126,'cancelled'),(127,'cancelled'),(1,'uncertain')):
            self.child.return_value = SimpleNamespace(returncode=status,stdout=b'')
            with self.assertRaisesRegex(ProfileError,error):
                a.execute(self.info,2,None,None)
        self.assertEqual(self.child.call_count,3)
        self.run.assert_not_called()

    def test_changed_device_or_manager_blocks_all_io(self):
        for changed in ({'instance':'new'},{'daemon':222}):
            with self.assertRaisesRegex(ProfileError,'changed'):
                a.execute(self.info | changed,2,None,None)
        for changed in ({'pid':'106b'},{'paused':False},{'phase':'blocked'},{'return_state':'native'}):
            with patch.dict(self.status.return_value, changed), self.assertRaisesRegex(ProfileError,'changed'):
                a.execute(self.info,2,None,None)
        self.child.assert_not_called()
        self.run.assert_not_called()

    def test_private_bounded_backup_before_save_verify_returned_values(self):
        dst = self.home/'.local/state/gamesir-native/g7-pro/last-109b-p2.json'
        def write(request):
            self.assertEqual(request['original'],snap()['original'])
            self.assertEqual(json.loads(dst.read_bytes())['original'], snap()['original'])
            blob = snap()
            p = bytearray.fromhex(blob['original'][0])
            p[0x20] = request['changes']['vib_left']
            blob['original'][0] = p.hex()
            return blob
        self.run.side_effect = write
        for value in (75,20):
            result,settings = a.execute(self.info,2,snap(),{'vib_left':value})
            self.assertEqual(settings['vib_left'],value)
        self.assertEqual(stat.S_IMODE(dst.stat().st_mode),0o600)
        self.assertEqual([dst],list(dst.parent.iterdir()))
        self.run.side_effect = None
        with self.assertRaisesRegex(ProfileError,'uncertain'):
            a.execute(self.info,2,snap(),{'vib_left':75})

    def test_bad_backup_and_bad_bank(self):
        with patch.object(a.tempfile,'NamedTemporaryFile',side_effect=OSError()), self.assertRaisesRegex(ProfileError,'backup'):
            a.execute(self.info,2,snap(),{'rate':250})
        with self.assertRaisesRegex(ProfileError,'changed'):
            a.execute(self.info,3,snap(),{'rate':250})
        self.run.assert_not_called()
        self.child.assert_not_called()


if __name__ == '__main__':
    unittest.main()
