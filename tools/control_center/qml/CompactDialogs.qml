// SPDX-License-Identifier: GPL-2.0-only
pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Item {
    id: screen
    readonly property var panel: compact
    readonly property var v: panel.view
    readonly property bool eight: typeof eightModel !== "undefined" && !!eightModel && eightModel.view.visible
    readonly property bool german: desktopModel.language === "de"
    function t(de, en) { return german ? de : en }
    readonly property bool updating: desktopModel.updateView.active
    onUpdatingChanged: {
        if (updating && tools.tool === "updates" && tools.visible)
            tools.close()
    }

    Loader {
        id: settingsPopup
        active: false
        source: "G7Settings.qml"
    }
    Connections {
        target: screen.panel
        function onShowDialog(name) {
            if (name === "settings") {
                settingsPopup.active = true
                if (settingsPopup.item) settingsPopup.item.open()
                else screen.panel.dismiss()
            }
            else if (name === "calibrate") calibration.open()
            else {
                tools.tool = name
                scroll.contentItem.contentY = 0
                tools.open()
            }
        }
    }

    // Same live worker, selection, raw traces, readiness and cancellation
    // controls as the separately authorized calibration-only window.
    DesktopCalibration {
        id: calibration
        controller: screen.panel.calibration
        texts: screen.panel.texts
        onClosed: screen.panel.dismiss()
    }

    component LabelLine: Text {
        Layout.fillWidth: true
        textFormat: Text.PlainText
        wrapMode: Text.Wrap
        color: "#b1bdc6"
        font.pixelSize: 14
        lineHeight: 1.24
    }
    Dialog {
        id: tools
        objectName: "compactDialog"
        property string tool: ""
        readonly property bool inputs: tool === "inputs"
        readonly property bool buttons: tool === "paddles" || inputs
        modal: true
        focus: true
        anchors.centerIn: Overlay.overlay
        padding: 20
        width: Math.min(580, Overlay.overlay.width - 24)
        height: Math.min(Overlay.overlay.height - 24, body.implicitHeight + 112)
        closePolicy: Popup.CloseOnEscape
        background: Rectangle { radius: 16; color: "#1d2329"; border.color: "#374149" }
        onClosed: screen.panel.dismiss()
        contentItem: ScrollView {
            id: scroll
            contentWidth: availableWidth
            clip: true
            ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
            ColumnLayout {
                id: body
                width: scroll.availableWidth
                spacing: 16
                LabelLine {
                    color: "#f0f3f5"
                    font.pixelSize: 21
                    font.weight: Font.DemiBold
                    text: ({
                        inputs: screen.t("Eingaben testen", "Test inputs"),
                        paddles: screen.t("PC-Belegung über Steam Input", "PC assignments via Steam Input"),
                        gyro: screen.t("Gyro testen", "Test gyro"),
                        vibration: screen.t("Vibration testen", "Test vibration"),
                        updates: screen.t("Updates prüfen", "Check for updates")
                    })[tools.tool] || ""
                }
                LabelLine {
                    visible: tools.tool !== "updates" && !screen.v.connected
                    color: "#efc98b"
                    text: screen.v.hint || screen.t("Schließe den Empfänger an und schalte den Controller ein.",
                                                  "Connect the receiver and turn on the controller.")
                }
                RowLayout {
                    visible: tools.inputs
                    Layout.alignment: Qt.AlignHCenter
                    spacing: 20
                    Repeater {
                        model: 2
                        DesktopStick {
                            required property int index
                            Layout.preferredWidth: Math.min(122, (body.width - 22) / 2)
                            leftStick: index === 0
                            dx: leftStick ? screen.v.lx : screen.v.rx
                            dy: leftStick ? screen.v.ly : screen.v.ry
                            live: screen.v.connected
                            label: leftStick ? screen.t("Links", "Left") : screen.t("Rechts", "Right")
                            prefix: leftStick ? "testL" : "testR"
                            light: false
                        }
                    }
                }
                Repeater {
                    model: tools.inputs ? ["LT", "RT"] : []
                    RowLayout {
                        required property string modelData
                        readonly property real value: modelData === "LT" ? screen.v.lt : screen.v.rt
                        LabelLine { Layout.fillWidth: false; text: parent.modelData }
                        Rectangle {
                            Layout.fillWidth: true; height: 8; radius: 4; color: "#364048"
                            Rectangle {
                                height: parent.height; radius: 4; color: "#7ce1c3"
                                width: parent.width * parent.parent.value
                            }
                        }
                        LabelLine {
                            Layout.fillWidth: false; Layout.preferredWidth: 52
                            horizontalAlignment: Text.AlignRight
                            text: screen.v.connected ? Math.round(parent.value * 100) + " %" : "—"
                        }
                    }
                }
                Flow {
                    visible: tools.buttons
                    Layout.fillWidth: true
                    spacing: 7
                    Repeater {
                        model: tools.inputs ? ["A", "B", "X", "Y", "LB", "RB", "L3", "R3", "Select", "Start",
                            "Home", "Share", "M", "Up", "Down", "Left", "Right", "L4", "R4", "L5", "R5"]
                            : screen.v.hasM1 ? ["L4", "R4", "L5", "R5", "M"] : ["L4", "R4", "L5", "R5"]
                        Rectangle {
                            required property string modelData
                            readonly property bool down: screen.v.buttons.includes(modelData)
                            objectName: "testButton" + modelData
                            radius: 8
                            width: Math.max(38, key.implicitWidth + 18); height: 34
                            color: down ? "#7ce1c3" : "#283038"
                            Text {
                                id: key
                                anchors.centerIn: parent
                                text: parent.modelData === "M" && screen.v.hasM1 ? "M1"
                                    : ({Up:"↑", Down:"↓", Left:"←", Right:"→"})[parent.modelData] || parent.modelData
                                color: parent.down ? "#0f2924" : "#dce4e8"
                                font.pixelSize: 14
                            }
                        }
                    }
                }
                LabelLine {
                    visible: tools.tool === "paddles"
                    text: (screen.v.steam ? "" : screen.t("Aktiviere zuerst Steam Input. ", "Enable Steam Input first. "))
                        + (screen.v.hasM1 ? screen.t("M1 ist die vordere Taste „M“. ", "M1 is the front button marked “M”. ") : "")
                        + screen.t("Nach dem Aktivieren einmal ab- und wieder anmelden. Wähle dein Spiel in Steam und öffne das Controller-Layout. Unter „Layout bearbeiten“ kannst du jeder Zusatztaste eine Aktion zuweisen. Drücke die Tasten hier zum Testen.",
                                   "Sign out and back in after enabling. Select a game in Steam, open its controller layout and choose Edit Layout to assign actions to the extra buttons. Press them here to test.")
                }
                ActionButton {
                    objectName: "compactOpenSteam"
                    visible: tools.tool === "paddles"
                    enabled: !screen.v.running
                    text: screen.v.running ? screen.t("Steam wird geöffnet …", "Opening Steam …")
                                           : screen.t("Steam-Bibliothek öffnen", "Open Steam library")
                    onClicked: screen.panel.openSteam()
                }
                LabelLine {
                    objectName: "compactSteamNotice"
                    visible: tools.tool === "paddles" && ["error", "pending"].includes(screen.v.result)
                    text: screen.v.result === "pending"
                        ? screen.t("Der Start dauert länger. Prüfe, ob Steam schon geöffnet ist.",
                                   "Startup is taking longer. Check whether Steam has already opened.")
                        : screen.t("Steam konnte nicht geöffnet werden. Prüfe, ob Steam installiert ist und sich über das Anwendungsmenü starten lässt.",
                                   "Could not open Steam. Check that Steam is installed and opens from your application menu.")
                }
                GyroCube {
                    id: gyro
                    Layout.fillWidth: true
                    visible: tools.tool === "gyro"
                    axes: screen.panel.gyroAxes
                    rates: screen.v.gyro
                    german: screen.german
                }
                LabelLine {
                    visible: tools.tool === "gyro" && screen.v.connected
                    text: gyro.live
                        ? screen.t("Drehe den Controller. „Zentrieren“ setzt nur die Ansicht zurück.\nDie Skalierung ist experimentell.",
                                   "Turn the controller. Recenter resets the view only.\nThe scale is experimental.")
                        : screen.t("Keine Gyrodaten. Prüfe, ob der Treiber die Bewegungssensoren bereitstellt.",
                                   "No gyro data. Check that the driver exposes the motion sensors.")
                }
                LabelLine {
                    visible: tools.tool === "vibration"
                    text: screen.t("Wähle einen Motor für einen kurzen Impuls mit 40 % Stärke.",
                                   "Choose a motor for a short pulse at 40% strength.")
                }
                LabelLine {
                    visible: tools.tool === "vibration" && screen.v.connected && screen.v.hasM1
                    text: screen.v.editionNotice
                }
                GridLayout {
                    Layout.fillWidth: true
                    visible: tools.tool === "vibration"
                    columns: width < 345 ? 1 : 2
                    Repeater {
                        model: ["LT", "RT", screen.t("Linker Griff", "Left grip"), screen.t("Rechter Griff", "Right grip")]
                        ActionButton {
                            required property int index
                            required property string modelData
                            objectName: "testMotor" + index
                            Layout.fillWidth: true
                            enabled: !screen.v.running && screen.v.canVibrate
                            text: modelData
                            onClicked: screen.panel.motor(index)
                        }
                    }
                }
                LabelLine {
                    objectName: "compactMotorResult"
                    visible: tools.tool === "vibration" && text !== ""
                    text: screen.v.running ? screen.t("Motor wird getestet …", "Testing motor …") : ({
                        "": "",
                        ok: screen.t("Impuls angefordert.", "Pulse requested."),
                        changed: screen.t("Verbindung geändert. Schließe nur einen Empfänger an.", "Connection changed. Connect a single receiver."),
                        permission: screen.t("Die Freigabe für Vibration fehlt. Schließe den Test und wähle „Reparieren“.",
                                             "Vibration needs permission. Close this test and select Repair."),
                        relogin: screen.t("Melde dich am Computer ab und wieder an, damit die Freigabe für Vibration wirksam wird.",
                                          "Sign out of your desktop and back in to enable vibration.")
                    })[screen.v.result] ?? screen.t("Der Vibrationsdienst ist nicht verfügbar oder belegt.", "The vibration service is unavailable or busy.")
                }
                CheckBox {
                    id: automatic
                    objectName: "compactAutomaticUpdates"
                    Layout.fillWidth: true
                    visible: tools.tool === "updates" && desktopModel.updateView.available
                    checked: desktopModel.updateView.automatic
                    onToggled: desktopModel.setAutomaticUpdates(checked)
                    text: screen.t("Beim Start automatisch aktualisieren", "Update automatically at startup")
                    font.pixelSize: 14
                    padding: 6
                    spacing: 10
                    contentItem: Text {
                        leftPadding: automatic.indicator.width + automatic.spacing
                        verticalAlignment: Text.AlignVCenter
                        text: automatic.text
                        color: "#f0f3f5"
                        font: automatic.font
                        wrapMode: Text.WordWrap
                    }
                    indicator: Rectangle {
                        x: automatic.leftPadding
                        anchors.verticalCenter: parent.verticalCenter
                        implicitHeight: 20; implicitWidth: 20
                        radius: 5
                        color: automatic.checked ? "#7ce1c3" : "#1d2329"
                        border.color: automatic.checked ? "#7ce1c3" : "#acbbc6"
                        DesktopGlyph {
                            anchors.centerIn: parent
                            visible: automatic.checked
                            width: 16
                            kind: "tick"; ink: "#0f2924"
                        }
                    }
                    background: Rectangle {
                        radius: 8
                        color: automatic.hovered ? "#283038" : "transparent"
                        border.color: automatic.visualFocus ? "#7ce1c3" : "transparent"
                    }
                }
                LabelLine {
                    visible: tools.tool === "updates" && text !== ""
                    color: "#f0f3f5"
                    text: ({
                        ahead: screen.t("Die lokale App ist neuer als die Version auf GitHub.", "The local app is newer than the GitHub release."),
                        current: screen.eight && !screen.v.installed ? screen.t("App ist aktuell.", "The app is up to date.")
                            : screen.t("App und Treiber sind aktuell.", "The app and driver are up to date."),
                        published: screen.t("Eine neuere AppImage ist auf GitHub verfügbar.", "A newer AppImage is available on GitHub."),
                        bundled: screen.eight ? screen.t("Treiberupdate verfügbar. Öffne „Treiber & G7 Pro“ und wähle „Treiber verwalten“ → „Reparieren“.",
                                                           "Driver update available. Open “Driver & G7 Pro” and choose “Manage driver” → “Repair”.")
                            : screen.t("Eine neuere Version liegt im AppImage. Wähle Reparieren, um sie zu installieren.", "The AppImage contains a newer version. Choose Repair to install it.")
                    })[screen.v.updateStatus] || ""
                }
                LabelLine {
                    visible: tools.tool === "updates"
                    objectName: "compactUpdateDriver"
                    text: "AppImage    " + screen.v.appVersion + "\n"
                        + screen.t("Installierter Treiber", "Installed driver") + "    "
                        + (screen.v.installed || "—") + "\n"
                        + screen.t("Im AppImage", "In the AppImage") + "    " + screen.v.bundled
                }
                LabelLine {
                    visible: tools.tool === "updates"
                    objectName: "compactUpdateSource"
                    color: screen.v.result === "error" ? "#efc98b" : "#7ce1c3"
                    text: screen.v.running ? screen.t("Versionen vergleichen …", "Comparing versions …")
                        : screen.v.result === "offline" ? screen.t("Diese Vorschau vergleicht nur den mitgelieferten Treiber. Die Online-Prüfung ist noch nicht aktiv.", "This preview only compares the bundled driver. Online checks are not enabled yet.")
                        : screen.v.result === "error" ? screen.t("Kein gültiger Update-Katalog verfügbar. Nur die lokalen Versionen wurden verglichen.", "No verified update catalog available. Only local versions were compared.")
                        : screen.t("Auf GitHub", "On GitHub") + "    " + screen.v.remoteApp
                            + screen.t("  ·  Treiber ", "  ·  Driver ") + screen.v.result
                }
            }
        }
        footer: RowLayout {
            ActionButton {
                objectName: "compactGyroCenter"
                visible: tools.tool === "gyro"
                enabled: gyro.live
                Layout.leftMargin: 20; Layout.bottomMargin: 18
                primary: true
                iconKind: tools.width < 345 ? "" : "update"
                text: screen.t("Zentrieren", "Recenter")
                onClicked: screen.panel.centerGyro()
            }
            Item { Layout.fillWidth: true }
            ActionButton {
                objectName: "compactDismiss"
                Layout.rightMargin: 20; Layout.bottomMargin: 18
                text: screen.t("Schließen", "Close")
                onClicked: tools.close()
            }
        }
    }
}
