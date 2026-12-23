// SPDX-License-Identifier: GPL-2.0-only
pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts

Item {
    id: welcome
    required property var theme
    readonly property bool de: theme.de
    readonly property bool updating: theme.setup.upgrading
    readonly property bool scheduled: theme.setup.state === "scheduled"
    readonly property string distro: theme.info.distro
    readonly property string step: theme.setup.step || "authorizing"
    readonly property int stage: scheduled ? 3 : theme.setup.state === "checking" ? 0 : step === "authorizing" ? 1 :
        (step === "activating" || step === "verifying") ? 3 : 2
    implicitHeight: content.implicitHeight + 2 * theme.inset

    component Description: Text {
        color: welcome.theme.muted
        font.family: "Adwaita Sans"
        font.pixelSize: welcome.theme.phone ? 13 : 14
        textFormat: Text.PlainText
        wrapMode: Text.WordWrap
        horizontalAlignment: Text.AlignHCenter
        lineHeight: 1.25
    }
    component Step: Item {
        id: row
        required property int number
        required property string label
        required property string icon
        readonly property bool current: welcome.stage === number
        readonly property bool future: welcome.stage < number
        width: parent.width
        height: Math.max(53, description.implicitHeight + 18)
        Rectangle {
            visible: row.number > 0
            width: parent.width; height: 1
            color: welcome.theme.edge
        }
        RowLayout {
            anchors.fill: parent
            spacing: welcome.theme.phone ? 9 : 13
            DesktopGlyph {
                kind: row.number < welcome.stage ? "tick" : row.icon
                ink: row.number < welcome.stage ? welcome.theme.ok : description.color
                Layout.preferredWidth: 20; Layout.preferredHeight: 20
            }
            Description {
                id: description
                objectName: "compactStep" + row.number
                Layout.fillWidth: true
                text: row.label
                horizontalAlignment: Text.AlignLeft
                font.weight: Font.Medium
                color: row.current ? welcome.theme.accent : row.future ? welcome.theme.muted : welcome.theme.ink
            }
            Description {
                visible: row.number === 0
                text: welcome.distro
                font.pixelSize: 12
            }
        }
    }

    Column {
        id: content
        width: Math.min(570, parent.width - 2 * welcome.theme.inset)
        anchors.centerIn: parent
        spacing: 14
        Rectangle {
            width: 58; height: width; radius: 18
            anchors.horizontalCenter: parent.horizontalCenter
            color: welcome.theme.light ? "#e0f3eb" : "#1c3c36"
            DesktopGlyph {
                anchors.centerIn: parent
                width: 30
                kind: welcome.scheduled ? "tick" : welcome.stage === 1 ? "lock" : welcome.stage === 2 ? "down" : "scan"
                ink: welcome.theme.accent
            }
        }
        Description {
            width: parent.width
            objectName: "compactSetupTitle"
            text: welcome.scheduled ? welcome.theme.setup.title
                : welcome.updating ? (welcome.de ? "Treiber aktualisieren" : "Update driver")
                : welcome.stage === 0 ? "GameSir G7 Pro"
                : (welcome.de ? "GameSir G7 Pro einrichten" : "Set up GameSir G7 Pro")
            color: welcome.theme.ink
            font.pixelSize: Math.min(29, Math.max(22, Math.round(welcome.width * 0.031)))
            font.weight: Font.DemiBold
            font.letterSpacing: -0.75
            lineHeight: 1
        }
        Description {
            objectName: "compactInstallationStatus"
            width: Math.min(parent.width, 450)
            anchors.horizontalCenter: parent.horizontalCenter
            text: welcome.scheduled || welcome.stage === 0 ? welcome.theme.setup.body
                : welcome.updating && welcome.stage === 1 ? (welcome.de
                ? "Schließe Spiele, lass den USB-Empfänger eingesteckt und bestätige das Update im Passwortfenster von %1."
                : "Close games, leave the USB receiver plugged in and confirm the update in the %1 system prompt.").arg(welcome.distro)
                : welcome.stage === 1 ? (welcome.de
                ? "Gib dein Passwort im Systemdialog von %1 (Polkit) ein. Danach läuft die Einrichtung automatisch."
                : "Enter your password in the %1 system prompt (Polkit). Setup will continue automatically.").arg(welcome.distro)
                : welcome.step === "receiver_update" ? welcome.theme.setup.title + ". " + welcome.theme.setup.body
                : welcome.theme.setup.title + ". " + (welcome.de
                    ? "Lass die App bis zum Abschluss der Prüfung geöffnet."
                    : "Keep the app open until verification is complete.")
        }
        Rectangle {
            width: parent.width
            height: steps.implicitHeight + 6
            radius: 13
            color: welcome.theme.flat; border.color: welcome.theme.edge
            Column {
                id: steps
                width: parent.width - (welcome.theme.phone ? 26 : 38)
                anchors.centerIn: parent
                Step {
                    number: 0; icon: "scan"
                    label: welcome.stage === 0 ? welcome.theme.setup.title : (welcome.de ? "System geprüft" : "System checked")
                }
                Step {
                    number: 1; icon: "lock"
                    visible: welcome.stage > 0
                    label: welcome.scheduled ? welcome.theme.setup.facts[1].name + "  ·  " + welcome.theme.setup.fromVersion
                        : welcome.stage === 1 ? (welcome.de ? "Auf Systemfreigabe warten" : "Waiting for authorization")
                        : (welcome.de ? "Systemfreigabe erhalten" : "Authorization granted")
                }
                Step {
                    number: 2; icon: "down"
                    visible: welcome.stage > 0
                    label: welcome.scheduled ? welcome.theme.setup.facts[2].name + "  ·  " + welcome.theme.setup.toVersion
                        : welcome.updating ? welcome.theme.setup.fromVersion + "  →  " + welcome.theme.setup.toVersion
                        : welcome.de ? "Treiber und Zusatzfunktionen einrichten" : "Set up driver and additional features"
                }
                Step {
                    number: 3; icon: "scan"
                    visible: welcome.stage > 0 && !welcome.scheduled
                    label: welcome.updating ? (welcome.de ? "Aktualisierung prüfen" : "Verify the update")
                        : welcome.de ? "Treiber starten und Verbindung prüfen" : "Start driver and check connection"
                }
            }
        }
        Description {
            objectName: "compactInstallationNotice"
            visible: welcome.stage > 0
            width: parent.width
            font.pixelSize: 12
            text: welcome.scheduled ? welcome.theme.setup.note
                : welcome.theme.setup.note + "\n" + (welcome.updating ? (welcome.de
                ? "Ein Neustart kann nötig sein. Die App startet ihn nicht selbst und kalibriert keine Sticks."
                : "You may need to restart. The app will not reboot your computer or calibrate the sticks.")
                : welcome.de ? "Die App aktiviert den experimentellen Treiber. TMR-Kalibrierung und Vibrationstest sind für die Dragon’s Dogma 2 Edition deaktiviert."
                : "Setup enables the experimental driver. TMR calibration and vibration tests are disabled for the Dragon’s Dogma 2 Edition.")
        }
    }
}
