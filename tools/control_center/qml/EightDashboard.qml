// SPDX-License-Identifier: GPL-2.0-only
pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Rectangle {
    id: screen
    objectName: "eightDashboard"
    readonly property var api: eightModel
    readonly property var info: api.view
    readonly property var config: info.settings || ({})
    readonly property bool live: info.connected
    readonly property bool working: info.busy
    readonly property bool editable: live && info.canSave && !working && config.profile > 0
    readonly property bool small: width < 720
    readonly property bool tiny: width < 520
    readonly property int inset: tiny ? 12 : small ? 16 : 24
    readonly property int gap: tiny ? 8 : 10
    readonly property bool light: Qt.styleHints.colorScheme === Qt.ColorScheme.Light
    readonly property color ink: light ? "#19232b" : "#f0f3f5"
    readonly property color muted: light ? "#586674" : "#b1bdc6"
    readonly property color edge: light ? "#dce2e6" : "#333b43"
    readonly property color flat: light ? "#ffffff" : "#1d2227"
    readonly property color control: light ? "#f7f9fa" : "#242a30"
    readonly property color faint: light ? "#edf7f3" : "#1b2c2a"
    readonly property color accent: light ? "#08695b" : "#7de1c0"
    readonly property color alert: light ? "#975320" : "#ffca84"
    readonly property color onAccent: light ? "#ffffff" : "#102e29"
    readonly property bool identified: ["wired", "receiver", "preview", "fallback"].includes(info.kind)
    readonly property string device: info.kind === "multiple" ? t("Mehrere Geräte", "Multiple devices")
        : info.kind === "idle" ? t("USB-Empfänger", "USB receiver")
        : identified ? "GameSir G7 Pro 8K" : "GameSir USB"
    color: light ? "#f7f9fa" : "#15191d"
    implicitHeight: foot.y + foot.height

    function t(de, en) { return info.de ? de : en }

    component Copy8: Text {
        font.family: "Adwaita Sans"
        color: screen.ink
        font.pixelSize: 13
        textFormat: Text.PlainText
    }
    component Card8: Rectangle {
        color: screen.flat
        border.color: screen.edge
        radius: 14
    }
    component Action8: Button {
        id: action
        property bool highlight: false
        property bool selected: false
        property string symbol: ""
        readonly property color fg: highlight ? screen.onAccent : selected ? screen.accent : screen.ink
        padding: 0
        implicitWidth: row.implicitWidth + 20
        implicitHeight: 34
        hoverEnabled: true
        activeFocusOnTab: true
        opacity: enabled ? 1 : 0.46
        Keys.onEnterPressed: clicked()
        Keys.onReturnPressed: clicked()
        contentItem: Item {
            Row {
                id: row
                anchors.centerIn: parent
                spacing: 6
                DesktopGlyph {
                    visible: !!action.symbol
                    anchors.verticalCenter: parent.verticalCenter
                    width: 16; ink: action.fg; kind: action.symbol
                }
                Copy8 {
                    text: action.text
                    color: action.fg
                    font.weight: Font.DemiBold
                    font.pixelSize: screen.tiny ? 12 : 13
                }
            }
        }
        background: Rectangle {
            radius: 8
            color: action.highlight ? screen.accent : action.selected || action.down ? screen.faint : screen.control
            border.width: action.activeFocus ? 2 : 1
            border.color: action.activeFocus && action.highlight ? screen.ink
                : action.hovered || action.activeFocus || action.selected || action.highlight ? screen.accent : screen.edge
        }
    }

    Rectangle {
        id: toolbar
        width: parent.width; height: 46
        color: screen.light ? "#fcfdfe" : "#1a1f24"
        Rectangle { width: parent.width; height: 1; y: parent.height - 1; color: screen.edge }
        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: screen.tiny ? 10 : 18
            anchors.rightMargin: anchors.leftMargin
            spacing: screen.tiny ? 6 : 10
            DesktopGlyph {
                kind: "logo"; ink: screen.accent
                Layout.preferredWidth: 24; Layout.preferredHeight: 24
            }
            Copy8 {
                text: screen.t("GameSir für Linux", "GameSir for Linux")
                font.weight: Font.DemiBold
                font.pixelSize: screen.tiny ? 12 : 13
            }
            Rectangle {
                implicitWidth: badge.implicitWidth + 12; implicitHeight: 20
                color: "transparent"; border.color: screen.edge; radius: 4
                Copy8 {
                    id: badge
                    objectName: "eightStage"
                    anchors.centerIn: parent
                    text: desktopModel.releaseStage
                    color: screen.muted; font.pixelSize: 10
                    font.weight: Font.DemiBold; font.letterSpacing: 0.7
                }
            }
            Item { Layout.fillWidth: true }
            Copy8 {
                visible: !screen.tiny
                text: screen.info.version
                font.pixelSize: 12; color: screen.muted
            }
            Action8 {
                objectName: "eightDe"
                text: "DE"; Accessible.name: "Deutsch"
                implicitWidth: 34; implicitHeight: 28
                selected: screen.info.de
                onClicked: screen.api.setLanguage("de")
            }
            Action8 {
                objectName: "eightEn"
                text: "EN"; Accessible.name: "English"
                implicitWidth: 34; implicitHeight: 28
                selected: !screen.info.de
                onClicked: screen.api.setLanguage("en")
            }
        }
    }

    Column {
        id: body
        x: screen.inset; y: toolbar.height + 14
        width: screen.width - 2 * x
        spacing: screen.gap
        Grid {
            columns: screen.small ? 1 : 2
            spacing: screen.gap
            Card8 {
                id: hero
                width: screen.small ? body.width : body.width - instruments.width - screen.gap
                height: screen.small ? Math.max(164, headline.height + 24) : Math.max(190, headline.height + 20)
                clip: true
                gradient: Gradient {
                    orientation: Gradient.Horizontal
                    GradientStop { position: 0; color: screen.faint }
                    GradientStop { position: 1; color: screen.light ? "#d5eee4" : "#24483e" }
                }
                Repeater {
                    model: 6
                    Rectangle {
                        required property int index
                        width: 54 + index * 56; height: width; radius: width / 2
                        x: hero.width * 0.78 - radius; y: hero.height / 2 - radius
                        color: "transparent"; border.color: screen.accent; opacity: 0.08
                    }
                }
                DesktopGlyph {
                    visible: !screen.identified
                    anchors.verticalCenter: parent.verticalCenter
                    width: Math.min(74, parent.width * 0.18)
                    x: parent.width * 0.76 - width / 2
                    kind: "usb"; ink: screen.accent
                    sourceSize: Qt.size(192, 192)
                }
                DesktopPad {
                    visible: screen.identified
                    anchors.verticalCenter: parent.verticalCenter
                    width: parent.width * 0.42; height: parent.height * 0.83
                    x: parent.width * 0.55
                    lx: screen.live ? screen.info.lx : 0; ly: screen.live ? screen.info.ly : 0
                    rx: screen.live ? screen.info.rx : 0; ry: screen.live ? screen.info.ry : 0
                }
                Column {
                    id: headline
                    x: screen.tiny ? 13 : 20
                    width: hero.width * 0.56 - x
                    spacing: 6
                    anchors.verticalCenter: parent.verticalCenter
                    Row {
                        spacing: 7
                        Rectangle {
                            width: 8; height: 8; radius: 4
                            anchors.verticalCenter: parent.verticalCenter
                            color: screen.live ? screen.accent : screen.alert
                        }
                        Copy8 {
                            objectName: "eightStatus"
                            width: headline.width - 15
                            text: screen.info.status
                            color: screen.live ? screen.accent : screen.alert
                            font.weight: Font.DemiBold
                            wrapMode: Text.Wrap
                        }
                    }
                    Copy8 {
                        objectName: "eightProduct"
                        width: parent.width
                        text: screen.device
                        font.pixelSize: 30; font.weight: Font.DemiBold
                        minimumPixelSize: 16; fontSizeMode: Text.HorizontalFit
                        font.letterSpacing: -0.75
                    }
                    Copy8 {
                        width: parent.width
                        readonly property string linkName: screen.info.kind === "receiver" ? screen.t("Funk", "2.4 GHz")
                            : screen.info.kind === "wired" ? screen.t("Kabel", "Cable") : "USB"
                        readonly property string edition: screen.info.name === "Black" ? screen.t("Schwarz", "Black")
                            : screen.info.name === "White" ? screen.t("Weiß", "White") : screen.info.name
                        text: [edition === "GameSir USB" ? "" : edition, linkName,
                               screen.info.pid ? "3537:" + screen.info.pid : ""].filter(Boolean).join(" · ")
                        color: screen.muted; font.pixelSize: 12; wrapMode: Text.Wrap
                    }
                    Copy8 {
                        objectName: "eightBattery"
                        visible: screen.live
                        width: parent.width
                        text: screen.t("Akku ", "Battery ") + (screen.info.battery < 0 ? "—" : screen.info.battery + " %")
                            + (screen.info.charging ? screen.t(" · lädt", " · charging") : "")
                        color: screen.info.battery >= 0 && screen.info.battery <= 15 ? screen.alert : screen.accent
                        font.weight: Font.DemiBold; wrapMode: Text.Wrap
                    }
                    Action8 {
                        objectName: "eightConnect"
                        visible: !screen.live && (screen.info.canRead || screen.info.canGrant)
                        enabled: !screen.working
                        highlight: true
                        text: screen.info.canGrant ? screen.t("Zugriff erlauben", "Allow access")
                                                   : screen.t("8K verbinden", "Connect 8K")
                        onClicked: editor.begin(screen.info.canGrant ? "grant" : "connect")
                    }
                }
            }
            Card8 {
                id: instruments
                width: screen.small ? body.width : Math.round(body.width * 0.374)
                height: screen.small ? 190 : hero.height
                Row {
                    anchors.centerIn: parent
                    spacing: 16
                    Repeater {
                        model: 2
                        Column {
                            id: gauge
                            required property int index
                            readonly property bool isLeft: index === 0
                            readonly property real trigger: !screen.live ? 0 : isLeft ? screen.info.lt : screen.info.rt
                            width: Math.min(140, (instruments.width - 44) / 2)
                            spacing: 6
                            DesktopStick {
                                anchors.horizontalCenter: parent.horizontalCenter
                                width: 102
                                prefix: gauge.isLeft ? "eightL" : "eightR"
                                leftStick: gauge.isLeft; live: screen.live; light: screen.light
                                label: gauge.isLeft ? screen.t("Links", "Left") : screen.t("Rechts", "Right")
                                dx: gauge.isLeft ? screen.info.lx : screen.info.rx
                                dy: gauge.isLeft ? screen.info.ly : screen.info.ry
                            }
                            RowLayout {
                                width: parent.width
                                spacing: 6
                                Copy8 { text: gauge.isLeft ? "LT" : "RT"; font.pixelSize: 11; font.weight: Font.DemiBold }
                                Rectangle {
                                    Layout.fillWidth: true
                                    implicitHeight: 5; radius: height / 2; color: screen.edge
                                    Rectangle {
                                        width: parent.width * Math.min(1, Math.max(0, gauge.trigger))
                                        height: parent.height; radius: parent.radius
                                        color: screen.accent
                                    }
                                }
                                Copy8 {
                                    objectName: gauge.isLeft ? "eightLt" : "eightRt"
                                    text: screen.live ? Math.round(gauge.trigger * 100) + " %" : "—"
                                    Layout.preferredWidth: 34
                                    horizontalAlignment: Text.AlignRight
                                    font.pixelSize: 11; color: screen.muted
                                }
                            }
                        }
                    }
                }
            }
        }

        Card8 {
            width: body.width
            height: keys.height + 22
            Grid {
                id: keys
                anchors.centerIn: parent
                columns: screen.tiny ? 5 : screen.width < 900 ? 11 : 21
                spacing: 4
                Repeater {
                    model: ["A", "B", "X", "Y", "LB", "RB", "L3", "R3", "Select", "Start", "Home", "Share",
                            "M", "Up", "Down", "Left", "Right", "L4", "R4", "L5", "R5"]
                    Rectangle {
                        id: key
                        required property string modelData
                        required property int index
                        objectName: "eightKey" + modelData
                        readonly property bool pressed: screen.live && (screen.info.buttons || []).some(
                            b => b.toLowerCase() === modelData.toLowerCase())
                        readonly property bool longKey: index >= 8 && index <= 11
                        width: Math.floor((body.width - 22 - (keys.columns - 1) * keys.spacing
                            - (keys.columns === 21 ? 44 : 0)) / keys.columns) + (longKey && keys.columns === 21 ? 11 : 0)
                        height: 28; radius: 7
                        color: pressed ? screen.accent : index > 16 ? screen.faint : screen.control
                        border.color: pressed ? screen.accent : screen.edge
                        Copy8 {
                            width: parent.width - 4
                            anchors.centerIn: parent
                            horizontalAlignment: Text.AlignHCenter
                            fontSizeMode: Text.HorizontalFit; minimumPixelSize: 9
                            text: ({Up:"↑", Down:"↓", Left:"←", Right:"→"})[key.modelData] || key.modelData
                            font.pixelSize: key.index >= 13 && key.index <= 16 ? 16 : 12
                            font.weight: Font.DemiBold
                            color: key.pressed ? screen.onAccent : key.index > 16 ? screen.accent : screen.muted
                        }
                    }
                }
            }
        }

        Grid {
            columns: screen.small ? 1 : 2
            spacing: screen.gap
            Card8 {
                width: screen.small ? body.width : Math.round(body.width * 0.34)
                height: 70
                Column {
                    anchors.centerIn: parent
                    width: parent.width - 24; spacing: 6
                    Copy8 {
                        text: screen.t("Aktives Profil", "Active profile")
                        font.weight: Font.DemiBold
                    }
                    Row {
                        id: profiles
                        spacing: 5
                        Repeater {
                            model: 4
                            Action8 {
                                required property int index
                                objectName: "eightProfile" + (index + 1)
                                width: Math.floor((profiles.parent.width - 15) / 4)
                                height: 29
                                text: String(index + 1)
                                selected: screen.config.profile === index + 1
                                enabled: screen.editable
                                Accessible.name: screen.t("Profil ", "Profile ") + text
                                onClicked: if (!selected) editor.begin("profile", index + 1)
                            }
                        }
                    }
                }
            }
            Card8 {
                width: screen.small ? body.width : body.width - Math.round(body.width * 0.34) - screen.gap
                height: 70
                Column {
                    anchors.centerIn: parent
                    width: parent.width - 24; spacing: 6
                    Copy8 {
                        text: screen.t("Abfragerate in Hz", "Polling rate in Hz")
                        font.weight: Font.DemiBold
                    }
                    Row {
                        id: rates
                        spacing: 4
                        Repeater {
                            model: [250, 500, 1000, 2000, 4000, 8000]
                            Action8 {
                                required property int modelData
                                objectName: "eightRate" + modelData
                                width: Math.floor((rates.parent.width - 20) / 6)
                                height: 29
                                text: String(modelData)
                                selected: screen.config.rate === modelData
                                enabled: screen.editable && screen.config.rate > 0
                                Accessible.name: text + " Hz"
                                onClicked: if (!selected) editor.begin("rate", modelData)
                            }
                        }
                    }
                }
            }
        }

        Grid {
            id: configuration
            columns: screen.tiny ? 2 : screen.small ? 3 : 6
            spacing: screen.gap
            Repeater {
                model: ["sticks", "triggers", "paddles", "vibration", "light", "gyro"]
                Button {
                    id: tile
                    required property string modelData
                    required property int index
                    objectName: "eightEdit" + modelData
                    readonly property string heading: editor.titleFor(modelData)
                    height: 78
                    width: Math.floor((body.width - (configuration.columns - 1) * configuration.spacing) / configuration.columns)
                    enabled: screen.editable && editor.supported(modelData)
                    opacity: enabled ? 1 : 0.55
                    hoverEnabled: true
                    Accessible.name: heading
                    Keys.onReturnPressed: clicked()
                    Keys.onEnterPressed: clicked()
                    onClicked: editor.begin(modelData)
                    background: Card8 {
                        border.color: tile.hovered || tile.activeFocus ? screen.accent : screen.edge
                        border.width: tile.activeFocus ? 2 : 1
                        color: tile.down ? screen.faint : screen.flat
                    }
                    contentItem: Column {
                        spacing: 4
                        topPadding: 5
                        DesktopGlyph {
                            anchors.horizontalCenter: parent.horizontalCenter
                            kind: ["target", "keys", "paddles", "wave", "logo", "gyro"][tile.index]
                            ink: screen.accent; width: 19
                        }
                        Copy8 {
                            width: parent.width; horizontalAlignment: Text.AlignHCenter
                            text: tile.heading
                            font.weight: Font.DemiBold
                            minimumPixelSize: 11; fontSizeMode: Text.HorizontalFit
                        }
                        Copy8 {
                            width: parent.width; horizontalAlignment: Text.AlignHCenter
                            text: [screen.t("Auflösung & Kurven", "Resolution & curves"),
                                   screen.t("Totzonen & Kurven", "Deadzones & curves"),
                                   "L4 · R4 · L5 · R5",
                                   screen.t("Griffstärke", "Grip intensity"),
                                   screen.t("Ring & Dock", "Ring & dock"),
                                   screen.t("Auf Stick legen", "Map to stick")][tile.index]
                            color: screen.muted; font.pixelSize: 12
                            minimumPixelSize: 10; fontSizeMode: Text.HorizontalFit
                        }
                    }
                }
            }
        }

        Copy8 {
            id: hint
            objectName: "eightHint"
            text: [screen.info.message, screen.info.hint].filter(Boolean).join("  ")
            visible: !!text
            width: body.width
            color: screen.info.message ? screen.accent : screen.muted
            wrapMode: Text.Wrap
        }
    }

    Rectangle {
        id: foot
        width: parent.width
        height: footerControls.height + 24
        y: Math.max(screen.Window.height - height, body.y + body.height + 12)
        color: screen.flat
        Rectangle { width: parent.width; height: 1; color: screen.edge }
        Flow {
            id: footerControls
            x: screen.inset; y: 12
            width: body.width; spacing: 6
            enabled: !screen.working
            Repeater {
                model: ["left", "right"]
                Action8 {
                    required property string modelData
                    objectName: modelData === "left" ? "eightLeftPulse" : "eightRightPulse"
                    text: modelData === "left" ? screen.t("Griff links", "Left grip") : screen.t("Griff rechts", "Right grip")
                    symbol: "wave"
                    enabled: screen.info.canRead && screen.live && ["receiver","wired"].includes(screen.info.kind)
                    Accessible.name: screen.t("Vibration · ", "Vibration · ") + text
                    onClicked: screen.api.pulse(modelData)
                }
            }
            Action8 {
                objectName: "eightReload"
                text: screen.t("Neu lesen", "Reload")
                enabled: screen.live && screen.info.canRead && ["receiver","wired"].includes(screen.info.kind)
                onClicked: screen.api.reload()
            }
            Action8 {
                objectName: "eightUpdates"
                text: screen.t("Updates prüfen", "Check for updates")
                onClicked: screen.api.updates()
            }
            Action8 {
                objectName: "eightDiagnostics"
                visible: !!screen.info.pid
                text: screen.t("Diagnose kopieren", "Copy diagnostics")
                onClicked: screen.api.copyDiagnostics()
            }
            Action8 {
                objectName: "eightRevoke"
                visible: screen.info.canRevoke === true
                text: screen.t("Zugriff entfernen", "Remove access")
                onClicked: editor.begin("revoke")
            }
            Action8 {
                objectName: "eightSwitch"
                visible: screen.info.canSwitch
                text: screen.t("Zum G7 Pro", "Show G7 Pro")
                onClicked: screen.api.switchDevice()
            }
        }
    }

    EightEditor { id: editor; dashboard: screen }
}
