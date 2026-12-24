# Alpha-Laufzeit und Besitzregeln

## PRE-ALPHA.15 · Revision -36 · Herunterfahren nach dem Standby

Beim Aufwachen kann sich der Empfänger am selben Anschluss von `109c`
auf `0575/usbhid` ummelden. Eine zuvor gesunde Sitzung kann dann beim
Ausschalten oder Neustarten geordnet enden, wenn die alte USB-Instanz
verschwunden ist. Der Dienst prüft den Auftrag von systemd, den Anschluss,
die neue Instanz und deren Bindung über mindestens eine Sekunde.
Er sendet keine USB-Befehle an das Ersatzgerät.

Der Eintrag `shutdown_hid_replaced` bestätigt diesen Sonderfall. Die
gespeicherte Zuordnung bleibt erhalten. Die Rückkehr zu `100a/xpad` ist
damit weiterhin offen. Für manuelles Pausieren, den Dienstneustart,
Updates und die Deinstallation gelten die bisherigen Bedingungen.
Bei unklaren Befunden bleibt die Sperre bestehen. Der Dienst protokolliert
eine abgelaufene Stoppfrist als `stop_timeout`.

Beim roten G7 Pro stoppte der Dienst mit -36 nach einem abgebrochenen
Standby beim Neustart in 1,046 Sekunden. Das Wecksignal bleibt ungeklärt.
Die [technische Beschreibung](MANAGER_RECONNECT_FIX.md) und die
[Testübersicht](RELEASE_AUDIT.md) trennen den Versuch am Gerät von den
zusätzlichen Tests mit simuliertem Empfänger.

## Lokale Revision -35 · Pause mit direkter Übergabe an xpad

Die App ab alpha31 sendet für den neuen Treiber `pause`. Der Dienst prüft
die verwalteten Sitzungen vor der Pause, speichert die Übernahmesperre
und beendet jede Sitzung einmal. Für `109c` und `106b` beobachtet er nach
erfolgreichem END zunächst eine Sekunde lang, ob der Empfänger von selbst
zu `100a/xpad` wechselt. Bleibt die ursprüngliche Instanz an `gs_native`,
prüfen Dienst und Kernel die Identität des Geräts, des Hubs und der
Schnittstelle 0 sowie beide Sitzungstoken. Der Kernel prüft vor dem Lösen
der Bindung, ob `xpad` passt und die Sitzung vollständig beendet ist.
ZZZ (`105e`) und Sunset BLVD (`0924`) behalten ihren bisherigen direkten Weg.
Ein bereits angeforderter Wechsel darf beim Dienststopp zu Ende laufen.
Der Stopp selbst erteilt keine Erlaubnis für diesen Wechsel.

`return_state=xpad` im Einzelbetrieb bestätigt die Bindung an derselben
USB-Instanz. `stock` setzt tatsächlich beobachtetes `100a/xpad` voraus.
Der Dienst prüft die Bindung erneut und wartet eine Sekunde auf Stabilität.
Die gespeicherte Bestätigung für `109c` und `106b` bleibt beim Dienstneustart
eine reine Beobachtung. Sie erlaubt keine weiteren Schreibzugriffe.
`resume` fordert die normale Übernahme neu an. Bleibt eine Antwort unklar,
gibt es keinen zweiten Versuch auf Verdacht. Die Sperre bleibt bestehen.

Für `109c` und `106b` erfordert die Deinstallation weiter `release` mit
beobachtetem `100a/xpad` oder bestätigter Abwesenheit. Das gilt auch bei
gestopptem Dienst. Für Updates und Reparaturen vorher fortsetzen.
Ein erfolgreicher Wechsel zu `xpad` belegt keine Tasteneingaben. Am roten
G7 Pro gelangen solche Eingaben in einem separaten manuellen Versuch unter
`109c/xpad` mit Revision -34. Für `106b/xpad` steht dieser Nachweis aus.

## Lokale Revision -34 · GameSir wieder verbinden

Bei einer späteren Rückkehr zu `100a/xpad` erkennt der pausierte Dienst
den Xbox-Modus weiterhin von selbst. Auch eine zeitweise unbekannte
USB-Kennung am verwalteten Anschluss setzt die Wartezeit für eine
physische Entfernung zurück. Andere Anschlüsse bleiben unabhängig.

Für eine erneute native Verbindung bietet alpha30 bei `blocked` und
`return_state=recoverable` die Aktion **GameSir wieder verbinden** an.
Sie entspricht `sudo gamesir-native recover`. Nur ein bestätigtes END nach
manueller Rückgabe aus `active` oder `receiver_wait` mit unverändertem
`109c` oder `106b` am selben Dienst und einer abgelaufenen Rückgabefrist
kommt infrage. Nach Dienstneustart, einem unklaren Scan, Wechsel der
Instanz oder einem unvollständigen END reicht der gespeicherte Zustand
nicht zur erneuten Freigabe.

