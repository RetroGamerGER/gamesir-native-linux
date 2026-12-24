# Updates for the compact Control Center

[Deutsch](#deutsch) · [Back to the project](../README.md)

## Which update do I need?

**Switching from alpha23 or an earlier AppImage?** Download and verify
[alpha25 for PRE-ALPHA.10](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/RELEASE_PRE_ALPHA_10.md#english)
once. Point your application menu entry at that file. Keep your current
driver installed. Earlier versions, including the alpha24 test build,
cannot perform this first AppImage update automatically.

**Already using alpha25?** Keep the same starter. On each regular launch
it checks the signed GitHub catalog by default. When a newer release is
available, the app downloads, verifies and starts it under your account.
You can cancel during the download. Under **Check for updates** you can
disable **Update automatically at startup**. Checking manually can still
download and start a verified newer release.

The original file stays in place. The last successfully activated version
can start offline after local verification. No background service checks
for updates while the app is closed. Linux loads the installed driver
independently of the app.

### Driver included with alpha25

Close games and controller tools. Finish any previously scheduled driver
update first. Leave the receiver plugged in. Only the driver bundled with
the running AppImage can be installed. Review the system password prompt
before approving changes. A saved pause stays in effect. You decide when
to reboot if required.

| Your starting point | What to do |
| --- | --- |
| Driver `-25` through `-30` | Open alpha25. A verified installation can prompt for `-31` automatically. The connection may drop briefly during the transfer. |
| A verified development installation of `-23` or `-24` | Alpha25 requests permission to install `-31`. With the receiver attached, the update may finish at the next normal boot. |
| The public driver `0.1.0.alpha3-20.1` | If alpha25 offers **Repair**, review the changes before accepting. A complete upgrade on hardware remains unverified. |
| The public alpha2 app | Its package list expired on 21 November 2026. Preserve a working installation. Download alpha25 once to switch update keys. |
| Driver `-31` | A healthy installation needs no driver update. Use alpha25 to test inputs, repair or uninstall. Earlier public AppImages treat this driver as newer than their own. |

The upgrade also replaces an older supported calibration helper and updates
an eligible Steam integration if installed. Sign out and back in to use
the updated Steam mapping. [Receiver handover and recovery](DESKTOP_SETUP.md)

Alpha2 cannot learn a new trusted key from an online message. Never
change the clock, bypass the signature check or install a key from an issue
comment. Follow the [download verification instructions](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/RELEASE_PRE_ALPHA_10.md#english)
before starting alpha25.

## Deutsch

[Zurück zur deutschen Übersicht](../README.de.md)

**Du nutzt alpha23 oder eine ältere AppImage?** Lade
[alpha25 für PRE-ALPHA.10](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/RELEASE_PRE_ALPHA_10.md#deutsch)
einmal direkt herunter und prüfe die Datei. Lass den bisherigen Treiber
installiert. Ändere den Eintrag im Anwendungsmenü so, dass er alpha25
öffnet. Ältere Versionen einschließlich der Testversion alpha24
beherrschen diesen ersten automatischen AppImage-Wechsel noch nicht.

**Du nutzt bereits alpha25?** Behalte den Starter. Beim Öffnen prüft die
App standardmäßig den signierten GitHub-Katalog. Eine neuere Version lädt,
prüft und startet sie automatisch in deinem Benutzerkonto. Du kannst den
Download abbrechen. Unter **Updates prüfen** kannst du **Beim Start
automatisch aktualisieren** abschalten. Eine manuelle Prüfung kann
weiterhin eine neue Version laden und starten.

Die ursprüngliche Datei bleibt unverändert. Offline kann die zuletzt
erfolgreich übernommene Version nach einer lokalen Prüfung starten. Bei
geschlossener App läuft keine Suche im Hintergrund. Linux lädt den
installierten Treiber selbstständig.

### Treiber in alpha25

Schließe Spiele und Controller-Programme. Beende ein bereits vorbereitetes
Update vor dem nächsten Wechsel. Lass den Empfänger eingesteckt. Die App
installiert ausschließlich den mitgelieferten Treiber. Prüfe die
Systemabfrage vor der Bestätigung. Eine gespeicherte Pause bleibt
erhalten. Einen eventuell nötigen Neustart führst du selbst durch.

- **Treiber `-25` bis `-30`** · Bei einer geprüften Installation kann
  alpha25 automatisch die Systemfreigabe für `-31` anfordern. Bei der
  Übergabe kann die Verbindung kurz aussetzen.
- **Lokale `-23` und `-24`** · Nach erfolgreicher Prüfung erscheint die
  Systemabfrage für `-31` automatisch. Bei **Update vorbereitet** wird
  der Wechsel beim nächsten normalen Systemstart abgeschlossen.
- **Öffentliche `-20.1`** · Wird **Reparieren** angeboten, prüfe die Änderungen
  vor der Bestätigung. Der vollständige Wechsel am Gerät steht noch aus.
- **Öffentliche alpha2** · Die Paketliste ist seit dem 21. November 2026
  abgelaufen. Eine funktionierende Installation kann bleiben. Lade alpha25
  direkt herunter. Die alte App kennt den neuen Schlüssel nicht.
- **Treiber `-31`** · Eine intakte Installation benötigt kein Treiberupdate.
  Verwende alpha25 zum Testen, Reparieren und Deinstallieren. Für die
  früheren veröffentlichten AppImages ist der Treiber zu neu.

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
The minimum revision remains **5** in alpha18, alpha19, alpha21, alpha23
and alpha25. [Revision 9](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/updates/compact.json)
pairs `v0.1.0-pre-alpha.10` with Control Center `0.1.0.alpha25` and driver
`0.1.0.alpha3-31`. It expires on **23 January 2027 at 07:35:00 UTC**.
A cached revision may remain valid as history after expiry. It cannot
authorize a new activation.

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
for the last activated version. The original starter and menu entry remain
unchanged. A fresh signed catalog is required for a new activation. For
offline reuse the installed receipt is verified as history and the bytes
are checked again. Catalog expiry does not uninstall a working version.
Removing this directory while the app is closed also removes local update
history and managed images. It does not remove the driver.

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

For a renewal after revision 9 use revision 10 or later. An explicit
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
