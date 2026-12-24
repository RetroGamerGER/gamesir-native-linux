// SPDX-License-Identifier: GPL-2.0-only
pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Rectangle {
    id: screen
    objectName: "desktopUpdate"
    required property var info
    required property bool german
    signal skip()
    readonly property string phase: info.phase
    readonly property bool light: Qt.styleHints.colorScheme === Qt.ColorScheme.Light
    readonly property bool small: width < 440 || height < 425
    readonly property bool error: phase === "failed" || phase === "offline"
    readonly property bool finished: error || phase === "current"
    readonly property bool measured: phase === "downloading" && info.percent >= 0
    readonly property bool stopping: !info.canSkip && ["checking", "downloading", "verifying"].includes(phase)
    readonly property color accent: error ? (light ? "#91420b" : "#ffda85") : (light ? "#08695b" : "#7de1c0")
    color: light ? "#f7f9fa" : "#15191d"
    function t(de, en) { return german ? de : en }

    component Caption: Text {
        Layout.fillWidth: true
        textFormat: Text.PlainText
        font.family: "Adwaita Sans"
        font.pixelSize: screen.small ? 13 : 14
        lineHeight: 1.2
        color: screen.light ? "#586674" : "#b1bdc6"
        horizontalAlignment: Text.AlignHCenter
        wrapMode: Text.Wrap
        Accessible.role: Accessible.StaticText
        Accessible.name: text
    }

    ColumnLayout {
        width: Math.min(484, screen.width - 36)
        anchors.centerIn: parent
        spacing: screen.small ? 10 : 16
        Rectangle {
            Layout.alignment: Qt.AlignHCenter
            implicitWidth: screen.small ? 44 : 58
            implicitHeight: implicitWidth
            radius: screen.small ? 14 : 18
            color: screen.error ? (screen.light ? "#ffeed5" : "#422f1e") : (screen.light ? "#e0f3eb" : "#1c3c36")
            DesktopGlyph {
                anchors.centerIn: parent
                width: screen.small ? 25 : 30
                ink: screen.accent
                kind: screen.phase === "current" ? "tick" : screen.phase === "downloading" ? "down"
                    : screen.phase === "verifying" ? "scan" : screen.error ? "lock" : "refresh"
            }
        }
        Caption {
            id: title
            objectName: "desktopUpdateTitle"
            font.pixelSize: screen.small ? 21 : 27
            font.weight: Font.DemiBold
            font.letterSpacing: -0.5
            color: screen.light ? "#19232b" : "#f0f3f5"
            text: screen.stopping ? screen.t("Abbruch läuft …", "Cancelling …") : ({
                checking: screen.t("Suche nach Updates", "Checking for updates"),
                downloading: screen.t("AppImage wird geladen", "Downloading AppImage"),
                verifying: screen.t("Update wird geprüft", "Verifying update"),
                starting: screen.t("Neue App wird gestartet", "Starting the updated app"),
                failed: screen.t("Update fehlgeschlagen", "Update failed"),
                current: screen.t("App ist aktuell", "App is up to date"),
                offline: screen.t("Prüfung nicht möglich", "Unable to check for updates")
            })[screen.phase] || ""
        }
        Caption {
            objectName: "desktopUpdateVersions"
            visible: !!screen.info.version && !!screen.info.driver
            color: screen.accent
            font.weight: Font.Medium
            text: "AppImage " + screen.info.version + (screen.small ? "\n" : "   ·   ")
                + screen.t("Treiber ", "Driver ") + screen.info.driver
        }
        RowLayout {
            visible: !screen.finished
            Layout.fillWidth: true
            spacing: 12
            ProgressBar {
                id: progress
                objectName: "desktopUpdateProgress"
                Layout.fillWidth: true
                Accessible.name: title.text
                indeterminate: visible && !screen.measured
                from: 0; to: 100
                value: screen.measured ? screen.info.percent : 0
                background: Rectangle {
                    implicitHeight: 7; radius: height / 2
                    color: screen.light ? "#d4e5e0" : "#29423e"
                }
                contentItem: Item {
                    implicitHeight: 7
                    Rectangle {
                        id: fill
                        width: parent.width * (progress.indeterminate ? 0.3 : progress.position)
                        height: parent.height; radius: height / 2
                        color: screen.accent
                        SequentialAnimation on x {
                            running: progress.indeterminate
                            loops: Animation.Infinite
                            onRunningChanged: if (!running) fill.x = 0
                            NumberAnimation { to: progress.availableWidth * 0.7; duration: 770; easing.type: Easing.InOutSine }
                            NumberAnimation { to: 0; duration: 770; easing.type: Easing.InOutSine }
                        }
                    }
                }
            }
            Caption {
                objectName: "desktopUpdatePercent"
                visible: screen.measured
                Layout.fillWidth: false
                color: screen.accent
                font.weight: Font.DemiBold
                text: screen.info.percent + " %"
            }
        }
        Caption {
            objectName: "desktopUpdateMessage"
            text: screen.stopping ? screen.t("Die bisherige App bleibt verfügbar.", "You can keep using this version.") : ({
                checking: screen.t("GameSir prüft auf GitHub, ob eine neue Version verfügbar ist.",
                                   "GameSir is checking GitHub for a new version."),
                downloading: screen.t("Die App lädt das Update von GitHub. Ein Treiberupdate bestätigst du danach im Systemdialog.",
                                      "The app is downloading the update from GitHub. Confirm any driver update in the system prompt afterwards."),
                verifying: screen.t("Die App vergleicht den Download mit den signierten Angaben.",
                                    "The app is checking the download against the signed release information."),
                starting: screen.t("Die neue Version prüft anschließend den installierten Treiber.",
                                   "The new version will check the installed driver."),
                failed: screen.t("Deine App bleibt unverändert. Versuche es später erneut.",
                                 "You can keep using this version. Try again later."),
                current: screen.t("Auf GitHub ist keine neuere App verfügbar.", "No newer app is available on GitHub."),
                offline: screen.t("Die App konnte das Update auf GitHub nicht prüfen. Du kannst sie weiterverwenden.",
                                  "The app could not check for updates on GitHub. You can keep using it.")
            })[screen.phase] || ""
        }
        ActionButton {
            objectName: "desktopSkipUpdate"
            Layout.alignment: Qt.AlignHCenter
            visible: screen.info.canSkip
            enabled: visible
            primary: screen.finished
            text: screen.finished ? screen.t("Weiter", "Continue")
                : screen.phase === "checking" ? screen.t("Überspringen", "Skip")
                : screen.t("Abbrechen", "Cancel")
            onClicked: screen.skip()
        }
    }
}
