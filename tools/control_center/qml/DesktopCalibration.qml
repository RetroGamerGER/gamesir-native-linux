// SPDX-License-Identifier: GPL-2.0-only
pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Popup {
    id: wizard
    objectName: "calibrationDialog"
    required property var controller
    required property var texts
    readonly property var v: controller.view
    readonly property bool de: desktopModel.language === "de"
    readonly property bool light: Qt.styleHints.colorScheme === Qt.ColorScheme.Light
    readonly property color ink: light ? "#19232b" : "#f0f3f5"
    readonly property color muted: light ? "#586674" : "#b1bdc6"
    readonly property color edge: light ? "#dce2e6" : "#333b43"
    readonly property color flat: light ? "#ffffff" : "#1d2227"
    readonly property color accent: light ? "#08695b" : "#7de1c0"
    readonly property bool choosing: v.phase === "selecting"
    readonly property bool done: v.phase === "completed"
    readonly property bool stopped: ["cancelled", "lost", "error"].includes(v.phase)
    readonly property int step: done || v.phase === "ready_to_finish" ? 3 :
        ["measuring", "preparing"].includes(v.phase) ? 2 : 1
    readonly property bool showPlots: step !== 1 && !done
    readonly property string heading: ({
        authorizing: de ? "Systemfreigabe abwarten" : "Waiting for authorization",
        selecting: texts.cal_step_1,
        ready: de ? "Beide Sticks loslassen" : "Release both sticks",
        preparing: de ? "Vorbereitung" : "Preparing",
        measuring: de ? "Beide Sticks im Kreis bewegen" : "Move both sticks in circles",
        ready_to_finish: de ? "Beide Sticks loslassen" : "Release both sticks",
        completed: texts.cal_live_state_completed,
        lost: texts.cal_state_lost,
        error: texts.cal_state_error,
        cancelled: texts.cal_state_cancelled
    })[v.phase] || texts.cal_title
    readonly property string instruction: ({
        authorizing: texts.cal_live_state_authorizing,
        selecting: v.targets.length ? texts.cal_live_intro : texts.cal_no_targets,
        ready: texts.cal_state_ready,
        preparing: texts.cal_state_preparing + " " + v.countdown + " s",
        measuring: texts.cal_live_state_measuring + (de ? " Warte, bis beide Sticks bereit sind." : " Wait for both sticks to be ready."),
        ready_to_finish: texts.cal_state_ready_to_finish,
        completed: texts.cal_live_completed_note,
        lost: texts.cal_lost_note,
        error: texts.cal_live_error,
        cancelled: texts.cal_cancelled_note
    })[v.phase] || ""
    parent: Overlay.overlay
    modal: true
    dim: false
    focus: true
    closePolicy: Popup.CloseOnEscape
    padding: 0
    width: parent ? parent.width : 0
    y: height === 0 ? 0 : 46
    height: parent ? Math.max(0, parent.height - 46) : 0
    background: Rectangle { color: wizard.light ? "#f7f9fa" : "#15191d" }
    onAboutToHide: controller.close()
    onOpened: {
        choices.currentIndex = 0
        cancel.forceActiveFocus()
    }

    component Line: Text {
        Layout.fillWidth: true
        textFormat: Text.PlainText
        horizontalAlignment: Text.AlignHCenter
        wrapMode: Text.Wrap
        color: wizard.muted
        font.pixelSize: 14
        lineHeight: 1.22
    }
    component ControlButton: Button {
        property bool highlight: false
        implicitWidth: label.implicitWidth + 32
        implicitHeight: 42
        activeFocusOnTab: true
        opacity: enabled ? 1 : .55
        Keys.onReturnPressed: clicked()
        Keys.onEnterPressed: clicked()
        contentItem: Text {
            id: label
            text: parent.text
            color: parent.highlight ? (wizard.light ? "#ffffff" : "#102e29") : wizard.ink
            font.pixelSize: 13; font.weight: Font.DemiBold
            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
        }
        background: Rectangle {
            radius: 9
            color: parent.highlight ? wizard.accent : wizard.flat
            border.color: parent.visualFocus || parent.hovered ? wizard.accent : parent.highlight ? color : wizard.edge
            border.width: parent.visualFocus ? 2 : 1
        }
    }

    contentItem: ScrollView {
        id: scroll
        clip: true
        contentWidth: availableWidth
        contentHeight: Math.max(availableHeight, body.implicitHeight + 30)
        ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
        ColumnLayout {
            id: body
            width: Math.min(570, scroll.availableWidth - 26)
            x: Math.round((scroll.availableWidth - width) / 2)
            y: Math.max(15, Math.round((scroll.availableHeight - implicitHeight) / 2))
            spacing: 13
            Line {
                text: wizard.stopped ? wizard.texts.cal_live_badge
                    : (wizard.de ? "Stick-Kalibrierung · Schritt " + wizard.step + " von 3"
                                 : "Stick calibration · Step " + wizard.step + " of 3")
                font.pixelSize: 13; font.weight: Font.DemiBold; color: wizard.accent
            }
            Line {
                text: wizard.heading
                font.pixelSize: body.width < 450 ? 20 : 23
                font.bold: true; color: wizard.ink
            }
            Line {
                objectName: "calibrationStatus"
                Layout.maximumWidth: 470
                Layout.alignment: Qt.AlignHCenter
                text: wizard.instruction
            }
            Line {
                visible: !!wizard.v.cleanupProblem || !!wizard.v.acquisitionUncertain
                text: wizard.texts.cal_cleanup_error
                color: wizard.light ? "#b43638" : "#ff9f9b"
            }
            ComboBox {
                id: choices
                objectName: "calibrationTarget"
                Layout.fillWidth: true
                Layout.maximumWidth: 380
                Layout.alignment: Qt.AlignHCenter
                visible: wizard.choosing && count > 0
                enabled: !wizard.v.busy
                model: wizard.v.targets.map(row => "GameSir G7 Pro"
                    + (row.pid === 0x105e ? " ZZZ" : row.pid === 0x106b ? " DD2"
                        : row.pid === 0x0924 ? " Sunset BLVD" : "") + " · USB " + row.port)
                onCountChanged: if (count > 0) currentIndex = 0
            }
            Line {
                objectName: "calibrationDD2Notice"
                readonly property var product: wizard.v.targets[choices.currentIndex]?.pid
                visible: wizard.choosing && (product === 0x106b || product === 0x0924)
                text: product === 0x0924 ? wizard.texts.sunset_notice : wizard.texts.dd2_notice
            }
            Rectangle {
                objectName: "calibrationPlots"
                visible: wizard.showPlots
                Layout.fillWidth: true
                implicitHeight: plots.implicitHeight + 32
                color: wizard.flat; border.color: wizard.edge; radius: 14
                Row {
                    id: plots
                    anchors.horizontalCenter: parent.horizontalCenter
                    y: 16
                    spacing: Math.min(105, body.width * .15)
                    Repeater {
                        model: 2
                        DesktopStick {
                            required property int index
                            width: Math.min(164, (body.width - plots.spacing - 38) / 2)
                            height: implicitHeight
                            leftStick: index === 0
                            light: wizard.light
                            label: leftStick ? wizard.texts.cal_left : wizard.texts.cal_right
                            calibration: wizard.v.sticks[index]
                            dx: calibration.x
                            dy: calibration.y
                            live: wizard.showPlots
                            prefix: leftStick ? "calibrationLeft" : "calibrationRight"
                        }
                    }
                }
            }
            GridLayout {
                Layout.alignment: Qt.AlignHCenter
                columns: body.width < 345 ? 1 : 2
                columnSpacing: 10
                ControlButton {
                    id: cancel
                    objectName: "calibrationCancel"
                    Layout.alignment: Qt.AlignHCenter
                    text: wizard.done ? wizard.texts.cal_done : wizard.stopped ? wizard.texts.close : wizard.texts.cal_cancel
                    onClicked: wizard.close()
                }
                ControlButton {
                    objectName: "calibrationSelect"
                    visible: wizard.choosing && choices.count > 0
                    Layout.alignment: Qt.AlignHCenter
                    text: wizard.texts.cal_select
                    enabled: !wizard.v.busy && choices.currentIndex >= 0
                    highlight: true
                    onClicked: wizard.controller.select(choices.currentIndex)
                }
                ControlButton {
                    objectName: "calibrationStart"
                    visible: wizard.v.phase === "ready"
                    Layout.alignment: Qt.AlignHCenter
                    text: wizard.texts.cal_live_start
                    enabled: wizard.v.canStart
                    highlight: true
                    onClicked: wizard.controller.start()
                }
                ControlButton {
                    objectName: "calibrationFinish"
                    visible: wizard.showPlots
                    Layout.alignment: Qt.AlignHCenter
                    text: wizard.texts.cal_finish
                    enabled: wizard.v.canFinish
                    highlight: true
                    onClicked: wizard.controller.finish()
                }
            }
        }
    }
}
