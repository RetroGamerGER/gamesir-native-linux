#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Phase-A state/translation contract; no Qt, host probes or real actions."""
import ast
from contextlib import redirect_stderr
from contextlib import ExitStack
import io
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
UI = ROOT / 'tools/control_center'
sys.path.insert(0, str(UI))
from i18n import CATALOGS, choose_language
from model import Preview, SITUATIONS, LINKS
import main as launcher
import desktop_steam


class SteamLibrary(unittest.TestCase):
    def setUp(self):
        self.start = self.enterContext(patch.object(desktop_steam.subprocess, 'Popen'))
        self.child = self.start.return_value
        self.enterContext(patch.object(desktop_steam.os, 'getuid', return_value=1000))
        self.enterContext(patch.object(desktop_steam.os, 'geteuid', return_value=1000))

    def test_feedback_opens_only_fixed_form_with_no_device_or_report_data(self):
        self.child.wait.return_value = 0
        self.assertEqual(desktop_steam.open_feedback(), 'ok')
        self.assertEqual(self.start.call_args.args[0], [
            '/usr/bin/xdg-open', 'https://github.com/RetroGamerGER/gamesir-native-linux/issues/new?template=controller.yml'])
        self.assertEqual(self.start.call_count, 1)
        with patch.object(desktop_steam.os, 'geteuid', return_value=0):
            self.assertEqual(desktop_steam.open_feedback(), 'error')
        self.assertEqual(self.start.call_count, 1)

    def test_only_user_library_uri_and_clean_session_for_kde_and_x11(self):
        for desktop, display in [('KDE', 'WAYLAND_DISPLAY'), ('XFCE', 'DISPLAY')]:
            self.start.reset_mock()
            keep = {'HOME': '/home/test', 'XDG_CURRENT_DESKTOP': desktop, display: 'test',
                    'XDG_RUNTIME_DIR': '/run/user/1000', 'DBUS_SESSION_BUS_ADDRESS': 'unix:path=/mock'}
            bundle = dict.fromkeys(('QT_PLUGIN_PATH', 'QT_QPA_PLATFORM_PLUGIN_PATH', 'QT_QUICK_BACKEND',
                                    'QT_QPA_PLATFORM', 'QML_IMPORT_PATH', 'QML2_IMPORT_PATH', 'LD_LIBRARY_PATH',
                                    'LD_PRELOAD', 'PYTHONPATH', 'PYTHONHOME', 'APPDIR', 'APPIMAGE', 'ARGV0',
                                    'APPIMAGE_EXTRACT_AND_RUN', 'OWD', 'PATH'), '/tmp/.mount_GameSir')
            self.child.wait.return_value = 0
            with patch.dict(os.environ, {**keep, **bundle}, clear=True):
                self.assertEqual(desktop_steam.open_library(), 'ok')
                self.assertEqual(dict(os.environ), {**keep, **bundle})
            self.start.assert_called_once_with(['/usr/bin/xdg-open', 'steam://open/games'],
                env={**keep, 'PATH': '/usr/bin:/bin'}, cwd='/', start_new_session=True,
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def test_only_ordinary_user_and_no_retry_on_failure(self):
        for uid, euid in ((0, 0), (1000, 0), (1000, 1001)):
            with patch.object(os, 'getuid', return_value=uid), patch.object(os, 'geteuid', return_value=euid):
                self.assertEqual(desktop_steam.open_library(), 'error')
        self.start.assert_not_called()
        for status in (1, 3, -6):
            self.start.reset_mock()
            self.child.wait.return_value = status
            self.assertEqual(desktop_steam.open_library(), 'error')
            self.start.assert_called_once()
        for failure in (FileNotFoundError, PermissionError):
            self.start.reset_mock()
            self.start.side_effect = failure
            self.assertEqual(desktop_steam.open_library(), 'error')
            self.start.assert_called_once()

    def test_long_running_handler_does_not_get_terminated_or_opened_again(self):
        self.child.wait.side_effect = subprocess.TimeoutExpired('xdg-open', 5)
        with patch.object(desktop_steam.threading, 'Thread') as watcher:
            self.assertEqual(desktop_steam.open_library(), 'pending')
            watcher.assert_called_once_with(target=self.child.wait, daemon=True)
            watcher.return_value.start.assert_called_once()
        self.child.wait.assert_called_once_with(timeout=5)
        self.start.assert_called_once()
        self.child.kill.assert_not_called()
        self.child.terminate.assert_not_called()


class Languages(unittest.TestCase):
    def test_catalogs_are_complete_and_not_empty(self):
        self.assertEqual(set(CATALOGS['de']), set(CATALOGS['en']))
        for language, catalog in CATALOGS.items():
            for key, value in catalog.items():
                with self.subTest(language=language, key=key):
                    self.assertIsInstance(value, str)
                    self.assertTrue(value.strip())

    def test_system_locale_and_english_fallback(self):
        for locale, expected in [('de_DE', 'de'), ('de-AT', 'de'), ('en_GB', 'en'),
                                 ('fr_FR', 'en'), ('C', 'en'), ('', 'en')]:
            self.assertEqual(choose_language(None, locale), expected)

    def test_saved_explicit_language_wins(self):
        self.assertEqual(choose_language('en', 'de_DE'), 'en')
        self.assertEqual(choose_language('de', 'en_US'), 'de')
        self.assertEqual(choose_language('unknown', 'de_DE'), 'de')

    def test_all_scenarios_and_outcomes_are_translatable(self):
        for catalog in CATALOGS.values():
            for s in SITUATIONS:
                self.assertIn(s.notice, catalog)
                self.assertIn('scenario_' + s.key, catalog)
            for key in ('offline', 'corrupt', 'incomplete', 'package', 'cancelled', 'removal'):
                self.assertIn('error_' + key, catalog)


class PreviewFlow(unittest.TestCase):
    def at(self, key):
        p = Preview()
        p.select(next(i for i, s in enumerate(SITUATIONS) if s.key == key))
        return p

    def test_construction_has_no_pending_action(self):
        p = Preview()
        self.assertEqual(p.pending, '')
        self.assertIsNone(p.result)
        self.assertTrue(p.can_install)
        self.assertFalse(p.can_remove)

    def test_confirmation_is_required_and_consumed_once(self):
        p = Preview()
        self.assertFalse(p.confirm())
        self.assertTrue(p.request('install'))
        self.assertFalse(p.situation.installed)
        self.assertFalse(p.request('install'))
        self.assertFalse(p.request('remove'))
        self.assertTrue(p.confirm())
        self.assertFalse(p.confirm())
        self.assertTrue(p.situation.installed)
        self.assertFalse(p.situation.loaded)  # Installing never claims runtime activation.

    def test_cancel_does_not_install(self):
        p = Preview()
        p.request('install')
        self.assertTrue(p.cancel())
        self.assertFalse(p.cancel())
        self.assertFalse(p.confirm())
        self.assertFalse(p.situation.installed)
        self.assertEqual(p.result[0], 'result_cancelled')

    def test_unsupported_distribution_and_missing_headers_block_action(self):
        for key in ('unsupported', 'headers'):
            p = self.at(key)
            self.assertFalse(p.can_install)
            self.assertFalse(p.request('install'))
            self.assertFalse(p.confirm())

    def test_already_installed_does_not_allow_duplicate_install(self):
        p = self.at('installed')
        self.assertFalse(p.can_install)
        self.assertFalse(p.request('install'))
        self.assertTrue(p.can_remove)

    def test_receiver_present_controller_off_is_a_normal_state(self):
        p = self.at('waiting')
        self.assertTrue(p.situation.receiver)
        self.assertTrue(p.situation.installed)
        self.assertTrue(p.situation.loaded)
        self.assertFalse(p.situation.connected)
        self.assertEqual(p.situation.notice, 'waiting_notice')

    def test_internet_integrity_and_package_failures_never_report_installation(self):
        for key in ('offline', 'corrupt', 'incomplete', 'package', 'cancelled'):
            with self.subTest(key=key):
                p = self.at(key)
                self.assertTrue(p.request('install'))
                self.assertTrue(p.confirm())
                self.assertFalse(p.situation.installed)
                self.assertEqual(p.result[1], 'error_' + key)

    def test_removal_requires_confirmation(self):
        p = self.at('installed')
        self.assertTrue(p.request('remove'))
        self.assertTrue(p.situation.installed)
        p.cancel()
        self.assertTrue(p.situation.installed)
        p.request('remove')
        p.confirm()
        self.assertFalse(p.situation.installed)
        self.assertFalse(p.situation.loaded)
        self.assertFalse(p.situation.connected)
        self.assertTrue(p.situation.receiver)  # Physical presence is not installation.

    def test_unresolved_removal_is_not_forced(self):
        p = self.at('removal')
        p.request('remove')
        p.confirm()
        self.assertTrue(p.situation.installed)
        self.assertEqual(p.result[1], 'error_removal')

    def test_scenario_selection_cancels_pending_flow(self):
        p = Preview()
        p.request('install')
        p.select(2)
        self.assertFalse(p.confirm())
        self.assertIsNone(p.result)

    def test_invalid_selection_and_action_are_rejected(self):
        p = Preview()
        for index in (-1, len(SITUATIONS), True, '0'):
            with self.assertRaises(ValueError):
                p.select(index)
        for action in ('resume', 'release', 'reboot', 'flash', 'sudo', ''):
            self.assertFalse(p.request(action))

    def test_all_demo_flows_without_file_network_process_or_device_io(self):
        with ExitStack() as stack:
            for name in ('subprocess.run', 'subprocess.Popen', 'socket.socket',
                         'urllib.request.urlopen', 'builtins.open', 'os.open',
                         'pathlib.Path.open', 'pathlib.Path.read_text', 'pathlib.Path.write_text'):
                stack.enter_context(patch(name, side_effect=AssertionError('Unexpected I/O: ' + name)))
            for i in range(len(SITUATIONS)):
                p = Preview()
                p.select(i)
                if p.can_install:
                    p.request('install'); p.confirm()
                if p.can_remove:
                    p.request('remove'); p.cancel(); p.request('remove'); p.confirm()
                p.dismiss_result()

    def test_only_explicit_io_boundaries_may_import_process_or_network_modules(self):
        forbidden = {'subprocess', 'socket', 'ctypes', 'requests', 'urllib', 'http', 'QtNetwork'}
        for source in UI.rglob('*.py'):
            tree = ast.parse(source.read_text())
            for node in ast.walk(tree):
                names = [n.name for n in node.names] if isinstance(node, ast.Import) else [node.module or ''] if isinstance(node, ast.ImportFrom) else []
                for name in names:
                    # Explicit boundaries only. Importing an adapter is inert.
                    allowed = {
                        'status.py': {'subprocess'}, 'privilege/transport.py': {'subprocess'},
                        'package_client.py': {'subprocess'}, 'package_host.py': {'subprocess'},
                        # Explicit sealed-byte OpenSSL signature verification;
                        # no shell/config/private key/network on import or startup.
                        'package_catalog.py': {'subprocess'},
                        'package_alpm.py': {'ctypes'},
                        # Desktop setup checks public metadata first. The client
                        # launches a one-shot worker only on an explicit action.
                        # Its only socket is the verified private manager socket.
                        'desktop_client.py': {'subprocess'},
                        # A user-confirmed fixed uaccess rule for 8K vendor HID.
                        # No package transaction, device commands or network.
                        'eight_access.py': {'subprocess'},
                        # A single reviewed profile transaction on a pinned
                        # xpad instance. No persistent permission or networking.
                        'g7_access.py': {'subprocess'},
                        # Local permissions and a verified root-owned profile service.
                        'g7_client.py': {'socket'},
                        # Verified AppImage launch is unprivileged and separate
                        # from the pinned package transaction.
                        'compact_updater.py': {'subprocess'},
                        'desktop_loader.py': {'ctypes'},
                        'desktop_runtime.py': {'subprocess', 'socket'},
                        # The authorized account change belongs solely to the
                        # worker. A stale desktop session can open a fresh group
                        # context for a single user-initiated test pulse.
                        'desktop_haptics.py': {'subprocess'},
                        'desktop_vibration.py': {'subprocess'},
                        # Fixed user-side Steam library URI, only on button click.
                        'desktop_steam.py': {'subprocess'},
                        # First-run setup uses validated fixed sudo/mkdir/install
                        # arguments only after its separate GUI confirmation.
                        'helper_setup.py': {'subprocess'},
                        # Explicit maintainer-only fixed-tool migration; never
                        # imported/offered as automatic repair by GUI startup.
                        'helper_migration.py': {'subprocess'},
                        # Sole explicit, user-side release downloader. Parsing
                        # and construction are inert; no root/network on launch.
                        'release_download.py': {'http', 'urllib'},
                        # Explicit calibration-only mode. Fixed installed
                        # Polkit entry and root-private manager endpoint only.
                        'tmr_client.py': {'subprocess'},
                        'tmr_channel.py': {'socket'},
                    }.get(source.relative_to(UI).as_posix(), set())
                    self.assertFalse((forbidden - allowed).intersection(name.split('.')), (source.name, name))

    def test_launcher_refuses_root_and_exposes_no_live_action(self):
        with patch.object(launcher.os, 'geteuid', return_value=0), redirect_stderr(io.StringIO()):
            self.assertEqual(launcher.main(['--demo']), 2)
        for action in ('--live', '--install', '--remove', '--flash'):
            with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
                launcher.main([action])
            self.assertEqual(error.exception.code, 2)

    def test_links_match_existing_project_references(self):
        readme = (ROOT / 'README.md').read_text()
        self.assertEqual(set(LINKS), {'github', 'deadband'})
        self.assertIn(LINKS['deadband'], readme)
        for url in LINKS.values():
            self.assertTrue(url.startswith('https://github.com/'))


if __name__ == '__main__':
    unittest.main()
