// SPDX-License-Identifier: GPL-2.0-only
pragma ComponentBehavior: Bound
import QtQuick

// Screen coordinates point down, driver coordinates point up. Keep the actual
// axis values for the readout even when the pair falls outside the unit circle.
Item {
    id: dial
    required property real dx
    required property real dy
    required property bool leftStick
    required property string label
    required property bool live
    required property bool light
    property var calibration: null
    readonly property string coverage: calibration ? calibration.sectors.map(x => x ? "1" : "0").join("") : ""
    property bool stacked: false
    property bool wide: false
    property string prefix: leftStick ? "compactL" : "compactR"
    readonly property color ink: light ? "#19232b" : "#f0f3f5"
    readonly property color muted: light ? "#586674" : "#b1bdc6"
    readonly property color accent: calibration && leftStick ? (light ? "#08695b" : "#7de1c0")
                                            : leftStick ? (light ? "#2866b1" : "#88bffc")
                                            : (light ? "#b6651d" : "#ffb961")
    implicitHeight: 17 + 5 + width + 5 + coordinates.height

    function signed(value) {
        if (!live || !isFinite(value))
            return "—"
        const magnitude = Math.abs(value).toFixed(2)
        const sign = magnitude === "0.00" ? "" : (value < 0 ? "−" : "+")
        return sign + (desktopModel.language === "de" ? magnitude.replace(".", ",") : magnitude)
    }

    Text {
        anchors.horizontalCenter: parent.horizontalCenter
        text: dial.label
        color: dial.ink
        font.pixelSize: dial.wide ? 13 : 12
        font.weight: Font.DemiBold
    }
    Item {
        id: plot
        y: 22
        width: dial.width
        height: width
        readonly property real norm: Math.max(1, Math.hypot(dial.dx, dial.dy))
        readonly property real xOffset: dial.live ? dial.dx * 60 / norm : 0
        readonly property real yOffset: dial.live ? -dial.dy * 60 / norm : 0

        Canvas {
            id: grid
            anchors.centerIn: parent
            width: 280; height: 280
            scale: plot.width / 280
            Connections {
                target: dial
                function onLightChanged() { grid.requestPaint() }
                function onAccentChanged() { grid.requestPaint() }
                function onCoverageChanged() { grid.requestPaint() }
            }
            onPaint: {
                const c = getContext("2d")
                c.reset()
                c.scale(2, 2)
                c.translate(70, 70)
                function ring(radius) {
                    c.beginPath()
                    c.arc(0, 0, radius, 0, 2 * Math.PI)
                }
                ring(65)
                c.fillStyle = dial.light ? "#edf7f3" : "#1b2c2a"
                c.fill()
                c.lineWidth = 1.2
                c.strokeStyle = dial.light ? "#dce2e6" : "#333b43"
                c.stroke()
                c.strokeStyle = dial.muted
                c.globalAlpha = 0.45
                c.beginPath()
                for (let i = 0; i < 48; ++i) {
                    const a = i * Math.PI / 24
                    c.moveTo(59 * Math.cos(a), 59 * Math.sin(a))
                    c.lineTo(62 * Math.cos(a), 62 * Math.sin(a))
                }
                c.stroke()
                c.lineWidth = 0.8
                ring(49)
                c.stroke()
                c.beginPath()
                c.moveTo(-58, 0); c.lineTo(58, 0)
                c.moveTo(0, -58); c.lineTo(0, 58)
                c.stroke()
                c.setLineDash([2.8, 3.3])
                ring(28)
                c.stroke()
                c.setLineDash([])
                ring(9)
                c.globalAlpha = 0.08
                c.fillStyle = dial.accent
                c.fill()
                c.globalAlpha = 1
                c.strokeStyle = dial.accent
                c.lineWidth = 1.3
                c.stroke()
                // Angles in the calibration samples go counterclockwise from +X.
                const count = dial.coverage.length
                c.lineWidth = 5.5
                c.lineCap = "round"
                for (let i = 0; i < count; ++i) {
                    if (dial.coverage[i] === "1") {
                        c.beginPath()
                        c.arc(0, 0, 65, -(i + 1) * 2 * Math.PI / count, -i * 2 * Math.PI / count)
                        c.stroke()
                    }
                }
            }
        }
        // Only the vector and dot change with each input sample.
        Item {
            visible: dial.live
            anchors.centerIn: parent
            scale: plot.width / 140
            rotation: Math.atan2(plot.yOffset, plot.xOffset) * 180 / Math.PI
            Rectangle {
                id: needle
                y: -height / 2
                width: Math.hypot(plot.xOffset, plot.yOffset)
                height: 2.7
                opacity: 0.65
                color: dial.accent
                antialiasing: true
            }
            Rectangle {
                x: needle.width - radius
                y: -radius
                width: 26; height: width; radius: width / 2
                color: dial.accent
                opacity: 0.16
            }
            Rectangle {
                x: needle.width - radius
                y: -radius
                width: 13.6; height: width; radius: width / 2
                color: dial.accent
            }
        }
    }

    component Coordinate: Row {
        id: value
        required property string axis
        required property real reading
        spacing: 3
        Text {
            text: value.axis
            color: dial.muted
            font.pixelSize: dial.wide ? 12 : 11
        }
        Text {
            objectName: dial.prefix + value.axis.toLowerCase()
            text: dial.signed(value.reading)
            color: dial.ink
            font.pixelSize: dial.wide ? 12 : 11
            font.weight: Font.Medium
        }
    }
    Text {
        anchors.horizontalCenter: parent.horizontalCenter
        y: plot.y + plot.height + 5
        visible: !!dial.calibration
        text: !dial.calibration ? "" : dial.calibration.ready
            ? (desktopModel.language === "de" ? "Bereit" : "Ready")
            : dial.calibration.coverage + (desktopModel.language === "de" ? " % erfasst" : "% covered")
        color: dial.calibration && dial.calibration.ready ? dial.accent : dial.muted
        font.pixelSize: 12
    }
    Grid {
        id: coordinates
        visible: !dial.calibration
        anchors.horizontalCenter: parent.horizontalCenter
        y: plot.y + plot.height + 5
        columns: dial.stacked ? 1 : 2
        columnSpacing: dial.wide ? 9 : 6
        horizontalItemAlignment: Grid.AlignHCenter
        Coordinate { axis: "X"; reading: dial.dx }
        Coordinate { axis: "Y"; reading: dial.dy }
    }
}
