# Updates for the compact Control Center

[Deutsch](#deutsch) · [Back to the project](../README.md)

## Which update do I need?

The **AppImage** contains the interface and a specific **driver package**.
You can close the app after setup. Linux loads the installed driver on its own.

**Already using alpha18?** Download [alpha19](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/RELEASE_PRE_ALPHA_7.md) directly.
Both versions use the same compact update key. **Check for updates**
reports versions. You choose when to download the new AppImage. The app
can only install the specific driver bundled with that download.

| Your starting point | What to do |
| --- | --- |
| Driver `-25` | Leave the receiver plugged in. Close games and controller tools. Open alpha19 and review the automatic offer to install `-26`. An in-place transfer may briefly interrupt the connection. |
| A verified development installation of `-23` or `-24` | Alpha19 requests permission to install `-26`. An attached receiver may cause the update to run at the next normal boot. |
| The public driver `0.1.0.alpha3-20.1` | If alpha19 offers **Repair**, review the changes before accepting. A complete upgrade on hardware remains unverified. |
| The public alpha2 app | Its package list expired on 21 November 2026. Preserve a working installation. Download alpha19 once to switch update keys. |
| Driver `-26` | Use alpha19 to test inputs, repair or uninstall. Alpha18 treats this driver as newer than its own. |

Complete any previously scheduled driver update before starting another
one. [Receiver handover and recovery](DESKTOP_SETUP.md)

Alpha2 cannot learn a new trusted key from an online message. Never
change the clock, bypass the signature check or install a key from an issue
comment. Follow the [download verification instructions](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/RELEASE_PRE_ALPHA_7.md)
before starting alpha19.

## Deutsch

[Zurück zur deutschen Übersicht](../README.de.md)

**Du nutzt schon alpha18?** Lade [alpha19](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/RELEASE_PRE_ALPHA_7.md#deutsch)
direkt herunter. Beide Versionen kennen denselben Update-Schlüssel.
**Updates prüfen** zeigt Versionsinformationen an. Du entscheidest, wann
du die neue AppImage herunterlädst. Die App installiert ausschließlich den
mitgelieferten Treiber. Danach lädt Linux ihn selbstständig.

- **Treiber `-25`** · Lass den Empfänger eingesteckt. Schließe Spiele und
  Controller-Programme. Öffne alpha19 und prüfe das angebotene Update auf
  `-26`. Bei der Übergabe kann die Verbindung kurz aussetzen.
- **Lokale `-23` und `-24`** · Nach erfolgreicher Prüfung erscheint die
  Systemabfrage für `-26` automatisch. Bei **Update vorbereitet** entscheidest
  du, wann du neu startest.
- **Öffentliche `-20.1`** · Wird **Reparieren** angeboten, prüfe die Änderungen
  vor der Bestätigung. Der vollständige Wechsel am Gerät steht noch aus.
- **Öffentliche alpha2** · Die Paketliste ist seit dem 21. November 2026
  abgelaufen. Eine funktionierende Installation kann bleiben. Lade alpha19
  direkt herunter. Die alte App kennt den neuen Schlüssel nicht.
- **Treiber `-26`** · Verwende alpha19 zum Testen, Reparieren und Deinstallieren.
  Für alpha18 ist der Treiber zu neu.

Schließe ein bereits vorbereitetes Update vor dem nächsten Wechsel ab.
[Hilfe beim Update](DESKTOP_SETUP.md#bedienung)

Bitte ändere bei einer abgelaufenen Paketliste weder die Systemzeit noch
die Prüfung der Signatur. Den öffentlichen Schlüssel brauchst du nicht
selbst zu installieren.

## Maintainer notes

The compact policy in `packaging/control-center/compact-signing-policy.json`
pins a single Ed25519 public key. Its SHA-256 identifier is
`8e636f45c6384da13039ff5a0df8fc2576a5935974331a122ae731995b067b80`.
The minimum revision is **5** for both alpha18 and alpha19. PRE-ALPHA.7
uses revision **6**. Keep the existing key and verify the transition from
a cached revision 5 in both clients.
The legacy `release-signing-policy.json` and `updates/pre-alpha.json` in the
repository remain available for historical verification. They are excluded from the compact app's
update settings. Existing helpers and installed systems retain their policy.

Only **Check for updates** requests the fixed `main/updates/compact.json`
endpoint. Redirects, a legacy envelope, unsigned JSON and untrusted keys
are refused. A trusted response is cached in the desktop preferences
and reverified before comparing revisions. This protects the advisory
check against older responses while that local history is available.
No response can select a package, change trusted keys or trigger installation.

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
Both packaged clients accepted it with revision 5 cached. Use revision 7
or later for renewal. Future signatures need separate approval. Use the compact key and the
existing Ed25519 envelope over the project domain and exact payload bytes. The strictly validated `compact` channel has a distinct
payload format. Verify the signed response using this client before
deploying it. Expired drafts need fresh review. After a signature, never
reuse its revision for changed bytes. Authenticate the first AppImage
download separately.

[Legacy catalog format and maintenance history](CONTROL_CENTER_RELEASE_UPDATES.md)
