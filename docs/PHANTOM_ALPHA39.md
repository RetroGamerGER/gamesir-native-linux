# G7 Pro 8K · Phantom Blade Zero · lokaler Versuch mit alpha39

## Gyro in der App

Nach **8K verbinden** öffnet **Gyro** den Test mit dem 3D-Würfel. Die
Stick-Zuordnung darf auf „Aus“ bleiben. **Zentrieren** setzt nur die Ansicht
zurück. Die Orientierung ist relativ und kann mit der Zeit abweichen. Bei
einem Signalausfall wird die letzte Bewegung nicht weitergerechnet.

An einer Phantom Blade Zero wurden am Kabel (3537:0927, bcdDevice 0229)
und am Empfänger (3537:0928, 0137) die drei Drehrichtungen beobachtet.
Andere 8K-Firmwarestände behalten die bestehenden Bedienelemente. Die
neue Auswertung verändert weder Abfragerate noch Controllerprofil.

| Messung | Funk | Kabel |
|---|---:|---:|
| Ausgewertete Live-Berichte | 22.482 | 25.503 |
| Erweiterte Berichte pro Sekunde, ungefähr | 125 | 250 |
| Waagerechte Linksdrehung, geschätzte Hauptachse | 94° | 93° |
| Rückdrehung, geschätzte Hauptachse | −97° | −93° |

Die Werte beschreiben die erweiterten HID-Berichte. Sie messen weder die
XInput-Abfragerate noch die interne Abtastrate des Sensors. Die Handbewegungen
bestätigen die Achsen und die Größenordnung. Eine präzise Kalibrierung steht aus.

## Report layout and evidence

The existing HID profile/live exchange elicits 64-byte report 0x12. On the
two measured revisions, offsets 13/15/17 are signed little-endian angular
rates. Positive X raises the USB edge, positive Y turns it left, positive Z
raises the right grip. Offsets 19/21/23 track gravity at rest and respond to
linear motion. In the neutral position the second component was near +8192.
Use 2000 / 32768 degrees/s per count and 8192 counts/g as experimental scales.
A flat left turn also produced a smaller Z component. No exact board alignment,
factory offset or sensor part number is inferred.

The wrapping little-endian counter at offset 10 advanced approximately
216,000 counts/s against host monotonic time. The decoder uses its differences
to space samples from a single queued read. It excludes stale frames, ignores
duplicates and starts a fresh segment on a clock discontinuity. The motion
path requires an identified controller, valid layout, fresh non-empty gamepad
data and plausible report structure. The profile field named gyro only selects
stick mapping. It is not a sensor sample.

## Optional Linux experiment

The ordinary alpha39 AppImage still packages the released DKMS driver -38.
The separate [gs8_motion test module](../experimental/gs8_motion/gs8_motion.c)
does not autoload and is not installed by the app. It requires a separately
approved, supervised test on a specific existing USB instance. Do not treat
it as a persistent installation, a production driver or an automatic fallback.

On the test host xpad returned ENOENT for EVIOCGUNIQ. SDL could not associate
a standalone sensor with that pad. The experiment registers a Linux sensor
before registering the matching gamepad and gives both a shared, nonempty
instance ID. Only interface 0 changes ownership. Interface 1 stays on usbhid.
The app sends verified input reports to a restricted per-interface node only
when this module is bound. The kernel feed emits angular velocities and
acceleration only. A timeout, pause or close clears the previous values.
The app must be connected and polling. Without access to that node the local
cube is still available. “Linux-Sensor aktiv” confirms a successful transfer,
not that a specific game has selected or enabled the sensor.

A module build, simulated SDL probes and live SDL measurements are separate
checks. Steam Input and Eden each need their own application-level acceptance.

## Messungen mit dem Zusatzmodul am 30. Dezember 2026

Auf CachyOS mit Kernel `7.4.0-6-cachyos` lief die Oberfläche aus der
geprüften alpha39 jeweils rund eine Minute mit der Phantom Blade Zero.
Die Messung nutzte eine getrennte App-Sitzung und ein temporär geladenes
Modul. Profil, Abfragerate und Stick-Zuordnung blieben unverändert.

| Beobachtung | Kabel 0927 | Funk 0928 |
|---|---:|---:|
| Änderungen der Würfelausrichtung | 678 | 617 |
| Oberfläche mit aktivem Linux-Sensor | 1.482 von 1.482 | 1.477 von 1.477 |
| Gyro-Ereignisse pro SDL-Test in 15 Sekunden | 3.745 | 1.872 |
| Beschleunigungsereignisse pro SDL-Test in 15 Sekunden | 3.745 | 1.872 |
| Beide Sticks, beide Trigger und A/B über Linux | bestätigt | bestätigt |
| Steuerkreuz über das Zusatzmodul | alle Richtungen | im Messfenster offen |
| Zurück bei xpad, Testmodul entladen | ja | ja |

