// SPDX-License-Identifier: GPL-2.0-only
pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

// Display and validate the changes only. Each model supplies its own field
// definitions and independently verifies the approved values before saving.
Column {
    id: form
    required property var theme
    required property string prefix
    required property var config
    required property var fields
    required property bool de
    required property bool review
    property bool paired: false
    property var draft: ({})
    readonly property bool dirty: Object.keys(draft).length > 0
    readonly property bool valid: validRanges()
    spacing: 10

    component FieldText: Text {
        font.family: "Adwaita Sans"
        color: form.theme.ink; font.pixelSize: 13
        textFormat: Text.PlainText
        wrapMode: Text.Wrap
    }

    function value(key) { return draft[key] === undefined ? config[key] : draft[key] }
    function setField(key, v) {
        const updated = Object.assign({}, draft)
        if (v === config[key]) delete updated[key]
        else updated[key] = v
        draft = updated
    }
    function validRanges() {
        for (const axis of ["left","right","lt","rt"]) {
            for (const suffix of ["_", "_anti_"]) {
                const lo = axis + suffix + "min", hi = axis + suffix + "max"
                if ((lo in draft || hi in draft) && !(value(lo) < value(hi)))
                    return false
            }
        }
        return true
    }
    function format(field, v) {
        if (field.codes.length) return field.options[field.codes.indexOf(v)] || "—"
        return (de ? String(v).replace(".", ",") : String(v)) + field.unit
    }

    Grid {
        id: grid
        readonly property bool split: form.paired && !form.review && width >= 560
        width: form.width
        flow: split ? Grid.TopToBottom : Grid.LeftToRight
        columns: split ? 2 : 1
        rows: split ? form.fields.length / 2 : -1
        columnSpacing: 28
        rowSpacing: split ? 5 : 10
        Repeater {
            model: form.fields
            Column {
                id: field
                required property var modelData
                readonly property string key: modelData.key
                readonly property bool choice: modelData.codes.length > 0
                visible: !form.review || key in form.draft
                width: grid.split ? (grid.width - grid.columnSpacing) / 2 : grid.width
                spacing: 2
                RowLayout {
                    width: parent.width
                    Rectangle {
                        visible: field.key.startsWith("hue")
                        implicitWidth: 17; implicitHeight: 17; radius: 9
                        color: visible ? Qt.hsva(form.value(field.key) / 360,
                            Math.max(0, form.value("sat" + field.key.slice(-1)) || 0) / 100, 1, 1) : "transparent"
                    }
                    FieldText { text: field.modelData.name; font.weight: Font.DemiBold; Layout.fillWidth: true }
                    FieldText {
                        Layout.maximumWidth: field.width * 0.58
                        color: form.theme.accent
                        visible: form.review || !field.choice
                        text: (form.review ? form.format(field.modelData, form.config[field.key]) + " → " : "")
                            + form.format(field.modelData, form.value(field.key))
                    }
                    ComboBox {
                        id: combo
                        objectName: form.prefix + "Choice_" + field.key
                        visible: field.choice && !form.review
                        Layout.preferredWidth: grid.split ? 116 : Math.min(174, field.width * 0.57)
                        implicitHeight: 34
                        model: field.modelData.options
                        palette.button: form.theme.control
                        palette.base: form.theme.control
                        palette.text: form.theme.ink
                        palette.buttonText: form.theme.ink
                        palette.windowText: form.theme.ink
                        palette.window: form.theme.flat
                        palette.highlight: form.theme.faint
                        palette.highlightedText: form.theme.accent
                        indicator: FieldText {
                            x: combo.width - width - 10
                            anchors.verticalCenter: parent.verticalCenter
                            text: "▾"; color: form.theme.muted
                        }
                        delegate: ItemDelegate {
                            id: option
                            required property int index
                            required property string modelData
                            width: combo.width
                            implicitHeight: 34
                            highlighted: index === combo.highlightedIndex
                            contentItem: FieldText {
                                text: option.modelData
                                color: option.highlighted ? form.theme.accent : form.theme.ink
                                verticalAlignment: Text.AlignVCenter
                            }
                            background: Rectangle {
                                color: option.highlighted ? form.theme.faint : form.theme.flat
                            }
                        }
                        background: Rectangle {
                            radius: 7; color: form.theme.control
                            border.color: combo.activeFocus || combo.hovered ? form.theme.accent : form.theme.edge
                        }
                        currentIndex: field.modelData.codes.indexOf(form.value(field.key))
                        onActivated: function(i) { form.setField(field.key, field.modelData.codes[i]) }
                        Accessible.name: field.modelData.name
                    }
                }
                Slider {
                    id: slider
                    objectName: form.prefix + "Slider_" + field.key
                    visible: !field.choice && !form.review
                    from: field.modelData.min || 0; to: field.modelData.max; stepSize: field.modelData.step
                    snapMode: Slider.SnapAlways
                    width: parent.width
                    implicitHeight: 21
                    value: form.value(field.key) || 0
                    onMoved: form.setField(field.key, Math.round(value * 10) / 10)
                    Accessible.name: field.modelData.name
                    background: Rectangle {
                        x: slider.leftPadding; y: slider.height / 2 - 2
                        width: slider.availableWidth; height: 4; radius: 2
                        color: form.theme.edge
                        Rectangle {
                            width: parent.width * slider.visualPosition; height: 4
                            radius: 2; color: form.theme.accent
                        }
                    }
                    handle: Rectangle {
                        x: slider.leftPadding + slider.visualPosition * (slider.availableWidth - width)
                        y: slider.height / 2 - height / 2
                        implicitWidth: 15; implicitHeight: 15; radius: 8
                        color: form.theme.accent
                        border.width: slider.activeFocus ? 2 : 0
                        border.color: form.theme.ink
                    }
                }
            }
        }
    }
    FieldText {
        visible: !form.valid
        color: form.theme.alert
        text: form.de ? "Das Minimum muss unter dem Maximum liegen." : "Minimum must be below maximum."
        width: form.width
    }
}
