// SPDX-License-Identifier: GPL-2.0-only
pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts

// Display only. The native and 8K backends supply separate, normalized samples.
Rectangle {
    id: instruments
    required property var theme
    required property bool de
    required property string prefix
    readonly property var info: theme.info
    readonly property bool live: info.connected
    color: theme.flat
    border.color: theme.edge
    radius: 14
    implicitHeight: 190
    Row {
        anchors.centerIn: parent
        spacing: 16
        component Gauge: Column {
            id: gauge
            required property bool isLeft
            readonly property real trigger: !instruments.live ? 0
                : Math.min(1, Math.max(0, isLeft ? instruments.info.lt : instruments.info.rt))
            width: Math.min(140, (instruments.width - 44) / 2)
            spacing: 6
            DesktopStick {
                anchors.horizontalCenter: parent.horizontalCenter
                width: Math.min(102, gauge.width, instruments.height - 88)
                prefix: instruments.prefix + (gauge.isLeft ? "L" : "R")
                leftStick: gauge.isLeft; live: instruments.live; light: instruments.theme.light
                label: gauge.isLeft ? (instruments.de ? "Links" : "Left") : (instruments.de ? "Rechts" : "Right")
                dx: gauge.isLeft ? instruments.info.lx : instruments.info.rx
                dy: gauge.isLeft ? instruments.info.ly : instruments.info.ry
            }
            RowLayout {
                width: parent.width
                spacing: 6
                Text {
                    text: gauge.isLeft ? "LT" : "RT"
                    font.family: "Adwaita Sans"; font.pixelSize: 11; font.weight: Font.DemiBold
                    color: instruments.theme.ink
                }
                Rectangle {
                    Layout.fillWidth: true
                    implicitHeight: 5; radius: height / 2; color: instruments.theme.edge
                    Rectangle {
                        width: parent.width * gauge.trigger
                        height: parent.height; radius: parent.radius
                        color: instruments.theme.accent
                    }
                }
                Text {
                    objectName: instruments.prefix + (gauge.isLeft ? "Lt" : "Rt")
                    text: instruments.live ? Math.round(gauge.trigger * 100) + " %" : "—"
                    Layout.preferredWidth: 34
                    horizontalAlignment: Text.AlignRight
                    font.family: "Adwaita Sans"; font.pixelSize: 11; color: instruments.theme.muted
                }
            }
        }
        Gauge { isLeft: true }
        Gauge { isLeft: false }
    }
}