SDL3 und SDL2-Compat erkannten jeweils ein Gamepad mit beiden Sensoren.
Die beiden Programme lasen gleichzeitig dieselben Ereignisse über die
Linux-Eingabegeräte. Die Zähler werden daher nicht addiert. Beide Sensoren
reagierten auf allen drei Achsen. Steam Input und Eden wurden nicht gestartet.

Die App liest das Steuerkreuz über die separate HID-Schnittstelle.
Dort wurden alle vier Richtungen über Funk bereits in alpha38 gemessen
und vom Nutzer bestätigt. Im Funkprotokoll des Zusatzmoduls fehlen
Richtungsereignisse auf den beiden XInput-Achsen. Das reicht weder als
Fehlernachweis noch als Bestätigung auf diesem zweiten Eingabeweg.

Beim ersten Kabelversuch lief die Frist nach zwei Sekunden ohne
Gamepad-Paket ab. Die Rückgabe an xpad funktionierte. Die korrigierte
Version wartet im Zustand `waiting` auf die erste gültige Eingabe und
meldet erst dann `confirmed`. Das funktionierte am Kabel und per Funk.
Am Kabel arbeitete der Würfel auch mit dem normalen xpad-Treiber, ohne
Linux-Sensor. Der Nutzer bestätigte die dargestellten Bewegungen.

Beim Lösen von xpad protokollierte der Kernel auf beiden Verbindungen
`usb_submit_urb failed with result -2`. Die Ursache ist offen. Die
Rückgabe an dieselbe USB-Instanz und das Entfernen des temporären
Sensorknotens wurden jeweils geprüft. Eine Warnung zur veralteten
Warteschlange des Testmoduls am Kabel wurde vor dem Funkversuch
korrigiert. Sie trat dabei nicht wieder auf. Ein erneuter Kabelversuch
mit genau diesem letzten Modulstand steht aus.

## Spätere lokale Einrichtung

Die Versuche oben betrafen den zeitlich begrenzten Prototyp. Die
[separate Einrichtung für den Dauerbetrieb](../experimental/gs8_motion/README.md)
verwendet ein eigenes DKMS-Modul und eine sitzungsgebundene Zugriffsregel.
Beim Start und beim Einstecken prüft der Dienst die Geräteinstanz. Die
AppImage selbst und der reguläre Treiber `-38` bleiben davon unabhängig.
Für die Bewegungsdaten in Linux muss alpha39 mit der Phantom verbunden bleiben.

## Erweiterte alpha39 für sieben 8K-Editionen

| Edition | USB-Kabel | Empfänger | Stand der Gyro-Prüfung |
|---|---|---|---|
| Phantom Blade Zero | `0927` | `0928` | Hardware mit Geräteversion 0229 bzw. 0137 |
| Black | `1034` | `1035` | experimentell |
| White | `0913` | `0914` | experimentell |
| Royal2 | `1032` | `1033` | experimentell |
| Championship | `10b7` | `10b9` | experimentell |
| Aimlabs | `10c5` | `10c6` | experimentell |
| Nioh 3 | `10c7` | `10c8` | experimentell |

Alle Kennungen gehören zum Hersteller `3537`. Die sechs weiteren Editionen
verwenden vorläufig die Messwerte für Achsen, Umrechnung und Zeitbasis
der Phantom. Der Würfel und die Linux-Sensorübergabe setzen ein passendes
USB-Layout und plausible Daten voraus. Die Anzeige nennt diesen Stand
experimentell. Die Simulation bestätigt den Programmablauf. Achsen,
Richtung und Empfindlichkeit auf echten Geräten sind noch offen.
Die alternative Kennung `10b8` und der Ruhezustand `0575` lösen keine
Übergabe aus. Die bisherige USB-Kompatibilitätseinstellung der Phantom
bleibt auf `0927` und `0928` beschränkt.

## Abnahme mit der dauerhaften Einrichtung am 30. Dezember 2026

Die erweiterte alpha39 lief mit dem separat installierten Zusatzmodul
unter `7.4.0-6-cachyos`. Nach dem Aufwachen meldete sich die Phantom
Blade Zero zunächst als `10b8`. Einmaliges Drücken von Ansicht und Menü
für zwei Sekunden wechselte den Empfänger zu `0928` (0137).

Die erste automatische Übernahme fiel wegen einer falschen Pfadprüfung
auf xpad zurück. Nach der Korrektur auf `/dev/input/event*` registrierte
der erneut gestartete Dienst Gamepad und Sensor an derselben USB-Instanz.
Beim Ablösen meldete xpad erneut den Fehler `-2`. Die Ursache ist offen.

Über Funk kamen jetzt auch am Linux-Gamepad alle vier Richtungen des
Steuerkreuzes an. Bei verbundener App öffneten erst Eden und danach
Steam jeweils Gamepad und Sensor. In beiden Einstellungsansichten
bestätigte der Tester Kippen, Rollen und Drehen bei ruhenden Sticks.
Die Prüfung umfasste kein Spiel. Die automatische Übernahme nach
Neustart, Standby oder erneutem Einstecken mit der korrigierten
Pfadprüfung sowie die Abnahme der anderen Editionen stehen noch aus.
