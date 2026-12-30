#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Pure offline checks of the local desktop opt-in and archive pins."""
import hashlib
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools/control_center'))
import desktop_tmr as tmr
from artifacts import BackendError
from tmr_wire import FILES


class DesktopHelper(unittest.TestCase):
    def setUp(self):
        tree = tempfile.TemporaryDirectory()
        self.addCleanup(tree.cleanup)
        self.root = Path(tree.name)
        self.etc = self.root / 'etc.conf'
        self.vendor = self.root / 'vendor.conf'
        self.helper = self.root / 'execute'
        self.helper.write_bytes(b'local')
        self.helper.chmod(0o755)
        self.vendor.write_text(tmr.OPTION + '\n')
        self.current = {tmr.TMR: tmr.VERSIONS[tmr.TMR]}
        self.previous = {tmr.TMR: '0.1.0.alpha1-8'}

    def fixture(self):
        def trusted(path):
            path = Path(path)
            self.assertEqual(path.parent, self.root)
            if path.is_symlink():
                raise BackendError('unsafe_package_helper_installation')
            return path
        return patch.multiple(tmr, protected=trusted, CONFIG=self.vendor, OVERRIDES=(self.etc,),
                              HELPER_FILES={str(self.helper): hashlib.sha256(b'local').hexdigest()})

    def test_older_helpers_need_replacement_before_family_calibration(self):
        self.etc.write_text(tmr.OPTION + '\n')
        with self.fixture():
            for old in ('0.1.0.alpha1-2', '0.1.0.alpha1-3','0.1.0.alpha1-4','0.1.0.alpha1-5',
                        '0.1.0.alpha1-6','0.1.0.alpha1-7','0.1.0.alpha1-8','0.1.0.alpha1-9'):
                self.assertFalse(tmr.helper_installed({tmr.TMR: old}))

    def test_pins_match_exact_calibration_protocol(self):
        self.assertEqual(set(tmr.HELPER_FILES), set(FILES))
        self.assertEqual(set(tmr.VERSIONS), {tmr.TMR, tmr.STEAM, tmr.GAMESCOPE})
        for sha in [*tmr.HELPER_FILES.values(), *(row[3] for row in tmr.ARCHIVES.values())]:
            self.assertRegex(sha, r'^[0-9a-f]{64}$')

    def test_bundle_rejects_modified_unreviewed_or_truncated_archives(self):
        blob = b'local'
        (self.root / 'tmr.pkg.tar.gz').write_bytes(blob)
        pins = {'tmr.pkg.tar.gz': (tmr.TMR, 'test', len(blob), hashlib.sha256(blob).hexdigest())}
        with patch.object(tmr, 'ARCHIVES', pins), patch.object(tmr, '__file__', str(self.root / 'test.py')):
            self.assertEqual(tmr.archive_bytes(tmr.TMR), ('tmr.pkg.tar.gz', blob))
            for filename, data in [('tmr.pkg.tar.gz', b'other'), ('tmr.pkg.tar.gz', b'loca'),
                                   ('tmr.pkg.tar.gz', bytearray(blob)), ('../tmr.pkg.tar.gz', blob)]:
                with self.assertRaisesRegex(BackendError, 'invalid_payload'):
                    tmr.check_archive(filename, data)
            with self.assertRaisesRegex(BackendError, 'invalid_payload'):
                tmr.archive_bytes('other')
            (self.root / 'tmr.pkg.tar.gz').write_bytes(b'other')
            with self.assertRaisesRegex(BackendError, 'invalid_payload'):
                tmr.archive_bytes(tmr.TMR)

    def test_unavailable_changed_or_non_executable_helper_never_reports_ready(self):
        with self.fixture():
            self.assertTrue(tmr.helper_installed(self.current))
            self.assertFalse(tmr.helper_installed({}))
            self.assertFalse(tmr.helper_installed({tmr.TMR: 'newer'}))
            self.helper.chmod(0o644)
            self.assertFalse(tmr.helper_installed(self.current))
            self.helper.chmod(0o755)
            self.helper.write_text('other')
            self.assertFalse(tmr.helper_installed(self.current))
            self.helper.unlink()
            self.assertFalse(tmr.helper_installed(self.current))

    def test_preserve_revision_23_vendor_comment_without_lax_config_parsing(self):
        approved = '# SPDX-License-Identifier: GPL-2.0-only\n' + tmr.OPTION + '\n'
        with self.fixture():
            self.vendor.write_text(approved)
            self.assertTrue(tmr.helper_installed(self.current))
            self.assertEqual(self.vendor.read_text(), approved)
            for changed in (approved + tmr.OPTION, approved + 'options gs_native experimental_tmr=0',
                            '# custom\n' + tmr.OPTION):
                self.vendor.write_text(changed)
                self.assertFalse(tmr.helper_installed(self.current))

    def test_preserve_overrides_and_earlier_manual_opt_in(self):
        with self.fixture():
            self.assertIsNone(tmr.override_enabled())
            self.assertFalse(tmr.helper_installed(self.previous))
            self.etc.write_text('# leave me alone\noptions gs_native receiver_wait=1 experimental_tmr=y\n')
            self.assertFalse(tmr.helper_installed(self.previous))
            self.assertTrue(tmr.helper_installed(self.current))
            self.vendor.unlink()
            self.assertFalse(tmr.helper_installed(self.current))
            self.assertFalse(tmr.helper_installed(self.previous))
            self.vendor.write_text(tmr.OPTION)
            for value in ('# ' + tmr.OPTION, tmr.OPTION + '\noptions gs_native experimental_tmr=0', ''):
                self.etc.write_text(value)
                self.assertIs(tmr.override_enabled(), False)
                self.assertFalse(tmr.helper_installed(self.current))
                self.assertEqual(self.etc.read_text(), value)
            self.etc.unlink()
            self.etc.symlink_to(self.vendor)
            self.assertIs(tmr.override_enabled(), False)
            self.assertFalse(tmr.helper_installed(self.current))


if __name__ == '__main__':
    unittest.main()
