// SPDX-License-Identifier: GPL-2.0-only
pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

// Receiver profiles travel through the active GameSir driver. Only cable access takes USB ownership.
// Choosing a bank never changes the profile active on the controller.
Popup {
    id: screen
    objectName: "g7Dialog"
    readonly property var api: compact.profiles
    readonly property var info: api.view
    readonly property var config: info.settings || ({})
    readonly property bool de: info.de
    readonly property bool nativeMode: info.kind === "native"
    readonly property bool sideBySide: nativeMode && Overlay.overlay.width >= 820 && Overlay.overlay.height >= 485
    readonly property real sideWidth: sideBySide ? Math.min(282, Math.round(width * 0.32)) : 0
    readonly property real formWidth: availableWidth - (sideBySide ? sideWidth + 18 : 0)
    readonly property bool narrow: width < 500
    readonly property bool light: Qt.styleHints.colorScheme === Qt.ColorScheme.Light
    readonly property color ink: light ? "#19232b" : "#f0f3f5"
    readonly property color muted: light ? "#586674" : "#b1bdc6"
    readonly property color edge: light ? "#dce2e6" : "#374149"
    readonly property color flat: light ? "#ffffff" : "#1d2329"
    readonly property color control: light ? "#f7f9fa" : "#242a30"
    readonly property color faint: light ? "#edf7f3" : "#1b2c2a"
    readonly property color accent: light ? "#08695b" : "#7de1c0"
    readonly property color onAccent: light ? "#ffffff" : "#102e29"
    readonly property color alert: light ? "#b43638" : "#ff9f9b"
    readonly property bool available: info.visible && !info.busy
    readonly property bool editable: available && info.canSave && info.bank > 0
    readonly property string identity: JSON.stringify([info.visible, info.pid, info.kind, info.instance, info.bank,
                                                       info.current, info.canRead, info.canSave, config, de])
    readonly property bool overview: group === ""
    // Native tiles open just one editor. A cable still needs the explicit
    // profile picker and its USB ownership confirmation first.
    property bool direct: false
    property string nextTool: ""
    readonly property string tool: direct && info.tools ? info.tools[group] || "" : ""
    readonly property int initialBank: info.bank || info.current || 1
    property string original: ""
    property string group: ""
    property int target: 0
    property bool review: false
    modal: true
    focus: true
    anchors.centerIn: Overlay.overlay
    width: Math.min(sideBySide ? 978 : 646, Overlay.overlay.width - 22)
    padding: narrow ? 14 : 20
    height: Math.min(Overlay.overlay.height - 22, 2 * padding +
                     Math.max(body.implicitHeight + buttons.height + 16, sideBySide ? livePanel.implicitHeight : 0))
    closePolicy: info.busy ? Popup.NoAutoClose : Popup.CloseOnEscape
    background: Rectangle { radius: 16; color: screen.flat; border.color: screen.edge }

    function t(german, english) { return de ? german : english }
    function title(kind) {
        return ({
            sticks: "Sticks", triggers: t("Trigger", "Triggers"), vibration: "Vibration",
            paddles: t("Tasten & Steuerkreuz", "Buttons & D-pad"), dock: t("Ladestation", "Dock"),
            gyro: t("Gyro-Ziel", "Gyro target"), rate: t("Abfragerate ändern?", "Change polling rate?"),
            read: t("Profil %1 lesen?", "Read profile %1?").arg(target)
        })[kind] || t("Controller-Einstellungen", "Controller settings")
    }
    function describe(kind) {
        const list = []
        function add(key, name, codes, options, min, max, unit) {
            const v = config[key]
            if (!Number.isInteger(v) || (codes ? !codes.includes(v) : v < (min || 0) || v > (max || 100)))
                return
            list.push({key, name, options:options || [], codes:codes || [], min:min || 0, max:max || 100,
                       unit:unit || " %", step:1})
        }
        const toggle = [t("Aus","Off"), t("Ein","On")]
        if (kind === "sticks" || kind === "triggers") {
            if (kind === "sticks")
                add("stick_bits", t("Stick-Auflösung","Stick resolution"), [8,9,10,11,12],
                    ["8 bit","9 bit","10 bit","11 bit","12 bit"])
            for (const axis of (kind === "sticks" ? ["left","right"] : ["lt","rt"])) {
                const label = (axis === "left" ? t("Links", "Left")
                    : axis === "right" ? t("Rechts", "Right") : axis.toUpperCase()) + " · "
                for (const pair of ["_", "_anti_"]) {
                    const low = axis + pair + "min", high = axis + pair + "max"
                    const suffix = pair === "_" ? t("Eingabe", "Input") : t("Ausgabe", "Output")
                    if (config[low] >= 0 && config[low] < config[high] && config[high] <= 100) {
                        add(low, label + suffix + " min.")
                        add(high, label + suffix + " max.")
                    }
                }
                add(axis + "_curve", label + t("Kurve", "Curve"), [0,1,2,3,4],
                    ["Linear", t("Konkav","Concave"), t("S-Kurve","S-curve"),
                     t("Linear (Variante)", "Linear (variant)"), t("S-Kurve (alt)", "S-curve (legacy)")])
                if (kind === "sticks") {
                    add(axis + "_raw", label + t("Modus","Mode"), [0,1],
                        [t("Kreis","Circular"), t("Rohdaten","Raw")])
                    add(axis + "_invert_x", label + t("X umkehren","Invert X"), [0,1], toggle)
                    add(axis + "_invert_y", label + t("Y umkehren","Invert Y"), [0,1], toggle)
                    add(axis + "_sensitivity", label + t("Empfindlichkeit","Sensitivity"))
                } else {
                    add(axis + "_hair", label + t("Kurzhub","Hair trigger"), [0,1,2],
                        [t("Aus","Off"), t("Adaptiv","Adaptive"), t("Fest","Fixed")])
                }
            }
        } else if (kind === "paddles") {
            for (const key of ["l4","r4","l5","r5"])
                add(key, key.toUpperCase(), [0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,31,32],
                    [t("Keine Belegung","Unassigned"),"↑","↓","←","→","LB","RB","L3","R3","A","B","X","Y",
                     "Home","View","Menu","Share","L4","R4","LT","RT","L5","R5"])
            add("x_as_a", t("X als A verwenden", "Use X as A"), [0,1], toggle)
            add("dpad_swap", t("Linken Stick und Steuerkreuz tauschen", "Swap left stick and D-pad"), [0,1], toggle)
            add("dpad_lock", t("Diagonalen sperren", "Block diagonals"), [0,1], toggle)
        } else if (kind === "gyro") {
            add("gyro", t("Gyro-Ziel","Gyro target"), [0,1,2],
                [t("Aus","Off"),t("Linker Stick","Left stick"),t("Rechter Stick","Right stick")])
            add("aim_invert_y", t("Zielen · Y umkehren", "Aim · Invert Y"), [0,1], toggle)
            add("aim_invert_yaw", t("Zielen · Drehung umkehren", "Aim · Invert yaw"), [0,1], toggle)
            add("tilt_invert_x", t("Neigung · X umkehren", "Tilt · Invert X"), [0,1], toggle)
        } else if (kind === "vibration") {
            add("vib_left", t("Linker Griff","Left grip"))
            add("vib_right", t("Rechter Griff","Right grip"))
            add("vib_lt", "LT")
            add("vib_rt", "RT")
            for (const side of ["lt", "rt"])
                add("vib_" + side + "_mode", side.toUpperCase() + t(" · Modus", " · Mode"), [0,1,2],
                    [t("Aus","Off"), t("Erzwingen","Force"), t("Synchronisieren","Sync")])
        } else if (kind === "dock") {
            add("dock_auto", t("Dock-Automatik","Dock auto"), [0,1], toggle)
            add("dock_brightness", t("Dock-Helligkeit","Dock brightness"))
            add("sleep", t("Ruhemodus nach","Sleep after"), null, null, 1, 255, " min")
        } else if (kind === "rate") {
            add("rate", t("Abfragerate","Polling rate"), [250,500,1000], ["250 Hz","500 Hz","1000 Hz"])
        }
        return list
    }
    function detail() {
        if (group === "read")
            return t("Die App übernimmt kurz die USB-Verbindung und liest die Einstellungen. Die Eingabe kann aussetzen. Bestätige eine Systemabfrage nur im Passwortfenster. Das aktive Profil bleibt unverändert.",
                     "The app takes temporary control of the USB connection to read settings. Input may pause. Use the system password prompt if asked. The active profile stays unchanged.")
        if (review) {
            const scope = group === "dock" ? t("Für alle Profile.", "Applies to all profiles.")
                : t("Profil %1.", "Profile %1.").arg(info.bank)
            return scope + " " + (group === "rate"
                ? t("Die USB-Verbindung kann kurz aussetzen. Lass den Controller angeschlossen und lies das Profil danach erneut.",
                    "USB may disconnect briefly. Keep the controller connected and read the profile again afterwards.")
                : nativeMode ? t("Die Änderungen werden im Controller gespeichert und anschließend geprüft.",
                             "Settings will be saved on your controller and verified.")
                : t("Die App übernimmt die USB-Verbindung kurz, um die Änderungen im Controller zu speichern.",
                    "The app takes temporary control of the USB connection to save these changes on your controller."))
        }
        if (group === "sticks" || group === "triggers")
            return t("Die Eingabegrenzen legen fest, wo die Bewegung beginnt und endet. Die Ausgabegrenzen bestimmen die an das Spiel gemeldeten Werte.",
                     "Input limits define where movement starts and ends. Output limits set the values sent to the game.")
        if (group === "paddles")
            return t("Diese Belegung gilt direkt im Controller. Steam Input hat eigene Einstellungen pro Spiel.",
                     "These assignments are stored on your controller. Steam Input has its own settings per game.")
        if (group === "gyro")
            return t("Diese Einstellungen gelten für die Stick-Belegung im Controller. Der Bewegungssensor für Steam und Eden bleibt unverändert.",
                     "These settings affect motion mapped to a stick. The motion sensor for Steam and Eden stays unchanged.")
        if (group === "dock")
            return t("Änderungen an der Ladestation und am Ruhemodus gelten für alle Profile.",
                     "Dock and sleep settings apply to all profiles.")
        return t("Stelle die Stärke der Griff- und Trigger-Motoren ein.", "Adjust the grip and trigger motors.")
    }
    function reset() {
        group = ""
        target = 0
        review = false
        form.draft = {}
        original = ""
        scroll.contentItem.contentY = 0
    }
    function begin(kind, number) {
        if (!overview || !available) return
        if (kind === "read" ? (!info.canRead || !(number >= 1 && number <= 4))
                            : !editable || !describe(kind).length) return
        original = identity
        target = number || 0
        group = kind
        if (kind === "rate") form.setField("rate", number)
        review = kind === "rate" || kind === "read"
        scroll.contentItem.contentY = 0
        secondary.forceActiveFocus()
    }
    function submit() {
        if (!available) return
        if (overview) {
            if (nativeMode && info.canRead) api.load(0)
            else begin("read", initialBank)
            return
        }
        if (identity !== original) { reset(); return }
        if (group === "read") {
            const bank = target
            reset()
            if (info.canRead) api.load(bank)
            return
        }
        if (!editable || !form.valid || !form.dirty) return
        if (!review) {
            review = true
            scroll.contentItem.contentY = 0
            secondary.forceActiveFocus()
            return
        }
        const changes = form.draft
        reset()
        api.save(changes)
    }

    onIdentityChanged: if (visible && !overview && identity !== original) reset()
    onAvailableChanged: if (visible && !available && !overview) reset()
    onInfoChanged: {
        if (visible && !info.busy && !info.visible) close()
        else if (visible && direct && nativeMode && !info.busy && overview) {
            // The dashboard shows the verified result or error. If the
            // connection changed, keep the warning until it is dismissed.
            Qt.callLater(function() {
                if (visible && direct && nativeMode && !info.busy && overview) close()
            })
        }
    }
    onOpened: {
        direct = nativeMode && !!info.section
        if (direct) {
            begin(info.section, info.choice)
            if (overview) { close(); return }
        }
        secondary.forceActiveFocus()
    }
    onClosed: {
        const launch = nextTool
        nextTool = ""
        direct = false
        reset()
        if (info.visible) compact.dismiss()
        if (launch) compact.action(launch)
    }

    component Label7: Text {
        font.family: "Adwaita Sans"
        color: screen.ink
        font.pixelSize: 13
        textFormat: Text.PlainText
        wrapMode: Text.Wrap
    }
    component Button7: Button {
        id: button
        property bool selected: false
        property bool primary: false
        implicitHeight: 38
        activeFocusOnTab: true
        hoverEnabled: true
        opacity: enabled ? 1 : 0.48
        Keys.onReturnPressed: clicked()
        Keys.onEnterPressed: clicked()
        contentItem: Label7 {
            text: button.text
            color: button.primary ? screen.onAccent : button.selected ? screen.accent : screen.ink
            horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
            font.weight: Font.DemiBold
        }
        background: Rectangle {
            radius: 9
            color: button.primary ? screen.accent : button.selected ? screen.faint : screen.control
            border.width: button.activeFocus ? 2 : 1
            border.color: button.activeFocus ? screen.ink : button.hovered || button.selected ? screen.accent : screen.edge
        }
    }

    component Monitor: Column {
        id: meter
        spacing: 10
        readonly property var info: compact.view
        readonly property bool light: screen.light
        readonly property color ink: screen.ink
        readonly property color muted: screen.muted
        readonly property color flat: screen.control
        readonly property color control: screen.flat
        readonly property color edge: screen.edge
        readonly property color accent: screen.accent
        readonly property color onAccent: screen.onAccent
        readonly property color faint: screen.faint
        Label7 {
            text: screen.t("Live-Eingaben", "Live input")
            font.pixelSize: 15
            font.weight: Font.DemiBold
        }
        LiveInstruments {
            theme: meter; width: meter.width; height: meter.width < 230 ? 158 : 184
            de: screen.de; prefix: "g7Live"
        }
        LiveButtons {
            theme: meter; width: meter.width; prefix: "g7Live"
        }
        Label7 {
            width: parent.width
            text: screen.t("Das aktive Profil wechselst du mit der Profiltaste am Controller.",
                           "Use the controller’s profile button to change the active profile.")
            color: screen.muted
        }
    }

    contentItem: Item {
        Loader {
            id: livePanel
            active: screen.sideBySide
            anchors.right: parent.right
            width: screen.sideWidth
            sourceComponent: Monitor {}
        }
        ScrollView {
            id: scroll
            width: screen.formWidth
            height: parent.height - buttons.height - 16
            clip: true
            contentWidth: availableWidth
            ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
            Column {
                id: body
                width: scroll.availableWidth - 10
                spacing: 12
                Label7 {
                    objectName: "g7Title"
                    width: parent.width
                    text: screen.review && !["read","rate"].includes(screen.group)
                        ? screen.t("Änderungen speichern?", "Save changes?") : screen.title(screen.group)
                    font.pixelSize: 20; font.weight: Font.DemiBold
                }
                Label7 {
                    objectName: "g7Status"
                    width: parent.width
                    text: [!screen.overview && !screen.review && screen.group !== "dock"
                             ? screen.t("Profil %1","Profile %1").arg(screen.info.bank) : screen.info.status,
                           screen.info.pid ? "3537:" + screen.info.pid : "",
                           screen.info.kind === "wired" ? screen.t("Kabel","Cable") :
                           screen.nativeMode || screen.info.kind === "receiver" ? screen.t("Funk","Wireless") : ""].filter(Boolean).join("  ·  ")
                    color: screen.accent; font.weight: Font.DemiBold
                }
                Label7 {
                    objectName: "g7Firmware"
                    width: parent.width
                    text: screen.overview ? screen.info.firmware || "" : ""
                    visible: !!text
                    color: screen.muted
                }
                Label7 {
                    objectName: "g7Hint"
                    visible: !!text
                    width: parent.width
                    text: screen.overview ? screen.info.hint : screen.detail()
                    lineHeight: 1.16
                    color: screen.muted
                }
                Button7 {
                    objectName: "g7Tool"
                    visible: !!screen.tool && !screen.review
                    width: parent.width
                    enabled: visible && screen.available && !form.dirty
                    text: ({
                        calibrateTriggers: screen.t("Trigger kalibrieren", "Calibrate triggers"),
                        calibrate: screen.t("Sticks kalibrieren", "Calibrate sticks"),
                        inputs: screen.t("Eingaben testen", "Test inputs"),
                        gyro: screen.t("Bewegung mit 3D-Würfel testen", "Test motion with 3D cube"),
                        vibration: screen.t("Griffe und Trigger testen", "Test grips and triggers"),
                        paddles: screen.t("PC-Belegung über Steam Input", "PC assignments via Steam Input")
                    })[screen.tool] || ""
                    onClicked: {
                        screen.nextTool = screen.tool
                        screen.close()
                    }
                }
                Column {
                    visible: screen.overview && !screen.direct
                    spacing: 10
                    width: parent.width
                    RowLayout {
                        width: parent.width
                        Label7 {
                            Layout.fillWidth: true
                            text: screen.t("Profil bearbeiten", "Edit profile")
                            font.weight: Font.DemiBold
                        }
                        Label7 {
                            objectName: "g7Active"
                            visible: screen.info.current > 0
                            text: screen.t("Profil %1 aktiv", "Profile %1 active").arg(screen.info.current)
                            color: screen.accent
                        }
                    }
                    Row {
                        width: parent.width
                        spacing: 6
                        Repeater {
                            model: 4
                            Button7 {
                                required property int index
                                objectName: "g7Bank" + (index + 1)
                                width: (body.width - 18) / 4
                                enabled: screen.available && screen.info.canRead
                                selected: screen.info.bank === index + 1
                                text: String(index + 1)
                                Accessible.name: screen.t("Profil %1 lesen", "Read profile %1").arg(index + 1)
                                onClicked: {
                                    if (screen.nativeMode) screen.api.load(index + 1)
                                    else screen.begin("read", index + 1)
                                }
                            }
                        }
                    }
                    Label7 {
                        visible: !screen.nativeMode
                        text: screen.t("Aktiviere das gewünschte Profil mit der Profiltaste am Controller.",
                                       "Use the controller’s profile button to activate a profile.")
                        width: parent.width
                        color: screen.muted
                    }
                    Label7 {
                        text: screen.t("Abfragerate", "Polling rate")
                        font.weight: Font.DemiBold
                    }
                    Row {
                        width: parent.width
                        spacing: 6
                        Repeater {
                            model: [250,500,1000]
                            Button7 {
                                required property int modelData
                                objectName: "g7Rate" + modelData
                                text: modelData + " Hz"
                                width: (body.width - 12) / 3
                                selected: screen.info.bank > 0 && screen.config.rate === modelData
                                enabled: screen.editable && !!screen.describe("rate").length
                                onClicked: if (!selected) screen.begin("rate", modelData)
                            }
                        }
                    }
                    Grid {
                        columns: screen.narrow ? 2 : 3
                        spacing: 6
                        Repeater {
                            model: ["sticks","triggers","vibration","paddles","gyro","dock"]
                            Button7 {
                                required property string modelData
                                objectName: "g7Edit" + modelData
                                width: (body.width - (parent.columns - 1) * 6) / parent.columns
                                text: screen.title(modelData)
                                enabled: screen.editable && !!screen.describe(modelData).length
                                onClicked: screen.begin(modelData)
                            }
                        }
                    }
                }
                Loader {
                    active: screen.nativeMode && !screen.sideBySide
                    visible: active
                    width: parent.width
                    sourceComponent: Monitor {}
                }
                ProfileFields {
                    id: form
                    width: parent.width
                    visible: !screen.overview && screen.group !== "read"
                    theme: screen; de: screen.de; prefix: "g7"
                    config: screen.config
                    fields: screen.describe(screen.group)
                    review: screen.review
                    // Align left and right only when both sides expose the same fields.
                    paired: {
                        if (!["sticks", "triggers"].includes(screen.group) || !fields.length || fields.length % 2)
                            return false
                        const n = fields.length / 2
                        for (let i = 0; i < n; ++i)
                            if (fields[i].key.replace(/^[^_]+/, "") !== fields[i+n].key.replace(/^[^_]+/, ""))
                                return false
                        return true
                    }
                }
            }
        }

        RowLayout {
            id: buttons
            width: screen.formWidth
            anchors.bottom: parent.bottom
            spacing: 10
            Button7 {
                id: secondary
                objectName: "g7Cancel"
                Layout.fillWidth: true; Layout.preferredWidth: 1
                text: screen.overview ? screen.t("Schließen","Close") : screen.t("Abbrechen","Cancel")
                enabled: !screen.info.busy
                onClicked: if (screen.overview || screen.direct) screen.close(); else screen.reset()
            }
            Button7 {
                objectName: "g7Confirm"
                Layout.fillWidth: true; Layout.preferredWidth: 1
                visible: !screen.overview || (!screen.direct && (screen.info.canRead || screen.nativeMode))
                primary: true
                enabled: screen.available && (screen.overview || screen.identity === screen.original &&
                    (screen.group === "read" ? screen.info.canRead : screen.editable && form.valid && form.dirty))
                text: screen.overview ? (screen.nativeMode ? screen.t("Aktives Profil lesen","Read active profile")
                       : screen.t("Profil %1 lesen","Read profile %1").arg(screen.initialBank))
                    : screen.group === "read" ? screen.t("Lesen","Read")
                    : screen.review ? screen.t("Speichern","Save") : screen.t("Prüfen","Review")
                onClicked: screen.submit()
            }
        }
    }
}
