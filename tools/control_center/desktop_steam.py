# SPDX-License-Identifier: GPL-2.0-only
"""Hand fixed Steam and GitHub links to the current desktop, never to the setup helper."""
import os
import subprocess
import threading


def _environment():
    # AppRun points Qt at the bundled plugins. Inheriting them in kde-open
    # mixes two different Qt installations and can abort the URL handler.
    # Keep the user's session, including Wayland/X11, D-Bus and XDG settings.
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(('QT_', 'QML', 'LD_', 'PYTHON', 'APPIMAGE'))
           and k not in ('APPDIR', 'ARGV0', 'OWD')}
    env['PATH'] = '/usr/bin:/bin'
    return env


def open_library():
    return _open(github=False)


def open_feedback():
    # The user selects the link. No device metadata, report body or credentials.
    return _open(github=True)


def _open(*, github):
    """Run on a worker. Success means the desktop accepted the link."""
    if os.getuid() == 0 or os.getuid() != os.geteuid():
        return 'error'
    try:
        url = ('https://github.com/RetroGamerGER/gamesir-native-linux/issues/new?template=controller.yml'
               if github else 'steam://open/games')
        child = subprocess.Popen(['/usr/bin/xdg-open', url],
                                 env=_environment(), cwd='/', start_new_session=True,
                                 stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL)
        return 'ok' if child.wait(timeout=5) == 0 else 'error'
    except subprocess.TimeoutExpired:
        # Some desktops keep the opener attached for the lifetime of the app.
        # Don't terminate the app, repeat a launch or hold the GUI open.
        threading.Thread(target=child.wait, daemon=True).start()
        return 'pending'
    except OSError:
        return 'error'
