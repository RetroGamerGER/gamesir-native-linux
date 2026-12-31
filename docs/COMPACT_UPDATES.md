# Updates for the compact Control Center

[Deutsch](#deutsch) · [Back to the project](../README.md)

## Which update do I need?

**Already using alpha25, alpha26, alpha27, alpha28, alpha31, alpha32, alpha33, alpha37 or alpha46?** Open GameSir as usual.
You can go straight to alpha47. By default the app checks the signed
GitHub catalog at startup, downloads the new version, verifies it and
opens it. You can cancel the download. Under **Check for updates** you
can update manually or turn off **Update automatically at startup**.

**First installation or an AppImage older than alpha25?** Download and verify
[alpha47 for ALPHA.4](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/RELEASE_ALPHA_4.md#english)
once. Save the original file in `~/Applications` and point your GameSir
menu entry at it. Leave your current driver installed. Earlier versions,
including the alpha24 test build, require this manual step.

**Why do I see two AppImages?** ALPHA.4 is one release. For manual
downloads choose `GameSir-Control-Center-ALPHA-0.1.0.alpha47-x86_64.AppImage`.
Automatic updates use the identical `PRE-ALPHA` file. Both have the same
SHA-256 checksum. The older technical tag is required by existing updaters.
A healthy `-44` driver can stay installed.

**Using Steam Input?** Accept the update to the existing [Steam integration](STEAM_INTEGRATION.md).
If there is no prompt, look under **Manage driver → Repair**. Sign out
and back in or restart the Gamescope session to load the new layout.
The integration stays off if you have not enabled it.

### What happens to my menu shortcut?

After the verified app starts and confirms the handoff, the existing
GameSir menu entry opens the current version directly at
`~/Applications/GameSir-Control-Center.AppImage`. The update folder keeps
the last working version as a backup. If you update from alpha32,
you keep alpha32. If you skip straight from alpha25 to alpha47, you keep alpha25.

This works with an existing `gamesir-control-center.desktop` in
`~/.local/share/applications` that launches a verified original GameSir
AppImage in `~/Applications`. Keep the release filename or the fixed
filename above. The app preserves the shortcut’s name and icon.
Alpha47 updates recognized project comments to ALPHA and keeps custom text. It
does not create a new menu entry or overwrite an unrelated file at the
destination.

Portable setups, custom commands, unknown files and symbolic links stay
untouched. In these cases the original launcher can remain alongside
the current and previous downloads. The app does not search other
folders for copies.

A cancelled download or failed launch leaves the old starter in place.
An interrupted menu change can temporarily leave extra copies. Reopen
GameSir after freeing space or restoring access so it can retry a
recorded change. You can open the installed version offline. No background
service checks for updates while the app is closed. Linux loads the
installed driver independently of the app.

### Driver included with alpha47

**G7 Pro 8K** · The app update and the driver update are separate.
When the app detects an 8K, it skips automatic driver installation.
Use XInput, then open **Driver & G7 Pro** for setup. To upgrade an older
driver choose **Manage driver** → **Repair**. The app can also request
USB access. [8K setup and limits](G7_PRO_8K.md)

**Standard G7 Pro** · The profile permission lets other programs running
as your user change supported [controller settings](G7_PRO_SETTINGS.md).

Close games and controller tools. Finish any previously scheduled driver
update first. Leave the receiver plugged in. Only the driver bundled with
the running AppImage can be installed. Review the system password prompt
before approving changes. A saved pause stays in effect. You decide when
to reboot if required.

| Your starting point | What to do |
| --- | --- |
| Driver `-25` through `-43` | Open alpha47. A verified installation can prompt for `-44` automatically. The connection may drop briefly during the transfer. |
| A verified development installation of `-23` or `-24` | Alpha47 requests permission to install `-44`. With the receiver attached, the update may finish at the next normal boot. |
| The public driver `0.1.0.alpha3-20.1` | If alpha47 offers **Repair**, review the changes before accepting. A complete upgrade on hardware remains unverified. |
| The public alpha2 app | Its package list expired on 21 November 2026. Preserve a working installation. Download alpha47 once to switch update keys. |
| Driver `-44` | A healthy installation needs no driver update. Use alpha47 to test inputs, repair or uninstall. |

If the app shows a direct handoff to `109c/xpad` or `106b/xpad`, choose
**Resume** before a driver update or repair. When updating from `-35` through `-43`,
alpha47 verifies the handoff and leaves the update pending. Choose
**Repair** or reopen the app to update. To uninstall on those models
wait for **Xbox mode confirmed** (`100a/xpad`) or unplug only that receiver
and wait for **Receiver removed**.

The upgrade also replaces an older supported calibration helper and updates
an eligible Steam integration if installed. Sign out and back in to use
the updated Steam mapping. [Receiver handover and recovery](DESKTOP_SETUP.md)

Alpha2 cannot learn a new trusted key from an online message. Never
change the clock, bypass the signature check or install a key from an issue
comment. Follow the [download verification instructions](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/RELEASE_ALPHA_4.md#english)
before starting alpha47.

## Deutsch

[Zurück zur deutschen Übersicht](../README.de.md)

**Du nutzt alpha25, alpha26, alpha27, alpha28, alpha31, alpha32, alpha33, alpha37 oder alpha46?** Öffne GameSir wie gewohnt.
Du kannst direkt zu alpha47 wechseln. Standardmäßig prüft die App beim
Start den signierten GitHub-Katalog, lädt die neue Version herunter,
prüft sie und öffnet sie. Du kannst den Download abbrechen. Unter
**Updates prüfen** kannst du das Update auch manuell starten oder
**Beim Start automatisch aktualisieren** abschalten.

**Du installierst zum ersten Mal oder nutzt eine ältere AppImage als alpha25?**
Lade [alpha47 für ALPHA.4](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/RELEASE_ALPHA_4.md#deutsch)
einmal selbst herunter und prüfe die Datei. Lege sie in `~/Applications`
ab und passe deinen GameSir-Menüeintrag an. Lass den bisherigen Treiber
installiert. Ältere Versionen einschließlich der Testversion alpha24
brauchen diesen manuellen Schritt.

**Warum gibt es zwei AppImages?** ALPHA.4 ist eine einzige Veröffentlichung.
Wähle für den manuellen Download `GameSir-Control-Center-ALPHA-0.1.0.alpha47-x86_64.AppImage`.
Für automatische Updates liegt dieselbe Datei mit `PRE-ALPHA` im Namen
bereit. Die SHA-256-Prüfsummen sind identisch. Ältere Updater benötigen
den bisherigen technischen Tag. Ein intakter Treiber `-44` kann installiert bleiben.

**Du nutzt Steam Input?** Bestätige das Update der vorhandenen
[Steam-Integration](STEAM_INTEGRATION.md). Falls kein Dialog erscheint,
prüfe **Treiber verwalten → Reparieren**. Melde dich anschließend ab
und wieder an oder starte die Gamescope-Sitzung neu. Eine deaktivierte
Integration bleibt ausgeschaltet.

### Was passiert mit meinem Menüeintrag?

Sobald die geprüfte App erfolgreich startet und die Übergabe bestätigt
ist, öffnet das Anwendungsmenü die aktuelle Version direkt über
`~/Applications/GameSir-Control-Center.AppImage`. Im Update-Ordner bleibt
eine funktionierende Vorgängerversion. Bei einem Update von alpha32
behältst du alpha32. Beim direkten Wechsel von alpha25 auf
alpha47 bleibt alpha25 erhalten.

Die App erkennt den vorhandenen Menüeintrag `gamesir-control-center.desktop`
in `~/.local/share/applications`, wenn er eine überprüfbare Originaldatei
in `~/Applications` startet. Behalte den Dateinamen aus dem Download
oder den festen Namen oben. Name und Symbol im Menü bleiben erhalten.
Alpha47 stellt bekannte Standardkommentare auf ALPHA um und behält eigene Texte.
Die App legt keinen neuen Menüeintrag an und überschreibt keine fremde
Datei am Ziel.

Portable Installationen, eigene Startbefehle, unbekannte Dateien und
symbolische Verknüpfungen bleiben unangetastet. Dann kann neben den
beiden Downloads noch der ursprüngliche Starter vorhanden sein. Die App
durchsucht keine anderen Ordner nach Kopien.

Wenn du den Download abbrichst oder die neue App nicht startet, bleibt
der bisherige Starter erhalten. Nach einer unterbrochenen Umstellung
können vorübergehend mehr Dateien vorhanden sein. Sobald wieder Platz
oder Schreibzugriff verfügbar ist, öffne GameSir erneut. Die App kann
eine vorgemerkte Umstellung dann zu Ende führen. Du kannst die installierte
Version auch offline öffnen. Bei geschlossener App läuft keine Suche im
Hintergrund. Linux lädt den installierten Treiber selbstständig.

### Treiber in alpha47

**G7 Pro 8K** · Bei erkanntem 8K aktualisiert die AppImage sich selbst.
Die automatische Treiberinstallation entfällt in dieser Ansicht. Nutze
XInput und öffne **Treiber & G7 Pro** zur Einrichtung. Für das Update
eines älteren Treibers wähle **Treiber verwalten** → **Reparieren**.
Der USB-Zugriff kann eine eigene Bestätigung erfordern.
[Einrichtung und Grenzen des 8K](G7_PRO_8K.md)

**Normaler G7 Pro** · Die Profilberechtigung erlaubt auch anderen
Programmen deines Kontos, unterstützte
[Controller-Einstellungen](G7_PRO_SETTINGS.md) zu ändern.

Schließe Spiele und Controller-Programme. Beende ein bereits vorbereitetes
Update vor dem nächsten Wechsel. Lass den Empfänger eingesteckt. Die App
installiert ausschließlich den mitgelieferten Treiber. Prüfe die
Systemabfrage vor der Bestätigung. Eine gespeicherte Pause bleibt
erhalten. Einen eventuell nötigen Neustart führst du selbst durch.

- **Treiber `-25` bis `-43`** · Bei einer geprüften Installation kann
  alpha47 automatisch die Systemfreigabe für `-44` anfordern. Bei der
  Übergabe kann die Verbindung kurz aussetzen.
- **Lokale `-23` und `-24`** · Nach erfolgreicher Prüfung erscheint die
  Systemabfrage für `-44` automatisch. Bei **Update vorbereitet** wird
  der Wechsel beim nächsten normalen Systemstart abgeschlossen.
- **Öffentliche `-20.1`** · Wird **Reparieren** angeboten, prüfe die Änderungen
  vor der Bestätigung. Der vollständige Wechsel am Gerät steht noch aus.
- **Öffentliche alpha2** · Die Paketliste ist seit dem 21. November 2026
  abgelaufen. Eine funktionierende Installation kann bleiben. Lade alpha47
  direkt herunter. Die alte App kennt den neuen Schlüssel nicht.
- **Treiber `-44`** · Eine intakte Installation benötigt kein Treiberupdate.
  Verwende alpha47 zum Testen, Reparieren und Deinstallieren.

Bei direkter Übergabe an `109c/xpad` oder `106b/xpad` wähle vor einem
Treiberupdate oder einer Reparatur **Fortsetzen**. Wenn du noch `-35` bis `-43`
verwendest, prüft alpha47 die Verbindung und lässt das Update offen.
Wähle danach **Reparieren** oder öffne die App erneut. Für die Deinstallation
warte bei diesen Modellen auf **Xbox-Modus bestätigt** (`100a/xpad`) oder
ziehe nur diesen Empfänger ab und warte auf **Empfänger entfernt**.

Die App ersetzt eine unterstützte ältere Kalibrierungshilfe und aktualisiert
eine vorhandene passende Steam-Integration. Melde dich für die neue
Steam-Belegung einmal ab und wieder an. [Hilfe beim Update](DESKTOP_SETUP.md#bedienung)

Bitte ändere bei einer abgelaufenen Paketliste weder die Systemzeit noch
die Prüfung der Signatur. Den öffentlichen Schlüssel brauchst du nicht
selbst zu installieren.

## Maintainer notes

The compact policy in `packaging/control-center/compact-signing-policy.json`
pins a single Ed25519 public key. Its SHA-256 identifier is
`8e636f45c6384da13039ff5a0df8fc2576a5935974331a122ae731995b067b80`.
The minimum revision remains **5** in alpha18, alpha19, alpha21, alpha23,
alpha25, alpha26, alpha27, alpha28, alpha31, alpha32, alpha33, alpha37, alpha46 and alpha47. [Revision 18](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/updates/compact.json)
pairs `v0.1.0-pre-alpha.19` with Control Center `0.1.0.alpha47` and driver
`0.1.0.alpha3-44`. It expires on **30 January 2027 at 13:41:32 UTC**.
A cached revision may remain valid as history after expiry. It cannot
authorize a new activation.

Alpha18, alpha19, alpha21 and alpha23 can report the update. Alpha25,
alpha26, alpha27, alpha28, alpha31, alpha32, alpha33, alpha37 and alpha46 can also download and launch alpha47.
Alpha47 recognizes this release as current.

Revision 18 binds the compatibility filename
`GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha47-x86_64.AppImage` and the
`PRE-ALPHA` source archive. The manual ALPHA download is a byte-for-byte
copy. The updater continues to use the signed filename and tag. Neither
the filename nor the display label alone proves authenticity.

The legacy `release-signing-policy.json` and `updates/pre-alpha.json` in the
repository remain available for historical verification. They are excluded from the compact app's
update settings. Existing helpers and installed systems retain their policy.

In alpha18 through alpha24 only **Check for updates** requests the fixed `main/updates/compact.json`
endpoint. Redirects, a legacy envelope, unsigned JSON and untrusted keys
are refused. A trusted response is cached in the desktop preferences
and reverified before comparing revisions. This protects the advisory
check against older responses while that local history is available.
In those versions no response can select a package, change trusted keys or trigger installation.

Starting with alpha25 the regular desktop startup also requests
that fixed metadata endpoint by default. Import, demo, bundle tests,
calibration-only mode and the privileged helper perform no such check.
Each candidate must have a valid signature, release window, newer app
version, matching repository, tag, canonical filename and compatible
driver version. The updater generates the release URL locally. It only
follows constrained GitHub asset redirects over HTTPS. It verifies
size and SHA-256 while streaming and checks the private file again.

The per-user store is `~/.local/share/GameSirNativeLinux/ControlCenter/updates`.
It holds content-addressed AppImages, signed history and a distinct receipt
for the last activated version. Through alpha27 the original starter and menu entry remain
unchanged. A fresh signed catalog is required for a new activation. For
offline reuse the installed receipt is verified as history and the bytes
are checked again. Catalog expiry does not uninstall a working version.
Removing this directory while the app is closed also removes local update
history and managed images. It does not remove the driver.

From alpha27 the app stores a copy of the signed catalog per managed download as
`download-<sha256>.json`. These receipts are solely evidence for cleanup.
They cannot authorize a launch, installation or downgrade. Cleanup checks
the signature, release order, file identity, permissions and contents
inside the locked private directory. The receipt from the preceding installation
identifies the last working version.
When alpha25, alpha26 or alpha27 starts alpha47, the new app reads that
receipt before signalling readiness and checks the new one under the lock
after ACK.
An offline reopen or a fallback after a failed handoff does not rotate
the pair. Cleanup errors do not reverse activation. The handoff confirms
the app and embedded payload before the separate driver authorization.

From alpha28 the app only migrates an existing user entry at
`~/.local/share/applications/gamesir-control-center.desktop`. It accepts a
direct command or the two fixed project launch forms. The desktop ID,
icon and unrelated fields survive the first path change. A stable path
then needs only a verified file replacement. Preserve the signed launcher
catalogs from revision 9 onward when packaging later versions. Archived
receipts identify original files and cannot authorize new downloads.
The child handles older starters after acknowledgement. A parent running
alpha28 or later can perform the change itself with a previous installed receipt.
A private, per-image marker allows retries after a partial switch.
Verify the predecessor before publishing, sync the new file and menu,
and recheck identities before retiring the original and the extra copy.
The remaining predecessor is a recovery copy. Its presence does not
authorize a downgrade.

The new process must load the GUI and verify its embedded payload. It reports
its release identity and driver digest before the previous process confirms
the handoff. Until then it cannot begin desktop setup. The original package
and authorization checks still apply to the bundled driver. Neither a URL nor
a standalone package from the catalog is passed to the privileged worker.

`scripts/prepare_compact_catalog.py` creates a canonical unsigned
`.payload.json` file outside the app. It binds repository, release tag,
source commit, validity window and the names, sizes and SHA-256 digests of
the AppImage, bundled driver package and corresponding source archive.
Use `--verify` for a local file comparison. This check is separate from
the signature check. Never put the unsigned file at the production URL.

The [signed compact catalog](https://github.com/RetroGamerGER/gamesir-native-linux/blob/89dd12e04ee5ef4d5e65402858fbc2a002a2cf67/updates/compact.json) started with revision
5 for PRE-ALPHA.6. That revision expires on 20 January 2027 at 18:33:57 UTC.
[Revision 6](https://github.com/RetroGamerGER/gamesir-native-linux/blob/41b4e6daa7de87391157303a12aad0ce0a0b7b40/updates/compact.json) covers PRE-ALPHA.7, Control Center
alpha19 and driver `-26`. It expires on **22 January 2027 at 09:00:12 UTC**.
Alpha18 and alpha19 accepted revision 6 with revision 5 cached.

[Revision 7](https://github.com/RetroGamerGER/gamesir-native-linux/blob/4a967d89026433f3594d833371e247c363f4d2fd/updates/compact.json)
covers PRE-ALPHA.8, alpha21 and driver `-28`. It expires on
22 January 2027 at 11:01:40 UTC.

[Revision 8](https://github.com/RetroGamerGER/gamesir-native-linux/blob/6bfc893d33b094fad0e87c155561c1946c888fde/updates/compact.json)
covers PRE-ALPHA.9, alpha23 and driver `-30`. It expires on
22 January 2027 at 15:32:53 UTC. The four packaged clients accepted
it with revisions 5, 6 and 7 cached.

[Revision 9](https://github.com/RetroGamerGER/gamesir-native-linux/blob/3b3845bc318014964f738913f81279382d278985/updates/compact.json)
covers PRE-ALPHA.10, alpha25 and driver `-31`. It expires on
23 January 2027 at 07:35:00 UTC. Alpha25 introduced automatic AppImage
downloads and activation at startup.

[Revision 10](https://github.com/RetroGamerGER/gamesir-native-linux/blob/d46fdbc7d95faa7d22c219a613f9d7865e2237bc/updates/compact.json)
covers PRE-ALPHA.11, alpha26 and driver `-32`. It expires on
23 January 2027 at 08:23:31 UTC. In offline tests, all six packaged
clients accepted revision 10 with an empty cache and with each of
revisions 5 through 9 cached. They also rejected rollback attempts.
The checks used simulated devices and made no system changes.

[Revision 11](https://github.com/RetroGamerGER/gamesir-native-linux/blob/691edb6c20f42d72f1a7d9bb7ddbb98ef18b0d79/updates/compact.json)
covers PRE-ALPHA.12, alpha27 and driver `-32`. It expires on
23 January 2027 at 09:57:14 UTC. Alpha27 introduced verified cleanup
inside the private download folder and kept the original starter.

[Revision 12](https://github.com/RetroGamerGER/gamesir-native-linux/blob/003e3dd384a9c4fb3572512abd5a37e559f9566f/updates/compact.json)
covers PRE-ALPHA.13, alpha28 and driver `-32`. It expires on
23 January 2027 at 11:21:59 UTC. Alpha28 introduced migration of
supported GameSir menu shortcuts after a verified update.

[Revision 13](https://github.com/RetroGamerGER/gamesir-native-linux/blob/7c6517cbc1c46863b3174c0a0ada57d8ff482a46/updates/compact.json)
covers PRE-ALPHA.14, alpha31 and driver `-35`. It expires on
23 January 2027 at 14:55:33 UTC. Alpha31 introduced direct handoff
to `xpad` when pausing on `109c` and `106b`.

[Revision 14](https://github.com/RetroGamerGER/gamesir-native-linux/blob/42796ea7c963564969d83ee663a498d9c631cf56/updates/compact.json)
covers PRE-ALPHA.15, alpha32 and driver `-36`. It expires on
23 January 2027 at 17:37:30 UTC. This driver addressed shutdown delays
after an interrupted suspend.

[Revision 15](https://github.com/RetroGamerGER/gamesir-native-linux/blob/0e6f798310643444776948ce2c251f258244b687/updates/compact.json)
covers ALPHA.1, alpha33 and driver `-37`. It expires on
24 January 2027 at 15:12:47 UTC. The public ALPHA name and the earlier
PRE-ALPHA filename refer to the same executable.

[Revision 16](https://github.com/RetroGamerGER/gamesir-native-linux/blob/58cedcddb08f538734490fdd0c3bc15800759f96/updates/compact.json)
covers ALPHA.2, alpha37 and driver `-38`. It expires on
27 January 2027 at 21:09:16 UTC. Its historical receipt is bundled in
alpha46 so a verified alpha37 menu launcher can be identified offline.

[Revision 17](https://github.com/RetroGamerGER/gamesir-native-linux/blob/67e9836789694378a0463297401e9b872a90c48c/updates/compact.json)
covers ALPHA.3, the corrected alpha46 and driver `-44`. It expires on
29 January 2027 at 20:34:17 UTC. Alpha47 includes this signed receipt
so it can identify a verified alpha46 menu launcher offline.

For a renewal after revision 18 use revision 19 or later. An explicit
request from the project owner to publish a specific release authorizes
exactly one local signature for that release's reviewed compact catalog.
No separate signature prompt is needed for that operation. A build or
test alone grants no signing permission. Keep the private key and
passphrase outside the repository and release artifacts.

Use the compact key and the existing Ed25519
envelope over the project domain and exact payload bytes. The strictly
validated `compact` channel has a distinct payload format. Verify the
signed response using the packaged clients before deploying it. Expired
drafts need fresh review. After a signature, never
reuse its revision for changed bytes. Authenticate the first AppImage
download separately.

[Legacy catalog format and maintenance history](CONTROL_CENTER_RELEASE_UPDATES.md)
