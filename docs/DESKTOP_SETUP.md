# GameSir G7 Pro desktop setup

[English overview](../README.md#setup) · [Deutsch](../README.de.md#einrichtung) · [Updates](COMPACT_UPDATES.md)

## ALPHA.4 · Control Center alpha47

> [!IMPORTANT]
> **G7 Pro 8K requires XInput.** For USB ID `3537:10b8`, hold View and
> Menu together for two seconds, then release both. Leave M untouched.
> Wait for detection. Skip this step if XInput is already active. The
> app does not force a mode switch. Physical 8K results come from earlier
> Phantom Blade Zero builds. Six other editions remain experimental.

[Download and verify alpha47](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/RELEASE_ALPHA_4.md#english) for CachyOS or Garuda Linux on x86-64.
The driver remains `gamesir-native-dkms 0.1.0.alpha3-44`. ALPHA.4 updates
the optional Steam integration for the classic G7 Pro. The G7 Pro 8K uses
a separate driver module and its setup is unchanged.
Kernel drivers can cause freezes, boot failures and data loss.
Use a disposable test system with a recovery path.

Use the `ALPHA` AppImage for a manual download. The identical
`PRE-ALPHA` file and the `v0.1.0-pre-alpha.19` tag keep earlier updaters
working. The application version, driver digest, catalog signature and
launch handshake are still checked during automatic updates.

**G7 Pro 8K** · Connect one 8K off the dock by USB data cable or receiver.
Close games and controller tools. Start the verified AppImage. When the
app recognizes an 8K it skips automatic driver installation. Select
**G7 Pro 8K** if needed. The dashboard reads the active profile and live
data when access is available.

1. Choose **Set up USB** when offered for Phantom Blade Zero. This enables
   USB compatibility for `0927` and `0928` now and at boot. **Allow access**
   alone installs just the access rule. Both grant local desktop users and
   their applications access to the vendor HID interface of supported
   XInput devices. Reconnect the receiver or cable after authorization.
2. For Linux motion and extra buttons with the app closed, open
   **Driver & G7 Pro** to install the bundled driver. To upgrade an older
   driver choose **Manage driver** → **Repair**. Return to the 8K view
   and check for live motion. Mapping gyro to a stick is optional.
3. To undo the access and USB setup choose **Remove access** in the 8K
   view, then reconnect USB. Driver removal is separate. See
   [8K IDs and restrictions](G7_PRO_8K.md) and [test results](RELEASE_AUDIT.md).

The instructions below refer to the regular G7 Pro unless stated otherwise.

**G7 Pro** uses the [20 receiver profiles](G7_PRO_VARIANTS.md) from
driver `-37`. Driver `-38` added on-device profile access for six of them.
If your edition works, choose **Open GitHub** and tell us the edition printed
on your controller or box, the USB ID shown in the app, and which features
you tried. The button opens a public issue form without attaching device
data. You choose what to submit. Leave out serial numbers and raw logs.
For unknown GameSir devices, **Copy diagnostics** copies a short
USB summary and the app and bundled driver versions to the clipboard.

For the 16 new profiles, the driver checks both USB interfaces before
taking over. White shares `1004` with the T4 Kaleid and also needs an exact
G7 Pro product name. A matching USB vendor alone is insufficient.

## Installation and upgrades

Close games and controller tools. Open alpha25, alpha26, alpha27, alpha28,
alpha31, alpha32, alpha33, alpha37 or alpha46 with automatic updates enabled
to update directly to alpha47. For a first installation or an older starter, save the
verified download in `~/Applications` and point the GameSir menu entry
at it. A local test build with the same version number needs a manual
replacement if the files differ.

The system prompt covers driver installation or upgrade, the calibration
helper and account access to motors and supported profiles. Other programs
on this account can also control the motors and read or change settings.

**Upgrading from drivers `-35` through `-43`?** Leave the receiver plugged in. If the
driver is paused on `109c/xpad` or `106b/xpad`, choose **Resume** first.
Alpha47 checks the existing session and USB binding and leaves the update
pending. Choose **Manage driver** → **Repair** or reopen the app to install `-44`.

**Already on driver `-44`?** A healthy installation stays in place. If you
use the optional [Steam integration](STEAM_INTEGRATION.md), accept its
separate update to `0.1.0.alpha3-4`. If no prompt appears, check
**Manage driver** → **Repair** and review the plan. A disabled integration
stays off. Sign out and back in or restart the Gamescope session after the
update. Press L4, R4, L5 and R5 individually in Steam’s input test.

After a confirmed update, a supported GameSir menu entry opens
`~/Applications/GameSir-Control-Center.AppImage` directly. The update
folder keeps the last working version as a fallback. Portable installations
and custom commands remain unchanged. Failed downloads and launches
leave the existing starter in place. See [automatic updates](COMPACT_UPDATES.md)
for supported shortcuts, recovery and offline use.

Use one 2.4 GHz receiver for the live display. The standard G7 Pro
(`109c`), ZZZ (`105e`), Dragon’s Dogma 2 (`106b`), Sunset BLVD (`0924`)
and the 16 experimental profiles share guided stick calibration and four
motor controls. The 16 new profiles have only been tested in simulation. For Sunset BLVD,
use its own receiver in 2.4 GHz mode. The tested receiver switched from
`xpad` to `gs_native` under `3537:0924`. The HID mode `3537:1022` remains
separate. Physical motor and calibration checks on Sunset BLVD are pending.

In [issue #2](https://github.com/RetroGamerGER/gamesir-native-linux/issues/2)
a tester confirmed all four motors and a service restart on a physical
`106b` with `-30`. Results for deliberate return to `100a/xpad` were mixed.
The issue is closed. A [further hardware report for `-32`](https://github.com/RetroGamerGER/gamesir-native-linux/issues/2#issuecomment-8032370321)
covers service stop and return. After our [simulated handoff on `-35`](106B_RETURN_COMPARISON.md),
[tit4nnub tested `-36` on a physical receiver](https://github.com/RetroGamerGER/gamesir-native-linux/issues/2#issuecomment-8064232639).
Four pauses handed the same receiver to `106b/xpad`. Standard controls
worked and GameSir resumed without unplugging. This CLI test did not cover
`100a` return, uninstall or the Arch desktop app.

### Using the compact dashboard

The stick and trigger gauges show live input. Click the button strip to
open **Test inputs**. Open **Sticks** for calibration, **Buttons**
for controller and Steam Input assignments, and **Vibration** for motor
settings and tests. When settings are unavailable, a tile can open the
corresponding test directly.

For receivers `109c`, `106b`, `105e`, `1004`, `10bb` and `10a8`, the app
can read the active profile in the background without pausing. Select
**1** to **4** to edit a profile. To change the active profile, press the
controller's profile button, then choose **Reload** in the app.
Review and confirm each change before saving. Keep the controller connected.
If a write is interrupted, reload the profile before trying again.
The firmware display is read-only. Blank curves and unknown trigger modes
remain protected. The experimental trigger calibration wizard is restricted
to the ZZZ receiver `3537:105e`. See [profile access and cable mode](G7_PRO_SETTINGS.md).

Open **Gyro** and turn the connected controller to see a live cube.
If the tile opens the profile editor, choose **Test motion with 3D cube**.
The cube estimates relative rotation from the three gyro axes. The scale is
experimental and the view can drift. **Recenter** resets the view only.
This test requires the native motion sensor and does not change calibration.

## Receiver status

Close games, Steam and controller tools. Choose **Manage driver** → **Pause** and leave the
receiver plugged in. Wait for **Returning receiver** to finish. A saved
pause survives reboots. Check which state the app shows before continuing.

| State | What you can do |
| --- | --- |
| **Xbox driver active** or **xpad active · Preview** | Linux has attached `xpad` under the same USB ID. Check the inputs separately, especially on White (`1004`), which `xpad` can mistake for a T4 Kaleid. Choose **Resume** to return to GameSir. |
| **Xbox mode confirmed** | The app observed `100a/xpad`. You can leave GameSir paused or choose **Resume**. |
| **Waiting for Xbox mode** | If **Reconnect GameSir** is offered, select it once for native play with the receiver plugged in. Otherwise wait and check the status. |
| **Receiver return failed** or **Still in native mode** | Follow the on-screen instructions. If asked, unplug only the identified receiver and wait for **Receiver removed**. Leave saved state intact. |
| **Receiver status unknown** | Wait for a fresh reading and choose **Check status**. Changes stay blocked while the state is unclear. |

With `109c/xpad` or `106b/xpad`, choose **Resume** before updating or
repairing the driver. To uninstall, wait for **Xbox mode confirmed** or
unplug only that receiver and wait for **Receiver removed**.
[Recovery checks](INSTALLATION.md#6-release-ownership-and-recover-safely)

## Empfängerstatus

Schließe Spiele, Steam und Controller-Programme. Wähle **Treiber verwalten** → **Pausieren** und
lass den Empfänger eingesteckt. **Xbox-Treiber aktiv** bestätigt, dass
`xpad` den Empfänger unter seiner bisherigen USB-Kennung übernommen hat.
Bei Dragon’s Dogma 2 (`106b`) und White (`1004`) zeigt die App **xpad aktiv · Testphase**.
Prüfe die Eingaben separat. Bei White kann `xpad` das Gerät als T4 Kaleid
erkennen. Wähle **Fortsetzen**, wenn die Eingaben ausbleiben. **Xbox-Modus bestätigt** erscheint nur bei
`100a/xpad`.

Mit **Fortsetzen** wechselst du wieder zu GameSir. Wähle bei `109c/xpad`
und `106b/xpad` vor einem Treiberupdate oder einer Reparatur **Fortsetzen**.
Für die Deinstallation warte bei diesen beiden Kennungen auf den Xbox-Modus
oder ziehe nur den betroffenen Empfänger ab, bis **Empfänger entfernt**
erscheint. Die App prüft den Status automatisch.

Zeigt die App bei **Xbox-Modus ausstehend** die Schaltfläche **GameSir
wieder verbinden**, kannst du den Empfänger eingesteckt lassen. Wähle sie
einmal, wenn du wieder mit GameSir spielen willst. Die App prüft die
Verbindung und zeigt die Eingabebereitschaft oder **Warte auf Controller**
an. Möchtest du zum Xbox-Modus wechseln, lass GameSir pausiert.

### Weitere Meldungen

* **Warte auf Controller** — Der Empfänger ist bereit. Schalte den
  Controller ein. Die App prüft die Verbindung selbst.
* **Rückgabe läuft** — Lass den Empfänger eingesteckt. Der Dienst wartet
  nach dem Sitzungsende bis zu 30 Sekunden auf die Rückgabe.
* **Rückgabe fehlgeschlagen** oder **Weiter im nativen Modus** — Folge den
  Hinweisen der App. Ziehe nur auf Aufforderung den eindeutig zugeordneten
  Empfänger ab. Warte auf **Empfänger entfernt**. Stecke ihn zum Spielen
  wieder ein und wähle **Fortsetzen**, sobald die App es anbietet.
* **Pausiert** — Die Pause bleibt auch nach einem Neustart gespeichert.
  Nur **Fortsetzen** hebt sie auf. Der Dienst kann dabei aktiv sein.
* **Empfängerstatus unklar** — Warte auf eine frische Meldung und wähle
  **Status prüfen**. Lösche keine Zustandsdateien. Bleibt die Sperre
  bestehen, prüfe das Dienstprotokoll.

## How the app checks receiver status

Alpha47 reads the [redacted service summary](ALPHA_RUNTIME.md)
from driver `-44`. The app checks file ownership, the running service
process and an age limit of three seconds. Display data can restrict
actions. The privileged helper independently verifies the private service
state before attempting to resume. A saved pause survives restarts.
For `109c` and `106b` the service must observe `100a/xpad` to confirm
stock return. For the other 18 profiles it checks the original device instance
under the same product ID with `xpad`. Refreshing status sends no command.

## Bedienung

> [!IMPORTANT]
> **Für den G7 Pro 8K ist XInput erforderlich.** Bei `3537:10b8` Ansicht
> und Menü einmal gleichzeitig zwei Sekunden halten und loslassen,
> ohne M. Ist XInput bereits aktiv, entfällt dieser Schritt. Die echten
> 8K-Tests betreffen frühere Versionen mit der Phantom Blade Zero.

**ALPHA.4** · [AppImage alpha47 herunterladen und prüfen](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/RELEASE_ALPHA_4.md#deutsch).
Lade nur die Datei mit `ALPHA` im Namen herunter. Die zweite AppImage
mit `PRE-ALPHA` im Namen ist bytegleich und dient älteren Updatern.
Lege die Datei in `~/Applications` ab und passe den Menüeintrag an.

**G7 Pro 8K** · Folge der [Anleitung für den 8K](G7_PRO_8K.md).
Bei erkanntem 8K entfällt die automatische Treiberinstallation. Richte
den USB-Zugriff nach Aufforderung ein und stecke das USB-Gerät erneut ein.
Für den Linux-Gyro und die Zusatztasten bei geschlossener App öffne
**Treiber & G7 Pro**. Bei einem ausstehenden Treiberupdate wähle
**Treiber verwalten** → **Reparieren**. Die folgenden Schritte beziehen
sich auf den klassischen G7 Pro.

**G7 Pro** · Öffne alpha25, alpha26, alpha27, alpha28, alpha31, alpha32,
alpha33, alpha37 oder alpha46 mit aktivierter Aktualisierung, um direkt auf alpha47 zu wechseln.
Für ältere Versionen oder einen abweichenden lokalen Testbau mit derselben
Versionsnummer ersetze die AppImage manuell. Lass den Treiber installiert
und schließe ein früher vorbereitetes Update zuerst ab. Unter **Updates prüfen**
kannst du **Beim Start automatisch aktualisieren** abschalten.

**Treiber `-44` bereits installiert?** Ein intakter Treiber bleibt erhalten.
Falls du die optionale [Steam-Integration](STEAM_INTEGRATION.md) nutzt,
bestätige ihr separates Update auf `0.1.0.alpha3-4`. Erscheint kein Dialog,
prüfe den Plan unter **Treiber verwalten** → **Reparieren**. Eine deaktivierte
Integration bleibt ausgeschaltet. Melde dich nach dem Update ab und wieder an
oder starte die Gamescope-Sitzung neu. Drücke anschließend L4, R4, L5 und R5
im Steam-Eingabetest einzeln.

**Update von Treibern `-35` bis `-43`** · Lass den Empfänger eingesteckt.
Hast du an `109c/xpad` oder `106b/xpad` übergeben, wähle zuerst **Fortsetzen**.
Die App prüft die Verbindung und lässt das Update offen. Wähle anschließend
**Treiber verwalten** → **Reparieren** oder öffne die App erneut, um `-44`
zu installieren.

Nach einem bestätigten Update öffnet ein unterstützter GameSir-Menüeintrag
direkt `~/Applications/GameSir-Control-Center.AppImage`. Im Update-Ordner
bleibt die letzte funktionierende Version als Rückfallkopie. Portable
Installationen und eigene Startbefehle bleiben unverändert. Scheitert
der Download oder der Start, bleibt der bisherige Starter erhalten.
[So funktionieren die Updates](COMPACT_UPDATES.md#deutsch)

Der frühere
Treiber `-20.1` kann nach erfolgreicher Prüfung über **Reparieren** übernommen
werden. Prüfe den Plan vor der Bestätigung. Dieser Wechsel ist auf echter
Hardware noch nicht vollständig getestet.

1. Spiele und Controller-Programme schließen. Die AppImage in der lokalen
   Desktop-Sitzung öffnen. Eine vorhandene Installation wird zunächst nur geprüft.
2. Fehlt der Treiber oder ist ein geprüftes Update möglich, erscheint
   automatisch die Systemfreigabe. Der Dialog kann als ausführendes
   Programm Python anzeigen.
   Das Passwort nur dort eingeben. Die App richtet den Treiber und die
   experimentelle Kalibrierungshilfe ein. Programme des angemeldeten
   Kontos dürfen anschließend die Motoren ansteuern und unterstützte
   Profile lesen und ändern. Nach einem Abbruch gibt es
   keine erneute automatische Abfrage.
3. Der Treiber startet künftig auch bei geschlossener App. Bei Bedarf Empfänger
   einstecken und Controller einschalten. Eine vorhandene Pause bleibt erhalten.
   Bei **Neustart erforderlich** das System selbst neu starten.
4. Die beiden Kreise zeigen die aktuelle Stickposition. Ein Strich steht für einen
   fehlenden Wert. Für die Anzeige einen einzelnen G7-Pro-Empfänger verwenden.
   **Sticks** → **Sticks kalibrieren** fordert eine eigene Systemfreigabe an. Controller
   auswählen, Hinweise lesen und ausdrücklich starten. Beide Sticks am Rand
   entlang bewegen. Erst nach beidseitiger Freigabe loslassen und abschließen.
   Bei Verbindungsverlust keine Befehle wiederholen. Die Anzeige allein bestätigt
   keine dauerhafte Speicherung im Controller.
5. Unter **Treiber verwalten** zeigen **Reparieren** und **Deinstallieren**
   vorab eine Bestätigung.
   Persönliche Einstellungen und allgemeine Systempakete bleiben erhalten.
   Das Löschen der AppImage allein entfernt keinen Treiber. Ein erneuter
   App-Start nach vollständiger Entfernung bietet die Installation wieder an.

**Kompakte Oberfläche** · Die Tastenleiste öffnet
den Eingabetest. Bei [sechs Funkkennungen](G7_PRO_SETTINGS.md) liest die
App das aktive Profil über den laufenden Treiber. Die Tasten 1 bis 4
wählen ein Profil zum Bearbeiten aus. Das aktive Profil wechselst du
mit der Profiltaste am Controller. Wähle danach **Neu lesen**.
Die App zeigt die Firmwarestände an und installiert keine Firmware.
Die experimentelle Triggerkalibrierung ist dem ZZZ-Empfänger `3537:105e`
vorbehalten.

**G7-Pro-Varianten** · Die Standardversion (`109c`), ZZZ (`105e`),
Dragon’s Dogma 2 (`106b`) und Sunset BLVD (`0924`) bieten dieselbe
Stick-Kalibrierung und vier einzeln wählbare Motoren. Die Installation
startet keine Kalibrierung. Die [16 neuen Empfängerprofile](G7_PRO_VARIANTS.md)
bieten dieselben Funktionen experimentell. Bisher liegen dafür ausschließlich
simulierte Tests vor. Mit **GitHub öffnen** kannst du deine Erfahrungen
freiwillig melden. Bei unbekannten GameSir-Geräten kopiert
**Diagnose kopieren** die USB-Kurzübersicht und die Versionen von
App und mitgeliefertem Treiber in die Zwischenablage. Die App sendet
diese Angaben nicht an GitHub.

Verwende für die **Sunset BLVD** den mitgelieferten Empfänger im
2,4-GHz-Modus. Beim Update von `-31` wechselte `3537:0924` von `xpad` zu
`gs_native`. Die Kennung `3537:1022` gehört zum getrennten HID-Modus.
Motoren und Stick-Kalibrierung sind an dieser Edition noch zu prüfen.

Für `106b` bestätigte ein Nutzer
[in Issue #2](https://github.com/RetroGamerGER/gamesir-native-linux/issues/2)
unter `-30` alle vier Motoren und den Dienstneustart. Die manuelle Rückgabe
an `100a/xpad` gelang bei einigen Versuchen und scheiterte bei anderen.
Für `-32` gibt es einen [Hardwarebericht zum Dienststopp und zur Rückgabe](https://github.com/RetroGamerGER/gamesir-native-linux/issues/2#issuecomment-8032370321).
Die direkte Übergabe mit `-35` haben wir für diese Edition simuliert.
[Mit `-36` bestätigte tit4nnub](https://github.com/RetroGamerGER/gamesir-native-linux/issues/2#issuecomment-8064232639)
vier Übergaben an `106b/xpad`, normale Eingaben und das Fortsetzen ohne
Abziehen. Der Test per Kommandozeile umfasste weder die Rückkehr zu `100a`
noch die Deinstallation oder die grafische Oberfläche unter Arch.

**Tasten** öffnet je nach Profil den Editor mit **PC-Belegung über Steam Input**
oder direkt die Live-Anzeige für L4, R4, L5 und R5. Bei `106b`, `0924`
und den 16 experimentellen Profilen erscheint zusätzlich die vordere M-Taste als M1. Share ist eine eigene
Taste. Mit **Steam-Bibliothek öffnen** ruft die App den registrierten
Steam-Client über die Desktop-Sitzung auf. Dafür werden Steam und `xdg-open` aus `xdg-utils` benötigt. Die App
übergibt nur den Bibliothekslink und startet kein Spiel. Die Zuordnung zum Spiel
erfolgt in Steam Input. Die optionale Gamescope-Anbindung benötigt die passende
CachyOS-Sitzung. Die App beendet keine Sitzung.

**Gyro** zeigt einen Würfel, der sich mit dem Controller dreht. Falls die
Kachel den Profileditor öffnet, wähle **Bewegung mit 3D-Würfel testen**.
Die App schätzt die Drehung aus den drei Gyroachsen. Die Skala ist
experimentell und die Ansicht kann mit der Zeit abweichen. **Zentrieren**
setzt nur die Ansicht zurück. Die Kalibrierung bleibt unverändert.
Fehlen Gyrodaten, prüfe, ob der GameSir-Treiber den Bewegungssensor
bereitstellt.

**Vibration** öffnet die Motorwerte oder direkt den Test. Wähle im Editor
**Griffe und Trigger testen** und einen Motor für einen kurzen Impuls.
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
Bei einer geprüften Installation von `-23` bis `-43` fragt die App beim
Öffnen einmal automatisch nach der Systemfreigabe für `-44`. Vorher Spiele und
Controller-Programme schließen. Abbrechen beendet diesen Versuch. Beim Update
kalibriert die App keine Sticks und startet den Rechner nicht selbst neu. Wenn
ein Neustart angefordert wird, die Arbeit speichern, neu starten und
die App erneut öffnen. Eine vorhandene Pause bei Bedarf über **Fortsetzen**
beenden. Für eine intakte `-44` fordert alpha47 kein Treiberupdate an. Unbekannte
oder neuere Treiber bleiben geschützt.

**Der Empfänger kann beim Update eingesteckt bleiben.** Kann der alte
Treiber ihn direkt freigeben, erfolgt das Update sofort. Bei `-23` und
`-24` kann die App **Update vorbereitet** anzeigen, wenn der Dienst einen
Empfänger im Modus `109c` verwaltet oder dessen Zuordnung noch offen ist. Bis zum
Neustart bleibt der bisherige Treiber installiert. Du kannst die App schließen. Beim nächsten
normalen Systemstart installiert die App `-44` vor dem Treiberstart.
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
`106b`. Bei den übrigen 18 Profilen prüft der Dienst
die Rückgabe an `xpad` unter derselben USB-Kennung. Während der
Übergabe ist die Verbindung zum Spiel kurz unterbrochen. Der Empfänger
bleibt am selben USB-Anschluss. Schließe vorab Controller-Programme und beende jede Kalibrierung. Bei einem Fehler prüfe
den Status in der App, bevor du es erneut versuchst. Für den ersten Wechsel
von `-23` oder `-24` entscheidet noch die bisherige Version über die Freigabe.

**Beim Neustart des GameSir-Dienstes** kann Treiber `-44` einen einzelnen
Empfänger (`109c` oder `106b`) wieder übernehmen, auch wenn der Controller
gerade aus ist. Dazu muss der Dienst die Sitzung sauber beendet haben
und beim selben Systemstart dieselbe freie USB-Schnittstelle erkennen.
Bei den übrigen 18 Profilen kann er nach bestätigter Rückgabe an `xpad` dieselbe
Instanz einmalig wieder übernehmen. Dazu muss er sie bei der ersten
Prüfung innerhalb von 30 Sekunden erkennen.
Bei einer früher fehlgeschlagenen Rückgabe bleibt die Sperre bestehen.
Prüfe in diesem Fall den [Empfängerstatus](#empfängerstatus) in der App.
Ein Neustart hebt eine gespeicherte Pause nicht auf.

**Beim Ausschalten oder Neustarten des Rechners** prüft der Dienst bei
`109c` und `106b`, ob der Treiber die Sitzung für genau diesen Empfänger
beendet hat. Das Gerät kann dabei im nativen Modus bleiben. Für das
Pausieren kann eine bestätigte Übergabe an `xpad` unter derselben Kennung
genügen. Die Deinstallation erfordert bei `109c` und `106b` weiterhin
`100a/xpad` oder die bestätigte Abwesenheit des Empfängers.
[Hilfe bei Problemen](INSTALLATION.md#6-release-ownership-and-recover-safely)

**Nach dem Standby** kann ein Empfänger von `109c` auf `0575/usbhid`
wechseln. Beim Ausschalten oder Neustart des PCs prüft `-44` diese
Änderung erneut. Bei eindeutiger Zuordnung kann sich der Dienst ohne
die bisherige Wartezeit von 75 Sekunden beenden. Im Protokoll steht
dann `shutdown_hid_replaced`. Die bisherige Zuordnung bleibt gespeichert.
Der Grund für den Standby-Abbruch ist weiterhin offen.
[Messungen am roten G7 Pro](RELEASE_AUDIT.md)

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
revisions `-23` through `-43` to `-44`. Each setup operation runs a single
pkexec worker. Isolated host Python verifies the sealed loader, planner,
ALPM bridge and four pinned archives.
No permanent privileged package installer is registered. The separate scoped
TMR helper `0.1.0.alpha1-10` installs its own Polkit action and a vendor
modprobe option. It never
runs automatically. Changes to package state and controller ownership are
blocked during calibration and after an uncertain lease return. No automatic
firmware writes, calibration replay or forced module unload.

After successful setup or repair, including upgrades from revisions
23 through 43, the installer grants the authenticated local desktop account
membership in `gamesir-native-haptics` and `gamesir-native-profiles`.
The worker checks the account and dedicated groups against local files
and NSS, appends missing memberships with usermod and verifies that existing
memberships survived. An unsuccessful check is reported separately.
Opening an up-to-date installation, testing a motor, pausing, toggling
integrations and removal leave group memberships unchanged.
System packages alone create the groups without enrolling users.
When the current session predates enrollment, an initial socket access denial
may start one short-lived user process with the new group. The motor command
is never retried. The same receiver and instance checks apply in both paths.

SHA-256 pins check consistency with the local build. They do not authenticate
the publisher.
Alpha17 reads the legacy signed catalog on explicit request. Alpha18,
alpha19, alpha21, alpha23, alpha25, alpha26, alpha27, alpha28, alpha31, alpha32, alpha33, alpha37,
alpha46 and alpha47 share a separate public key. From alpha25 the default startup check can download, verify and start a newer
AppImage under the desktop account. An expired catalog cannot authorize a
new activation. A supported menu entry opens the current version offline. An
unchanged starter can recheck and open a previously activated version offline.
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
reviewed core revisions 16 through 20, 20.1, 20.2 and 23 through 44.
The automatic upgrade path checks the installed package metadata
and guard files, verifies package integrity and rechecks the plan at
authorization. Declining a request or losing a result never starts a retry.
Damaged or overridden removal guards block changes.

For a managed 109c, the verified -23 and -24 managers can end its session while
still refusing return. Binding xpad to a 109c does not prove a return to
100a. The desktop worker checks the manager under the prepared package lock.
For this case it stages the self-contained, local delta once in the private
`/var/lib/gamesir-native-update-44` directory. The system unit
`gamesir-native-update-44.service` is wanted by multi-user.target and ordered
before gamesir-native.service. It checks a different kernel boot ID, the
snapshot digest, old package and on-disk module, account and distribution.
With the same kernel, the complete inventory and exact plan must still match.
For a different kernel, alpha47 permits only a newer version of the same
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

Revisions 25 through 44 support in-place transfer of managed `109c`
receivers during upgrades. Revisions 27 through 44 also support this for
`106b`. The remaining 18 profiles use the same-instance
return path under their own product IDs.
The worker records the manager PID and USB lifetime tokens under the
package lock. The old manager ends its session, validates the kernel
release and remains paused. After the package operation, the app verifies
the new module, a new paused process and the same free receivers before
resuming. It then verifies new leases for those exact instances. A failed
package operation can restore only a fully stopped, intact original with
unchanged inventory, guards and module build. A mixed installation is
left for explicit repair. Healthy installations need no forced reinstall.

The [shutdown correction](MANAGER_RECONNECT_FIX.md) is in the session
manager. Driver packages `-35` and `-36` shared identical kernel sources.
Driver `-37` added the new receiver profiles. Driver `-38` added native
profile transactions for six receivers.
The installer checks both package identity and the loaded module.
Driver `-32` introduced kernel support for `0924`. The earlier packages
`-28`, `-29`, `-30` and `-31` also shared kernel sources. Neither the
module version `0.1.0.alpha3` nor its source ID identifies the package.
Check `pacman -Q gamesir-native-dkms`. For a live upgrade compare the
loaded `/sys/module/gs_native/srcversion` with `modinfo -F srcversion gs_native`.
The running module and the installed build for this kernel must agree.

After suspend, a receiver can reappear as `0575/usbhid` on the same
port. During a confirmed power-off or reboot, driver `-44` can log
`shutdown_hid_replaced` after repeated checks of the shutdown request,
the previous healthy `109c` session and the new HID instance. The service
keeps the ownership record and sends no USB command. This result leaves
return to `100a/xpad` unconfirmed. Pause, removal, upgrade and service
restart keep their existing checks.

On a confirmed shutdown or reboot the service can log `shutdown_quiesced`
after verifying the end of the exact `109c` or `106b` session. It retains
the ownership record and explicitly reports when a return to `100a/xpad`
remains unconfirmed. If a previous return was already blocked and a
different instance of the same model now uses xpad on that port, the
service can report `shutdown_blocked` after confirming the change. It
keeps the lock and exits with an error. Other unresolved cases can still
take the full timeout.

During a systemd stop or restart with one healthy managed `109c` or `106b`,
the service can log `service_detached` and save `restart_detached`. Since
`-30` the service waits for the first successful device scan before comparing boot IDs.
Only the same free interface in the same boot can resume this way. Neither
detachment nor shutdown confirms stock return. Since `-35`, Pause can
hand the verified interface directly to `xpad` under the same ID. Explicit
release and uninstall still require verified stock return or stable absence
for these two receivers.

For a confirmed systemd restart with a single healthy receiver from the other 18 profiles,
the service checks that the session ended and that the same device
returned to `xpad`. Only the first scan within 30 seconds in the same boot
can authorize one new attempt for that exact instance. A saved pause, a
failed return or a start limit still prevents takeover.

After a confirmed END, a manual return can exceed its 30-second
deadline. If systemd then requests a stop, driver `-44` can report
`stop_blocked` earlier. The same process must still have evidence for
the same native instance and binding. It checks the pending stop
and the instance again after at least one second. The stop fails and
retains the lock and any saved pause. An unclear identity or a change
of process can still require the full 75-second stop deadline.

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
from the corresponding source archive. For a Git build of ALPHA.4, check
out `e944c0b181618f7848e4730f9ebc08bb5439a5d1` with the driver commit
`de5bdf7abb1b41aef082005770698f463d8d4fe9` in its history. The driver
inputs include the original package documentation. The source manifest
`project/driver-44/SHA256SUMS` for `SOURCE_DATE_EPOCH=1798660545` has SHA-256
`efb5761d9961d8bf0c36f8a65846d4597ceb1adfbe890afff5458499ea13b298`.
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
   Use the [ALPHA.4 source archive](RELEASE_ALPHA_4.md#checksums) for
   `project/companions`. Verify its manifest and follow the included
   `README.md` to run `rebuild-steam.py` for `gamesir-native-steam 0.1.0.alpha3-4`.
   Keep the unchanged PRE-ALPHA.3 Gamescope package. Place `tmr.pkg.tar.gz`,
   `steam.pkg.tar.zst` and `gamescope.pkg.tar.zst` alongside the driver.
   Use `scripts/package_control_center.py stage --desktop-driver DRIVER_FILE --dest OVERLAY`.
   The overlay contains only project files and cannot be compressed alone.
3. Verify the [ALPHA.3 AppImage, distribution lock and source archive](RELEASE_ALPHA_3.md#checksums).
   Extract the alpha46 AppImage and source kit separately. Run
   `scripts/prepare_control_center_distribution.py` with `--previous` pointing
   to the extracted alpha46 AppDir, `--sources` to the alpha46 kit and `--lock`
   to its distribution lock. Set `--current` to the new overlay AppDir,
   `--desktop-sources` to the **alpha47** kit’s `project` directory and
   `--dest` to a new directory. This retains the reviewed x86-64 libraries.
4. Verify the [original alpha2 runtime container](evidence/PRE_ALPHA4_PUBLICATION_20261022.json).
   Run `scripts/package_control_center.py image` on the prepared AppDir with
   that container, its full SHA-256, `--epoch 1798723640` and a trusted
   local mksquashfs. Check the output manifest and the image
   against the new source lock. The optional `desktop --extract-and-run`
   subcommand stages a launcher without registering it on a live desktop.

Run `make test`, `make test-control-center-ui` and the AppImage flag
`--bundle-desktop-self-test`. The latter runs a real nonprivileged loader
probe and simulated workflows for both desktop distributions. The source
kit predates the final release notes. Use the current
[ALPHA.4 build guide](COMPACT_REBUILD.md) for alpha47 and keep the
original files intact for byte comparisons.

## Verification scope

### ALPHA.4 · extra buttons in Steam Input

On a red G7 Pro (`3537:109c`, USB revision `0157`) with driver `-44`, Steam
registered L4, R4, L5 and R5 separately on KDE Plasma and in a nested
Gamescope window. These tests used a temporary mapping. The packaged
integration generated the same mapping for this receiver. We simulated
all 20 classic receiver IDs with the system and Steam SDL libraries.
A dedicated Gamescope login and individual games remain untested.

### ALPHA.3 · firmware, profile and motion checks

The [hardware audit](RELEASE_AUDIT.md) separates the physical red
G7 Pro test on driver `-44` from the KDE layout correction and earlier
Phantom Blade Zero tests. One repeat read of profile 3 timed out on
`109c`. If this occurs, wait briefly and reload before editing.


### ALPHA.2 compact dashboard and controller profiles

On CachyOS `7.4.0-6-cachyos`, alpha37 read 42 settings from profile 1 of
a physical red G7 Pro (`109c`) over the active `-38` connection. The app
showed 500 Hz, the setting stored on the controller. This test did not
measure the USB report rate. The dashboard and input test agreed on all
four D-pad directions, L3, R3 and all four extra buttons. Both sticks,
both triggers, battery and the gyro cube responded. The receiver stayed
connected. No calibration or profile write was performed with alpha37.

A separate test with alpha36 and the same driver changed the left grip
strength from 100% to 99% and restored it to 100%, with readback each
time. That test used the same red G7 Pro. **8K testing was simulation only.**


### ALPHA.1 receiver profiles and updates

A red `109c` stayed on the same USB instance during the upgrade from
`-36` to `-37` on CachyOS `7.4.0-4-cachyos`. An earlier alpha33 build
installed the identical driver package without rebooting. All 100 samples
over five seconds included sticks, triggers and three gyro axes. Battery
status showed 96%. This check did not test full travel, vibration,
calibration or a subsequent reboot.

Two independent ALPHA.1 builds matched. All six bundle self-tests passed
on each. Simulations covered all 20 profiles, including the 16 new profiles
that still need real controller tests. In isolated tests, the original
alpha25, alpha26, alpha27, alpha28, alpha31 and alpha32 updaters downloaded
and launched alpha33 with a local test catalog. These checks exercised the
AppImage handoff separately from driver installation and public delivery.


### PRE-ALPHA.15 shutdown after interrupted suspend

On CachyOS `7.4.0-4-cachyos`, alpha32 upgraded `-35` to `-36` with the
receiver plugged in. With the red G7 Pro off, an interrupted suspend
reproduced the change from `109c` to `0575/usbhid`. On reboot the
service stopped successfully in 1.046 seconds. It had taken 75.195
seconds and failed on power-off with `-35`. The measurements cover
the service stop alone. The wake source remains unknown.

The build passed 2,678 automated tests, 109 SDL cases and six AppImage
self-tests. Two builds reproduced the AppImage, package and source archive.
Separate virtual machine tests covered power-off and reboot after both
complete and interrupted suspend, using simulated USB devices.
[Hardware and simulation results](RELEASE_AUDIT.md)

### PRE-ALPHA.14 direct xpad handoff

The alpha31 build passed 2,656 automated tests, 109 SDL cases and six
AppImage self-tests. Two builds reproduced the AppImage, driver package
and corresponding sources. Simulations covered all four receiver IDs,
including failed handoffs and a sleeping controller.

On CachyOS `7.4.0-4-cachyos`, alpha31 upgraded a red G7 Pro from `-34` to
`-35` with the receiver plugged in. In one cycle the same `109c` interface
moved to `xpad` 1.24 seconds after session end. Sticks, triggers, D-pad and
buttons registered there. Neither stick click was recorded. On resuming,
GameSir inputs were ready 1.01 seconds after takeover began. All 1,300
subsequent samples over 65 seconds included valid stick, trigger, gyro
and battery readings. These times exclude system authorization.

This test did not cover a `100a` return, removal, vibration, calibration or
other editions. The direct switch with `-35` on `105e`, `106b` and `0924`
has only been simulated. [Detailed results](RELEASE_AUDIT.md)

### PRE-ALPHA.13 menu updates

For alpha28, 2,589 automated tests, 109 additional SDL checks and all six
AppImage self-tests passed. Both builds produced identical AppImages,
source archives and driver packages. The driver matched PRE-ALPHA.12.

Tests in temporary home directories covered versioned and fixed launcher
names, direct updates, skipped versions and reopening offline. They used
the alpha26 and alpha27 updater code and simulated alpha28 catalog data.
A successful switch left two managed AppImages. Tests also covered
interrupted writes, failed cleanup, invalid files and a full disk.
Driver and hardware results below come from earlier releases.

### PRE-ALPHA.12 update checks

For alpha27, 2,567 automated tests, 109 additional SDL checks and all six
AppImage self-tests passed. Two independent builds produced identical
AppImages, source archives and driver packages. The driver also matched
the package from PRE-ALPHA.11.

In isolated tests, the alpha27 AppImage exited without changing the existing
downloads when its launcher disconnected or sent an invalid acknowledgement.
Simulated updates covered a full disk, retry after a failed launch and
cleanup after a successful handoff. A read-only check on CachyOS found
`-32` installed and no pending driver update. The receiver was waiting for
the controller. No new physical controller or reboot test was performed.

### PRE-ALPHA.11 hardware and simulated checks

For alpha26, 2,545 automated tests and 109 additional SDL checks passed.
Both builds passed all six AppImage self-tests and produced byte-identical
images and corresponding source archives. Tests of service restarts with
`105e` and `0924` used simulated active and waiting controllers.

On CachyOS with kernel `7.4.0-2-cachyos`, alpha26 upgraded `-31` to `-32`
with the Sunset BLVD receiver attached. The same `3537:0924` device
switched from `xpad` to `gs_native` without unplugging or rebooting.
The app reported a connected controller in all 50 reads. Stick and trigger
values were in range, the battery was readable and all 50 samples included
three finite gyro values. The observed stick position stayed constant.

The checks did not cover full axis travel, gyro orientation, individual
extra buttons, physical vibration or stick calibration. A full reboot,
fresh installation, removal and Garuda hardware testing also remain
open for alpha26. See the [PRE-ALPHA.11 release notes](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/RELEASE_PRE_ALPHA_11.md#english).

### Earlier checks

On CachyOS with kernel `7.4.0-2-cachyos`, alpha25 upgraded `-30` to `-31`
with a standard `109c` receiver attached, without unplugging or rebooting.
During a later reboot the service stopped in 1.25 seconds while waiting
for the controller (`receiver_wait`). It restarted automatically. Inputs
were ready 1.13 seconds after the native `109c` identity appeared. All
50 checks of sticks, triggers and gyro passed at each stage, before and
after the upgrade and again after reboot. The battery was readable.

This was a normal reboot with a confirmed session end. Return to `100a/xpad`
remained unconfirmed. The blocked return path and `106b` were simulated
for `-31`. These hardware checks did not cover a full power-off, fresh
installation, removal, Garuda, vibration or calibration. See the
[release notes](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/RELEASE_PRE_ALPHA_10.md#english).

On CachyOS, alpha23 upgraded `-29` to `-30` with an active standard `109c`
receiver attached, without rebooting. On a separate service restart, the
service stopped in 1.32 seconds. The gap between valid sensor readings
was 2.564 seconds on the same USB device. During a later PC reboot, the
service stopped in 1.28 seconds and started automatically on boot. After
the controller was switched on, all 100 input checks passed. These checks
did not cover a full power-off, fresh installation or removal. See the
[PRE-ALPHA.9 release notes](RELEASE_PRE_ALPHA_9.md).

For comparison only, PRE-ALPHA.7 used driver commit
`a7cae5e715d499783c0c1a29aa6fc0f1de55c4fd` and 203 source inputs. Their
archive at `SOURCE_DATE_EPOCH=1798012800` had SHA-256
`67fd194dfe48c60fad167ed14defcb568186b9c28baf91d4b6ab90f807ee414f`.
The alpha19 image epoch was 1798015800.
