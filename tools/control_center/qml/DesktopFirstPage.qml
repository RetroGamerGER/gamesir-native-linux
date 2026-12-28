// SPDX-License-Identifier: GPL-2.0-only
pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Rectangle {
    id: screen
    objectName: "compactInstallation"
    implicitHeight: welcome.y + welcome.height
    readonly property var info: compact.view
    readonly property var setup: desktopModel.view
    readonly property bool de: desktopModel.language === "de"
    readonly property bool small: width < 820
    readonly property bool phone: width < 500
    readonly property int inset: phone ? 12 : small ? 16 : 24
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
    color: light ? "#f7f9fa" : "#15191d"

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
        active: true
        y: toolbar.height
        width: screen.width
        height: Math.max(screen.Window.height - y, item ? item.implicitHeight : 0)
        sourceComponent: DesktopFirst { theme: screen }
    }
}
