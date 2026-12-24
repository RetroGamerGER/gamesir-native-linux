# GameSir G7 Pro desktop setup

[English overview](../README.md#setup) · [Deutsch](../README.de.md#einrichtung) · [Updates](COMPACT_UPDATES.md)

[Control Center alpha23](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/RELEASE_PRE_ALPHA_9.md) includes
`gamesir-native-dkms 0.1.0.alpha3-30` for x86-64 CachyOS and Garuda Linux.
The standard G7 Pro (`109c`), ZZZ (`105e`) and Dragon’s Dogma 2 (`106b`)
share guided stick calibration and four motor controls. The `106b`
paths have been tested with simulated devices. Physical verification is
still needed. Use one 2.4 GHz receiver for the live display.
Kernel drivers can cause freezes, boot failures and data loss.
Use a disposable test system with a recovery path.

Open **Test gyro** and turn the connected controller to see a live cube.
The cube estimates relative rotation from the three gyro axes. The scale is
experimental and the view can drift. **Recenter** resets the view only.
This test requires the native motion sensor and does not change calibration.

## Lokaler Teststand alpha24 mit Treiber -31

Die folgenden Hinweise zur neuen Statusanzeige gelten für den lokalen
Teststand. Die Download- und Installationsanleitung darunter beschreibt
weiterhin die veröffentlichte alpha23. Die lokale alpha24 prüft auch
`-30` als Vorgänger. Schließe Spiele vor dem Öffnen. Bei geprüftem
Vorgänger kann die Systemfreigabe für `-31` direkt erscheinen.

* **Warte auf Controller** — Der Empfänger ist bereit. Schalte den
  Controller ein. Die App prüft die Verbindung selbst.
* **Rückgabe läuft** — Lass den Empfänger eingesteckt. Der Dienst wartet
  nach dem Sitzungsende bis zu 30 Sekunden auf die Rückgabe.
* **Rückgabe fehlgeschlagen** — Die angezeigte Kennung und der Treiber
  gehören zusammen. `106b` oder `109c` mit `xpad` bestätigt keine Rückkehr
  zu `100a`. Wähle **Status prüfen**. Nur wenn die App bei einer gespeicherten
  Pause ausdrücklich dazu auffordert und du den Empfänger eindeutig zuordnen
  kannst, ziehe diesen einen Empfänger ab. Warte auf **Pausiert**. Stecke ihn
  wieder ein und wähle **Fortsetzen**, wenn du spielen möchtest.
* **Pausiert** — Die Pause bleibt auch nach einem Neustart gespeichert.
  Nur **Fortsetzen** hebt sie auf. Der Dienst kann dabei aktiv sein.
* **Empfängerstatus unklar** — Warte auf eine frische Meldung und wähle
  **Status prüfen**. Lösche keine Zustandsdateien. Bleibt die Sperre
  bestehen, prüfe das Dienstprotokoll.

The local alpha24 build reads the [redacted service summary](ALPHA_RUNTIME.md)
from driver `-31`. The app checks file ownership, the running service
process and an age limit of three seconds. Display data can restrict
actions. The privileged helper independently verifies the private service
state before attempting to resume. A saved pause survives restarts.
An expired return can still fail, including when the receiver is bound to
`xpad` under its native product ID. Refreshing status sends no command.

## Bedienung

**Versionshinweis** · [Prüfe die AppImage vor dem ersten Start](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/RELEASE_PRE_ALPHA_9.md#deutsch).
Nur **Updates prüfen** ruft den signierten Katalog ab. Lade die AppImage
alpha23 für Treiber `-30` direkt herunter. Eine vorhandene Version von
`-23` bis `-29` kann installiert bleiben. Schließe ein früher vorbereitetes
Update zuerst ab.
Bei Problemen bleibt der lokale Versionsvergleich verfügbar. Der frühere
Treiber `-20.1` kann nach erfolgreicher Prüfung über **Reparieren** übernommen
werden. Prüfe den Plan vor der Bestätigung. Dieser Wechsel ist auf echter
Hardware noch nicht vollständig getestet.

1. Spiele und Controller-Programme schließen. Die AppImage in der lokalen
   Desktop-Sitzung öffnen. Eine vorhandene Installation wird zunächst nur geprüft.
2. Fehlt der Treiber und sind alle Voraussetzungen erfüllt, erscheint automatisch
   die Systemfreigabe. Der Dialog kann als ausführendes Programm Python anzeigen.
   Das Passwort nur dort eingeben. Die App richtet den Treiber und die
   experimentelle Kalibrierungshilfe ein und schaltet die Vibration für
   das angemeldete Konto frei. Ein Abbruch löst keine
   erneute automatische Abfrage aus.
3. Der Treiber startet künftig auch bei geschlossener App. Bei Bedarf Empfänger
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
   Das Löschen der AppImage allein entfernt keinen Treiber. Ein erneuter
   App-Start nach vollständiger Entfernung bietet die Installation wieder an.

**G7-Pro-Varianten** · Die Standardversion (`109c`), die ZZZ-Edition
(`105e`) und die Dragon’s Dogma 2 Edition (`106b`) bieten dieselbe
Stick-Kalibrierung und vier einzeln wählbare Motoren. Für `106b` stehen
die Prüfung der Motoren und das Speichern der Kalibrierung am echten
Gerät noch aus. Die Installation startet keine Kalibrierung.

**Zusatztasten belegen** zeigt L4, R4, L5 und R5 live an. Bei `106b`
erscheint zusätzlich die vordere M-Taste als M1. Share ist eine eigene
Taste. Mit **Steam-Bibliothek öffnen** ruft die App den registrierten
Steam-Client über die Desktop-Sitzung auf. Dafür werden Steam und `xdg-open` aus `xdg-utils` benötigt. Die App
übergibt nur den Bibliothekslink und startet kein Spiel. Die Zuordnung zum Spiel
erfolgt in Steam Input. Das Update kann eine unterstützte vorhandene
Steam-Integration auf `0.1.0.alpha3-1` aktualisieren. Nach Änderungen an
Steam oder Gamescope einmal ab- und wieder anmelden. Die App beendet keine
Sitzung. Die optionale Gamescope-Anbindung benötigt die passende
CachyOS-Sitzung.

**Gyro testen** zeigt einen Würfel, der sich mit dem Controller dreht.
Die App schätzt die Drehung aus den drei Gyroachsen. Die Skala ist
experimentell und die Ansicht kann mit der Zeit abweichen. **Zentrieren**
setzt nur die Ansicht zurück. Die Kalibrierung bleibt unverändert.
Fehlen Gyrodaten, prüfe, ob der GameSir-Treiber den Bewegungssensor
bereitstellt.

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
Bei einer geprüften Installation von `-23` bis `-29` fragt die App beim
Öffnen einmal automatisch nach der Systemfreigabe für `-30`. Vorher Spiele und
Controller-Programme schließen. Abbrechen beendet diesen Versuch. Beim Update
kalibriert die App keine Sticks und startet den Rechner nicht selbst neu. Wenn
ein Neustart angefordert wird, die Arbeit speichern, neu starten und
die App erneut öffnen. Eine vorhandene Pause bei Bedarf über **Fortsetzen**
beenden. Bei `-30` wird kein automatisches Update angefordert. Unbekannte
oder neuere Treiber bleiben geschützt.

**Der Empfänger kann beim Update eingesteckt bleiben.** Kann der alte
Treiber ihn direkt freigeben, erfolgt das Update sofort. Bei `-23` und
`-24` kann die App **Update vorbereitet** anzeigen, wenn der Dienst einen
Empfänger im Modus `109c` verwaltet oder dessen Zuordnung noch offen ist. Bis zum
Neustart bleibt der bisherige Treiber installiert. Du kannst die App schließen. Beim nächsten
normalen Systemstart installiert die App `-30` vor dem Treiberstart.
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
gerade ausgeschaltet ist. Ab `-27` gibt es denselben Übergabeweg für
`106b`. Die ZZZ-Edition `105e` behält ihren eigenen Rückgabeweg. Während
der Übergabe ist die Verbindung zum Spiel kurz unterbrochen. Der Empfänger
bleibt am selben USB-Anschluss. Schließe vorab Controller-Programme und beende jede Kalibrierung. Bei einem Fehler prüfe
den Status in der App, bevor du es erneut versuchst. Für den ersten Wechsel
von `-23` oder `-24` entscheidet noch die bisherige Version über die Freigabe.

**Beim Neustart des GameSir-Dienstes** kann Treiber `-30` einen einzelnen
Empfänger (`109c` oder `106b`) wieder übernehmen, auch wenn der Controller
gerade aus ist. Dazu muss der Dienst die Sitzung sauber beendet haben
und beim selben Systemstart dieselbe freie USB-Schnittstelle erkennen.
Bei einer früher fehlgeschlagenen Rückgabe bleibt die Sperre bestehen.
Starte in diesem Fall den Rechner neu und prüfe den Status in der App.

**Beim Ausschalten oder Neustarten des Rechners** prüft der Dienst bei
`109c` und `106b`, ob der Treiber die Sitzung für genau diesen Empfänger
beendet hat. Das Gerät kann dabei im nativen Modus bleiben. Für Pausieren
und Deinstallieren muss die Rückgabe des Empfängers oder seine Abwesenheit
bestätigt sein. Eine ausstehende Rückgabe kann Zeit beanspruchen.
[Hilfe bei Problemen](INSTALLATION.md#6-release-ownership-and-recover-safely)

## Build and policy

The graphical session must be an active, local Wayland or X11 desktop.
Gamescope sessions are outside this first profile. Runtime requirements
include glibc 2.44+, system Python 3, systemd, pacman with libalpm.so.16,
pkexec with a graphical authentication agent, and normal Arch package paths.
The AppImage bundles the GUI runtime. The optional desktop launcher uses
the runtime's extract-and-run mode if FUSE is unavailable. The launcher
points at the exact local image path and should be regenerated after a move.

Only an eligible initial inspection may automatically request system
authorization for a fresh installation or a verified upgrade from
revisions `-23` through `-29` to `-30`. Each setup operation runs a single
pkexec worker. Isolated host Python verifies the sealed loader, planner,
ALPM bridge and four pinned archives.
No permanent privileged package installer is registered. The separate scoped
TMR helper `0.1.0.alpha1-5` installs its own Polkit action and a vendor
modprobe option. It never
runs automatically. Changes to package state and controller ownership are
blocked during calibration and after an uncertain lease return. No automatic
firmware writes, calibration replay or forced module unload.

The verified installer adds motor access only after a successful install or
repair, including upgrades from revisions 23 through 29. The authenticated desktop
caller's UID selects a local account. The worker checks the account and dedicated system
group against local files and NSS, appends the single membership with usermod
and verifies that existing memberships survived. An unsuccessful check is
reported separately. No app launch, motor test, pause, integration toggle or
removal enrolls an account. System packages alone still create only the group.
When the current session predates enrollment, an initial socket access denial
may start one short-lived user process with the new group. The motor command
is never retried. The same receiver and instance checks apply in both paths.

SHA-256 pins check consistency with the local build. They do not authenticate
the publisher.
Alpha17 reads the legacy signed catalog on explicit request. Alpha18,
alpha19, alpha21 and alpha23 share a separate public key. An explicit
check reads compact metadata and falls back to a local comparison if
verification fails.
The installer uses only the bundled GameSir packages.
See [compact updates](COMPACT_UPDATES.md) for the transition.

The desktop and authorized worker compare a plan covering session, boot,
kernel, packages, repository metadata, removal candidates and service state.
The package plan is checked again under the ALPM lock. Missing dependencies
and exact matching headers may require network access. Only supported
configured HTTPS repositories with trusted package signatures are used.
There is no automatic database refresh, system upgrade or reboot. Unavailable
matching headers, kernel signing restrictions and unknown package layouts
can block setup. The app preserves unrecognized or newer drivers. It supports
reviewed core revisions 16 through 20, 20.1, 20.2 and 23 through 30.
The automatic upgrade path checks the installed package metadata
and guard files, verifies package integrity and rechecks the plan at
authorization. Declining a request or losing a result never starts a retry.
Damaged or overridden removal guards block changes.

For a managed 109c, the verified -23 and -24 managers can end its session while
still refusing return. Binding xpad to a 109c does not prove a return to
100a. The desktop worker checks the manager under the prepared package lock.
For this case it stages the self-contained, local delta once in the private
`/var/lib/gamesir-native-update-30` directory. The system unit
`gamesir-native-update-30.service` is wanted by multi-user.target and ordered
before gamesir-native.service. It checks a different kernel boot ID, the
snapshot digest, old package and on-disk module, account and distribution.
With the same kernel, the complete inventory and exact plan must still match.
For a different kernel, alpha23 permits only a newer version of the same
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

Revisions 25 through 30 support in-place transfer of managed `109c`
receivers during upgrades. Revisions 27 through 30 also support this for
`106b`. The ZZZ `105e` uses its own same-instance return path.
The worker records the manager PID and USB lifetime tokens under the
package lock. The old manager ends its session, validates the kernel
release and remains paused. After the package operation, the app verifies
the new module, a new paused process and the same free receivers before
resuming. It then verifies new leases for those exact instances. A failed
package operation can restore only a fully stopped, intact original with
unchanged inventory, guards and module build. A mixed installation is
left for explicit repair. Healthy installations need no forced reinstall.

The kernel sources are identical in `-28`, `-29` and `-30`. Neither the
module version `0.1.0.alpha3` nor its source ID identifies the package.
Check `pacman -Q gamesir-native-dkms`. For a live upgrade compare the
loaded `/sys/module/gs_native/srcversion` with `modinfo -F srcversion gs_native`.
The running module and the installed build for this kernel must agree.

On a confirmed shutdown or reboot the service can log `shutdown_quiesced`
after verifying the end of the exact `109c` or `106b` session. It retains
the ownership record and explicitly reports when a return to `100a/xpad`
remains unconfirmed. If a previous return was already blocked and a
different instance of the same model now uses xpad on that port, the
service can report `shutdown_blocked` after confirming the change. It
keeps the lock and exits with an error. Other unresolved cases can still
take the full timeout.

During a systemd stop or restart with one healthy managed `109c` or `106b`,
the service can log `service_detached` and save `restart_detached`. Driver
`-30` waits for the first successful device scan before comparing boot IDs.
Only the same free interface in the same boot can resume this way. Neither
detachment nor shutdown confirms stock return. Pause, explicit release
and uninstall still require verified return or stable absence.

The post-install hook is limited to first installation.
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
from the companion source archive. For a Git build of PRE-ALPHA.9, check
out `3eba7d2c035cf8a09f163e5f7fa28e88ebb37944` with the driver commit
`95808244b15d9a958a9880c9cfbd593daf054723` in its history. The 204 driver
inputs include the original package documentation. Their source archive
at `SOURCE_DATE_EPOCH=1798039167` has SHA-256
`b6be96a2779febb3dd10a60bea87239f745f2fb2d9e4e4c1de0760f07f8fa9cd`.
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
   Rebuild Steam from the companion source kit and use the unchanged
   PRE-ALPHA.3 Gamescope package. Place `tmr.pkg.tar.gz`, `steam.pkg.tar.zst`
   and `gamescope.pkg.tar.zst` alongside the driver.
   Use `scripts/package_control_center.py stage --desktop-driver DRIVER_FILE --dest OVERLAY`.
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
   the original alpha2 runtime container, its full SHA-256, epoch 1798039167
   and a trusted local mksquashfs. Check the output manifest and the image
   against the new source lock. The optional `desktop --extract-and-run`
   subcommand stages a launcher without registering it on a live desktop.

Run `make test`, `make test-control-center-ui` and the AppImage flag
`--bundle-desktop-self-test`. The latter runs a real nonprivileged loader
probe and simulated workflows for both desktop distributions. Simulations
covered upgrades from `-28` and `-29`, the blocked return and the `106b`
restart path.

On CachyOS, alpha23 upgraded `-29` to `-30` with an active standard `109c`
receiver attached, without rebooting. On a separate service restart, the
service stopped in 1.32 seconds. The gap between valid sensor readings
was 2.564 seconds on the same USB device. During a later PC reboot, the
service stopped in 1.28 seconds and started automatically on boot. After
the controller was switched on, all 100 input checks passed. These checks
did not cover a full power-off, fresh installation or removal. See the
[release audit](RELEASE_AUDIT.md) for the scope of PRE-ALPHA.9.

For comparison only, PRE-ALPHA.7 used driver commit
`a7cae5e715d499783c0c1a29aa6fc0f1de55c4fd` and 203 source inputs. Their
archive at `SOURCE_DATE_EPOCH=1798012800` had SHA-256
`67fd194dfe48c60fad167ed14defcb568186b9c28baf91d4b6ab90f807ee414f`.
The alpha19 image epoch was 1798015800.
