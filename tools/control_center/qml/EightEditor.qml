// SPDX-License-Identifier: GPL-2.0-only
pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

// Settings and direct actions are confirmed against the original USB session.
// Live stick samples must not overwrite edits or reset the selected control.
Popup {
    id: editor
    required property var dashboard
    readonly property var info: dashboard.info
    readonly property var config: dashboard.config
    readonly property string current: JSON.stringify([info.visible, info.instance, info.pid, info.port,
                                                        info.kind, info.connected, info.canSave, config])
    property string original: ""
    property string group: ""
    property int number: 0
    property var fields: []
    property bool review: false
    readonly property bool settings: fields.length > 0
    // Testing a verified live device does not require an editable profile.
    readonly property bool liveTarget: info.visible && info.connected && info.canRead
        && !!info.instance && ["receiver", "wired"].includes(info.kind)
    readonly property bool canPulse: liveTarget && !info.busy
    readonly property bool canGyro: liveTarget && !!info.canGyro
    readonly property bool testingGyro: visible && group === "gyro" && canGyro && !review
    readonly property bool testOnly: (group === "vibration" || group === "gyro") && !settings
    onTestingGyroChanged: dashboard.api.setGyroTest(testingGyro)
    Timer { id: cooldown; interval: 500 }
    objectName: "eightDialog"
    modal: true
    focus: true
    anchors.centerIn: Overlay.overlay
    padding: dashboard.tiny ? 14 : 20
    width: Math.min(524, Overlay.overlay.width - 22)
    height: Math.min(Overlay.overlay.height - 22, body.implicitHeight + 2 * padding + buttons.height + 16)
    closePolicy: Popup.CloseOnEscape
    background: Rectangle { radius: 16; color: editor.dashboard.flat; border.color: editor.dashboard.edge }

    function t(de, en) { return dashboard.t(de, en) }

    function titleFor(kind) {
        return ({
            sticks: "Sticks", triggers: t("Trigger", "Triggers"), paddles: t("Zusatztasten", "Extra buttons"),
            vibration: "Vibration", light: t("Beleuchtung", "Lighting"),
            gyro: canGyro ? "Gyro" : t("Gyro-Ziel", "Gyro target"),
            connect: info.autonomous ? t("Profil und Eingaben lesen?", "Read profile and inputs?")
                                    : t("8K verbinden?", "Connect 8K?"),
            grant: t("Zugriff erlauben?", "Allow access?"),
            phantom: t("Phantom Blade Zero einrichten?", "Set up Phantom Blade Zero?"),
            revoke: t("Zugriff entfernen?", "Remove access?"),
            rate: t("Abfragerate ändern?", "Change polling rate?"),
            profile: t("Profil wechseln?", "Switch profile?")
        })[kind] || ""
    }

    function explanation() {
        switch (group) {
        case "connect":
            if (info.autonomous)
                return t("Die App liest Profil und Eingaben für die Live-Anzeige. Der Treiber erfasst den Gyro selbstständig. Deine Einstellungen bleiben unverändert.",
                         "The app reads your profile and inputs for the live display. The driver handles the gyro independently. Your settings stay unchanged.")
            return t("Die App sendet dem Controller alle 500 ms ein Signal und liest Eingaben und Einstellungen. Die 8K-Unterstützung ist experimentell. Es werden keine Profile geändert.",
                     "The app sends a signal to the controller every 500 ms and reads inputs and settings. 8K support is experimental. Profiles remain unchanged.")
        case "phantom":
            return t("Nur für den G7 Pro 8K Phantom Blade Zero. Die App aktiviert die USB-Kompatibilität für Kabel (0927) und Funk (0928) jetzt und bei jedem Systemstart. Lokal angemeldete Benutzer erhalten Zugriff auf die HID-Schnittstelle der unterstützten 8K-Modelle.",
                     "Only for the G7 Pro 8K Phantom Blade Zero. The app enables USB compatibility for cable (0927) and wireless (0928) now and at each boot. Local desktop users get access to the HID interface of supported 8K models.")
                + (info.kind === "fallback"
                    ? t("\n\nDie Kennung 10b8 verrät die Edition nicht. Bestätige nur für die Phantom Blade Zero. Halte nach der Freigabe Ansicht und Menü gleichzeitig 2 Sekunden gedrückt.",
                        "\n\nID 10b8 does not identify the edition. Confirm only for Phantom Blade Zero. After approval, hold View and Menu together for 2 seconds.")
                    : t("\n\nStecke danach das Kabel oder den Empfänger neu ein.",
                        "\n\nReconnect the cable or receiver afterwards."))
        case "grant":
            return t("Lokal angemeldete Benutzer erhalten Zugriff auf die HID-Schnittstelle bekannter G7 Pro 8K. Dafür ist eine Systemfreigabe nötig. Stecke den Empfänger oder das Kabel danach neu ein.",
                     "Local desktop users will get access to the HID interface of known G7 Pro 8K controllers. Your system will ask for authorization. Reconnect the receiver or cable afterwards.")
        case "revoke":
            return t("Die App entfernt ihre 8K-Zugriffsregel und die von ihr eingerichtete USB-Kompatibilität. Stecke den Empfänger oder das Kabel danach neu ein.",
                     "The app will remove its 8K access rule and any USB compatibility settings it installed. Reconnect the receiver or cable afterwards.")
        case "profile":
            return t("Der Controller wechselt von Profil ", "The controller will switch from profile ")
                + config.profile + t(" zu Profil ", " to profile ") + number + "."
        case "rate":
            return t("Profil ", "Profile ") + config.profile + "  ·  " + config.rate + " Hz → " + number + " Hz\n\n"
                + t("Der Controller kann die USB-Verbindung kurz unterbrechen. Lass ihn angeschlossen und warte auf die erneute Erkennung.",
                    "The controller may briefly disconnect from USB. Leave it plugged in and wait for it to reconnect.")
                + (number > 1000 ? t("\n\nÜber 1000 Hz können bei Proton-Spielen Eingabeverzögerungen auftreten.",
                                     "\n\nRates above 1000 Hz may cause input lag in Proton games.") : "")
        case "gyro":
            if (canGyro && info.experimentalMotion)
                return t("Gyro experimentell · Diese Edition ist noch ungeprüft. Der Würfel reagiert unabhängig von der Stick-Zuordnung. „Zentrieren“ setzt nur die Ansicht zurück.",
                         "Experimental gyro · Untested on this edition. The cube works independently of stick mapping. Recenter resets the view only.")
            if (canGyro)
                return t("Drehe den Controller. Der Würfel reagiert unabhängig von der Stick-Zuordnung. „Zentrieren“ setzt nur die Ansicht zurück.",
                         "Turn the controller. The cube works independently of stick mapping. Recenter resets the view only.")
            return t("Optional für Spiele ohne Gyro-Unterstützung. Die Stick-Zuordnung im Controller ist unabhängig vom Linux-Gyro.",
                     "Optional for games without gyro support. Stick mapping on the controller is independent of the Linux gyro.")
        case "light":
            return t("Die Beleuchtung gilt für alle Profile. Farbton und Sättigung stellen den statischen Leuchtring ein.",
                     "Lighting applies to all profiles. Hue and saturation adjust the static light ring.")
        case "sticks":
        case "triggers":
            return t("Minimum setzt den Beginn der Reaktion, Maximum den Punkt des Vollausschlags.",
                     "Minimum sets where input begins, maximum sets where it reaches full output.")
        case "paddles":
            return t("Die Belegung wird direkt im Controller gespeichert. Bestehende Sonderfunktionen werden ausgelassen.",
                     "Assignments are stored on the controller. Existing custom functions are skipped.")
        case "vibration":
            return t("Jeder Test sendet einen festen Impuls (0,4 s) und speichert keine Änderungen.",
                     "Each test sends a fixed pulse (0.4 s) without saving any changes.")
        default:
            return ""
        }
    }

    function describe(kind) {
        let list = []
        function add(key, name, options, codes, max, unit, step) {
            if (!(config[key] >= 0) || (codes && !codes.includes(config[key])))
                return
            list.push({key, name, options:options || [], codes:codes || [], max:max || 100,
                       unit:unit || " %", step:step || 1})
        }
        const curves = [t("Linear", "Linear"), t("Konkav", "Concave"), t("S-Kurve", "S-curve")]
        if (kind === "sticks" || kind === "triggers") {
            if (kind === "sticks")
                add("bits", t("Auflösung", "Resolution"), ["8 bit","9 bit","10 bit","11 bit","12 bit"], [8,9,10,11,12])
            for (const axis of (kind === "sticks" ? ["left","right"] : ["lt","rt"])) {
                const label = axis === "left" ? t("Links", "Left") : axis === "right" ? t("Rechts", "Right") : axis.toUpperCase()
                add(axis + "_min", label + " · Minimum", [], null, 100, " %", 0.1)
                add(axis + "_max", label + " · Maximum", [], null, 100, " %", 0.1)
                add(axis + "_curve", label + t(" · Kurve", " · Curve"), curves, [0,1,2])
            }
        } else if (kind === "paddles") {
            for (const key of ["l4", "r4", "l5", "r5"]) {
                add(key, key.toUpperCase(), [t("Standard", "Default"),"↑","↓","←","→","LB","RB","L3","R3",
                            "A","B","X","Y","LT","RT",t("Aus", "Off")], [0,1,2,3,4,5,6,7,8,9,10,11,12,19,20,255])
            }
        } else if (kind === "gyro") {
            add("gyro", t("Auf Stick legen", "Map to stick"), [t("Aus", "Off"), t("Immer links", "Always left"), t("Immer rechts", "Always right")], [0,1,2])
        } else if (kind === "vibration") {
            add("vib_left", t("Linker Griff", "Left grip"))
            add("vib_right", t("Rechter Griff", "Right grip"))
        } else if (kind === "light") {
            add("mode", t("Leuchtring", "Light ring"), [t("Aus", "Off"), t("Statisch", "Static"),
                t("Bunt", "Colorful"), t("Regenbogen", "Rainbow")], [0,1,4,3])
            add("brightness", t("Helligkeit", "Brightness"))
            for (let i=1; i<=4; i++) {
                add("hue"+i, t("Farbton ", "Hue ") + i, [], null, 359, "°")
                add("sat"+i, t("Sättigung ", "Saturation ") + i)
            }
            add("dock_mode", t("Ladestation", "Dock"), [t("Akku", "Battery"), t("Animation", "Animation")], [0,1])
            add("dock_brightness", t("Dock-Helligkeit", "Dock brightness"))
            add("sleep", t("Ruhemodus", "Sleep"), [t("Aus", "Off"), "1 min", "5 min", "10 min", "20 min"], [0,1,5,10,20])
        }
        return list
    }

    function supported(kind) { return describe(kind).length > 0 }
    function permitted() {
        if (!info.visible || info.busy)
            return false
        if (group === "vibration") return canPulse
        if (group === "gyro") return canGyro || dashboard.editable && supported("gyro")
        if (group === "connect") return !info.connected && info.canRead
        if (group === "phantom") return !!info.canSetup
        if (group === "grant") return !!info.canGrant
        if (group === "revoke") return !!info.canRevoke
        return dashboard.editable
    }
    function begin(kind, target) {
        if (visible) return
        group = kind
        number = target || 0
        if (!permitted()) return
        original = current
        form.draft = {}
        fields = dashboard.editable ? describe(group) : []
        review = fields.length === 0 && !testOnly
        scroll.contentItem.contentY = 0
        open()
        cancel.forceActiveFocus()
    }
    function testGrip(side) {
        if (!visible || group !== "vibration" || review || current !== original || !canPulse || cooldown.running)
            return
        cooldown.restart()
        dashboard.api.pulse(side)
    }
    function act() {
        if (testOnly || info.busy) return
        if (!permitted() || current !== original || (settings && (!form.dirty || !form.valid))) {
            close()
            return
        }
        if (!review) {
            review = true
            scroll.contentItem.contentY = 0
            cancel.forceActiveFocus()
            return
        }
        // Closing the popup also clears drafts. Capture the reviewed changes first.
        const changes = settings ? form.draft : null
        close()
        switch (group) {
        case "phantom": dashboard.api.setupUsb(); break
        case "grant": dashboard.api.grant(); break
        case "revoke": dashboard.api.revoke(); break
        case "connect": dashboard.api.reload(); break
        case "profile": dashboard.api.selectProfile(number); break
        case "rate": dashboard.api.save({rate:number}); break
        default: if (changes) dashboard.api.save(changes)
        }
    }
    onCurrentChanged: if (visible && current !== original) close()
    onClosed: {
        fields = []
        form.draft = {}
    }
    readonly property bool allowed: permitted()
    // A running pulse temporarily blocks both actions. It must not reset edits.
    onAllowedChanged: if (visible && !allowed && !(group === "vibration" && liveTarget && info.busy)) close()

    component Copy8: Text {
        font.family: "Adwaita Sans"
        color: editor.dashboard.ink; font.pixelSize: 13
        textFormat: Text.PlainText
        wrapMode: Text.Wrap
    }

    component Confirm: Button {
        id: button
        property bool primary: false
        Layout.fillWidth: true; Layout.preferredWidth: 1
        implicitHeight: 38
        enabled: !primary || (editor.allowed && (!editor.settings || form.valid && form.dirty))
        opacity: enabled ? 1 : 0.45
        Keys.onReturnPressed: event => { if (!event.isAutoRepeat) clicked() }
        Keys.onEnterPressed: event => { if (!event.isAutoRepeat) clicked() }
        background: Rectangle {
            radius: 9
            color: button.primary ? editor.dashboard.accent : editor.dashboard.control
            border.color: button.activeFocus ? editor.dashboard.ink : button.hovered ? editor.dashboard.accent : editor.dashboard.edge
            border.width: button.activeFocus ? 2 : 1
        }
        contentItem: Copy8 {
            horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
            text: button.text; font.weight: Font.DemiBold
            color: button.primary ? editor.dashboard.onAccent : editor.dashboard.ink
        }
    }

    contentItem: Item {
        ScrollView {
            id: scroll
            width: parent.width
            height: parent.height - buttons.height - 16
            clip: true
            contentWidth: availableWidth
            ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
            Column {
                id: body
                width: scroll.availableWidth - 10
                spacing: 10
                RowLayout {
                    width: parent.width
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 0
                        Copy8 {
                            objectName: "eightTitle"
                            Layout.fillWidth: true
                            font.pixelSize: 20; font.weight: Font.DemiBold
                            text: editor.review && editor.settings ? editor.t("Änderungen speichern?", "Save changes?")
                                : editor.titleFor(editor.group)
                        }
                        Copy8 {
                            objectName: "eightLinuxMotion"
                            Layout.fillWidth: true
                            visible: editor.testingGyro && editor.info.linuxMotion === true && !!motion.item && motion.item.live
                            color: editor.dashboard.accent
                            font.pixelSize: 12; font.weight: Font.Medium
                            text: editor.t("Linux-Sensor aktiv", "Linux sensor active")
                        }
                    }
                    Confirm {
                        objectName: "eightGyroCenter"
                        visible: editor.testingGyro
                        enabled: visible && !!motion.item && motion.item.live
                        Layout.fillWidth: false
                        Layout.preferredWidth: 112
                        text: editor.t("Zentrieren", "Recenter")
                        onClicked: if (enabled) editor.dashboard.api.centerGyro()
                    }
                }
                Copy8 {
                    objectName: "eightExplanation"
                    width: parent.width
                    color: editor.dashboard.muted
                    text: editor.review && editor.settings
                        ? editor.group === "light" ? editor.t("Alle Profile", "All profiles")
                          : editor.t("Profil ", "Profile ") + editor.config.profile
                        : editor.explanation()
                    lineHeight: 1.18
                }

                Loader {
                    id: motion
                    active: editor.testingGyro
                    visible: active
                    width: parent.width
                    sourceComponent: GyroCube {
                        objectName: "eightGyro"
                        axes: editor.dashboard.api.gyroAxes
                        rates: editor.info.gyro || []
                        german: editor.info.de
                    }
                }
                RowLayout {
                    width: parent.width
                    spacing: 8
                    visible: editor.group === "vibration" && !editor.review
                    enabled: editor.canPulse && !cooldown.running
                    Confirm {
                        objectName: "eightLeftPulse"
                        text: editor.t("Links testen", "Test left grip")
                        onClicked: editor.testGrip("left")
                    }
                    Confirm {
                        objectName: "eightRightPulse"
                        text: editor.t("Rechts testen", "Test right grip")
                        onClicked: editor.testGrip("right")
                    }
                }
                ProfileFields {
                    id: form
                    theme: editor.dashboard
                    prefix: "eight"
                    width: body.width
                    config: editor.config
                    fields: editor.fields
                    review: editor.review
                    de: editor.info.de
                }
            }
        }

        RowLayout {
            id: buttons
            width: parent.width
            anchors.bottom: parent.bottom
            spacing: 10
            Confirm {
                id: cancel
                objectName: "eightCancel"
                text: editor.testOnly ? editor.t("Schließen", "Close") : editor.t("Abbrechen", "Cancel")
                onClicked: editor.close()
            }
            Confirm {
                objectName: "eightConfirm"
                visible: !editor.testOnly
                primary: true
                text: !editor.review ? editor.t("Prüfen", "Review")
                    : editor.group === "connect" ? editor.t("Verbinden", "Connect")
                    : editor.group === "phantom" ? editor.t("Einrichten", "Set up")
                    : editor.group === "grant" ? editor.t("Erlauben", "Allow")
                    : editor.group === "revoke" ? editor.t("Entfernen", "Remove")
                    : editor.group === "profile" ? editor.t("Wechseln", "Switch")
                    : editor.t("Speichern", "Save")
                onClicked: editor.act()
            }
        }
    }
}
