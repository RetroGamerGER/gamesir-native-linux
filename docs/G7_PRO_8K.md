# GameSir G7 Pro 8K PC · ALPHA.2

> [!WARNING]
> **Noch an keinem echten G7 Pro 8K getestet.** Alle 8K-Tests dieser App
> liefen ausschließlich in der Simulation. Das gilt für alle Editionen,
> sowohl per Kabel als auch per Funk. Der rote G7 Pro aus dem Praxistest
> ist ein anderes Modell.

[AppImage alpha37 herunterladen und prüfen](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/RELEASE_ALPHA_2.md#deutsch)
· [Funktionen beider Modelle](COMPACT_ALPHA37.md)

Die App nutzt für den 8K einen eigenen HID-Zugang. Sie lässt den normalen
Spieletreiber gebunden. Der mitgelieferte Treiber `-38` ist für die
[20 Funkkennungen des bisherigen G7 Pro](G7_PRO_VARIANTS.md) vorgesehen.

## Erster Start auf CachyOS oder Garuda

1. Schließe Spiele und andere Konfigurationsprogramme. Verbinde einen
   eingeschalteten Controller per USB-Kabel oder 2,4-GHz-Empfänger und nimm
   ihn vom Ladedock. Starte die AppImage als normaler Benutzer.
2. Die Erkennung liest zunächst nur USB-Metadaten. Erst nach Bestätigung von
   **8K verbinden** öffnet die App den geprüften HID-Kanal und sendet etwa
   alle 500 ms ein Signal, um den Datenstrom aufrechtzuerhalten.
3. Fehlt der Zugriff, kannst du **Zugriff erlauben** wählen. Die
   Systemfreigabe richtet die udev-Regel `70-gamesir-native-g7-8k.rules`
   ein. Sie gibt lokal aktiven Desktopbenutzern und damit auch ihren
   Programmen Zugriff auf HID-Schnittstelle 1 der zwölf Profilkennungen
   und des Kandidaten `0928`. **Zugriff entfernen** entfernt die eigene
   unveränderte Regel. Stecke das USB-Gerät nach beiden Vorgängen neu ein.
4. Prüfe Sticks, Trigger, Tasten, Akku und Ladeanzeige. Bei freigegebenen
   Modellen löst **Vibration** → **Links testen** oder **Rechts testen**
   einen kurzen Impuls im jeweiligen Griff aus. **Diagnose kopieren**
   kopiert die App-Version und verfügbare USB-Daten ohne Seriennummer
   in die Zwischenablage. Bei einem Wechsel enthält die Kopie auch die
   letzten acht beobachteten Zustandswechsel in der 8K-Ansicht. Kurze
   Aussetzer können zwischen zwei Abfragen liegen. Die App verschickt
   diese Daten nicht.

## Erkennung der 25 USB-Kennungen

Alle Angaben verwenden die Herstellerkennung `3537`. Die Namen dienen der
Orientierung. Gerade bei Aimlabs ist die Zuordnung zu Kabel und Funk
noch vorläufig. Vor einer aktiven Sitzung prüft die App unter anderem die
Geräteinstanz und die HID-Berichtsbeschreibung.

| Profil mit Einstellungen | Kabel | Empfänger |
| --- | --- | --- |
| Nioh 3 | `10c7` | `10c8` |
| Aimlabs | `10c5` | `10c6` |
| Royal2 | `1032` | `1033` |
| Championship | `10b7` | `10b9` |
| Schwarz | `1034` | `1035` |
| Weiß | `0913` | `0914` |

- **Live-Vorschau** für `0928`. Ein [Bericht in Deadband #29](https://github.com/broroeror/deadband/issues/29)
  mit [angehängter Diagnose](https://github.com/user-attachments/files/34165194/GameSir.G7.8K.Pro.Phantom.Blade_DeadBand-git_PostWindows_probe2.txt)
  deutet auf Phantom Blade Zero hin. Modell und zugehörige zweite Kennung
  sind unbestätigt. Profilwechsel, Schreibzugriffe auf Einstellungen und
  Motorbefehle bleiben gesperrt.
- **Nur Diagnose** für `10c9`, `10ca`, `10cb`, `10cc`, `10cd`, `10ce`,
  `10fb`, `10fc`, `10fd` und `10fe`. Bei `10cc` zählt die Schnittstelle.
  HID an Schnittstelle 1 führt zur 8K-Diagnose. Das experimentelle
  MechaBreak-Profil des bisherigen Treibers verlangt das separate GIP-Layout.
- **HID-Modus** bei `10b8`. Diese Kennung allein belegt weder eine bestimmte
  Edition noch einen USB-Fehler. Bei Verbindungsabbrüchen ist der Verlauf
  am selben USB-Port entscheidend. Auch [weiße Geräte](https://github.com/broroeror/deadband/issues/57)
  zeigen diese Kennung beim Moduswechsel. Die App ändert keine Kernelparameter.
- **Ruhezustand** bei `0575` mit Produktname `Gamepad`. Die Kennung kann
  auch bei anderen Geräten auftreten. Warte auf die aktive Kennung.

## Einstellungen und Grenzen

Die App bietet vier Profile, Stick-Auflösung, Totzonen, Kennlinien,
Paddle-Belegung, Griffstärke und Gyro-Zuordnung auf einen Stick an, soweit
die gespeicherten Werte lesbar und bekannt sind. Die Beleuchtung gilt
profilübergreifend. Echte Stick-Kalibrierung, unabhängige Linux-Paddles und
Live-Gyrodaten für den Würfel oder Steam sind beim 8K noch offen.

Vor dem Speichern sichert die App betroffene Register in
`~/.local/state/gamesir-native/8k/last-<PID>-p<Profil>.json`. Pro Kennung
und Profil bleibt ein Stand. Die App liest Änderungen zur Kontrolle zurück.
Bei Fehlern versucht sie, die alten Werte auf derselben Instanz wiederherzustellen.
Bleibt der Zustand unklar, lies die Einstellungen erneut.

Die App bietet für die **Abfragerate** 250, 500, 1000, 2000, 4000 und
8000 Hz an. Bestätige eine Änderung separat. Der Empfänger kann sich dabei
neu anmelden. Lass ihn eingesteckt, verbinde den 8K erneut und prüfe die
zurückgelesene Rate. Sie beschreibt die Einstellung. Die tatsächlich
erreichte Übertragungsrate erfordert eine getrennte Messung.

## Nachweise und Herkunft

Die [HID-Tests](../tests/test_eight_hid.py), [Einstellungstests](../tests/test_eight_settings.py)
und [Qt-Tests](../tests/test_eight_qml.py) verwenden simulierte Geräte.
Kabel und Funk, Laden, Wiederverbindung nach einem Ratenwechsel, Standby
und Spielebetrieb benötigen noch eine Prüfung an echter Hardware.

Grundlage sind die [8K-Profile](https://github.com/broroeror/deadband/blob/v0.9.1/controller_profile.py#L524-L614),
die [unbestätigten Kennungen](https://github.com/broroeror/deadband/blob/v0.9.1/vendors/gamesir/known_ids.py#L24-L34)
und der [Eingabeparser](https://github.com/broroeror/deadband/blob/v0.9.1/vendors/gamesir/enhanced.py#L36-L97)
von Deadband v0.9.1. Danke an broroeror und die Mitwirkenden.
Copyright (c) 2026 broroeror. Der unveränderte [MIT-Lizenztext](../tools/control_center/Deadband-MIT.txt)
liegt der App bei.