Der Dienst prüft die gespeicherte Zuordnung, das Startbudget und fremde
Zugriffe. Der Kernel prüft bei der Freigabe die stillgelegte Instanz und
beide Kennungen. Der Dienst übernimmt den frisch geprüften freien Anschluss
einmal kontrolliert mit `claim_reason=recover`. Der USB-Empfänger bleibt
eingesteckt. Die alte Kernel-Kennung ist auch nach einem Abbruch gesperrt.
Die gespeicherte Pause endet erst bei bestätigtem neuen Betrieb oder
bestätigter Empfangsbereitschaft. Die fehlgeschlagene Xbox-Rückgabe
bleibt als solche protokolliert. Es gibt keine automatische Wiederholung.
Die Schaltfläche erlaubt weder die Deinstallation noch das Überspringen
von Schutzprüfungen. Siehe [Anleitung](INSTALLATION.md#6-release-ownership-and-recover-safely).

## Lokale Revision -33 · Rückgabe und Wiederherstellung

Der Dienst protokolliert für jede neue Übernahme `claim_start` und nach
geprüfter Bindung `claim_verified`. Unter `devices` zeigt der private Status
die anfängliche USB-Kennung (`origin_pid`), die Bindung der Schnittstelle 0
vor der Übernahme (`claim_driver`) und den Anlass (`claim_reason`). Der
Anlass beschreibt den Scan bei Dienststart, neuem Systemstart, kontrollierter
Wiederübernahme, manuellem Fortsetzen, Gerätewechsel oder regulärer Erkennung.
Bei älteren Sitzungen können `claim_driver` und `claim_reason` den Wert `unknown` haben.

Die aktuelle Übernahme kann direkt bei `106b` oder `109c` beginnen, auch
nach einer früheren Sitzung aus `100a`. `handover=1` bezeichnet einen
ausdrücklichen Bindungsversuch beim Start. `pad=1` bezeichnet ein dabei
empfangenes Gamepad-Paket. Beide bleiben historische Angaben.

Für eine einzelne, sicher zuzuordnende Rückgabe zeigt die lokale Statusdatei
in Schema 2 zusätzlich `return_state`. Sonst bleibt Schema 1 erhalten. Im
privaten Status steht das Feld auf oberster Ebene und ist ohne eindeutigen
Befund leer.

| Phase | `return_state` | Bedeutung |
| --- | --- | --- |
| `blocked` | `native` | Direkt übernommen, END bestätigt, dieselbe native Instanz nach 30 Sekunden weiterhin an `gs_native`. Die Sperre bleibt bestehen. |
| `blocked` | `failed` | Rückgabe ungeklärt, z. B. nach Start über `100a` oder fehlgeschlagenem END. |
| `paused` | `absent` | Der Empfänger war mindestens zehn Sekunden nachweislich abwesend. |
| `paused` | `native` | Ein nativer Empfänger ist sichtbar, etwa nach erneutem Einstecken. |
| `paused` | `stock` | Aktuell ist `100a` mit `xpad` an Schnittstelle 0 bestätigt. |

`end_confirmed` beschreibt nur das Ende der Sitzung. Auch nach bestätigter
Abwesenheit kann `returned=true` gelten. Eine spätere Beobachtung von
`100a/xpad` lässt den früheren Eintrag `physically_absent` unverändert.
Die Anzeige erteilt keine Freigabe. Die Pause gilt bis zum ausdrücklichen
Fortsetzen, eine gesperrte Sitzung bleibt geschützt. Der
[Vergleichstest für 106b](106B_RETURN_COMPARISON.md) trennt beide Startwege.

## Lokale Revision -32 · G7 Pro Sunset BLVD

Für den Empfänger mit der Kennung `3537:0924` gelten die Regeln des
Direktstarts. Wie bei `105e` bleiben Anschluss, USB-Instanz und
Produktkennung während der Übernahme erhalten. Die Rückgabe prüft
`0924` und `xpad` auf Schnittstelle 0. Ein Austausch gegen einen anderen
Controller gibt dem Dienst keine Rechte an der Ersatzinstanz. Der Übergang
aus `100a` bleibt auf `109c` und `106b` beschränkt.

Der Empfänger meldete sich mit `bcdDevice=0153`, Schnittstellenklasse
`ff/47/d0` und Interrupt-Endpunkten `02/82` für bis zu 64 Byte. Auch
`3537:1022` wurde am selben Anschluss beobachtet. Dieser HID-Modus bleibt
separat. Das Startprotokoll für `0924`, die Sensorwerte, die tatsächliche
Zuordnung der Zusatztasten und Motoren und die Kalibrierung benötigen
noch Bestätigung an der Hardware. Die erste Messung verwendete `xpad`
für die Xbox-Eingaben. Auf dem System war GameSir Revision -31 installiert.

Bei einem bestätigten Dienstneustart kann der Dienst eine gesunde
Einzelsitzung für `0924` oder `105e` nach erfolgreichem END und kontrollierter
Rückgabe an `xpad` erneut starten. Dafür muss die erste Beobachtung der
unveränderten USB-Instanz binnen 30 Sekunden im selben Systemstart erfolgen.
Die Ausnahme gilt einmalig. Die Begrenzung der Startversuche bleibt bestehen.
Pausieren, ein reiner Stopp und eine unsichere Rückgabe erlauben diese
Ausnahme nicht.

## Lokale Revision -31 · Rückgabe und Status

Ein explizites Pausieren sperrt die automatische Übernahme sofort und bleibt
auch bei fehlgeschlagener Rückgabe über einen Neustart erhalten. Das Journal
meldet dies mit `pause_restored`. Ist der Dienst aktiv und `devices` leer,
kann trotzdem ein Empfänger am Rechner stecken. Vor dem bewussten Fortsetzen
Status, USB-Kennung und Treiber prüfen. Bei offener Sperre die
[Hinweise zur Wiederherstellung](INSTALLATION.md#6-release-ownership-and-recover-safely)
beachten. Keine Zustandsdateien löschen.

`bootstrap_result` zeigt die ursprüngliche USB-Kennung. `pad` und `imu`
geben während des Starts beobachtete Pakete an. Sie belegen keine aktuelle
Funkverbindung. `return_end` meldet die Ausgangsphase der Rückgabe, das
Ergebnis des einmaligen END und die beobachtete Kennung und Bindung.
Auch im Zustand `receiver_wait` darf eine eindeutig zugeordnete Sitzung
beendet werden. Für die Rückkehr aus `106b` oder `109c` bleibt die
Beobachtung von `100a` mit `xpad` an Schnittstelle 0 erforderlich.
`xpad` allein genügt nicht. Bei abgezogenem Empfänger kann der Dienst die
Zuordnung nach mindestens zehn Sekunden nachgewiesener Abwesenheit aufheben.

Ist die reguläre 30-Sekunden-Frist einer manuellen Rückgabe nach bestätigtem
END bereits vor einem systemd-Stopp abgelaufen, kann der Dienst den Fehler
`stop_blocked` früher melden. Das gilt nur für einen unveränderten,
weiterhin nativ gebundenen Empfänger mit passendem Nachweis aus demselben
Prozess. Der Dienst prüft nach mindestens einer Sekunde den Systemauftrag
und die Instanz erneut. Fehlerstatus, Pause und Sperre bleiben bestehen.
Bei unklarer Zuordnung oder nach einem Prozesswechsel kann weiterhin die
volle Stoppfrist von 75 Sekunden gelten.

Der Dienst legt in `/run/gamesir-native-status.json` eine lokale, für alle
Konten lesbare Statusanzeige ab. Sie enthält Anzeigezustand, Pause,
beobachtete Produktkennung, Treiberklasse, Restzeit, Schema, Prozessnummer
und Zeitstempel. Sie enthält keine Seriennummern, Eingabewerte, Gerätepfade
oder Steuerbefehle. Die private Steuerbuchse und die gespeicherten
Zuordnungen bleiben ausschließlich für root zugänglich. Die Anzeige allein
erteilt keine Berechtigung.

## Wiederanlauf und Herunterfahren im lokalen Teststand -30

Bei einem echten Dienstneustart mit `-29` gab der Kernel die Schnittstelle
`109c` frei. Der Dienst stoppte in 1,37 Sekunden. Der neue Prozess prüfte
jedoch die gespeicherte Zuordnung, bevor er die aktuelle Boot-ID eingelesen
hatte. Er sperrte den weiterhin angeschlossenen Empfänger mit der Meldung
`Invalid service restart record`. Der erste Offline-Test hatte einen bereits
gefüllten Zwischenspeicher verwendet und den Fehler deshalb übersehen.

Ab `-30` prüft der Dienst beim Einlesen zunächst die gespeicherten Angaben.
Erst nach einem erfolgreichen Scan vergleicht er die Boot-IDs. Bei einer
neuen Boot-ID gelten die bisherigen Regeln für den Systemstart. Innerhalb
desselben Systemlaufs muss die gespeicherte Schnittstelle unverändert und
frei sein. Die Übernahme erfolgt über die normale Erkennung im nächsten
Durchlauf. Eine fehlende oder beschädigte Zuordnung verleiht keine Rechte.

Ist beim tatsächlichen Herunterfahren bereits eine Rückgabe abgelaufen,
kann der Dienst früher mit Fehler enden. Das gilt nur für eine alte,
gesperrte Sitzung nach erfolgreichem END, wenn am selben Anschluss eine
andere Instanz derselben Empfängerkennung unter `xpad` stabil sichtbar ist.
Der Dienst prüft den Systemauftrag erneut, protokolliert `shutdown_blocked`
und behält die Sperre. Er meldet keine erfolgreiche Rückgabe. Die normalen
Fristen für laufende Vorgänge, Pausen und die Deinstallation bleiben bestehen.

## Dienstneustart nach einem Paketupdate im lokalen Teststand -29

Wenn die Paketverwaltung den Dienst neu startet, kann der USB-Empfänger
auch bei ausgeschaltetem Controller weiter als `109c` angemeldet sein.
Ab `-29` gilt der geprüfte Dienststopp von `106b` auch für `109c`.
Er setzt genau eine gesunde, aktive oder wartende Sitzung voraus.
Der Dienst prüft den laufenden systemd-Auftrag vor und nach dem Sitzungsende.
Ein einzelnes SIGTERM oder ein früherer Zeitablauf reicht dafür nicht.

Kehrt das Gerät während der Prüfung zu `100a/xpad` zurück, hat dieser
Rückweg Vorrang. Andernfalls darf der Kernel nach bestätigtem `END` nur
die nachgewiesene Schnittstelle einmal freigeben. Der Dienst protokolliert
`service_detached` und speichert `restart_detached`. Beim nächsten Start
muss dieselbe Schnittstelle im selben Systemlauf weiterhin frei sein.
Erst ein neuer Scan darf die reguläre Übernahme mit Startlimit auslösen.

Bei einem älteren Fehler mit `109c/xpad` fehlt diese Bestätigung.
Die Zuordnung bleibt gesperrt. Keine Zustandsdateien löschen.
Ein normaler Neustart des Rechners beendet die alte Kernelinstanz.
Eine ausdrücklich gewählte Pause bleibt dabei erhalten. Für Pausieren
und Deinstallieren bleibt der bestätigte Rückweg erforderlich.

## Lokaler Teststand -26 vom 23. Dezember 2026

Der Dienst unterscheidet beim Standardempfänger `109c` zwei Ergebnisse.
Nach `END` kann der Kernel eine stillgelegte Sitzung bestätigen. Die
Rückkehr zur USB-Kennung `100a` und zum Treiber `xpad` muss der Dienst
gesondert beobachten. Eine Garantie für diesen Wechsel nach `END` ist nicht belegt.
In zwei Systemprotokollen mit `-25` blieb `109c` nach 30 Sekunden
sichtbar. Erst nach insgesamt 75 Sekunden endete der Dienst mit Fehler.
Warum die Firmware die Kennung beibehielt, ist ungeklärt.

Beim Ausschalten oder Neustart des Rechners prüft der Dienst nach SIGTERM
den Zustand des Systemmanagers, den laufenden Stopp von `gamesir-native.service`
und die wartenden Startaufträge für `shutdown.target` und genau eines von
`poweroff.target` oder `reboot.target`. Einen Dienstneustart oder einen
Neustart allein des Benutzerlands behandelt er weiterhin wie einen normalen
Stopp. Dasselbe gilt, wenn die Abfrage fehlschlägt.

Für eine gesunde aktive oder wartende `109c`-Sitzung prüft `shutdown-end`
über denselben geöffneten Gerätezugang die beiden Kernelkennungen und den
Ausgangszustand. Es fordert einmal `END` an und liest anschließend erneut
den Zustand. Nur `GS_QUIESCED` ohne Fehler, Ausgabeerlaubnis oder aktive
Sitzung sowie ein erfolgreicher Abschluss des Gerätezugangs zählen. Nach
mindestens einer Sekunde prüft der Dienst den Systemauftrag und die
Gerätezuordnung erneut. Alle verwalteten Anschlüsse müssen geklärt sein.

Bei bestätigtem Sitzungsende ohne beobachtete Rückkehr meldet das Journal
`shutdown_quiesced`. Der Dienst darf mit Status 0 enden. `returned` bleibt
falsch und die gespeicherte Zuordnung bleibt erhalten. Ein Neustart des
Dienstes im selben Systemlauf berechtigt weder zu einem zweiten `END` noch
zur Übernahme der alten Bestätigung. Erst eine neue Boot-ID belegt, dass
die früheren Kernelobjekte nicht mehr existieren. Eine manuelle Pause bleibt
gespeichert.

**Manuelle Freigabe, Reparatur und Entfernung** erhalten durch diesen
Abschaltpfad keine zusätzlichen Rechte. Die gesonderte Freigabe für
Treiberupdates bleibt unverändert. Bei unklarer Lage gelten weiterhin die
bisherigen Prüfungen und Fristen. Bitte keine Zustandsdateien löschen.

Die Offline-Tests laufen mit `make test-startup test-alpha`. Die reale
Abnahme am Empfänger steht aus. Beim Test sind die Meldungen des
vorherigen Systemstarts und die Eingaben nach dem nächsten Start relevant.
Für weitere Gerätekennungen wie `106b` ist damit keine Aussage verbunden.

## Frühere Teststände

20. Oktober: Eine enge Offline-Korrektur löst die Sperre einer neuen,
noch unversuchten `100a`-Instanz nach nachgewiesen beendetem direktem
`109c`-Start mit fehlenden Daten und VERIFY-Timeout. Erst ein neuer vollständiger
Scan und die üblichen Besitz-/Budgetprüfungen erlauben den nächsten Start.
Keine Wiederholung auf der fehlgeschlagenen Instanz oder Migration alter Sperren.
[Abgrenzung und Tests](REVISION13_FIRST_START.md#offline-manager-correction--20-october-2026).
Noch nicht installiert; der folgende Architekturstand ist historisch.

PRE-ALPHA-Architekturstand: 19. Oktober 2026, Modul `0.1.0.alpha3`,
vorbereitete Paketrevision 12. Die korrigierten Startfälle sind nur offline
geprüft; ihre Hardwareabnahme steht aus. [Änderungsumfang](STANDALONE_STARTUP.md).
Dieser Text beschreibt Besitz- und Laufzeitregeln, keinen aktuellen Zustand
eines bestimmten Rechners. Der Standardpfad ist in begrenzten Hardwareläufen
mit eigenständigem Start, Eingaben und Roh-IMU bestätigt; ein Boot mit späterem
Controller-Einschalten und Steam-Paddles ist dokumentiert. Der 105e-Pfad ist
inzwischen begrenzt auf Hardware geprüft, bleibt aber experimentell. Allgemeine
Boot-, Hotplug-, Suspend-/Resume- und Langzeitzuverlässigkeit sind nicht belegt.

Öffentlicher Einstieg und aktuelle Funktionsgrenzen: [README](../README.md),
[Release-Audit](RELEASE_AUDIT.md). Allgemeine Installation und Rückbau:
[INSTALLATION.md](INSTALLATION.md). Die älteren Aktivierungs-, Statuskonflikt-
und Rückwegberichte bleiben als zeitgebundene Nachweise erhalten; sie gelten
nicht als aktuelle globale Betriebszustände. Gyrokalibrierung bleibt pausiert.

Die lokale Paketrevision 6 korrigiert den [Reconnect-Statuslauf](MANAGER_RECONNECT_FIX.md)
offline. Ein veralteter passiver Getter einer gesunden 109c-Sitzung darf eine
frisch erkannte 100a/xpad-Instanz nicht als bereits abgegeben blockieren. Das
alte Ergebnis gewährt keinerlei Besitz am Ersatzgerät; die nächste frische
Enumeration, normale Guards und das Startbudget bleiben erforderlich.
Unvollständige Metadaten werden zurückgestellt, globale Beobachtungsfehler
stoppen weitere Aktionen im selben Tick. Echte Fehler bleiben persistent
verriegelt. Bereits vom alten Manager gespeicherte Fehler werden nicht allein
anhand ihrer Meldung automatisch gelöscht. Noch keine neue Hardwareabnahme.

## Aktivierung und Gerätezuordnung

`gs_native` bleibt für normale native Spielsitzungen zuständig. `xpad` ist
ausschließlich Fallback bei Deaktivierung, Deinstallation oder terminalem
Fehler; weder Wartung noch kurze Funkpausen führen planmäßig zu xpad zurück.
Das Aufräumen einer eigenen Instanz ist unabhängig von der Berechtigung,
einen neuen Start auszulösen.

Das Paket bleibt nach Installation inaktiv. Erst die separat freizugebende
Dienstaktivierung lädt den Adapter mit `bootstrap_mode=1`, `enable_output=1`
und `persistent_mode=1`. Ohne diese ausdrückliche Kombination bleibt der
bisherige endliche Entwicklermodus erhalten. Keine xpad-Blacklist und keine
pauschale Abbindung anderer Controller. [Paket und Rücknahme](ALPHA_INSTALLATION.md).

`tools/service/gamesir_native.py` untersucht unterstützte VID/PID-Kombinationen
mit den erwarteten Interfaces und Endpunkten. Er verwaltet jeden dynamisch
gefundenen Anschluss getrennt; `8-6` ist keine Produktionsvorgabe.
Bootkennung, Geräteinstanz und Lebensdauer des übergeordneten USB-Objekts
verhindern die Wiederverwendung alter Sitzungen nach einem Neustart oder
Hubwechsel. USB-Adresse und Produktname sind keine individuelle UID.
Die vorhandenen Serienstrings sind nicht als stabile modusübergreifende UID
bestätigt. Ein passendes Gerät an einem fremden Port ist kein Übergangskandidat.

Beim Standardexemplar übernimmt der Manager ein geprüftes freies oder optional
xpad-gebundenes 100a-Interface 0, prüft den passiven Laufzeitstatus und
beauftragt einmal den vorhandenen Bootstrap. Seit Revision 12 ist dafür kein
vorheriger Tastendruck oder akzeptierter Gamepad-Bericht mehr erforderlich. Der Kernel korreliert die neue 109c-Instanz am aktuellen Anschluss
und initialisiert sie genau einmal. Ein bereits als 109c erkanntes Gerät kann
seit Revision 12 mit einem eigenen exakten Übernahmeauftrag direkt initialisiert
werden, sofern IF0 frei oder xpad-gebunden ist. Fremde/native Besitzer werden
weiterhin ausgeschlossen; keine Übernahme allein aufgrund der PID. Interface 1
bleibt unverändert. Direkter 109c-Start und 105e benötigen keinen Moduswechsel.
Für `105e` übernimmt er ebenfalls ausschließlich das geprüfte freie oder
xpad-gebundene Interface 0. xpad wird weder geladen noch vorab zur Initialisierung
gebunden. Der einmalige Bootstrap beginnt direkt auf dieser Instanz mit der
gemeinsamen GIP-Initialisierung und den Heartbeats. Keine Übergangspakete,
keine neue PID, kein `--handoff-xpad`; frische IMU und eindeutige Kernel-Tokens
bleiben Voraussetzungen der Runtime-Übergabe. Ausbleibende IMU führt zu einer
begrenzten Fehlerbehandlung, nicht zu einer geratenen alternativen Sequenz.
Der Manager prüft fremde Zugriffe vor Änderungen; normale evdev-Spielzugriffe
sind erlaubt. Reine Statusgetter prüfen exakte native Instanz und Kontroll-
Exklusivität, behandeln aber einen offenen usbfs-FD allein nicht als
Besitzverlust. Belegter Kontrollkanal verschiebt nur die Getter-Abfrage;
Statuswarnung und begrenzter Abfrageabstand sind sichtbar. Aktive Operationen
behalten den strengen Guard. [Statusvertrag](MANAGER_CONFLICT_FIX.md).
Pro Instanz gibt es einen Startversuch und zusätzlich ein Budget
von drei Starts pro Anschluss innerhalb von zehn Minuten. Das Budget wird vor
der Übernahme geprüft und der Versuch unmittelbar vor dem Bootstrap persistent
verbucht. Eine noch nicht mögliche Statusprüfung verbraucht keinen Startversuch;
eine fehlende Tastenänderung verhindert den Start nach gültiger Prüfung nicht.
Die Startberechtigung ist von der Bereinigung eigener Instanzen getrennt.

Korrektur vom 21. Oktober in Revision18 (auf beiden Testrechnern installiert
und aktiviert; Funktions-/Reconnect-Abnahme noch offen): Eine vor der Übernahme
abgelehnte Instanz wartet in `cooldown`; `start_retry_in` zeigt die Restzeit.
Nach Ablauf folgt eine frische Geräteprüfung. 60 Sekunden durchgehend bestätigter,
fehlerfreier aktiver Betrieb geben das Anschlussbudget wieder frei. Kurze
Startfolgen bleiben begrenzt; bloßes Warten auf den Controller genügt nicht.
Echte Fehler und ungeklärter Besitz werden nicht durch Zeitablauf aufgehoben.
[Regeln und Tests](MANAGER_RECONNECT_FIX.md).

Im Dauerbetrieb lehnt der Kernel jeden gewöhnlichen Start-Probe ohne passenden
Übernahmeauftrag ab; für den korrelierten Übergang gilt dessen Besitznachweis. Fehlende
Autoload-Aliase allein würden dies bei bereits geladenem Modul nicht verhindern.
Erst der budgetgeprüfte Manager darf die private, versionierte Schreibschnittstelle
`/sys/bus/usb/drivers/gs_native/acquire_100a`, `acquire_105e` oder `acquire_109c`
verwenden (0200 und CAP_SYS_ADMIN). Jeder Eingang prüft seine exakte PID;
es gibt keine pauschale Gerätefreigabe.
Ihr Format ist `1 IFNAME BUS ADDRESS DEVICE_INODE PARENT_INODE` mit abschließendem
Zeilenumbruch. Der Kernel prüft das referenzierte Interface, die aktuelle
USB-Identität und beide sysfs-Inodes unter der USB-Gerätesperre. Er hält eine
Referenz auf dieses Interface und löst ausschließlich dort einen optionalen
xpad-Besitzer. Freie Interfaces werden direkt übernommen. Die anschließende
Probe prüft die Identität erneut. Die Probe-Erlaubnis gilt nur einmal innerhalb dieses synchronen Aufrufs
für genau dessen Task und Interface; Hotplug und generisches `bind` erhalten
keine solche Freigabe. Es bleibt kein ungenutztes Claim-Ticket zurück.
Der spätere korrelierte 109c-Probe verwendet weiterhin den vorhandenen Bootstrap-
Besitznachweis. Ein direkt übernommenes 109c muss dagegen auf derselben
referenzierten Instanz bleiben; ein Ersatz ist kein gültiger Direktstart.
Der endliche historische Testmodus bleibt unverändert.
Die bisherigen `claim_100a`-/`claim_105e`-Attribute bleiben unverändert auf freie
Interfaces begrenzt. Der neue Manager verlangt die neuen Attribute; ein altes
geladenes Modul wird nicht durch einen unsicheren Kompatibilitätspfad umgangen.
Eine vor dem Schreibzugriff abgelehnte Übernahme gewährt keinen Rückgabebesitz.
Bei Prozessabbruch oder Fehler vor bestätigter Übernahme einer nativen Bindung
bleibt diese gesperrt zur manuellen Klärung. Der ursprüngliche Übernahmefehler
bleibt auch bei späteren Bereinigungsfehlern und Manager-Neustarts gespeichert.

**Verbleibende Grenze:** Eine spätere 100a-/105e-Rückgabe des Managers ist
zwischen letzter Metadatenprüfung und Schreibzugriff nicht atomar gegen
extrem schnelles Abziehen/Ersetzen am selben Anschluss. Nachprüfungen und der
Kernel-Probe verhindern einen ungeprüften Bootstrap; eine zwischenzeitliche
Abbindung eines Ersatzgeräts ist dadurch nicht vollständig ausgeschlossen.
Die anfängliche optionale xpad-Abbindung findet dagegen seit Revision 11 am
geprüften, referenzierten Kernelobjekt statt. Konkurrierende Probes oder
Entfernung beim anschließenden Attach können weiterhin zum Abbruch führen.
Diese Alpha ist keine Zusicherung atomarer Geräteübernahme. Die spätere
Produktionsfreigabe benötigt hierfür eine gezielte Lösung oder nachweisbar
engere Besitzgarantien. Auch ein gleichartiger Ersatzdongle ohne authentisierte
UID kann nicht allein aus Hersteller-/Produktkennung unterschieden werden.
Fehlt die xpad-Rückbindeschnittstelle, stoppt der Manager vor dem Abbindeschritt
mit ausdrücklichem Fehler; er lädt xpad nicht implizit nach und behauptet keine
Rückkehr. Auch bei vorhandenem xpad muss der reale Rückkehrzustand bestätigt werden.

## Dauerbetrieb, Funkverlust und Suspend

Die persistente Sitzung hat kein Entwicklerzeitlimit. Ein einziger Kernelpfad
serialisiert Initialisierung, Wartung, Antworten und alle Motorpakete.
Gamepad und sechs IIO-Rohkanäle teilen den eingehenden Strom.

Fehlende Gamepad-Änderungen bei Ruhe sind kein Fehler. Erst wenn sowohl
akzeptierte Gamepad- als auch IMU-Daten mehr als zwei Sekunden ausbleiben,
neutralisiert der Adapter die Eingaben und verwirft Motorziele einmalig.
Er behält die Gerätezuordnung und Wartung bei. Neue akzeptierte Daten heben
die Datensperre auf; alte Vibrationen starten nicht erneut. Eine tatsächliche
USB-Neuanmeldung erzeugt dagegen eine neue Geräteinstanz und eine neue Prüfung.
Funkverhalten ohne USB-Neuanmeldung ist noch auf Hardware zu validieren.

Suspend beendet Ausgaben und neutralisiert den Zustand. Nach abgeschlossenem
Kernel-Resume kann der Manager genau einen geprüften Wiederaufnahmeauftrag
für dieselbe vorher initialisierte 109c-/105e-Instanz senden. Dieser wiederholt nur
die bekannte native Initialisierung mit Frist und frischer IMU-Bereitschaft,
keinen Identitätswechsel. Ein Fehler bleibt terminal; keine blinde Schleife.

## Spiele-Force-Feedback

Standard-`FF_RUMBLE` nutzt den Linux-Memless-Core für Effektlaufzeit,
Wiederholungen, Überlagerung und Ende beim Entfernen/Schließen des Effekts.
Der Callback merkt nur den gewünschten Zustand der zwei Griffmotoren; USB
wird anschließend außerhalb des Input-Spinlocks übertragen. Der Worker
erneuert nötigenfalls alle 500 ms die höchstens 1.000 ms lange Hardware-Lease.
Ein fünfsekündiger Spieleffekt bleibt damit fünf Sekunden beauftragt.
Die Sekundenbegrenzung ist eine Transfer-/Ausfallsicherung, kein Effektlimit.

Die Trigger sind eigene Kanäle. Ein Stopp der Griffmotoren darf sie nicht
beenden und umgekehrt. Fehler, Suspend, Disconnect und ausdrücklich befohlenes
END löschen alle Motorziele; fehlgeschlagene Stopps werden gemeldet und nicht
durch endlose Wiederholungen verdeckt. Das Abspielen über reale Spiele und die
Mechanik bei langen Effekten benötigen einen gesondert freigegebenen Test.

Der integrierte [Haptik-Broker mit API v1](HAPTICS_API.md) vermittelt vier
Anwendungskanäle über einen gruppengeschützten lokalen Socket. Apps erhalten
keinen USB-Zugriff. Jede Verbindung besitzt eine begrenzte Lease, jede Instanz
einen eigenen Auswahlwert und jeder Motor seine eigene Effektfrist. Die
Python-Clientbibliothek erneuert die Verbindungslease automatisch. Standard-FF
an den Griffen und Broker-Trigger können nebeneinander laufen; konkurrierende
Aufträge auf demselben Griff folgen dem dokumentierten Last-Writer-Vertrag.
Ein späterer privater Kanalstopp beendet keine inzwischen von FF übernommenen
Griffe. [Kernelvertrag und tatsächliche FF-Core-Grenze](FOUR_MOTOR_KERNEL.md).

SDLs Linux-Backend unterstützt Trigger-Rumble hier noch nicht. Die lokale API
ist deshalb eine verwendbare Anwendungsanbindung, keine automatische
Kompatibilität für unveränderte Spiele. [SDL/Steam/Wine und Zusatztasten](SDL_EXTRA_BUTTONS.md).

## Freigabe, Fehler und Rückkehr

Der Manager speichert die Ausgangs-PID zusätzlich zu Instanz, Kernel-Tokens,
Start- und Bereinigungsstatus. Ein Budgetlimit blockiert weiterhin nur neue
Starts. Beim 105e-Direktstart bleiben Ursprung und Runtime dieselbe Instanz.
Nach bestätigtem END darf genau diese Instanz gezielt an xpad zurückgegeben
werden; ein neuer Scan muss `105e/xpad` bestätigen. Fehlendes oder gescheitertes
END erlaubt keine Wiederholung oder automatische Abbindung. Bei einem vor
dem Bootstrap gescheiterten Claim bleibt die begrenzte Rückgabe der eigenen
Instanz möglich. Ein Ersatzgerät, fremder Besitzer oder unklarer Besitznachweis
berechtigt nicht zur Übernahme. Ein tatsächlich bereits an xpad zurückgekehrtes
oder physisch entferntes Gerät wird nur beobachtet. Funktionierende Eingaben
müssen bei der Hardwareabnahme zusätzlich bestätigt werden.

Die folgenden Übergangsdetails betreffen den bisherigen 100a→109c-Pfad:

Nach einem fehlgeschlagenen Bootstrap bleiben die Kernel-Port-/Instanztokens
der tatsächlich übernommenen 109c-Instanz verfügbar. Der Manager prüft sie
erneut über `boot-info` am neuen Kontrollknoten und akzeptiert nur den zur
eigenen Übergabe passenden Nachweis bei unveränderter USB-/Hub-Instanz. Der
END-Client prüft dieselben Tokens auf dem bereits geöffneten FD, bevor er END
sendet. Ein gleichnamiger neuer Knoten reicht nicht als Besitznachweis.

Der Kernel erlaubt END vor erfolgreicher Runtime-Übergabe ausschließlich für
den eigenen korrelierten, bereits stillgelegten fehlgeschlagenen 109c-Start.
In diesem Zustand wurden keine Motorbefehle freigegeben: END neutralisiert
lokal und sendet keinen geratenen Moduswechsel. Die bestehende erfolgreiche
Runtime führt weiterhin ihren begrenzten Motor-STOP aus. Das Bootstrap-
Fehlerprotokoll bleibt erhalten. Fehlgeschlagener Start ist keine Bereitschaft.

`gamesir-native release` setzt zuerst eine persistente Übernahmesperre und
beendet nur verwaltete Sitzungen. Der Manager betrachtet den Rückweg erst als
erfolgreich, wenn die verwalteten Anschlüsse stabil wieder 100a/xpad mit den
erwarteten Metadaten zeigen oder physisch entfernt sind. Eine andere
Deadband-Sitzung an einem niemals übernommenen Dongle wird nicht beendet.
Ein unsicherer eigener Anschluss bleibt gesperrt und verhindert eine falsche
Erfolgsmeldung. Fehler eines zweiten Anschlusses werden getrennt behandelt.
Besitz, offene Rückwege und bereits begonnener END-Versuch werden über
Dienstneustarts erhalten. Ein Startlimit verbietet nie die Rückgabe einer
nachgewiesen eigenen 100a-Instanz; fremde Ersetzungen bleiben unangetastet.

Bleibt das Gerät nach END unter 109c, meldet der Manager einen offenen manuellen
Rückweg. Er behauptet weder einen Wechsel zu 100a noch normale Spielfunktion.
Die bekannte native Bindung bleibt dem Recovery-Zustand zugeordnet und wird
nicht als aktive Spielsitzung ausgegeben. Kein weiteres END auf Verdacht,
kein automatischer USB-Reset. Ein physischer Rückweg und seine Grenzen stehen
in [ALPHA_INSTALLATION.md](ALPHA_INSTALLATION.md).

Ein vorher geöffneter Kontroll-FD darf nach Disconnect keinen freigegebenen
Input-Speicher verwenden. Langsame Clientprozesse werden begrenzt abgebrochen,
aber nicht per SIGKILL aus einem unbekannten Kernelzustand gerissen. Ein
fehlgeschlagener END-Aufruf wird nicht auf Verdacht wiederholt. Rückkehr wird
weiter lesend geprüft und ein konkreter Fehler gemeldet.

Vor Deadband die erfolgreiche Freigabe abwarten. Danach darf die unveränderte
Anwendung wieder ihren bisherigen exklusiven libusb-Pfad verwenden. `resume`
ist eine ausdrückliche administrative Wiederaufnahme. Eine integrierte
Deadband-Konfigurations-API bei laufendem nativen Gamepad bleibt ein weiterer
Entwicklungsschritt.

## Nachweisgrenzen

Der reale Start und die frühere Viermotor-Wirkung sind in separaten kontrollierten
Hardwareläufen belegt. Der erste automatische Dienststart und reale Eingaben
sind inzwischen ebenfalls geprüft. Weitere Automatikfälle, FF-Laufzeit, PM-Wiederaufnahme,
Paketentfernung und Mehrgerätefälle sind mit künstlichen Backends, tatsächlichen
C-Kernelfunktionen sowie lokalen Builds geprüft. Das ersetzt keine echten
Workqueue-/USB-Core-Races, Suspend/Resume- oder plattformübergreifenden Tests.
Installation und Aktivierung sind bisher nur auf dem vorhandenen Garuda-System
real geprüft. Sensorwerte bleiben roh; 8192 LSB/g ist experimentell und liefert
keinen Gyroskopmaßstab.
