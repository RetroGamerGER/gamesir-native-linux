# GameSir G7 Pro 8K PC · ALPHA.4

> [!IMPORTANT]
> **Der G7 Pro 8K benötigt für die App den XInput-Modus.** Wenn die App
> `3537:10b8` anzeigt, halte **Ansicht und Menü** links und rechts vom Logo
> einmal gleichzeitig zwei Sekunden gedrückt und lasse beide los. Die
> M-Taste bleibt frei. Warte, bis die App den Controller neu erkannt hat.
> Wenn XInput bereits aktiv ist, überspringe diesen Schritt.

[AppImage alpha47 herunterladen und prüfen](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/RELEASE_ALPHA_4.md#deutsch)
· [Hardwaretests nach Version](RELEASE_AUDIT.md)

**Die 8K-Unterstützung bleibt unverändert.** Das Update der optionalen
Steam-Integration betrifft nur die 20 bekannten Empfängerkennungen des
klassischen G7 Pro. Für den 8K bleibt der Treiber `0.1.0.alpha3-44` aktuell.

Die Phantom Blade Zero wurde mit früheren Entwicklungsständen an echter
Hardware geprüft. Die anderen sechs Editionen sind experimentell und
bisher nur simuliert.

## Erster Start auf CachyOS oder Garuda

1. Schließe Spiele, Steam und andere Controller-Programme. Verbinde
   einen eingeschalteten 8K per USB-Datenkabel oder 2,4-GHz-Empfänger.
   Nimm ihn vom Dock und starte die AppImage als normaler Benutzer.
2. Prüfe den Modus wie oben beschrieben. In XInput liest die App das
   aktive Profil und die Live-Daten automatisch, sobald sie Zugriff hat.
   Bei `10b8` zeigt sie nur die Anleitung und Diagnose. Die App sendet
   keinen Befehl für den Moduswechsel.
3. Wähle **USB einrichten**, wenn die App dies für Phantom Blade Zero
   anbietet. Die Systemfreigabe richtet die USB-Kompatibilität für Kabel
   (`0927`) und Funk (`0928`) sofort und bei jedem Systemstart ein.
   Bei **Zugriff erlauben** richtet die App nur die Zugriffsregel ein.
   Stecke Kabel oder Empfänger nach der Einrichtung einmal neu ein.
4. Für den Linux-Gyro und die vier Zusatztasten bei geschlossener App
   installiere den mitgelieferten Treiber über **Treiber & G7 Pro**.
   Bei einem ausstehenden Treiberupdate wähle **Treiber verwalten** →
   **Reparieren**. Prüfe danach in der 8K-Ansicht den Sensorstatus.
   Die automatische Profilerkennung ersetzt die Treiberinstallation nicht.
5. Prüfe die Live-Anzeige für Sticks, Trigger, Tasten und Akku. Unter
   **Gyro** lässt sich die Bewegung am 3D-Würfel prüfen. Die Zuordnung
   des Gyros zu einem Stick kann dafür ausgeschaltet bleiben.

Die Regel `70-gamesir-native-g7-8k.rules` gibt lokal aktiven Desktopbenutzern
und ihren Programmen Zugriff auf HID-Schnittstelle 1 der 14 Kennungen
in der Tabelle. Diese zweite Schnittstelle liefert im XInput-Modus
zusätzliche Daten. Der separate HID-Modus `10b8` ist dafür ungeeignet.
Der Dienst `gamesir-native-8k-usb.service` setzt die Kompatibilität nur
für die beiden Phantom-Kennungen. **Zugriff entfernen** entfernt die
eigene unveränderte Regel und die von der App eingerichtete USB-Kompatibilität.
Stecke das USB-Gerät anschließend neu ein. Das Treiberpaket lässt sich
getrennt unter **Treiber & G7 Pro** → **Treiber verwalten** deinstallieren.

**Diagnose kopieren** kopiert USB-Daten ohne Seriennummer, die App-Version
und verfügbare Zustandswechsel in die Zwischenablage. Kurze Aussetzer
können zwischen zwei Abfragen liegen. Die App verschickt diese Daten nicht.

## Erkennung der 26 USB-Kennungen

Alle Angaben verwenden die Herstellerkennung `3537`. Die Namen dienen der
Orientierung. Gerade bei Aimlabs ist die Zuordnung zu Kabel und Funk
noch vorläufig. Vor einer aktiven Sitzung prüft die App unter anderem die
Geräteinstanz, das XInput-Layout und die HID-Berichtsbeschreibung.

| Profil mit Einstellungen | Kabel | Empfänger |
| --- | --- | --- |
| Nioh 3 | `10c7` | `10c8` |
| Aimlabs | `10c5` | `10c6` |
| Royal2 | `1032` | `1033` |
| Championship | `10b7` | `10b9` |
| Schwarz | `1034` | `1035` |
| Weiß | `0913` | `0914` |
| Phantom Blade Zero | `0927` | `0928` |

- **Phantom Blade Zero** · Die Firmwareanzeige und der Gyro sind auf die
  geprüften USB-Revisionen `0229` und `0242` am Kabel sowie `0137` und
  `0142` über Funk begrenzt. Die App fragt am Kabel die Controller-Firmware
  ab, über Funk zusätzlich die des Empfängers. Unbekannte Revisionen
  sperren die normalen Profile bei passender Schnittstelle nicht.
  Die App installiert keine Firmware.
- **Nur Diagnose** für `10c9`, `10ca`, `10cb`, `10cc`, `10cd`, `10ce`,
  `10fb`, `10fc`, `10fd` und `10fe`. Bei `10cc` zählt die Schnittstelle.
  HID an Schnittstelle 1 führt zur 8K-Diagnose. Das experimentelle
  MechaBreak-Profil des bisherigen Treibers verlangt das separate GIP-Layout.
- **HID-Modus** bei `10b8`. Diese Kennung allein belegt weder eine bestimmte
  Edition noch einen USB-Fehler. Bei Verbindungsabbrüchen ist der Verlauf
  am selben USB-Port entscheidend. Auch [weiße Geräte](https://github.com/broroeror/deadband/issues/57)
  zeigen diese Kennung beim Moduswechsel. Der Treiber übernimmt diese Kennung nicht.
- **Ruhezustand** bei `0575` mit Produktname `Gamepad`. Die Kennung kann
  auch bei anderen Geräten auftreten. Warte auf die aktive Kennung.

## Einstellungen und Grenzen

Die App bietet vier Profile, Stick-Auflösung, Totzonen, Kennlinien,
Paddle-Belegung, Griffstärke und Gyro-Zuordnung auf einen Stick an, soweit
die gespeicherten Werte lesbar und bekannt sind. Die Beleuchtung gilt
profilübergreifend. Die Stick-Kalibrierung des
klassischen G7 Pro steht beim 8K nicht zur Verfügung. Der Treiber
`gs8_motion` stellt bei bestätigter Übernahme ein Gamepad und einen
eigenen Bewegungssensor für Linux bereit. Verwende in Steam oder Eden
das physische Gamepad. Der Test im Einstellungsfenster ersetzt keinen
Spieletest.

Vor dem Speichern sichert die App betroffene Register in
`~/.local/state/gamesir-native/8k/last-<PID>-p<Profil>.json`. Pro Kennung
und Profil bleibt ein Stand. Die App liest Änderungen zur Kontrolle zurück.
Bei Fehlern kann sie einzelne Änderungen auf derselben Geräteinstanz
zurücknehmen. Das gilt nicht für eine bereits angestoßene Änderung der
Abfragerate. Bleibt der Zustand unklar, lies die Einstellungen erneut.

Die App bietet für die **Abfragerate** 250, 500, 1000, 2000, 4000 und
8000 Hz an. Bestätige eine Änderung separat. Der Empfänger kann sich dabei
neu anmelden. Lass ihn eingesteckt, warte auf die erneute Erkennung und
prüfe die zurückgelesene Rate. Sie beschreibt die Einstellung. Die tatsächlich
erreichte Übertragungsrate erfordert eine getrennte Messung.

## Nachweise und Herkunft

Die [HID-Tests](../tests/test_eight_hid.py), [Einstellungstests](../tests/test_eight_settings.py)
und [Qt-Tests](../tests/test_eight_qml.py) verwenden simulierte Geräte.
Am Funkempfänger der Phantom wurden in früheren Testversionen unter
anderem beide Griffmotoren, die Wiederverbindung nach einem Wechsel
der Abfragerate und die Bewegungsanzeigen in Steam und Eden bestätigt.
Die [Testergebnisse](RELEASE_AUDIT.md) nennen die jeweiligen Versionen.
Die Tests für alpha46 und alpha47 mit Treiber `-44` am 8K wurden simuliert.
Der Steam-Eingabetest unter Plasma und im Gamescope-Fenster für ALPHA.4
galt dem roten G7 Pro ohne 8K.

Grundlage sind die [8K-Profile](https://github.com/broroeror/deadband/blob/v0.9.1/controller_profile.py#L524-L614),
die [unbestätigten Kennungen](https://github.com/broroeror/deadband/blob/v0.9.1/vendors/gamesir/known_ids.py#L24-L34)
und der [Eingabeparser](https://github.com/broroeror/deadband/blob/v0.9.1/vendors/gamesir/enhanced.py#L36-L97)
von Deadband v0.9.1. Danke an broroeror und die Mitwirkenden.
Copyright (c) 2026 broroeror. Der unveränderte [MIT-Lizenztext](../tools/control_center/Deadband-MIT.txt)
liegt der App bei.
