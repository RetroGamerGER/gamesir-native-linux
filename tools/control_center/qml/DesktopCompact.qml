// SPDX-License-Identifier: GPL-2.0-only
pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Rectangle {
    id: screen
    required property bool installing
    objectName: installing ? "compactInstallation" : "compactDashboard"
    implicitHeight: installing ? welcome.y + welcome.height : footer.y + footer.height
    readonly property var info: compact.view
    readonly property var setup: desktopModel.view
    readonly property bool de: desktopModel.language === "de"
    readonly property bool wide: width >= 881
    readonly property bool small: width < 820
    readonly property bool stacked: width < 660
    readonly property bool phone: width < 500
    readonly property int inset: phone ? 12 : small ? 16 : 24
    readonly property int gap: small ? 8 : 10
    readonly property int contentWidth: width - 2 * inset
    readonly property int cardWidth: Math.floor((width - 2 * inset - (stacked ? gap : 2 * gap)) / (stacked ? 2 : 3))
    readonly property bool light: Qt.styleHints.colorScheme === Qt.ColorScheme.Light
    readonly property color ink: light ? "#19232b" : "#f0f3f5"
    readonly property color muted: light ? "#586674" : "#b1bdc6"
    readonly property color edge: light ? "#dce2e6" : "#333b43"
    readonly property color flat: light ? "#ffffff" : "#1d2227"
    readonly property color control: light ? "#ffffff" : "#242a30"
    readonly property color faint: light ? "#edf7f3" : "#1b2c2a"
    readonly property color accent: light ? "#08695b" : "#7de1c0"
    readonly property color ok: light ? "#0c7252" : "#78e4b7"
    readonly property color alert: light ? "#b43638" : "#ff9f9b"
    readonly property color onAccent: light ? "#ffffff" : "#102e29"
    readonly property string phase: info.managerPhase
    readonly property color statusInk: info.returnState === "stock" || info.returnState === "xpad" ? ok
        : info.returnState === "native" ? (light ? "#775000" : "#ffda85")
        : phase === "blocked" ? alert
        : info.paused ? (light ? "#2158ad" : "#94caff")
        : phase === "returning" ? (light ? "#91420b" : "#ffb279")
        : phase === "receiver_wait" || phase === "cooldown" ? (light ? "#775000" : "#ffda85")
        : info.connected || info.wiredConfig ? ok : muted
    color: light ? "#f7f9fa" : "#15191d"

    function integrationLabel(steam, active, available) {
        const status = active ? (de ? "Aktiv" : "On") : (de ? "Aus" : "Off")
        if (available)
            return status
        if (info.checkOnly || setup.state === "newer" || setup.state === "repair")
            return status + (de ? " · gesperrt" : " · locked")
        if (steam && info.gamescope)
            return de ? "Erst Gamescope ausschalten" : "Disable Gamescope first"
        if (!steam && !info.steam)
            return de ? "Erst Steam Input aktivieren" : "Enable Steam Input first"
        if (!steam && !active)
            return de ? "Passende Sitzung nötig" : "Requires a supported session"
        return active ? (de ? "Aktiv · gesperrt" : "On · locked") : (de ? "Nicht verfügbar" : "Unavailable")
    }

    component Caption: Text {
        font.family: "Adwaita Sans"
        color: screen.ink
        font.pixelSize: 13
        textFormat: Text.PlainText
    }
    component ControlButton: Button {
        id: button
        property string symbol: ""
        property bool highlight: false
        property bool destructive: false
        property bool selected: false
        readonly property color foreground: highlight ? screen.onAccent
            : destructive ? screen.alert : selected ? screen.accent : screen.ink
        implicitWidth: inner.implicitWidth + (highlight && !screen.small ? 30 : 20)
        implicitHeight: highlight ? 37 : 35
        padding: 0
        hoverEnabled: true
        activeFocusOnTab: true
        opacity: enabled ? 1 : 0.58
        Keys.onReturnPressed: clicked()
        Keys.onEnterPressed: clicked()
        contentItem: Item {
            Row {
                id: inner
                anchors.centerIn: parent
                spacing: button.highlight ? 8 : screen.small ? 6 : 8
                DesktopGlyph {
                    anchors.verticalCenter: parent.verticalCenter
                    width: button.highlight ? 20 : 16
                    visible: !!button.symbol && (button.highlight || screen.width > 748 || screen.phone)
                    kind: button.symbol
                    ink: button.foreground
                }
                Caption {
                    text: button.text
                    color: button.foreground
                    font.pixelSize: button.highlight ? 14 : (screen.width < 710 && !screen.phone ? 12 : 13)
                    font.weight: Font.DemiBold
                }
            }
        }
        background: Rectangle {
            radius: 9
            color: button.highlight ? screen.accent : button.selected ? screen.faint : screen.control
            border.width: button.activeFocus ? 2 : button.highlight ? 0 : 1
            border.color: button.activeFocus ? (button.highlight ? screen.ink : screen.accent)
                : button.hovered ? screen.accent : screen.edge
            opacity: button.down ? 0.72 : button.hovered ? 0.87 : 1
        }
    }

    component DiagnosticButton: ControlButton {
        implicitHeight: 34
        enabled: visible && !screen.info.busy
        selected: true
        text: copied.running ? (screen.de ? "Kopiert" : "Copied")
                             : (screen.de ? "USB-Diagnose kopieren" : "Copy USB diagnostics")
        onClicked: if (compact.copyDiagnostics()) copied.restart()
        onVisibleChanged: if (!visible) copied.stop()
        Timer { id: copied; interval: 2200 }
    }

    Rectangle {
        id: toolbar
        width: parent.width
        height: 46
        color: screen.light ? "#fcfdfe" : "#1a1f24"
        Rectangle { width: parent.width; height: 1; y: parent.height - 1; color: screen.edge }
        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: screen.phone ? 10 : 18
            anchors.rightMargin: anchors.leftMargin
            spacing: screen.phone ? 6 : 10
            DesktopGlyph {
                kind: "logo"; ink: screen.accent
                Layout.preferredWidth: 24; Layout.preferredHeight: 24
            }
            Caption {
                text: screen.de ? "GameSir für Linux" : "GameSir for Linux"
                font.weight: Font.DemiBold
                font.pixelSize: screen.phone ? 12 : 13
            }
            Rectangle {
                implicitWidth: badge.implicitWidth + 12
                implicitHeight: 20
                color: "transparent"; border.color: screen.edge; radius: 4
                Caption {
                    id: badge
                    objectName: "compactStage"
                    anchors.centerIn: parent
                    text: desktopModel.releaseStage; color: screen.muted
                    font.pixelSize: screen.phone ? 9 : 10
                    font.letterSpacing: 0.7
                    font.weight: Font.DemiBold
                }
            }
            Item { Layout.fillWidth: true }
            Caption {
                visible: screen.width >= 380
                text: screen.info.distro + (screen.width >= 520 ? "   ·   " + screen.info.appVersion : "")
                font.pixelSize: 12; color: screen.muted
            }
            ControlButton {
                objectName: "compactDe"
                text: "DE"; Accessible.name: "Deutsch"
                implicitWidth: 34; implicitHeight: 28
                selected: screen.de
                onClicked: desktopModel.setLanguage("de")
            }
            ControlButton {
                objectName: "compactEn"
                text: "EN"; Accessible.name: "English"
                implicitWidth: 34; implicitHeight: 28
                selected: !screen.de
                onClicked: desktopModel.setLanguage("en")
            }
        }
    }

    Loader {
        id: welcome
        active: screen.installing
        y: toolbar.height
        width: screen.width
        height: Math.max(screen.Window.height - y, item ? item.implicitHeight : 0)
        sourceComponent: DesktopFirst { theme: screen }
    }

    Rectangle {
        id: hero
        visible: !screen.installing
        x: screen.inset
        y: toolbar.height + (screen.small ? 10 : 14)
        width: screen.contentWidth - (screen.stacked ? 0 : positions.width + screen.gap)
        height: Math.max(heroCopy.height + 16, screen.phone ? 167 : screen.small ? 173 : 186)
        radius: 14
        border.color: Qt.alpha(screen.accent, 0.16)
        gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0; color: screen.faint }
            GradientStop { position: 0.65; color: screen.light ? "#e0f3eb" : "#1c3c36" }
            GradientStop { position: 1; color: screen.light ? "#d5eee4" : "#24483e" }
        }
        clip: true
        Repeater {
            model: 6
            Rectangle {
                required property int index
                width: 54 + index * 62
                height: width
                x: hero.width * 0.75 - radius; y: hero.height / 2 - radius
                radius: width / 2; color: "transparent"
                border.color: screen.accent
                opacity: 0.105 - index * 0.012
            }
        }
        DesktopPad {
            visible: !screen.info.unknownOnly
            width: parent.width * (screen.phone ? 0.37 : 0.42)
            height: parent.height * (screen.phone ? 0.61 : 0.83)
            x: parent.width * 0.97 - width
            y: screen.phone ? parent.height * 0.06 : (parent.height - height) / 2
            lx: screen.info.connected ? screen.info.lx : 0
            ly: screen.info.connected ? screen.info.ly : 0
            rx: screen.info.connected ? screen.info.rx : 0
            ry: screen.info.connected ? screen.info.ry : 0
        }
        DesktopGlyph {
            visible: screen.info.unknownOnly
            width: Math.min(78, hero.width * 0.18)
            sourceSize: Qt.size(192, 192)
            x: hero.width * 0.75 - width / 2
            y: hero.height * (screen.phone ? 0.37 : 0.5) - height / 2
            kind: "usb"
            ink: screen.accent
            opacity: 0.72
        }
        Column {
            id: heroCopy
            x: screen.small ? 13 : 20
            width: hero.width - 2 * x
            anchors.verticalCenter: parent.verticalCenter
            spacing: screen.small ? 4 : 6
            Row {
                spacing: 7
                Rectangle {
                    anchors.verticalCenter: parent.verticalCenter
                    width: 16; height: width; radius: width / 2
                    color: Qt.alpha(stateDot.color, 0.13)
                    Rectangle {
                        id: stateDot
                        anchors.centerIn: parent
                        width: 8; height: 8; radius: 4
                        color: screen.statusInk
                    }
                }
                Caption {
                    objectName: "compactStatus"
                    width: hero.width * 0.56 - heroCopy.x - 22
                    text: screen.info.status
                    color: stateDot.color; font.weight: Font.DemiBold
                    wrapMode: Text.WordWrap
                    font.pixelSize: screen.phone ? 12 : 13
                }
            }
            Caption {
                objectName: "compactProduct"
                text: screen.info.unknownOnly ? "GameSir USB" : "GameSir G7 Pro"
                width: hero.width * 0.56 - heroCopy.x
                readonly property int titleSize: Math.min(30, Math.max(20, Math.round(screen.width * 0.035)))
                font.pixelSize: titleSize
                fontSizeMode: Text.HorizontalFit
                minimumPixelSize: 18
                font.weight: Font.DemiBold
                font.letterSpacing: -titleSize * 0.028
            }
            Caption {
                objectName: "compactEdition"
                visible: !!screen.info.edition
                width: hero.width * (screen.phone ? 0.52 : 0.47)
                text: screen.info.edition
                color: screen.accent
                font.weight: Font.DemiBold
                font.pixelSize: screen.wide ? 14 : 13
                fontSizeMode: Text.HorizontalFit
                minimumPixelSize: 10
            }
            Grid {
                visible: !screen.info.receiverDetail && !screen.info.checkOnly && screen.info.returnState !== "absent"
                columns: screen.phone ? 1 : 2
                columnSpacing: screen.small ? 6 : 12
                rowSpacing: 3
                Row {
                    spacing: screen.small ? 4 : 7
                    DesktopGlyph { kind: "radio"; ink: screen.muted; width: 18 }
                    Caption {
                        anchors.verticalCenter: parent.verticalCenter
                        text: screen.de ? "USB-Funk · 2,4 GHz" : "USB radio · 2.4 GHz"
                        color: screen.muted
                        font.pixelSize: screen.small ? 12 : 13
                    }
                }
                Row {
                    spacing: screen.small ? 4 : 7
                    Item {
                        width: 23; height: 18
                        readonly property color charge: screen.info.battery < 0 ? screen.muted
                            : screen.info.battery <= 15 ? screen.alert : screen.ok
                        Rectangle {
                            y: 3; width: 20; height: 12
                            radius: 3; border.color: parent.charge; color: "transparent"
                            Rectangle {
                                x: 2; y: 2; height: 8; radius: 1
                                width: Math.round(Math.max(0, Math.min(100, screen.info.battery)) * 0.16)
                                color: parent.border.color
                            }
                        }
                        Rectangle { x: 21; y: 7; height: 4; width: 2; color: parent.charge }
                    }
                    Caption {
                        objectName: "compactBattery"
                        anchors.verticalCenter: parent.verticalCenter
                        text: screen.info.battery >= 0 ? screen.info.battery + " %" : "—"
                        color: screen.muted
                        font.pixelSize: screen.small ? 12 : 13
                    }
                }
            }
            Caption {
                objectName: "compactReceiverDetail"
                visible: !!text
                width: hero.width * 0.53
                text: screen.info.receiverDetail
                color: screen.muted
                font.pixelSize: screen.small ? 12 : 13
                wrapMode: Text.Wrap
            }
            ControlButton {
                objectName: "compactCalibrate"
                visible: !screen.info.canRecover && !screen.info.unknownOnly && !screen.info.wiredConfig
                symbol: "target"; highlight: true
                width: screen.phone ? parent.width : implicitWidth
                enabled: !screen.info.busy && !screen.info.blocked && screen.info.canCalibrate
                text: screen.de ? "Sticks kalibrieren" : "Calibrate sticks"
                onClicked: compact.action("calibrate")
            }
            DiagnosticButton {
                objectName: "compactCopyDiagnostics"
                visible: screen.info.unknownOnly
                width: screen.phone ? parent.width : implicitWidth
                highlight: true
                implicitHeight: 42
                selected: false
            }
            ControlButton {
                objectName: "compactRecover"
                visible: screen.info.canRecover
                symbol: screen.small && !screen.phone ? "" : "refresh"; highlight: true
                width: screen.phone ? parent.width : implicitWidth
                enabled: visible && !screen.info.busy && !screen.info.blocked
                text: screen.de ? "GameSir wieder verbinden" : "Reconnect GameSir"
                onClicked: compact.action("recover")
            }
        }
    }

    LiveInstruments {
        id: positions
        theme: screen; de: screen.de; prefix: "compact"
        visible: !screen.installing
        x: screen.stacked ? hero.x : hero.x + hero.width + screen.gap
        y: screen.stacked ? hero.y + hero.height + screen.gap : hero.y
        width: screen.stacked ? screen.contentWidth : Math.round(screen.contentWidth * 0.374)
        height: screen.stacked ? 174 : hero.height
    }

    LiveButtons {
        id: keys
        theme: screen; prefix: "compact"
        visible: !screen.installing && screen.info.connected
        x: screen.inset; y: positions.y + positions.height + screen.gap
        width: screen.contentWidth
    }

    Button {
        id: settings
        objectName: "g7Settings"
        visible: !screen.installing && !screen.info.unknownOnly
        enabled: visible && screen.info.canSettings === true && !screen.info.checkOnly
            && !screen.info.busy && !screen.info.blocked
        x: screen.inset; y: keys.y + (keys.visible ? keys.height + screen.gap : 0)
        width: screen.contentWidth
        height: screen.small ? 40 : 48
        text: screen.de ? "Controller-Einstellungen" : "Controller settings"
        Accessible.description: description.text
        activeFocusOnTab: true
        hoverEnabled: true
        Keys.onReturnPressed: clicked()
        Keys.onEnterPressed: clicked()
        onClicked: compact.action("settings")
        opacity: enabled ? 1 : 0.56
        background: Rectangle {
            radius: 12
            color: settings.down ? screen.faint : screen.flat
            border.width: settings.activeFocus ? 2 : 1
            border.color: settings.hovered || settings.activeFocus ? screen.accent : screen.edge
        }
        contentItem: RowLayout {
            spacing: screen.small ? 8 : 12
            Item { implicitWidth: screen.small ? 0 : 6 }
            DesktopGlyph {
                kind: "sliders"; ink: screen.accent
                Layout.preferredWidth: 20; Layout.preferredHeight: 20
            }
            Caption {
                text: settings.text
                font.pixelSize: screen.small ? 13 : 14
                font.weight: Font.DemiBold
            }
            Caption {
                id: description
                readonly property var profile: compact.profiles.view
                objectName: "g7Summary"
                visible: !screen.phone
                Layout.fillWidth: true
                color: screen.muted
                text: profile.kind === "native" && profile.bank > 0 && !profile.busy
                    ? (screen.de ? "Profil " : "Profile ") + profile.bank
                      + (profile.settings.rate ? "  ·  " + profile.settings.rate + " Hz" : "")
                    : profile.kind === "native" && profile.busy ? profile.status
                    : screen.small ? (screen.de ? "Profile und Abfragerate" : "Profiles and polling rate")
                    : (screen.de ? "Profile · Abfragerate · Sticks · Trigger · Vibration" : "Profiles · Polling rate · Sticks · Triggers · Vibration")
                font.pixelSize: screen.small ? 12 : 13
                horizontalAlignment: Text.AlignRight
            }
            Item { visible: screen.phone; Layout.fillWidth: true }
            DesktopGlyph {
                kind: "chevron"; ink: screen.accent
                Layout.preferredWidth: 18; Layout.preferredHeight: 18
            }
            Item { implicitWidth: screen.small ? 0 : 5 }
        }
    }

    component Feature: Button {
        id: tile
        required property string detail
        required property string symbol
        required property string command
        property bool toggle: false
        property bool active: false
        property bool available: true
        readonly property int inset: screen.phone ? 10 : screen.small ? 11 : 14
        objectName: "compact" + command.charAt(0).toUpperCase() + command.slice(1)
        width: screen.cardWidth
        height: screen.phone ? 85 : screen.small ? 60 : hint.visible ? 57 : 66
        enabled: !screen.info.busy && !screen.info.blocked && available
        padding: 0
        hoverEnabled: true
        activeFocusOnTab: true
        Accessible.name: text + ", " + detail
        Keys.onReturnPressed: clicked()
        Keys.onEnterPressed: clicked()
        onClicked: compact.action(command)
        background: Rectangle {
            radius: 13
            color: tile.down ? screen.faint : screen.flat
            border.color: tile.hovered || tile.activeFocus ? screen.accent : screen.edge
            border.width: tile.activeFocus ? 2 : 1
        }
        contentItem: Item {
            opacity: tile.enabled ? 1 : 0.6
            Rectangle {
                id: iconBox
                x: tile.inset
                y: screen.phone ? 6 : (parent.height - height) / 2
                width: screen.phone ? 20 : screen.small ? 32 : 36
                height: width
                color: screen.phone ? "transparent" : screen.faint
                radius: screen.small ? 8 : 11
                DesktopGlyph {
                    anchors.centerIn: parent
                    kind: tile.symbol; ink: screen.accent
                    width: screen.small ? 20 : 22
                }
            }
            Column {
                x: screen.phone ? tile.inset : iconBox.x + iconBox.width + (screen.small ? 9 : 14)
                y: screen.phone ? 30 : (parent.height - height) / 2
                width: parent.width - x - tile.inset - (tile.toggle && !screen.phone ? toggleBar.width + 5 : 0)
                spacing: screen.phone || screen.small ? 2 : 3
                Caption {
                    width: parent.width
                    text: tile.text
                    font.pixelSize: screen.width < 366 ? 12 : screen.small ? 13 : 14
                    font.weight: Font.DemiBold
                    font.letterSpacing: -0.2
                    wrapMode: Text.WordWrap
                }
                Caption {
                    width: parent.width
                    text: tile.detail
                    color: tile.active ? screen.ok : screen.muted
                    font.pixelSize: screen.wide ? 13 : screen.width < 366 ? 11 : 12
                    font.weight: tile.active ? Font.DemiBold : Font.Normal
                    wrapMode: Text.WordWrap
                }
            }
            Rectangle {
                id: toggleBar
                visible: tile.toggle
                x: parent.width - width - tile.inset
                y: screen.phone ? 8 : (parent.height - height) / 2
                width: screen.width <= 748 ? 26 : 32
                height: screen.width <= 748 ? 16 : 19
                radius: height / 2
                color: tile.active ? screen.accent : screen.light ? "#859099" : "#66727c"
                Rectangle {
                    width: parent.height - 6; height: width; radius: width / 2
                    x: tile.active ? parent.width - width - 3 : 3
                    y: 3
                    color: tile.active ? screen.onAccent : "#ffffff"
                }
            }
        }
    }

    Grid {
        id: features
        visible: !screen.installing
        x: screen.inset
        y: settings.y + (settings.visible ? settings.height + screen.gap : 0)
        spacing: screen.gap
        columns: screen.stacked ? 2 : 3
        Feature {
            command: "inputs"; symbol: "keys"
            available: screen.info.canTest
            text: screen.de ? "Eingaben testen" : "Test inputs"
            detail: screen.de ? "Tasten, Sticks, Trigger" : "Buttons, sticks, triggers"
        }
        Feature {
            command: "paddles"; symbol: "paddles"
            available: !screen.info.checkOnly && !screen.info.unknownOnly
            text: screen.de ? "Zusatztasten belegen" : "Assign extra buttons"
            detail: screen.info.hasM1 ? "L4, R4, L5, R5, M1"
                    : screen.de ? "L4, R4, L5 und R5" : "L4, R4, L5 and R5"
        }
        Feature {
            command: "vibration"; symbol: "wave"
            text: screen.de ? "Vibration testen" : "Test vibration"
            detail: screen.de ? "Griffe und Trigger" : "Grips and triggers"
            available: screen.info.canVibrate
        }
        Feature {
            command: "gyro"; symbol: "gyro"
            available: screen.info.canTest
            text: screen.de ? "Gyro testen" : "Test gyro"
            detail: screen.de ? "Steam & Eden · Testphase" : "Steam & Eden · Preview"
        }
        Feature {
            command: "steam"; symbol: "steam"
            text: "Steam Input"
            detail: screen.integrationLabel(true, active, available)
            toggle: true; active: screen.info.steam
            available: screen.info.canSteam
        }
        Feature {
            command: "gamescope"; symbol: "screen"
            text: "Gamescope"
            detail: screen.integrationLabel(false, active, available)
            toggle: true; active: screen.info.gamescope
            available: screen.info.canGamescope
        }
    }

    Caption {
        id: hint
        objectName: "compactHint"
        text: screen.info.hint
        visible: !screen.installing && !!text
        x: screen.inset
        width: screen.width - 2 * x - (feedback.visible && !screen.phone ? feedback.width + 12 : 0)
        y: features.y + features.height + (feedback.visible ? (screen.phone ? 5 : Math.max(3, (37 - height) / 2)) : 10)
        color: screen.phase === "blocked" ? screen.statusInk : screen.muted
        wrapMode: Text.Wrap
    }

    ControlButton {
        id: feedback
        objectName: "compactFeedback"
        visible: !screen.installing && screen.info.feedback
        enabled: visible && !screen.info.busy
        selected: true
        text: screen.de ? "GitHub öffnen ↗" : "Open GitHub ↗"
        Accessible.description: hint.text
        implicitHeight: 29
        x: screen.phone ? screen.inset : screen.width - screen.inset - width
        y: screen.phone ? hint.y + hint.height + 5 : features.y + features.height + 4
        onClicked: compact.openFeedback()
    }
    readonly property real hintBottom: Math.max(hint.visible ? hint.y + hint.height + 10 :
        features.y + features.height + screen.gap, feedback.visible ? feedback.y + feedback.height + 4 : 0)

    Flow {
        id: extra
        visible: !screen.installing && screen.info.unknownUSB && !screen.info.unknownOnly && !screen.info.wiredConfig
        x: screen.inset
        width: screen.width - 2 * x
        y: hint.visible ? screen.hintBottom : features.y + features.height + 8
        spacing: 8
        Caption {
            text: screen.de ? "Weiteres GameSir-Gerät nicht zugeordnet" : "Additional GameSir device not recognized"
            color: screen.muted
            height: 34
            verticalAlignment: Text.AlignVCenter
        }
        DiagnosticButton { objectName: "compactExtraDiagnostics" }
    }

    Rectangle {
        id: footer
        visible: !screen.installing
        width: parent.width
        readonly property bool offerResume: !screen.phase && screen.info.canPause && !screen.info.connected && !screen.info.paused
        readonly property bool vertical: screen.stacked || (offerResume && screen.width < 881)
        height: vertical ? controls.height + 56 : screen.small ? 57 : 64
        y: Math.max(screen.Window.height - height, extra.visible ? extra.y + extra.height + 8 : screen.hintBottom)
        color: screen.flat
        Rectangle { width: parent.width; height: 1; color: screen.edge }
        Row {
            x: screen.inset
            y: footer.vertical ? 15 : (footer.height - height) / 2
            spacing: screen.small ? 7 : 12
            DesktopGlyph {
                anchors.verticalCenter: parent.verticalCenter
                width: footer.vertical ? 20 : 24
                kind: screen.info.checkOnly ? (screen.phase === "returning" ? "refresh" : "lock")
                    : screen.info.paused ? "pause" : screen.setup.state === "repair" ? "wrench" : "tick"
                ink: screen.info.checkOnly || screen.info.paused ? screen.statusInk
                    : screen.setup.state === "repair" ? screen.muted : screen.ok
            }
            Grid {
                anchors.verticalCenter: parent.verticalCenter
                columns: footer.vertical ? 2 : 1
                spacing: footer.vertical ? 6 : 3
                verticalItemAlignment: Grid.AlignVCenter
                Caption {
                    objectName: "compactDriverState"
                    text: screen.phase === "blocked" ? (screen.de ? "Empfänger gesperrt" : "Receiver locked")
                        : screen.info.checkOnly ? (screen.de ? "Treiber installiert" : "Driver installed")
                        : screen.info.paused ? (screen.de ? "Treiber pausiert" : "Driver paused")
                        : screen.setup.state === "repair" || screen.setup.state === "newer"
                        ? (screen.de ? "Treiber installiert" : "Driver installed")
                        : (screen.de ? "Treiber aktiv" : "Driver active")
                    font.pixelSize: screen.wide ? 15 : screen.phone ? 12 : 14
                    font.weight: Font.DemiBold
                }
                Caption {
                    text: screen.info.installed
                    color: screen.muted
                    font.pixelSize: screen.phone ? 11 : 12
                }
            }
        }

        Grid {
            id: controls
            x: footer.vertical ? screen.inset : parent.width - width - screen.inset
            y: footer.vertical ? 44 : (footer.height - height) / 2
            spacing: screen.small ? 6 : 7
            columns: screen.phone || (footer.offerResume && screen.width < 640) ? 2 : footer.offerResume ? 5 : 4
            enabled: !screen.info.busy && !screen.info.blocked
            component Tool: ControlButton {
                width: footer.vertical ? Math.floor((footer.width - 2 * screen.inset
                    - (controls.columns - 1) * controls.spacing) / controls.columns) : implicitWidth
                height: screen.phone ? 40 : implicitHeight
            }
            Tool {
                objectName: "compactPause"
                visible: !screen.info.checkOnly
                symbol: screen.info.paused ? "play" : "pause"
                text: screen.info.paused ? (screen.de ? "Fortsetzen" : "Resume") : (screen.de ? "Pausieren" : "Pause")
                enabled: screen.info.canPause
                onClicked: compact.action(screen.info.paused ? "resume" : "pause")
            }
            Tool {
                objectName: "compactCheckStatus"
                visible: screen.info.checkOnly
                symbol: "scan"
                text: screen.de ? "Status prüfen" : "Check status"
                onClicked: desktopModel.refresh()
            }
            Tool {
                objectName: "compactResume"
                visible: footer.offerResume
                symbol: "play"; text: screen.de ? "Fortsetzen" : "Resume"
                onClicked: compact.action("resume")
            }
            Tool {
                objectName: "compactUpdates"
                symbol: "refresh"; text: screen.de ? "Updates prüfen" : "Check for updates"
                onClicked: compact.action("updates")
            }
            Tool {
                objectName: "compactRepair"
                symbol: "wrench"; text: screen.de ? "Reparieren" : "Repair"
                enabled: !screen.info.checkOnly && screen.setup.canRepair && !screen.setup.busy
                onClicked: desktopModel.request("repair")
            }
            Tool {
                objectName: "compactRemove"
                destructive: true; symbol: "delete"
                text: screen.de ? "Deinstallieren" : "Uninstall"
                enabled: !screen.info.checkOnly && screen.setup.canRemove && !screen.setup.busy
                onClicked: desktopModel.request("remove")
            }
        }
    }
}
