// SPDX-License-Identifier: GPL-2.0-only
import QtQuick

// Static shell with separate caps, so live input only moves two small items.
Item {
    id: pad
    property real tilt: -8
    property string imageName: ""
    property real lx: 0
    property real ly: 0
    property real rx: 0
    property real ry: 0
    implicitWidth: 264
    implicitHeight: 167
    Accessible.ignored: true

    Image {
        anchors.centerIn: parent
        width: Math.min(pad.width, pad.height * 360 / 228)
        height: width * 228 / 360
        objectName: pad.imageName
        rotation: pad.tilt
        sourceSize: Qt.size(720, 456)
        source: "DesktopController.svg"

        component Thumb: Image {
            required property real cx
            required property real cy
            required property real dx
            required property real dy
            required property real factor
            readonly property real unit: parent.width / 360
            sourceSize: Qt.size(112, 112)
            source: "DesktopThumb.svg"
            width: 56 * unit * factor
            height: width
            x: (cx + factor * (dx * 8 - 28)) * unit
            y: (cy - factor * (dy * 8 + 29)) * unit
        }
        Thumb { cx: 86; cy: 70; factor: 1.02; dx: pad.lx; dy: pad.ly }
        Thumb { cx: 226; cy: 117; factor: 0.9; dx: pad.rx; dy: pad.ry }
    }
}
