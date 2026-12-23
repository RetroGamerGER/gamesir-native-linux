// SPDX-License-Identifier: GPL-2.0-only
pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts

ColumnLayout {
    id: gyro
    required property var axes
    required property var rates
    required property bool german
    readonly property bool live: axes.length === 9 && rates.length === 3
    readonly property var colors: ["#83bfff", "#ffc270", "#71e5bf"]
    spacing: 10

    Rectangle {
        id: stage
        objectName: "gyroStage"
        Layout.fillWidth: true
        Layout.preferredHeight: width < 360 ? 126 : 222
        color: "#131a20"
        radius: 12
        border.color: "#344149"
        clip: true

        Canvas {
            anchors.fill: parent
            anchors.margins: 6
            onPaint: {
                const c = getContext("2d")
                c.reset()
                c.translate(width / 2, height / 2)
                c.fillStyle = "#2a383f"
                for (let x = 0; x < width / 2; x += 16) {
                    for (let y = -96; y < height / 2; y += 16) {
                        c.fillRect(x, y, 1.5, 1.5)
                        c.fillRect(-x, y, 1.5, 1.5)
                    }
                }
                c.scale(height / 210, height / 210)
                c.strokeStyle = "#31444b"
                c.lineWidth = 1
                c.beginPath()
                c.ellipse(-134, -47, 268, 94)
                c.stroke()
                c.fillStyle = "#0c1217"
                c.beginPath()
                c.ellipse(-73, 72, 146, 18)
                c.fill()
            }
        }

        // Orthographic view from above and to the right. Rotate the face
        // markings with the same basis as the cube, including its rear faces.
        Canvas {
            id: cube
            objectName: "gyroCube"
            anchors.centerIn: parent
            width: 420; height: width
            scale: Math.min(stage.height, stage.width) / width
            opacity: gyro.live ? 1 : 0.32
            readonly property var basis: gyro.live ? gyro.axes : [1,0,0, 0,1,0, 0,0,1]
            onBasisChanged: requestPaint()
            onVisibleChanged: if (visible) requestPaint()
            Accessible.role: Accessible.Graphic
            Accessible.name: gyro.german ? "Drehung des Controllers" : "Controller rotation"

            function project(i) {
                const x = basis[i], y = basis[i+1], z = basis[i+2]
                const yaw = 34 * Math.PI / 180, pitch = 24 * Math.PI / 180
                const depth = x * Math.sin(yaw) + z * Math.cos(yaw)
                return [x * Math.cos(yaw) - z * Math.sin(yaw),
                        depth * Math.sin(pitch) - y * Math.cos(pitch),
                        depth * Math.cos(pitch) + y * Math.sin(pitch)]
            }

            function face(c, axis, n, right, up) {
                if (Math.abs(n[2]) < 0.0001) return
                const side = n[2] > 0 ? 1 : -1
                const accent = gyro.live ? gyro.colors[axis] : "#95a6b0"
                c.save()
                c.setTransform(right[0] * side, right[1] * side, -up[0], -up[1],
                            width / 2 + side * n[0] * 100, height / 2 - 5 + side * n[1] * 100)
                const shade = c.createLinearGradient(-90, -100, 65, 110)
                const light = 0.85 + 0.15 * Math.abs(n[2]) - 0.12 * side * n[1]
                shade.addColorStop(0, Qt.lighter(accent, 1.10 * light))
                shade.addColorStop(1, Qt.darker(accent, 1.25 / light))
                c.fillStyle = shade
                c.fillRect(-100, -100, 200, 200)
                c.strokeStyle = "#13232b"
                c.lineWidth = 4
                c.strokeRect(-100, -100, 200, 200)
                c.strokeStyle = "rgba(255,255,255,0.42)"
                c.lineWidth = 2
                c.beginPath()
                c.roundedRect(-88, -88, 176, 176, 14, 14)
                c.stroke()

                // Draw the axis letters as paths so they stay crisp at any angle.
                c.strokeStyle = "#142a34"
                c.lineWidth = 12
                c.lineCap = "round"
                c.lineJoin = "round"
                c.beginPath()
                if (axis === 0) {
                    c.moveTo(-24, -32); c.lineTo(24, 32)
                    c.moveTo(-24, 32); c.lineTo(24, -32)
                } else if (axis === 1) {
                    c.moveTo(-26, -32); c.lineTo(0, 2); c.lineTo(26, -32)
                    c.moveTo(0, 2); c.lineTo(0, 32)
                } else {
                    c.moveTo(-24, -32); c.lineTo(24, -32)
                    c.lineTo(-24, 32); c.lineTo(24, 32)
                }
                c.stroke()
                c.lineWidth = 6
                c.beginPath()
                c.moveTo(-73, -64); c.lineTo(-53, -64)
                if (side > 0) {
                    c.moveTo(-63, -74); c.lineTo(-63, -54)
                }
                c.stroke()
                c.restore()
            }

            onPaint: {
                const c = getContext("2d")
                c.reset()
                const x = project(0), y = project(3), z = project(6)
                face(c, 0, x, z.map(v => -v), y)
                face(c, 1, y, x, z.map(v => -v))
                face(c, 2, z, x, y)
            }
        }

        Row {
            anchors { top: parent.top; left: parent.left; margins: 14 }
            spacing: 7
            Rectangle {
                width: 7; height: width; radius: width / 2
                anchors.verticalCenter: parent.verticalCenter
                color: gyro.live ? "#71e5bf" : "#82909a"
            }
            Text {
                objectName: "gyroLive"
                text: gyro.live ? "Live" : (gyro.german ? "Kein Signal" : "No signal")
                color: gyro.live ? "#89e7cd" : "#afbac3"
                font { pixelSize: 13; weight: Font.DemiBold }
            }
        }
    }

    RowLayout {
        Layout.fillWidth: true
        spacing: 8
        Repeater {
            model: 3
            Rectangle {
                required property int index
                Layout.preferredWidth: 1
                Layout.fillWidth: true
                Layout.preferredHeight: gyro.width < 400 ? 60 : 46
                radius: 9
                color: "#252e35"
                Grid {
                    anchors.centerIn: parent
                    columns: gyro.width < 400 ? 1 : 2
                    columnSpacing: 10
                    rowSpacing: 2
                    horizontalItemAlignment: Grid.AlignHCenter
                    verticalItemAlignment: Grid.AlignVCenter
                    Text {
                        text: "XYZ"[index]
                        color: gyro.live ? gyro.colors[index] : "#9ca9b3"
                        font { pixelSize: 15; weight: Font.Bold }
                    }
                    Text {
                        objectName: "gyroRate" + index
                        text: gyro.live ? Number(gyro.rates[index]).toLocaleString(
                                Qt.locale(gyro.german ? "de" : "en"), "f", 2) + " °/s" : "—"
                        color: "#e5ecf1"
                        font { pixelSize: gyro.width < 480 ? 13 : 16; weight: Font.Medium }
                        font.features: { "tnum": 1 }
                        minimumPixelSize: 10
                        fontSizeMode: Text.HorizontalFit
                        width: Math.min(implicitWidth, parent.parent.width - (parent.columns === 1 ? 6 : 32))
                        horizontalAlignment: Text.AlignHCenter
                    }
                }
            }
        }
    }
}
