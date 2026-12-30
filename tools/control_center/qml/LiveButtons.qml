// SPDX-License-Identifier: GPL-2.0-only
pragma ComponentBehavior: Bound
import QtQuick

// A pressed state is only meaningful for the current connected sample.
Rectangle {
    id: strip
    required property var theme
    required property string prefix
    readonly property var info: theme.info
    readonly property bool narrow: width < 820
    color: theme.flat
    border.color: theme.edge
    radius: 14
    implicitHeight: keys.height + (narrow ? 14 : 22)
    Grid {
        id: keys
        anchors.centerIn: parent
        columns: strip.width < 464 ? 7 : strip.width < 620 ? 11 : 21
        spacing: 4
        Repeater {
            model: ["A", "B", "X", "Y", "LB", "RB", "L3", "R3", "Select", "Start", "Home", "Share",
                    "M", "Up", "Down", "Left", "Right", "L4", "R4", "L5", "R5"]
            Rectangle {
                id: key
                required property string modelData
                required property int index
                objectName: strip.prefix + "Key" + modelData
                readonly property bool pressed: strip.info.connected && (strip.info.buttons || []).some(
                    b => b.toLowerCase() === modelData.toLowerCase())
                readonly property bool longKey: index >= 8 && index <= 11
                width: Math.floor((strip.width - (strip.narrow ? 14 : 22) - (keys.columns - 1) * keys.spacing
                    - (keys.columns === 21 ? 44 : 0)) / keys.columns) + (longKey && keys.columns === 21 ? 11 : 0)
                height: strip.narrow ? 24 : 28; radius: 7
                color: pressed ? strip.theme.accent : index > 16 ? strip.theme.faint : strip.theme.control
                border.color: pressed ? strip.theme.accent : strip.theme.edge
                Text {
                    width: parent.width - 4
                    anchors.centerIn: parent
                    horizontalAlignment: Text.AlignHCenter
                    fontSizeMode: Text.HorizontalFit; minimumPixelSize: 9
                    text: ({Up:"↑", Down:"↓", Left:"←", Right:"→"})[key.modelData] || key.modelData
                    font.family: "Adwaita Sans"; font.pixelSize: key.index >= 13 && key.index <= 16 ? 16 : 12
                    font.weight: Font.DemiBold
                    color: key.pressed ? strip.theme.onAccent : key.index > 16 ? strip.theme.accent : strip.theme.muted
                }
            }
        }
    }
}
