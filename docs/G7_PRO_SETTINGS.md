# G7 Pro · Controller-Einstellungen in ALPHA.3

[AppImage alpha46 mit Treiber `-44`](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/RELEASE_ALPHA_3.md#deutsch)
nutzt bei sechs Funkempfängern die laufende GameSir-Verbindung. Für den
[G7 Pro 8K](G7_PRO_8K.md) gilt eine separate Anleitung.

## Firmware und Einstellungen

Die Windows-Aufnahmen des normalen G7 Pro zeigen zwei Firmwarestände für
den Controller (6.2.8 und 6.3.9) und den Empfänger (6.0.7 und 6.1.5).
Die App zeigt die gemeldeten Versionen nach dem Lesen an. Fehlende
Versionsangaben und unbekannte Versionsnummern sperren keine Profile.
Die App installiert keine Firmware. Bei gemeldetem Shift-Profil die
Shift-Taste loslassen und **Neu lesen** wählen. Profil 5 bleibt geschützt.

* **Sticks** bietet eine Auflösungsauswahl für die beobachtete Einstellung
  an Position 50. Position 82 bleibt unverändert. Links und rechts lassen
  sich getrennt auf Kreis oder Rohdaten stellen.
* **Trigger** und **Sticks** verwenden die gemessenen S-Kurvenpunkte.
  Für die genaue Rückkehr zu einer früheren Kurve die ursprünglich
  angezeigte Variante wählen, beispielsweise **Linear (Variante)**.
  Unbekannte oder leere Kurven werden nicht ersetzt.
* **Tasten** bietet zusätzlich zur bisherigen Belegung die Diagonalsperre,
  den Tausch von Stick und Steuerkreuz und die bestätigte Zuordnung X auf A.
  Andere vorhandene Zuordnungen für X bleiben unangetastet.
* **Vibration** trennt die Stärke der vier Motoren von den Betriebsarten
  Aus, Erzwingen und Synchronisieren für LT und RT.
* **Gyro** erlaubt die belegten Umkehrungen beim Zielen und Neigen.
  Sie betreffen die Zuordnung im Controller. Die Linux-Sensordaten
  bleiben davon unabhängig.

Die getrennte Triggerkalibrierung ist experimentell und nur für den
per Funk aufgezeichneten Empfänger `3537:105e` vorgesehen. Erst nach
Bestätigung starten. Nach Abbruch oder unbestätigtem Abschluss den
Controller aus- und wieder einschalten. Ein eigener Abbruchbefehl
für Trigger ist nicht belegt. Die bestehenden Stick-Befehle bleiben
getrennt. Die Triggerkalibrierung muss unter Linux noch am ZZZ geprüft werden.

## Funkbetrieb

1. Die AppImage starten und den Treiber installieren oder aktualisieren.
   Die Systemfreigabe richtet für das lokale Konto den Zugang über die
   Gruppe `gamesir-native-profiles` ein. Auch andere Programme dieses
   Kontos können damit die freigegebenen Einstellungen lesen und ändern.
   Die Gruppe gewährt weder allgemeine USB-Rechte noch Administratorrechte.
2. Einen einzelnen eingeschalteten G7 Pro mit seinem Empfänger verwenden.
   Sobald er im nativen Betrieb Eingaben liefert, lädt die App im Hintergrund
   das aktive Profil. Die App fordert dafür kein Passwort an und lässt
   die Verbindung aktiv.
   Eine bewusst gesetzte Pause bleibt bestehen, bis du **Fortsetzen** wählst.
3. Auf der Startseite das gewünschte Profil 1 bis 4 zum Bearbeiten
   auswählen. Das Spielprofil wechselst du mit der Profiltaste am
   Controller. Wähle danach **Neu lesen**.
4. Eine Kachel öffnen, Werte bearbeiten und
   mit **Prüfen** und **Speichern** bestätigen. Währenddessen
   die Verbindung und das aktive Profil unverändert lassen. Die Abfragerate
   (250, 500 oder 1000 Hz) einzeln ändern. Die Ladestation und der Ruhemodus
   gelten gemeinsam für alle Profile. Eine geänderte Einstellung kann sich
   unmittelbar auf das Spiel auswirken.
5. Bei einem Abbruch oder einer unbestätigten Änderung zuerst neu lesen.
   Ein Teil der Werte kann schon gespeichert sein. Es gibt keine automatische
   Wiederholung des Schreibvorgangs. Bei einem fehlenden Profilzugang nach
   manueller Treiberinstallation **Treiber verwalten** → **Reparieren** wählen.

Je nach gelesenen Werten sind Stick- und Triggerbereiche, Kurven,
Achsenumkehr, Auflösung, Empfindlichkeit, Kurzhub, die vier Motorstärken,
Gamepad-Belegungen für L4/R4/L5/R5 sowie Dockhelligkeit und Ruhezeit
bearbeitbar. Das Gyro-Ziel setzt ein bekanntes einfaches Aim-Profil voraus.
Unbekannte oder nicht initialisierte Einträge bleiben unangetastet.
Der Live-Gyrotest und die Kalibrierung arbeiten unabhängig vom Profileditor.

## Umfang und Grenzen

Die Live-Anzeige bleibt für die [20 Funkkennungen](G7_PRO_VARIANTS.md)
des normalen G7 Pro verfügbar. Für die Profilbefehle müssen USB-Kennung,
Geräteprüfung und Profilformat passen. Alle Einträge haben die
Herstellerkennung `3537`. Die Tabelle benennt unterstützte Zuordnungen im
Code. Der [Hardwaretest](RELEASE_AUDIT.md) mit dem roten G7 Pro und
dem Treiber `-44` bestätigte die Firmwareanzeige (Controller 2.5.5,
Empfänger 1.5.7) und die vier Profile bei eingestellten 500 Hz. In
Profil 1 änderten wir den linken Griffmotor von 100 auf 99 Prozent
und zurück. Alle 991 gelesenen Profil- und Dockbytes stimmten danach
wieder überein. Für die übrigen Einträge liegt für diese Version
keine entsprechende Linux-Hardwareprüfung vor.

**Wenn Einstellungen fehlen** · Im Test lieferte Profil 1 alle 51 Werte.
In Profil 2 bis 4 waren die vier Kurven leer und beide Kurzhubwerte
unbekannt. Deshalb blieben dort jeweils 45 Einstellungen sichtbar.
Beim erneuten Lesen von Profil 3 kam es einmal zu einer Zeitüberschreitung.
Nach einer kurzen Pause ließen sich alle Profile wieder auslesen.
Warte bei einer Zeitüberschreitung kurz und wähle **Neu lesen**, bevor
du etwas änderst.

| Edition | Nativer Funkbetrieb | USB-Datenkabel |
| --- | --- | --- |
| Standard | `109c` | `109b` |
| Dragon’s Dogma 2 | `106b` | `106a` |
| Zenless Zone Zero | `105e` | `105d` |
| White | `1004` | `1003` |
| Amazon | `10bb` | `10ba` |
| Wuchang Fallen Feathers | `10a8` | `10a7` |

Für andere Funkkennungen, darunter Sunset BLVD, fehlt ein belegter
Zugang zu den Profilen. Für `100a`, generische HID-Geräte und unbekannte
Layouts löst der Editor keinen Moduswechsel aus.

**USB-Datenkabel** verwenden weiterhin den getrennten direkten USB-Zugang.
Dazu Spiele, Steam und andere Controller-Programme schließen und den
Empfänger entfernen. Der Manager muss im Leerlauf oder ohne Empfänger
pausiert sein. Wähle bei erkanntem Kabel **Controller-Einstellungen**.
Der Zugriff kann eine Systemfreigabe erfordern und die Eingabe kurz
unterbrechen. Die App prüft die Rückgabe an `xpad`.

## Schutz beim Speichern

Bei Funkbetrieb prüft der Dienst am lokalen Socket die Identität des
Aufrufers, die Kontofreigabe und die eindeutige aktive Verbindung.
Der Treiber prüft die laufende Sitzung und begrenzt die Profilbefehle.
Eine neue Verbindung, ein weiterer Lesevorgang oder ein veränderter
Ausgangszustand kann die Freigabe für den alten Stand ungültig machen.

Vor einem Speicherversuch ersetzt die App die letzte lokale Sicherung
für diese USB-Produktkennung und Profilnummer in
`~/.local/state/gamesir-native/g7-pro/last-<PID>-p<Nummer>.json`.
Zwei identische Geräte teilen sich diesen Platz. Dies ist eine Diagnosekopie.
Es erfolgt keine automatische Wiederherstellung. Der Ausgangszustand
wird erneut verglichen. Änderungen werden durch Zurücklesen geprüft.

## Quellen

Grundlage sind die [Gerätezuordnung](https://github.com/broroeror/deadband/blob/v0.9.1/vendors/gamesir/models/g7pro/protocol.py),
die [USB-Kommandos](https://github.com/broroeror/deadband/blob/v0.9.1/vendors/gamesir/control.py)
und die [Profilbedienung](https://github.com/broroeror/deadband/blob/v0.9.1/MANUAL.md)
von Deadband v0.9.1. Der [MIT-Hinweis](../tools/control_center/Deadband-MIT.txt)
liegt der AppImage und dem Treiberpaket bei.
