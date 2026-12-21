# SPDX-License-Identifier: GPL-2.0-only
"""Hand a fixed library link to the current desktop, never to the setup helper."""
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
    """Run on a worker. Success means the desktop accepted the link."""
    if os.getuid() == 0 or os.getuid() != os.geteuid():
        return 'error'
    try:
        child = subprocess.Popen(['/usr/bin/xdg-open', 'steam://open/games'],
                                 env=_environment(), cwd='/', start_new_session=True,
                                 stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL)
        return 'ok' if child.wait(timeout=5) == 0 else 'error'
    except subprocess.TimeoutExpired:
        # Some desktops keep the opener attached for the lifetime of Steam.
        # Don't terminate Steam, repeat a launch or hold the GUI open.
        threading.Thread(target=child.wait, daemon=True).start()
        return 'pending'
    except OSError:
        return 'error'
