# GameSir Control Center alpha37 · ALPHA.2

> [!WARNING]
> **Der G7 Pro 8K wurde nur in der Simulation getestet.** Die App
> wurde noch an keinem echten G7 Pro 8K erprobt, weder per Kabel noch per Funk.

[Download und Prüfsummen](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/RELEASE_ALPHA_2.md#deutsch)
· [G7 Pro](G7_PRO_SETTINGS.md) · [G7 Pro 8K](G7_PRO_8K.md)

G7 Pro und G7 Pro 8K nutzen dieselbe Startseite. Die Live-Anzeige zeigt
Sticks, Trigger und Tasten. Beim G7 Pro öffnet ein Klick auf die Tastenleiste
den ausführlichen Eingabetest. Das Fenster passt bei 938 × 604 Pixeln mit
der regulären Anzeige auf eine Seite. Auf schmalen Bildschirmen ordnet die
App die Gruppen untereinander an.

| Bereich | G7 Pro | G7 Pro 8K |
| --- | --- | --- |
| Profil 1 bis 4 | Zum Bearbeiten lesen. Die Profiltaste am Controller bestimmt das aktive Profil. | Profilwechsel am Gerät nach Bestätigung |
| Abfragerate | 250, 500 oder 1000 Hz | zusätzlich 2000, 4000 und 8000 Hz |
| Sticks | Kurven und Kalibrierung | Auflösung und Kurven |
| Trigger | Totzonen, Kurven und Test | Totzonen und Kurven |
| Zusatztasten | Controller- und PC-Belegung | Controller-Belegung |
| Vibration | Stärke und Test für Griffe und Trigger | Stärke und Test für beide Griffe |
| Ladestation oder Beleuchtung | Licht und Ruhezeit | Ring und Dock |
| Gyro | Bewegungstest mit Würfel und Zielsteuerung, falls im Profil vorhanden | Zuordnung zum Stick |

Die Tabelle beschreibt die verfügbaren Funktionen je nach Anschluss, Gerät
und gelesenen Profilfeldern. Die gemeinsame Oberfläche erweitert keine
Gerätefreigabe. Beim G7 Pro mit Treiber -38 unterstützen sechs der 20
Empfängerkennungen den direkten Profilzugriff. Auch ohne diesen Zugriff
bleiben die jeweils verfügbaren Live-Tests und die Kalibrierung erreichbar.
Für die Kabelverbindung gibt es weiterhin den gesonderten Einstieg.
Beim 8K bleiben der separate Verbindungsdialog und die
[Schutzregeln für unbestätigte Kennungen](G7_PRO_8K.md) bestehen.

**Neu lesen** liest beim G7 Pro das aktive Profil. Die App kennzeichnet
abweichende Profile zum Bearbeiten. Ein Motorentest speichert keine Werte.
Zum Speichern von Profiländerungen ist eine Bestätigung erforderlich.

**Treiber verwalten** bündelt beim G7 Pro Pause, Reparatur und Deinstallation.
Bei einer gewollten Pause erscheint **Fortsetzen** auf der Startseite. Nach
einer fehlgeschlagenen Rückgabe richtet sich die angebotene Wiederherstellung
nach dem bestätigten Zustand des Empfängers. Der Status allein löst keine
Wiederverbindung aus.

ALPHA.2 enthält den Treiber `0.1.0.alpha3-38` für den G7 Pro. Der
[Update-Katalog](COMPACT_UPDATES.md#deutsch) führt diese Version als
Revision 16. Der technische Tag lautet `v0.1.0-pre-alpha.17`.
