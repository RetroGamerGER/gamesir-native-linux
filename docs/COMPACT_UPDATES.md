# Updates for the compact Control Center

[Deutsch](#deutsch) · [Back to the project](../README.md)

## Which update do I need?

**Already using alpha25 or alpha26?** Keep your starter. Open it to download, verify
and start alpha27 from the signed GitHub catalog. If you disabled automatic
updates, select **Check for updates**. You can cancel the download.
Alpha27 uses the same process for future releases. The **Update automatically
at startup** setting is under **Check for updates**.

**First installation or an AppImage older than alpha25?** Download and verify
[alpha27 for PRE-ALPHA.12](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/RELEASE_PRE_ALPHA_12.md#english)
once. Point your application menu entry at that file. Keep your current
driver installed. Earlier versions, including the alpha24 test build,
cannot perform this first AppImage update automatically.

The original file stays in place. The last successfully activated version
can start offline after local verification. No background service checks
for updates while the app is closed. Linux loads the installed driver
independently of the app.

Starting with alpha27, the app cleans up its own update folder only after
the new version starts successfully. It keeps the active download, the
last working download before it and the original starter.
Failed or cancelled updates do not retire a working copy. A verified
candidate that failed to start can be reused or removed after a later
successful upgrade. Files without verifiable download records are left alone.

### Local alpha28 preview

After a verified update starts and the handoff succeeds, the application
menu opens the current version directly at
`~/Applications/GameSir-Control-Center.AppImage`. The update folder keeps
one working predecessor. For example, when alpha26 has already started
alpha27 successfully, moving to alpha28 keeps alpha27. A direct update
from alpha26 keeps alpha26 instead.

This works for the existing GameSir menu entry and a verified original
AppImage in `~/Applications`. Portable setups, custom commands, unknown
files and links are left alone. An interrupted migration can temporarily
leave extra files. Reopen GameSir after freeing space or restoring access
so it can retry a recorded migration. Driver `-32` stays the same.

### Driver included with alpha27

Close games and controller tools. Finish any previously scheduled driver
update first. Leave the receiver plugged in. Only the driver bundled with
the running AppImage can be installed. Review the system password prompt
before approving changes. A saved pause stays in effect. You decide when
to reboot if required.

| Your starting point | What to do |
| --- | --- |
| Driver `-25` through `-31` | Open alpha27. A verified installation can prompt for `-32` automatically. The connection may drop briefly during the transfer. |
| A verified development installation of `-23` or `-24` | Alpha27 requests permission to install `-32`. With the receiver attached, the update may finish at the next normal boot. |
| The public driver `0.1.0.alpha3-20.1` | If alpha27 offers **Repair**, review the changes before accepting. A complete upgrade on hardware remains unverified. |
| The public alpha2 app | Its package list expired on 21 November 2026. Preserve a working installation. Download alpha27 once to switch update keys. |
| Driver `-32` | Alpha27 includes the same driver as alpha26. A healthy installation needs no driver update. Use alpha27 to test inputs, repair or uninstall. Alpha25 and earlier treat this driver as newer than their own. |

The upgrade also replaces an older supported calibration helper and updates
an eligible Steam integration if installed. Sign out and back in to use
the updated Steam mapping. [Receiver handover and recovery](DESKTOP_SETUP.md)

Alpha2 cannot learn a new trusted key from an online message. Never
change the clock, bypass the signature check or install a key from an issue
comment. Follow the [download verification instructions](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/RELEASE_PRE_ALPHA_12.md#english)
before starting alpha27.

## Deutsch

[Zurück zur deutschen Übersicht](../README.de.md)

**Du nutzt bereits alpha25 oder alpha26?** Behalte deinen Starter. Beim Öffnen prüft er
den signierten GitHub-Katalog, lädt alpha27, prüft die Datei und startet
sie in deinem Benutzerkonto. Du kannst den Download abbrechen. Wenn du
die Automatik ausgeschaltet hast, wähle **Updates prüfen**. Dort findest
du auch die Option **Beim Start automatisch aktualisieren**. Alpha27
übernimmt künftige Updates auf demselben Weg.

**Du installierst zum ersten Mal oder nutzt eine ältere AppImage als alpha25?**
Lade [alpha27 für PRE-ALPHA.12](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/RELEASE_PRE_ALPHA_12.md#deutsch)
einmal direkt herunter und prüfe die Datei. Lass den bisherigen Treiber
installiert. Ändere den Eintrag im Anwendungsmenü so, dass er alpha27
öffnet. Ältere Versionen einschließlich der Testversion alpha24
beherrschen diesen ersten automatischen AppImage-Wechsel noch nicht.

Die ursprüngliche Datei bleibt unverändert. Offline kann die zuletzt
erfolgreich übernommene Version nach einer lokalen Prüfung starten. Bei
geschlossener App läuft keine Suche im Hintergrund. Linux lädt den
installierten Treiber selbstständig.

Ab alpha27 räumt die App ihren eigenen Update-Ordner erst auf, wenn die
neue Version erfolgreich gestartet ist. Der aktuelle Download, sein letzter
funktionierender Vorgänger und die ursprüngliche Starterdatei bleiben
erhalten. Bei einem Fehler oder Abbruch wird keine
funktionierende Version entfernt. Ein vollständig geladener, aber nicht
gestarteter Download kann beim nächsten Versuch wiederverwendet oder
nach einem späteren erfolgreichen Update entfernt werden. Dateien ohne
prüfbaren Downloadbeleg bleiben erhalten.

### Lokale Vorschau auf alpha28

Sobald die geprüfte neue Version erfolgreich gestartet und die Übergabe
bestätigt ist, öffnet das Anwendungsmenü die aktuelle App direkt über
`~/Applications/GameSir-Control-Center.AppImage`. Im Update-Ordner bleibt
eine funktionierende Vorgängerversion. Hat der Starter alpha26 schon
alpha27 erfolgreich aktiviert, bleibt beim Wechsel auf alpha28 die
alpha27 erhalten. Beim direkten Wechsel von alpha26 bleibt die alpha26.

Das gilt für den vorhandenen GameSir-Menüeintrag mit einer überprüfbaren
Originaldatei in `~/Applications`. Portable Installationen, eigene
Startbefehle, unbekannte Dateien und Verknüpfungen bleiben unangetastet.
Nach einer Unterbrechung können vorübergehend mehr Dateien vorhanden
sein. Sobald wieder Platz oder Schreibzugriff verfügbar ist, öffne
GameSir erneut. Die App kann eine vorgemerkte Umstellung dann zu Ende
führen. Der Treiber bleibt bei `-32`.

### Treiber in alpha27

Schließe Spiele und Controller-Programme. Beende ein bereits vorbereitetes
Update vor dem nächsten Wechsel. Lass den Empfänger eingesteckt. Die App
installiert ausschließlich den mitgelieferten Treiber. Prüfe die
Systemabfrage vor der Bestätigung. Eine gespeicherte Pause bleibt
erhalten. Einen eventuell nötigen Neustart führst du selbst durch.

- **Treiber `-25` bis `-31`** · Bei einer geprüften Installation kann
  alpha27 automatisch die Systemfreigabe für `-32` anfordern. Bei der
  Übergabe kann die Verbindung kurz aussetzen.
- **Lokale `-23` und `-24`** · Nach erfolgreicher Prüfung erscheint die
  Systemabfrage für `-32` automatisch. Bei **Update vorbereitet** wird
  der Wechsel beim nächsten normalen Systemstart abgeschlossen.
- **Öffentliche `-20.1`** · Wird **Reparieren** angeboten, prüfe die Änderungen
  vor der Bestätigung. Der vollständige Wechsel am Gerät steht noch aus.
- **Öffentliche alpha2** · Die Paketliste ist seit dem 21. November 2026
  abgelaufen. Eine funktionierende Installation kann bleiben. Lade alpha27
  direkt herunter. Die alte App kennt den neuen Schlüssel nicht.
- **Treiber `-32`** · Alpha27 enthält denselben Treiber wie alpha26.
  Eine intakte Installation benötigt kein Treiberupdate. Verwende alpha27
  zum Testen, Reparieren und Deinstallieren. Für alpha25 und ältere
  AppImages ist der Treiber zu neu.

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
alpha25, alpha26 and alpha27. [Revision 11](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/updates/compact.json)
pairs `v0.1.0-pre-alpha.12` with Control Center `0.1.0.alpha27` and driver
`0.1.0.alpha3-32`. It expires on **23 January 2027 at 09:57:14 UTC**.
A cached revision may remain valid as history after expiry. It cannot
authorize a new activation.

Alpha18, alpha19, alpha21 and alpha23 can report the update. Alpha25 and
alpha26 can also download and launch alpha27. Alpha27 recognizes this
release as current.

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

Alpha27 stores a copy of the signed catalog per managed download as
`download-<sha256>.json`. These receipts are solely evidence for cleanup.
They cannot authorize a launch, installation or downgrade. Cleanup checks
the signature, release order, file identity, permissions and contents
inside the locked private directory. The previous installed receipt,
not the latest fetched catalog, identifies the working predecessor.
For alpha25 and alpha26 starters, the child reads that receipt before
signalling readiness and checks the new one under the lock after ACK.
An offline reopen or a fallback after a failed handoff does not rotate
the pair. Cleanup errors do not reverse activation. The handoff confirms
the app and embedded payload before the separate driver authorization.

The alpha28 preview only migrates an existing user entry at
`~/.local/share/applications/gamesir-control-center.desktop`. It accepts a
direct command or the two fixed project launch forms. The desktop ID,
icon and unrelated fields survive the first path change. A stable path
then needs only a verified file replacement. Preserve the signed launcher
catalogs from revision 9 onward when packaging later versions. Archived
receipts identify original files and cannot authorize new downloads.
The child handles older starters after acknowledgement. An alpha28 parent
can perform the change itself when it has a previous installed receipt.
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

For a renewal after revision 11 use revision 12 or later. An explicit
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
