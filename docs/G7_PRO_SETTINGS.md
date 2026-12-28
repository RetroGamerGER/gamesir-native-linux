# G7 Pro · Controller-Einstellungen in der lokalen alpha35

**Testversion mit Treiber `-37`.** Die neue Oberfläche und die Profilzugriffe
wurden mit simulierten Geräten geprüft. Die Abnahme der neuen Funktionen an
echten Controllern steht aus. Die [8K-Version](G7_PRO_8K.md) verwendet einen
eigenen USB-Zugang.

## Spielen und Profile bearbeiten

Die Übersicht zeigt Sticks, Trigger und Tasten für die
[20 Funkkennungen](G7_PRO_VARIANTS.md) des normalen G7 Pro, sobald der
Treiber Live-Daten liefert. Die bisherigen Tests, die Stick-Kalibrierung,
Steam Input und Gamescope bleiben erreichbar.

1. Zum Bearbeiten der im Controller gespeicherten Profile Spiele, Steam und
   andere Controller-Programme schließen. Einen einzelnen eingeschalteten
   G7 Pro außerhalb des Docks verwenden.
2. **Controller-Einstellungen** öffnen. Bei Standard und Dragon’s Dogma 2
   über Funk zuerst **Pausieren** wählen. Nach der bestätigten Übergabe an
   xpad die Einstellungen erneut öffnen. Bei Kabelbetrieb den Empfänger
   entfernen und ein USB-Datenkabel verwenden.
3. Das gewünschte Profil 1 bis 4 auswählen und das Lesen bestätigen. Die
   Eingabe kann kurz aussetzen. Falls das System um Erlaubnis bittet, das
   Passwort nur im Systemdialog eingeben. Die App zeigt nach dem Lesen
   separat das zu diesem Zeitpunkt aktive Profil an. Das aktive Profil
   wechselt mit der Profiltaste am Controller.
4. Eine Gruppe bearbeiten, die Änderungen prüfen und bestätigen. Währenddessen
   die Verbindung und das aktive Profil unverändert lassen. Die Abfragerate
   (250, 500 oder 1000 Hz) einzeln ändern. Die Ladestation und der Ruhemodus
   gelten gemeinsam für alle Profile.
5. Bei einer unbestätigten Änderung das Profil vor weiteren Änderungen
   neu lesen. Ein Teil der Werte kann schon gespeichert sein. Bei einer
   unbestätigten USB-Rückgabe und ausbleibender Eingabe die Verbindung
   prüfen und gegebenenfalls das USB-Gerät neu verbinden. Für das native
   Spielen den Empfänger verwenden und eine vorher gewählte Pause mit
   **Fortsetzen** beenden. Die Pause bleibt auch über Neustarts erhalten.

Je nach gelesenen Werten sind Stick- und Triggerbereiche, Kurven,
Achsenumkehr, Auflösung, Empfindlichkeit, Kurzhub, die vier Motorstärken,
Gamepad-Belegungen für L4/R4/L5/R5 sowie Dockhelligkeit und Ruhezeit
bearbeitbar. Das Gyro-Ziel setzt ein bekanntes einfaches Aim-Profil voraus.
Unbekannte, komplexe oder nicht initialisierte Einträge bleiben unangetastet.
Der Live-Gyrotest und die Kalibrierung arbeiten unabhängig vom Profileditor.

## Umfang und Grenzen

Alle Kennungen haben die Herstellerkennung `3537`. Die Tabelle benennt
Kandidaten für den Profileditor. Sie ist kein Hardware-Testprotokoll.

| Edition | Empfänger | USB-Datenkabel |
| --- | --- | --- |
| Standard | `109c` nach bestätigter Pause | `109b` |
| Dragon’s Dogma 2 | `106b` nach bestätigter Pause | `106a` |
| Zenless Zone Zero | `105e` nur Live-Betrieb | `105d` |
| White | `1004` nur Live-Betrieb | `1003` |
| Amazon | `10bb` nur Live-Betrieb | `10ba` |
| Wuchang Fallen Feathers | `10a8` nur Live-Betrieb | `10a7` |

Für alle anderen Funkkennungen, darunter Sunset BLVD, fehlt ein belegter
Zugang zu den Profilen. Der bestehende native Funktionsumfang bleibt erhalten.
Für `100a`, generische HID-Geräte und unbekannte Layouts erfolgt kein
Moduswechsel. Nur für `109c` und `106b` schützt der Manager die überprüfte
xpad-Übergabe auch vor gleichzeitigem Fortsetzen während des USB-Zugriffs.
Für Kabel muss der Manager im Leerlauf oder ohne Empfänger pausiert sein.

Die App überprüft Gerät, USB-Schnittstelle, Endpunkte, xpad-Bindung und
Dienststatus vor jedem Zugriff. Bei fehlenden Zugriffsrechten öffnet ein
einmalig autorisierter Helfer den geprüften Geräteknoten. Er legt die
erhöhten Rechte vor der Übernahme der Schnittstelle ab. Die App richtet
keine dauerhaften USB-Rechte für den normalen G7 Pro ein. Nach dem Zugriff
prüft sie die Rückgabe an xpad am ursprünglichen Gerät.

Vor einem Speicherversuch ersetzt die App die letzte lokale Sicherung
für diese USB-Produktkennung und Profilnummer in
`~/.local/state/gamesir-native/g7-pro/last-<PID>-p<Nummer>.json`.
Zwei identische Geräte teilen sich diesen Platz. Dies ist eine Diagnosekopie.
Es erfolgt keine automatische Wiederherstellung. Die App vergleicht den
Ausgangszustand erneut und prüft Änderungen durch Zurücklesen. Bei Fehlern
wiederholt sie keine Schreibvorgänge.

## Quellen

Grundlage sind die [Gerätezuordnung](https://github.com/broroeror/deadband/blob/v0.9.1/vendors/gamesir/models/g7pro/protocol.py),
die [USB-Kommandos](https://github.com/broroeror/deadband/blob/v0.9.1/vendors/gamesir/control.py)
und die [Profilbedienung](https://github.com/broroeror/deadband/blob/v0.9.1/MANUAL.md)
von Deadband v0.9.1. Der [MIT-Hinweis](../tools/control_center/Deadband-MIT.txt)
liegt auch in der AppImage.
