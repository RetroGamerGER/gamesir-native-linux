// SPDX-License-Identifier: GPL-2.0-only
pragma ComponentBehavior: Bound
import QtQuick

// 10b8 is shared. Show the controls, never infer an edition from this ID.
Rectangle {
    id: guide
    objectName: "eightXinputGuide"
    required property var dashboard
    readonly property bool stacked: width < 690
    readonly property int inset: width < 500 ? 18 : 32
    readonly property real inside: width - 2 * inset
    readonly property color accent: dashboard.accent
    readonly property color ink: dashboard.ink
    readonly property color muted: dashboard.muted
    function t(de, en) { return dashboard.t(de, en) }
    implicitHeight: status.y + status.height + 1
    radius: 16
    color: dashboard.flat
    border.color: dashboard.edge
    clip: true

    component Label8: Text {
        font.family: "Adwaita Sans"
        font.pixelSize: 15
        color: guide.ink
        textFormat: Text.PlainText
        wrapMode: Text.Wrap
    }

    Item {
        id: main
        x: guide.inset; y: guide.inset
        width: guide.inside
        height: guide.stacked ? copy.height + 24 + drawing.height : Math.max(330, copy.height, drawing.height)
        Column {
            id: copy
            width: guide.stacked ? main.width : main.width * 0.46
            y: guide.stacked ? 0 : (main.height - height) / 2
            spacing: 10
            Row {
                height: 24; spacing: 8
                Rectangle {
                    anchors.verticalCenter: parent.verticalCenter
                    width: 9; height: width; radius: width / 2
                    color: guide.dashboard.alert
                }
                Label8 {
                    anchors.verticalCenter: parent.verticalCenter
                    color: guide.dashboard.alert
                    font.pixelSize: 13; font.weight: Font.DemiBold
                    text: "GameSir G7 Pro 8K  ·  " + guide.t("HID-Modus", "HID mode")
                }
            }
            Label8 {
                objectName: "eightXinputTitle"
                width: parent.width
                text: guide.t("XInput erforderlich", "XInput required")
                font.pixelSize: width < 300 ? 24 : 30
                font.weight: Font.DemiBold
            }
            Label8 {
                objectName: "eightXinputHint"
                width: parent.width
                color: guide.muted
                lineHeight: 1.15
                text: guide.t("Die GameSir-App und ihre Funktionen sind nur im XInput-Modus verfügbar.",
                              "The GameSir app and its features are only available in XInput mode.")
            }
            Item { width: 1; height: 4 }
            Label8 {
                objectName: "eightXinputKeys"
                width: parent.width
                color: guide.accent
                font.weight: Font.DemiBold; font.pixelSize: 21
                text: guide.t("Ansicht + Menü", "View + Menu")
            }
            Label8 {
                objectName: "eightXinputSteps"
                width: parent.width
                lineHeight: 1.15
                text: guide.t("Halte beide Tasten gleichzeitig 2 Sekunden gedrückt und lass sie dann los. Drücke dabei nicht die M-Taste.",
                              "Hold both highlighted buttons together for 2 seconds, then release them. Leave the M button untouched.")
            }
            Label8 {
                width: parent.width
                font.pixelSize: 13
                color: guide.muted
                text: guide.t("Über USB-Kabel oder 2,4-GHz-Empfänger", "Via USB cable or 2.4 GHz receiver")
            }
        }
        Item {
            id: drawing
            width: Math.min(465, main.width * (guide.stacked ? 1 : 0.51))
            height: pad.height + pad.y
            x: guide.stacked ? (main.width - width) / 2 : main.width - width
            y: guide.stacked ? copy.height + 24 : (main.height - height) / 2
            DesktopPad {
                id: pad
                imageName: "eightXinputImage"
                tilt: 0
                y: 50
                width: drawing.width
                height: width * 228 / 360
                Accessible.ignored: false
                Accessible.role: Accessible.Graphic
                Accessible.name: guide.t("Ansicht links neben dem Logo, Menü rechts daneben.",
                                         "View is to the left of the logo. Menu is to the right.")
            }
            // DesktopController.svg has a 360 × 228 viewBox. Anchor the
            // pointers to the two button centres, even on narrow screens.
            Repeater {
                model: 2
                delegate: Item {
                    id: marker
                    required property int index
                    readonly property real unit: pad.width / 360
                    readonly property real cx: (index ? 215.5 : 144.5) * unit
                    readonly property real cy: pad.y + 68.5 * unit
                    readonly property real offset: (index ? 1 : -1) * Math.max(11, 48 * unit)
                    readonly property real elbow: pad.y - 6
                    Rectangle {
                        x: marker.cx - width / 2; y: marker.elbow
                        height: marker.cy - marker.elbow - 11 * marker.unit
                        width: 2; color: guide.accent
                    }
                    Rectangle {
                        x: marker.cx + Math.min(marker.offset, 0) - 1; y: marker.elbow
                        width: Math.abs(marker.offset) + 2; height: 2
                        color: guide.accent
                    }
                    Rectangle {
                        x: marker.cx + marker.offset - 1; y: 29
                        width: 2; height: marker.elbow - y
                        color: guide.accent
                    }
                    Rectangle {
                        x: marker.cx - width / 2; y: marker.cy - height / 2
                        width: 33 * marker.unit; height: 25 * marker.unit
                        radius: height / 2
                        color: "#207de1c0"
                        border.width: 2; border.color: "#8affd5"
                    }
                    Rectangle {
                        x: marker.cx + marker.offset - width / 2
                        width: keyLabel.width + 26; height: 30; radius: 8
                        color: guide.accent
                        Label8 {
                            id: keyLabel
                            anchors.centerIn: parent
                            font.pixelSize: 14; font.weight: Font.DemiBold
                            color: guide.dashboard.onAccent
                            text: marker.index ? guide.t("Menü", "Menu") : guide.t("Ansicht", "View")
                        }
                    }
                }
            }
        }
    }

    Item {
        id: status
        x: 1; width: guide.width - 2
        y: main.y + main.height + guide.inset
        height: note.height + 36
        Rectangle { width: parent.width; height: 1; color: guide.dashboard.edge }
        Label8 {
            id: note
            anchors.centerIn: parent
            width: guide.inside
            color: guide.accent
            font.pixelSize: 14; font.weight: Font.DemiBold
            horizontalAlignment: Text.AlignHCenter
            text: guide.t("Sobald die App XInput erkennt, öffnet sich die Steuerung automatisch.",
                          "The controls will open automatically when the app detects XInput.")
        }
    }
}
