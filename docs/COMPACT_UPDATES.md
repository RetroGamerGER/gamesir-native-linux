# Updates for the compact Control Center

[Deutsch](#deutsch) · [Back to the project](../README.md)

## Which update do I need?

The **AppImage** contains the interface and a specific **driver package**.
You can close the app after setup. Linux loads the installed driver on its own.

| Your starting point | What to do |
| --- | --- |
| The public alpha2 app | Its package list expired on 21 November 2026. Preserve a working installation. Download [alpha18](RELEASE_PRE_ALPHA_6.md) once to switch update keys. |
| The public driver `0.1.0.alpha3-20.1` | Alpha18 checks the installed files. If it offers **Repair**, review the plan before accepting. A direct automatic upgrade from this release has not been validated. |
| A verified development installation of `-23` or `-24` | On opening, the compact app asks once for permission to install `-25`. An attached receiver may cause the update to run at the next normal boot. |
| The local alpha17 AppImage | Its online check still uses the old channel. An unavailable catalog does not prevent a local driver check or repair. |
| Control Center alpha18 | **Check for updates** requests the new signed catalog. Without a verified response the app compares local versions only. |

The old app cannot learn a new trusted key from an online message. Never
change the clock, bypass the signature check or install a key from an issue
comment. Follow the [download verification instructions](RELEASE_PRE_ALPHA_6.md) before starting alpha18.

## Deutsch

[Zurück zur deutschen Übersicht](../README.de.md)

Die **AppImage** enthält die Oberfläche und eine feste **Treiberversion**.
Nach der Einrichtung lädt Linux den Treiber selbstständig. Die App muss
dafür nicht geöffnet bleiben.

- **Öffentliche alpha2** · Die Paketliste ist seit dem 21. November 2026
  abgelaufen. Eine funktionierende Installation kann bleiben. Lade
  [alpha18](RELEASE_PRE_ALPHA_6.md#deutsch) einmal direkt herunter.
  Die alte App kennt den neuen Schlüssel nicht.
- **Öffentliche `-20.1`** · Die kompakte App prüft die vorhandenen Dateien.
  Wird **Reparieren** angeboten, prüfe die Änderungen vor der Bestätigung.
- **Lokale `-23` und `-24`** · Nach erfolgreicher Prüfung erscheint die
  Systemabfrage für `-25` automatisch. Lass den Empfänger eingesteckt.
  Bei **Update vorbereitet** entscheidest du, wann du neu startest.
- **Lokale alpha17** · Sie fragt noch den alten Katalog ab. Die Prüfung
  kann fehlschlagen. Die lokale Reparatur bleibt davon unabhängig.
- **Testversion alpha18** · Nur **Updates prüfen** fragt den neuen
  Katalog bei GitHub ab. Bei einem Verbindungsfehler oder einer ungültigen Signatur
  vergleicht die App nur den installierten Treiber mit dem in der AppImage.
  Der Abgleich lädt keine Programme und ändert keinen Treiber.

Bitte ändere bei einer abgelaufenen Paketliste weder die Systemzeit noch
die Prüfung der Signatur. Den öffentlichen Schlüssel brauchst du nicht
selbst zu installieren.

## Maintainer notes

The compact policy in `packaging/control-center/compact-signing-policy.json`
pins a single Ed25519 public key. Its SHA-256 identifier is
`8e636f45c6384da13039ff5a0df8fc2576a5935974331a122ae731995b067b80`.
The minimum revision is **5**, above all previous catalog revisions.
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
Future signatures need separate approval. Use the compact key and the
existing Ed25519 envelope over the project domain and exact payload bytes. The strictly validated `compact` channel has a distinct
payload format. Verify the signed response using this client before
deploying it. Expired drafts need fresh review. After a signature, never
reuse its revision for changed bytes. Authenticate the first AppImage
download separately.

[Legacy catalog format and maintenance history](CONTROL_CENTER_RELEASE_UPDATES.md)
