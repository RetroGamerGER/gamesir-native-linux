# GameSir G7 Pro desktop setup

[English overview](../README.md#setup) · [Deutsch](../README.de.md#einrichtung) · [Updates](COMPACT_UPDATES.md)

The local alpha17 build and the alpha18 candidate pair the compact app
with `gamesir-native-dkms 0.1.0.alpha3-25` on x86-64 CachyOS and Garuda Linux. The published alpha2 AppImage and the public catalog are
unchanged. Kernel drivers can cause freezes, boot failures and data loss.
Use a disposable test system with a recovery path.

## Bedienung

**Versionshinweis** · Alpha18 prüft den neuen Katalog nur nach einem Klick
auf **Updates prüfen**. Solange der signierte Katalog fehlt, bleibt der
lokale Versionsvergleich verfügbar. In alpha17 kann die Online-Prüfung
noch am alten Katalog scheitern. Die veröffentlichte alpha2 hat eine andere
Oberfläche. Für den öffentlichen Treiber `-20.1` zeigt die Vorschau nach
erfolgreicher Prüfung **Reparieren** an. Prüfe den Plan vor der Bestätigung.

1. Spiele und Controller-Programme schließen. Das AppImage in der lokalen
   Desktop-Sitzung öffnen. Eine vorhandene Installation wird zunächst nur geprüft.
2. Fehlt der Treiber und sind alle Voraussetzungen erfüllt, erscheint automatisch
   die Systemfreigabe. Der Dialog kann als ausführendes Programm Python anzeigen.
   Das Passwort nur dort eingeben. Die App richtet den Treiber und die
   experimentelle Kalibrierungshilfe und die Vibrationsfreigabe für das
   angemeldete Konto gemeinsam ein. Ein Abbruch löst keine
   erneute automatische Abfrage aus.
3. Der Treiber startet künftig ohne geöffnetes AppImage. Bei Bedarf Empfänger
   einstecken und Controller einschalten. Eine vorhandene Pause bleibt erhalten.
   Bei **Neustart erforderlich** das System selbst neu starten.
4. Die beiden Kreise zeigen die aktuelle Stickposition. Ein Strich steht für einen
   fehlenden Wert. Für die Anzeige einen einzelnen G7-Pro-Empfänger verwenden.
   **Sticks kalibrieren** fordert eine eigene Systemfreigabe an. Controller
   auswählen, Hinweise lesen und ausdrücklich starten. Beide Sticks am Rand
   entlang bewegen. Erst nach beidseitiger Freigabe loslassen und abschließen.
   Bei Verbindungsverlust keine Befehle wiederholen. Die Anzeige allein bestätigt
   keine dauerhafte Speicherung im Controller.
5. **Reparieren** und **Deinstallieren** zeigen vorab eine Bestätigung.
   Persönliche Einstellungen und allgemeine Systempakete bleiben erhalten.
   Das Löschen des AppImages allein entfernt keinen Treiber. Ein erneuter
   App-Start nach vollständiger Entfernung bietet die Installation wieder an.

**Zusatztasten belegen** zeigt die vier Tasten live an. Mit **Steam-Bibliothek
öffnen** ruft die App den registrierten Steam-Client über die Desktop-Sitzung
auf. Dafür werden Steam und `xdg-open` aus `xdg-utils` benötigt. Die App
übergibt nur den Bibliothekslink und startet kein Spiel. Die Zuordnung zum Spiel
erfolgt in Steam Input. Nach Änderungen an Steam oder Gamescope einmal ab- und
wieder anmelden. Die App beendet keine Sitzung. Die optionale Gamescope-Anbindung
benötigt die passende CachyOS-Sitzung. Die Gyro-Anzeige setzt einen passenden Sensorknoten voraus und
ist experimentell. Die Skala ist nicht kalibriert.

**Vibration testen** löst nur nach Auswahl eines Motors einen kurzen Impuls aus.
Installation, Update und Reparatur erlauben den Apps des aufrufenden Kontos
dauerhaft, die vier Motoren über den lokalen Dienst anzusteuern. Dazu ergänzt
die App die Mitgliedschaft in `gamesir-native-haptics` bei Bedarf mit derselben
Systemfreigabe. Bei fehlender Vibrationsfreigabe genügt einmal **Reparieren**.
Das Öffnen der App bei aktueller Installation ändert keine Benutzerrechte.
Die Deinstallation lässt die Gruppe und bestehende Mitgliedschaften erhalten.

Bei einer älteren Desktop-Sitzung kann der Vibrationstest die neue Berechtigung
für diesen einzelnen Impuls über `newgrp` übernehmen. Wenn das System dies
blockiert oder andere Programme noch die alten Rechte haben, einmal vollständig
abmelden und wieder anmelden. Die App beendet keine Sitzung.

Bei einer belegten Paketverwaltung wartet die App. Nach einem unklaren
Ergebnis zuerst den Status aktualisieren. Bei unpassenden Kernel-Headern
das System über die Distribution aktualisieren, neu starten und erneut prüfen.
Bei einer geprüften lokalen Revision `-23` oder `-24` fragt die App beim Öffnen einmal
automatisch nach der Systemfreigabe für `-25`. Vorher Spiele und
Controller-Programme schließen. Abbrechen beendet diesen Versuch. Die App
kalibriert keine Sticks und startet den Rechner nicht selbst neu. Wenn
ein Neustart angefordert wird, die Arbeit speichern, neu starten und
die App erneut öffnen. Eine vorhandene Pause bei Bedarf über **Fortsetzen**
beenden. Bei `-25` wird kein automatisches Update angefordert. Unbekannte
oder neuere Treiber bleiben geschützt.

**Der Empfänger kann beim Update eingesteckt bleiben.** Kann der alte
Treiber ihn direkt freigeben, erfolgt das Update sofort. Bei einem vom
alten Dienst verwalteten Empfänger im Modus `109c` oder einer noch offenen
Zuordnung in diesem Modus zeigt die App **Update vorbereitet**. Bis zum
Neustart bleibt der bisherige Treiber installiert. Du kannst die App schließen. Beim nächsten
normalen Systemstart wird `-25` automatisch vor dem Treiberstart installiert.
Du brauchst die App dafür nicht erneut zu öffnen. Der PC startet nie von
selbst neu.

**Ein Kernel-Update vor dem Neustart ist möglich.** Starte wie gewohnt
dieselbe Kernelvariante, etwa CachyOS oder Linux Zen. Die App prüft beim
Start die neue Version, die passenden Kernel-Header und das vorhandene
GameSir-Modul. Wenn alles zusammenpasst, führt sie das vorbereitete Update
automatisch aus. Andere Programme dürfen dabei ebenfalls aktualisiert
worden sein. Ein Wechsel etwa von CachyOS auf CachyOS LTS, zusätzliche
oder entfernte Pakete und geänderte GameSir-Komponenten brauchen eine neue
Prüfung. Bei einem Abbruch die App erneut öffnen. Ein weiterer Neustart
allein wiederholt den Auftrag nicht.

**Ab installiertem Treiber `-25`** kann die App den Empfänger im Modus
`109c` bei einem Treiberwechsel direkt übergeben, auch wenn der Controller
gerade ausgeschaltet ist. Währenddessen ist die Verbindung zum Spiel kurz
unterbrochen. Der Empfänger bleibt am selben USB-Anschluss. Schließe vorab
Controller-Programme und beende jede Kalibrierung. Bei einem Fehler prüfe
den Status in der App, bevor du es erneut versuchst. Für den ersten Wechsel
von `-23` oder `-24` entscheidet noch die bisherige Version über die Freigabe.
Die Deinstallation verlangt weiterhin die vollständige Rückgabe des Geräts.

## Build and policy

The graphical session must be an active, local Wayland or X11 desktop.
Gamescope sessions are outside this first profile. Runtime requirements
include glibc 2.44+, system Python 3, systemd, pacman with libalpm.so.16,
pkexec with a graphical authentication agent, and normal Arch package paths.
The AppImage bundles the GUI runtime. The optional desktop launcher uses
the runtime's extract-and-run mode if FUSE is unavailable. The launcher
points at the exact local image path and should be regenerated after a move.

Only an eligible initial inspection may automatically request system
authorization for a fresh installation or the verified upgrade from -23 or -24 to -25. Each setup operation runs a single pkexec worker. Isolated host
Python verifies the sealed loader, planner, ALPM bridge and four pinned archives.
No permanent privileged package installer is registered. The separate scoped
TMR helper installs its own Polkit action and a vendor modprobe option. It never
runs automatically. Changes to package state and controller ownership are
blocked during calibration and after an uncertain lease return. No automatic
firmware writes, calibration replay or forced module unload.

The verified installer adds motor access only after a successful install or
repair, including upgrades from revisions 23 and 24. The authenticated desktop caller's
UID selects a local account. The worker checks the account and dedicated system
group against local files and NSS, appends the single membership with usermod
and verifies that existing memberships survived. An unsuccessful check is
reported separately. No app launch, motor test, pause, integration toggle or
removal enrolls an account. System packages alone still create only the group.
When the current session predates enrollment, an initial socket access denial
may start one short-lived user process with the new group. The motor command
is never retried. The same receiver and instance checks apply in both paths.

SHA-256 pins check consistency with the local build. They do not authenticate
the publisher. This profile uses no new GameSir signatures or private keys.
Alpha17 reads the legacy signed catalog on explicit request. Alpha18 has
a separate public key. An explicit check reads compact metadata and falls
back to a local comparison if verification fails. Neither installer selects
packages from a feed.
See [compact updates](COMPACT_UPDATES.md) for the transition.

The desktop and authorized worker compare a plan covering session, boot,
kernel, packages, repository metadata, removal candidates and service state.
The package plan is checked again under the ALPM lock. Missing dependencies
and exact matching headers may require network access. Only supported
configured HTTPS repositories with trusted package signatures are used.
There is no automatic database refresh, system upgrade or reboot. Unavailable
matching headers, kernel signing restrictions and unknown package layouts
can block setup. The app preserves unrecognized or newer drivers. It supports
reviewed core revisions 16 through 20, 20.1, 20.2 and the local 23, 24 and 25
packages. The automatic upgrade path checks the installed package metadata
and guard files, verifies package integrity and rechecks the plan at
authorization. Declining a request or losing a result never starts a retry.
Damaged or overridden removal guards block changes.

For a managed 109c, the verified -23 and -24 managers can end its session while
still refusing return. Binding xpad to a 109c does not prove a return to
100a. The desktop worker checks the manager under the prepared package lock.
For this case it stages the self-contained, local delta once in the private
`/var/lib/gamesir-native-update-25` directory. The system unit
`gamesir-native-update-25.service` is wanted by multi-user.target and ordered
before gamesir-native.service. It checks a different kernel boot ID, the
snapshot digest, old package and on-disk module, account and distribution.
With the same kernel, the complete inventory and exact plan must still match.
For a different kernel, alpha17 permits only a newer version of the same
package as identified by its protected pkgbase file and package ownership.
It requires matching header ownership, version and UTS release, a valid DKMS
build for the running kernel and the original driver source identity. The
package name set, every GameSir version, the package policy and the approved
actions must match. The worker plans against the fresh inventory, checks
the entire transaction under the ALPM lock and rechecks the account,
original module and offline service just before commit. No additional
dependencies can be installed by the boot job. It requires the old service
to be inactive and the module, socket and native bindings absent. No downloads,
port power changes or edits to saved ownership are used. The existing upgrade
hook makes the final decision about leases from the previous boot. The job
consumes its boot link before applying, verifies a changed module build and
queues the enabled service without waiting on its own ordering dependency.
The application confirms preparation separately from completed installation.
Boot failures are recorded in the system journal under the update unit.

An installed revision 25 upgrade guard supports an in-place transfer.
The worker records the manager PID and USB lifetime tokens under the
package lock. The old manager ends its session, validates the kernel
release and remains paused. After the package operation, the app verifies
the new module, a new paused process and the same free receivers before
resuming. It then verifies new leases for those exact instances. A failed
package operation can restore only a fully stopped, intact original with
unchanged inventory, guards and module build. A mixed installation is
left for explicit repair. Healthy installations need no forced reinstall.

The revision 25 post-install hook is limited to first installation.
The desktop worker verifies the resulting state. Updates and repairs
can restore files, build a missing module and enable or start the service. Removal uses the package guards and checks DKMS, service, module
and binding state. It includes known installed Steam, Gamescope, trigger
bridge and TMR packages shown in the confirmation. It leaves external
settings, shared dependencies and pre-existing standalone helpers intact.
Repair also checks enabled, supported Steam and Gamescope files.
Package and activation failures
can leave partial changes. The GUI rechecks and never retries a write on
its own.

## Offline build

See [rebuild instructions](COMPACT_REBUILD.md) for a Git-free reconstruction
from the companion source archive. For a build from Git, use a checkout with `e842b46`, the 196 driver build inputs
preserved on the public baseline. Their source archive at `SOURCE_DATE_EPOCH=1797873600`
has SHA-256 `a643ff7539e8ffdd7320adf3bdd26bd55ee0572c60693605b54daa3ebefc9044`.
The GitHub-generated source ZIP alone lacks this history.

Build as an ordinary user in an empty workspace. The driver builder verifies
the recorded source commit and its manifest, then produces a local gzip
archive using makepkg. The exact package hash is pinned in desktop_plan.py.
A changed build must be reviewed before updating any pin.

1. Supply the verified generic Arch `glibc-2.44+r95+ga19add984c22-1-x86_64.pkg.tar.zst`
   archive to `python -B scripts/desktop_driver.py --dest DRIVER --glibc ARCHIVE`.
   The script checks its fixed digest and links the client using its generic
   startup objects. It refuses client builds that require a newer CPU.
2. Run `python -B scripts/desktop_companion.py --dest HELPER` as a normal user.
   Place `tmr.pkg.tar.gz` and the two checksum-pinned published integration
   packages named `steam.pkg.tar.zst` and `gamescope.pkg.tar.zst` alongside the
   driver. Use `scripts/package_control_center.py stage --desktop-driver DRIVER_FILE --dest OVERLAY`.
   The overlay contains only project files and cannot be compressed alone.
3. Check the alpha2 AppImage, distribution lock and source archive against
   [the published hashes](evidence/PRE_ALPHA4_PUBLICATION_20261022.json).
   Extract them separately. Run `scripts/prepare_control_center_distribution.py`
   with `--previous` pointing to the extracted alpha2 AppDir, `--sources` to
   the source kit, `--lock` to its distribution lock, `--current` to the new
   overlay AppDir, `--desktop-sources` to the matching kit’s `project` directory
   and `--dest` to a new directory. This retains the verified
   generic x86-64 libraries and notices even on a CPU-optimized build host.
4. Use `scripts/package_control_center.py image` on the prepared AppDir with
   the original alpha2 runtime container, its full SHA-256, epoch 1797877500
   and a trusted local mksquashfs. Check the output manifest and the image
   against the new source lock. The optional `desktop --extract-and-run`
   subcommand stages a launcher without registering it on a live desktop.

Run `make test`, `make test-control-center-ui` and the AppImage flag
`--bundle-desktop-self-test`. The latter runs a real nonprivileged loader
probe and both simulated workflows. The [CachyOS upgrade test](PROJECT_STATE.md)
covered one real restart and reconnect. Clean installations, downloads,
cancellation and removal on both targets still need hardware acceptance.
No publication is authorized.
