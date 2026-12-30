// SPDX-License-Identifier: GPL-2.0-only
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

ApplicationWindow {
    id: win
    objectName: "desktopWindow"
    title: "GameSir Control Center · " + desktopModel.releaseStage
    color: "#101417"
    visible: true
    width: 682; height: 562
    minimumWidth: 320; minimumHeight: 360
    property var v: desktopModel.view
    readonly property var appUpdate: desktopModel.updateView
    readonly property bool updating: appUpdate.active
    readonly property var panel: typeof compact === "undefined" ? null : compact
    readonly property var extra: typeof eightModel === "undefined" ? null : eightModel
    readonly property bool isEight: !!extra && extra.view.visible && !updating
    readonly property bool offerEight: !!extra && extra.view.available && !isEight
        && !reviewing && !v.working && !firstRun && !updating
    onIsEightChanged: if (scroll && scroll.contentItem) scroll.contentItem.contentY = 0
    readonly property bool reviewing: v.review !== ""
    readonly property bool scheduled: v.state === "scheduled"
    readonly property bool firstRun: !!panel && (v.state === "checking" || scheduled || v.upgrading || (v.working && v.state === "available"))
    readonly property bool dashboard: isEight || !!panel && !reviewing && !v.working
        && !!panel.view.installed
        && ["active", "ready", "waiting", "missing", "repair", "paused", "newer"].includes(v.state)
    readonly property bool narrow: width < 525
    readonly property int margin: narrow ? 16 : 24
    readonly property color accent: v.warning ? "#efc98b" : "#a6d8c2"
    property bool expanded: false

    onClosing: function(event) {
        // Keep the package manager and its hooks attached to the visible app.
        if (v.working || (extra && extra.view.busy) || (panel && panel.view.busy) || (updating && !appUpdate.canSkip))
            event.accepted = false
        else
            desktopModel.stopPolling()
    }
    onActiveFocusItemChanged: Qt.callLater(ensureVisible)
    function ensureVisible() {
        const item = activeFocusItem
        if (updating || !item || !scroll.contentItem || !item.activeFocusOnTab)
            return
        const top = item.mapToItem(page, 0, 0).y
        const bottom = top + item.height + 12
        if (top < scroll.contentItem.contentY + 10)
            scroll.contentItem.contentY = Math.max(0, top - 10)
        else if (bottom > scroll.contentItem.contentY + scroll.availableHeight)
            scroll.contentItem.contentY = bottom - scroll.availableHeight
    }
    Shortcut {
        sequence: "Escape"
        enabled: win.updating ? win.appUpdate.canSkip : win.reviewing
        onActivated: win.updating ? desktopModel.skipUpdate() : desktopModel.cancel()
    }
    Connections {
        target: desktopModel
        function onReviewChanged() {
            win.expanded = false
            scroll.contentItem.contentY = 0
            if (win.reviewing)
                cancel.forceActiveFocus()
        }
    }

    Loader {
        active: !!win.panel
        anchors.fill: parent
        source: "CompactDialogs.qml"
    }

    DesktopUpdate {
        anchors.fill: parent
        visible: win.updating
        info: win.appUpdate
        german: desktopModel.language === "de"
        onSkip: desktopModel.skipUpdate()
    }

    ScrollView {
        id: scroll
        visible: !win.updating
        enabled: visible
        anchors.fill: parent
        objectName: "desktopScroll"
        contentWidth: availableWidth
        clip: true
        ScrollBar.horizontal.policy: ScrollBar.AlwaysOff

        ColumnLayout {
            id: page
            width: scroll.availableWidth
            spacing: 0

            ActionButton {
                objectName: "showEightSetup"
                Layout.alignment: Qt.AlignRight
                Layout.rightMargin: 16
                visible: win.offerEight && !win.dashboard
                text: "G7 Pro 8K  ›"
                onClicked: win.extra.switchDevice()
            }
            Loader {
                Layout.fillWidth: true
                active: win.isEight
                visible: active
                source: "EightDashboard.qml"
            }
            Loader {
                Layout.fillWidth: true
                active: !win.isEight && win.firstRun
                visible: active
                sourceComponent: DesktopFirstPage {}
            }
            Loader {
                Layout.fillWidth: true
                active: !win.isEight && !win.firstRun && win.dashboard
                visible: active
                sourceComponent: ControllerDashboard {
                    nativeMode: true
                    api: win.panel
                    offerEight: win.offerEight
                    onSwitchToEight: win.extra.switchDevice()
                }
            }

            RowLayout {
                visible: !win.dashboard && !win.firstRun
                Layout.fillWidth: true
                Layout.margins: win.margin
                Layout.topMargin: 16; Layout.bottomMargin: 16
                spacing: 8
                Icon {
                    visible: win.width >= 420
                    width: 28; height: 28; ink: "#a6d8c2"
                }
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 3
                    Copy {
                        Layout.fillWidth: true
                        text: "GameSir Control Center"
                        font.bold: true; font.pixelSize: win.narrow ? 14 : 17
                    }
                    Copy {
                        objectName: "desktopStage"
                        text: desktopModel.releaseStage
                        color: "#efc98b"; font.pixelSize: 10; font.letterSpacing: 1.1
                    }
                }
                ActionButton {
                    objectName: "desktopDe"; text: "DE"; compact: true
                    primary: desktopModel.language === "de"; Accessible.name: "Deutsch"
                    onClicked: desktopModel.setLanguage("de")
                }
                ActionButton {
                    objectName: "desktopEn"; text: "EN"; compact: true
                    primary: desktopModel.language === "en"; Accessible.name: "English"
                    onClicked: desktopModel.setLanguage("en")
                }
            }

            Rectangle { visible: !win.dashboard && !win.firstRun; Layout.fillWidth: true; implicitHeight: 1; color: "#29332f" }

            ColumnLayout {
                visible: !win.dashboard && !win.firstRun
                Layout.fillWidth: true
                Layout.margins: win.margin
                Layout.topMargin: 19; Layout.bottomMargin: 16
                spacing: 15

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 16
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 7
                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 7
                            Rectangle { implicitWidth: 8; implicitHeight: 8; radius: 4; color: win.accent }
                            Copy {
                                objectName: "desktopStatus"
                                Layout.fillWidth: true
                                color: win.accent; font.bold: true; font.pixelSize: 12
                                text: win.v.status
                            }
                        }
                        Copy {
                            objectName: "desktopTitle"
                            Layout.fillWidth: true
                            text: win.v.title
                            font.pixelSize: win.narrow ? 22 : 25
                            font.bold: true
                            lineHeight: 1.1
                        }
                        Copy {
                            objectName: "desktopBody"
                            Layout.fillWidth: true
                            color: "#b9c9c1"
                            text: win.v.body
                        }
                    }
                    DesktopPad {
                        visible: !win.narrow && !win.reviewing
                        Layout.preferredWidth: Math.min(196, win.width * 0.29)
                        Layout.preferredHeight: Math.round(width * 0.65)
                    }
                }

                ProgressBar {
                    objectName: "desktopProgress"
                    Layout.fillWidth: true
                    visible: win.v.working || win.v.state === "checking" || win.v.state === "busy"
                    indeterminate: true
                    palette.highlight: "#a6d8c2"; palette.mid: "#25352f"
                    Accessible.name: win.v.title
                }
                Card {
                    objectName: "desktopFacts"
                    Layout.fillWidth: true
                    color: "#18221f"; border.color: "#293d35"
                    visible: win.v.state !== "checking"
                    inset: 14
                    Repeater {
                        model: win.v.facts
                        delegate: GridLayout {
                            required property var modelData
                            required property int index
                            Layout.fillWidth: true
                            columns: win.narrow ? 1 : 2
                            columnSpacing: 12; rowSpacing: 3
                            Copy {
                                Layout.preferredWidth: win.narrow ? -1 : 155
                                Layout.fillWidth: win.narrow
                                Layout.alignment: Qt.AlignTop
                                text: modelData.name
                                color: "#a2b8ae"
                            }
                            Copy {
                                objectName: "desktopFact" + index
                                Layout.fillWidth: true
                                text: modelData.value
                                wrapMode: Text.Wrap
                                horizontalAlignment: win.narrow ? Text.AlignLeft : Text.AlignRight
                                color: "#e5f1ea"
                            }
                        }
                    }
                }

                Copy {
                    objectName: "desktopNotice"
                    Layout.fillWidth: true
                    visible: text.length > 0
                    text: win.v.note
                    color: "#e9c997"; font.pixelSize: 12
                }

                GridLayout {
                    objectName: "desktopActions"
                    Layout.fillWidth: true
                    columns: win.narrow ? 1 : 3
                    columnSpacing: 10; rowSpacing: 8
                    visible: !win.scheduled && !win.v.working && win.v.state !== "checking"
                    enabled: !win.v.busy
                    ActionButton {
                        objectName: "desktopInstall"
                        Layout.fillWidth: win.narrow
                        visible: !win.reviewing && win.v.canInstall
                        primary: true; iconKind: "download"; text: win.v.install
                        onClicked: desktopModel.request("install")
                    }
                    ActionButton {
                        objectName: "desktopRepair"
                        Layout.fillWidth: win.narrow
                        visible: !win.reviewing && win.v.canRepair
                        primary: win.v.state === "repair"; text: win.v.repair
                        onClicked: desktopModel.request("repair")
                    }
                    ActionButton {
                        objectName: "desktopRemove"
                        Layout.fillWidth: win.narrow
                        visible: !win.reviewing && win.v.canRemove
                        text: win.v.remove
                        onClicked: desktopModel.request("remove")
                    }
                    ActionButton {
                        id: cancel
                        objectName: "desktopCancel"
                        Layout.fillWidth: win.narrow
                        visible: win.reviewing
                        text: win.v.cancel
                        onClicked: desktopModel.cancel()
                    }
                    Item {
                        visible: win.reviewing && !win.narrow
                        Layout.fillWidth: true
                    }
                    ActionButton {
                        id: confirm
                        objectName: "desktopConfirm"
                        Layout.fillWidth: win.narrow
                        visible: win.reviewing
                        primary: true; text: win.v.confirm
                        background: Rectangle {
                            color: win.v.review === "remove"
                                   ? (confirm.hovered ? "#fabcb3" : "#f1a199")
                                   : (confirm.hovered ? "#bee8d7" : "#a6d8c2")
                            radius: 11
                            border.width: confirm.activeFocus ? 2 : 0
                            border.color: "#f0fff8"
                        }
                        onClicked: desktopModel.confirm()
                    }
                    ActionButton {
                        objectName: "desktopRefresh"
                        Layout.fillWidth: win.narrow
                        visible: !win.reviewing
                        text: win.v.busy ? win.v.progress : win.v.refresh
                        onClicked: desktopModel.refresh()
                    }
                }
                RowLayout {
                    Layout.fillWidth: true
                    visible: !win.scheduled && !win.reviewing && !win.v.working && win.v.state !== "checking"
                    spacing: 8
                    ActionButton {
                        objectName: "desktopDetails"
                        compact: true; text: win.v.info + (win.expanded ? "  −" : "  +")
                        onClicked: {
                            win.expanded = !win.expanded
                            if (win.expanded)
                                Qt.callLater(function() {
                                    scroll.contentItem.contentY = Math.max(0, page.height - scroll.availableHeight)
                                })
                        }
                    }
                    Item { Layout.fillWidth: true }
                    ActionButton {
                        objectName: "desktopMore"
                        visible: win.v.hasCenter
                        enabled: !win.v.busy
                        compact: true; text: win.v.more
                        iconKind: win.narrow ? "" : "sliders"
                        onClicked: desktopModel.openCenter()
                    }
                }
                Copy {
                    objectName: "desktopDiagnostics"
                    Layout.fillWidth: true
                    visible: !win.scheduled && win.expanded && !win.reviewing && !win.v.working
                    text: win.v.details; color: "#a2b8ae"; wrapMode: Text.Wrap
                    font.pixelSize: 12
                }
            }
        }
    }
}
