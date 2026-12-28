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
                                                        info.kind, info.connected, config])
    property string original: ""
    property string group: ""
    property int number: 0
    property var fields: []
    property var draft: ({})
    property bool review: false
    readonly property bool dirty: Object.keys(draft).length > 0
    readonly property bool settings: fields.length > 0
    readonly property bool valid: validRanges()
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
            vibration: "Vibration", light: t("Beleuchtung", "Lighting"), gyro: t("Gyro-Ziel", "Gyro target"),
            connect: t("8K verbinden?", "Connect 8K?"), grant: t("Zugriff erlauben?", "Allow access?"),
            revoke: t("Zugriff entfernen?", "Remove access?"),
            rate: t("Abfragerate ändern?", "Change polling rate?"),
            profile: t("Profil wechseln?", "Switch profile?")
        })[kind] || ""
    }

    function explanation() {
        switch (group) {
        case "connect":
            return t("Die App sendet dem Controller alle 500 ms ein Signal und liest Eingaben und Einstellungen. Die 8K-Unterstützung ist experimentell. Es werden keine Profile geändert.",
                     "The app sends a signal to the controller every 500 ms and reads inputs and settings. 8K support is experimental. Profiles remain unchanged.")
        case "grant":
            return t("Lokal angemeldete Benutzer erhalten Zugriff auf die HID-Schnittstelle bekannter G7 Pro 8K. Dafür ist eine Systemfreigabe nötig. Stecke den Empfänger oder das Kabel danach neu ein.",
                     "Local desktop users will get access to the HID interface of known G7 Pro 8K controllers. Your system will ask for authorization. Reconnect the receiver or cable afterwards.")
        case "revoke":
            return t("Die App entfernt ihre Zugriffsregel für G7 Pro 8K auf diesem PC. Stecke den Empfänger oder das Kabel danach neu ein.",
                     "The app will remove its G7 Pro 8K access rule on this PC. Reconnect the receiver or cable afterwards.")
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
            return t("Der Controller überträgt Bewegungen auf einen Stick. Das ist eine Einstellung im Controller, ohne separate Gyro-Achsen für Linux.",
                     "The controller maps movement to a stick. This on-device setting provides no separate gyro axes for Linux.")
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
        default:
            return t("Stelle die Stärke für jeden Griff ein.", "Adjust each grip's intensity.")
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
            add("gyro", t("Gyro", "Gyro"), [t("Aus", "Off"), t("Immer links", "Always left"), t("Immer rechts", "Always right")], [0,1,2])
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
        if (group === "connect") return !info.connected && info.canRead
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
        draft = {}
        fields = describe(group)
        review = fields.length === 0
        scroll.contentItem.contentY = 0
        open()
        cancel.forceActiveFocus()
    }
    function value(key) { return draft[key] === undefined ? config[key] : draft[key] }
    function setField(key, v) {
        const updated = Object.assign({}, draft)
        if (v === config[key]) delete updated[key]
        else updated[key] = v
        draft = updated
    }
    function validRanges() {
        for (const axis of ["left","right","lt","rt"]) {
            const lo = axis + "_min", hi = axis + "_max"
            if ((lo in draft || hi in draft) && !(value(lo) < value(hi)))
                return false
        }
        return true
    }
    function format(field, v) {
        if (field.codes.length) return field.options[field.codes.indexOf(v)] || "—"
        return (info.de ? String(v).replace(".", ",") : String(v)) + field.unit
    }
    function act() {
        if (!permitted() || current !== original || (settings && (!dirty || !valid))) {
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
        const changes = settings ? draft : null
        close()
        switch (group) {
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
        draft = {}
    }
    readonly property bool allowed: permitted()
    onAllowedChanged: if (visible && !allowed) close()

    component Copy8: Text {
        font.family: "Adwaita Sans"
        color: editor.dashboard.ink; font.pixelSize: 13
        textFormat: Text.PlainText
        wrapMode: Text.Wrap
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
                Copy8 {
                    objectName: "eightTitle"
                    width: parent.width
                    font.pixelSize: 20; font.weight: Font.DemiBold
                    text: editor.review && editor.settings ? editor.t("Änderungen speichern?", "Save changes?")
                        : editor.titleFor(editor.group)
                }
                Copy8 {
                    width: parent.width
                    color: editor.dashboard.muted
                    text: editor.review && editor.settings
                        ? editor.group === "light" ? editor.t("Alle Profile", "All profiles")
                          : editor.t("Profil ", "Profile ") + editor.config.profile
                        : editor.explanation()
                    lineHeight: 1.18
                }

                Repeater {
                    model: editor.fields
                    Column {
                        id: field
                        required property var modelData
                        readonly property string key: modelData.key
                        readonly property bool choice: modelData.codes.length > 0
                        visible: !editor.review || key in editor.draft
                        width: body.width
                        spacing: 2
                        RowLayout {
                            width: parent.width
                            Rectangle {
                                visible: field.key.startsWith("hue")
                                implicitWidth: 17; implicitHeight: 17; radius: 9
                                color: visible ? Qt.hsva(editor.value(field.key) / 360,
                                    Math.max(0, editor.value("sat" + field.key.slice(-1)) || 0) / 100, 1, 1) : "transparent"
                            }
                            Copy8 { text: field.modelData.name; font.weight: Font.DemiBold; Layout.fillWidth: true }
                            Copy8 {
                                Layout.maximumWidth: body.width * 0.58
                                color: editor.dashboard.accent
                                visible: editor.review || !field.choice
                                text: (editor.review ? editor.format(field.modelData, editor.config[field.key]) + " → " : "")
                                    + editor.format(field.modelData, editor.value(field.key))
                            }
                            ComboBox {
                                id: combo
                                objectName: "eightChoice_" + field.key
                                visible: field.choice && !editor.review
                                Layout.preferredWidth: Math.min(174, body.width * 0.57)
                                implicitHeight: 34
                                model: field.modelData.options
                                palette.button: editor.dashboard.control
                                palette.base: editor.dashboard.control
                                palette.text: editor.dashboard.ink
                                palette.buttonText: editor.dashboard.ink
                                palette.windowText: editor.dashboard.ink
                                palette.window: editor.dashboard.flat
                                palette.highlight: editor.dashboard.faint
                                palette.highlightedText: editor.dashboard.accent
                                indicator: Copy8 {
                                    x: combo.width - width - 10
                                    anchors.verticalCenter: parent.verticalCenter
                                    text: "▾"; color: editor.dashboard.muted
                                }
                                delegate: ItemDelegate {
                                    id: option
                                    required property int index
                                    required property string modelData
                                    width: combo.width
                                    implicitHeight: 34
                                    highlighted: index === combo.highlightedIndex
                                    contentItem: Copy8 {
                                        text: option.modelData
                                        color: option.highlighted ? editor.dashboard.accent : editor.dashboard.ink
                                        verticalAlignment: Text.AlignVCenter
                                    }
                                    background: Rectangle {
                                        color: option.highlighted ? editor.dashboard.faint : editor.dashboard.flat
                                    }
                                }
                                background: Rectangle {
                                    radius: 7; color: editor.dashboard.control
                                    border.color: combo.activeFocus || combo.hovered ? editor.dashboard.accent : editor.dashboard.edge
                                }
                                currentIndex: field.modelData.codes.indexOf(editor.value(field.key))
                                onActivated: function(i) { editor.setField(field.key, field.modelData.codes[i]) }
                                Accessible.name: field.modelData.name
                            }
                        }
                        Slider {
                            id: slider
                            objectName: "eightSlider_" + field.key
                            visible: !field.choice && !editor.review
                            from: 0; to: field.modelData.max; stepSize: field.modelData.step
                            snapMode: Slider.SnapAlways
                            width: parent.width
                            implicitHeight: 21
                            value: editor.value(field.key) || 0
                            onMoved: editor.setField(field.key, Math.round(value * 10) / 10)
                            Accessible.name: field.modelData.name
                            background: Rectangle {
                                x: slider.leftPadding; y: slider.height / 2 - 2
                                width: slider.availableWidth; height: 4; radius: 2
                                color: editor.dashboard.edge
                                Rectangle {
                                    width: parent.width * slider.visualPosition; height: 4
                                    radius: 2; color: editor.dashboard.accent
                                }
                            }
                            handle: Rectangle {
                                x: slider.leftPadding + slider.visualPosition * (slider.availableWidth - width)
                                y: slider.height / 2 - height / 2
                                implicitWidth: 15; implicitHeight: 15; radius: 8
                                color: editor.dashboard.accent
                                border.width: slider.activeFocus ? 2 : 0
                                border.color: editor.dashboard.ink
                            }
                        }
                    }
                }
                Copy8 {
                    visible: !editor.valid
                    color: editor.dashboard.alert
                    text: editor.t("Das Minimum muss unter dem Maximum liegen.", "Minimum must be below maximum.")
                    width: body.width
                }
            }
        }

        RowLayout {
            id: buttons
            width: parent.width
            anchors.bottom: parent.bottom
            spacing: 10
            component Confirm: Button {
                id: button
                property bool primary: false
                Layout.fillWidth: true; Layout.preferredWidth: 1
                implicitHeight: 38
                enabled: !primary || (editor.allowed && (!editor.settings || editor.valid && editor.dirty))
                opacity: enabled ? 1 : 0.45
                Keys.onReturnPressed: clicked()
                Keys.onEnterPressed: clicked()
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
            Confirm {
                id: cancel
                objectName: "eightCancel"
                text: editor.t("Abbrechen", "Cancel")
                onClicked: editor.close()
            }
            Confirm {
                objectName: "eightConfirm"
                primary: true
                text: !editor.review ? editor.t("Prüfen", "Review")
                    : editor.group === "connect" ? editor.t("Verbinden", "Connect")
                    : editor.group === "grant" ? editor.t("Erlauben", "Allow")
                    : editor.group === "revoke" ? editor.t("Entfernen", "Remove")
                    : editor.group === "profile" ? editor.t("Wechseln", "Switch")
                    : editor.t("Speichern", "Save")
                onClicked: editor.act()
            }
        }
    }
}
