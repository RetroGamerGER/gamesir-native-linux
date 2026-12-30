// SPDX-License-Identifier: GPL-2.0-only
pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Rectangle {
    id: screen
    required property bool nativeMode
    required property var api
    property var editor: null
    readonly property string prefix: nativeMode ? "compact" : "eight"
    objectName: prefix + "Dashboard"
    readonly property var info: api.view
    readonly property var profile: nativeMode ? api.profiles.view : ({})
    readonly property var config: nativeMode ? profile.settings : info.settings || ({})
    readonly property bool de: nativeMode ? desktopModel.language === "de" : info.de
    readonly property bool live: info.connected
    readonly property bool working: info.busy || (nativeMode && (info.blocked || profile.busy))
    readonly property bool editable: nativeMode ? profile.dashboardSave
        : live && info.canSave && !working && !info.shift && config.profile > 0 && config.profile <= 4
    readonly property bool physicalProfile: nativeMode && profile.bank > 0 && profile.current !== profile.bank
    readonly property bool restricted: nativeMode && (info.checkOnly || info.unknownOnly || info.paused)
    readonly property bool direct: !nativeMode && !!info.directMode
    readonly property bool showProfiles: !nativeMode ? !direct : live && !restricted && profile.kind === "native"
    readonly property bool showTiles: !nativeMode ? !direct : (live || info.canCalibrate) && !restricted
    readonly property var ratesHz: nativeMode ? [250, 500, 1000] : [250, 500, 1000, 2000, 4000, 8000]
    readonly property bool small: width < 720
    readonly property bool tiny: width < 520
    readonly property int inset: tiny ? 12 : small ? 16 : 24
    readonly property int gap: tiny ? 8 : 10
    readonly property bool light: Qt.styleHints.colorScheme === Qt.ColorScheme.Light
    readonly property color ink: light ? "#19232b" : "#f0f3f5"
    readonly property color muted: light ? "#586674" : "#b1bdc6"
    readonly property color edge: light ? "#dce2e6" : "#333b43"
    readonly property color flat: light ? "#ffffff" : "#1d2227"
    readonly property color control: light ? "#f7f9fa" : "#242a30"
    readonly property color faint: light ? "#edf7f3" : "#1b2c2a"
    readonly property color accent: light ? "#08695b" : "#7de1c0"
    readonly property color alert: light ? "#975320" : "#ffca84"
    readonly property color onAccent: light ? "#ffffff" : "#102e29"
    readonly property bool identified: nativeMode ? !info.unknownOnly : direct ? !!info.verifiedHid
        : ["wired", "receiver", "preview"].includes(info.kind)
    readonly property string device: nativeMode ? (info.unknownOnly ? "GameSir USB" : "GameSir G7 Pro")
        : info.kind === "multiple" ? t("Mehrere Geräte", "Multiple devices")
        : info.kind === "idle" ? t("USB-Empfänger", "USB receiver")
        : identified ? "GameSir G7 Pro 8K" : "GameSir USB"
    color: light ? "#f7f9fa" : "#15191d"
    implicitHeight: foot.y + foot.height

    function t(german, english) { return de ? german : english }

    function tileEnabled(key) {
        if (working) return false
        if (nativeMode) return profile.availableSections.includes(key)
        if (!editor) return false
        if (key === "gyro" && editor.canGyro) return true
        return key === "vibration" ? editor.canPulse : editable && editor.supported(key)
    }
    function subtitle(key) {
        const fields = nativeMode && profile.profileSections.includes(key)
        switch (key) {
        case "sticks":
            if (nativeMode && !fields) return info.canCalibrate ? t("Kalibrieren", "Calibrate") : t("Eingaben testen", "Test inputs")
            return nativeMode && info.canCalibrate ? t("Kurven & Kalibrierung", "Curves & calibration")
                                                    : t("Auflösung & Kurven", "Resolution & curves")
        case "triggers":
            return nativeMode && !fields ? t("Eingaben testen", "Test inputs") : t("Totzonen & Kurven", "Deadzones & curves")
        case "paddles":
            return nativeMode ? (fields ? t("Controller & PC", "Controller & PC") : t("PC-Belegung", "PC mapping"))
                              : "L4 · R4 · L5 · R5"
        case "vibration":
            if (nativeMode && !fields) return t("Motoren testen", "Test motors")
            if (!nativeMode && (!editable || !editor || !editor.supported(key))) return t("Griffe testen", "Test grips")
            return nativeMode && !info.canVibrate ? t("Stärke", "Intensity") : t("Stärke & Test", "Intensity & test")
        case "dock": return fields ? t("Licht & Ruhezeit", "Light & sleep") : t("Nicht verfügbar", "Unavailable")
        case "light": return t("Ring & Dock", "Ring & dock")
        case "gyro":
            if (!nativeMode) {
                if (!editor || !editor.canGyro) return t("Auf Stick legen", "Map to stick")
                return editable && editor.supported(key) ? t("Ziel & Test", "Target & test") : t("Bewegungstest", "Motion test")
            }
            return fields ? t("Ziel & Test", "Target & test") : t("Bewegungstest", "Motion test")
        }
        return ""
    }
    function message() {
        if (!nativeMode) return [info.message, info.hint, info.motionHint].filter(Boolean).join("  ")
        if (restricted || !live || profile.kind !== "native") return info.hint
        if (profile.problem) return [profile.hint, info.hint].filter(Boolean).join("  ")
        if (physicalProfile) return t("Profil %1 bearbeiten · Profil %2 aktiv", "Editing profile %1 · Profile %2 active")
            .arg(profile.bank).arg(profile.current)
        return info.hint || profile.status
    }

    component Copy8: Text {
        font.family: "Adwaita Sans"
        color: screen.ink
        font.pixelSize: 13
        textFormat: Text.PlainText
    }
    component Card8: Rectangle {
        color: screen.flat
        border.color: screen.edge
        radius: 14
    }
    component Action8: Button {
        id: action
        property bool highlight: false
        property bool selected: false
        property string symbol: ""
        readonly property color fg: highlight ? screen.onAccent : selected ? screen.accent : screen.ink
        padding: 0
        implicitWidth: row.implicitWidth + 20
        implicitHeight: 34
        hoverEnabled: true
        activeFocusOnTab: true
        opacity: enabled ? 1 : 0.46
        Keys.onEnterPressed: clicked()
        Keys.onReturnPressed: clicked()
        contentItem: Item {
            Row {
                id: row
                anchors.centerIn: parent
                spacing: 6
                DesktopGlyph {
                    visible: !!action.symbol
                    anchors.verticalCenter: parent.verticalCenter
                    width: 16; ink: action.fg; kind: action.symbol
                }
                Copy8 {
                    text: action.text
                    color: action.fg
                    font.weight: Font.DemiBold
                    font.pixelSize: screen.tiny ? 12 : 13
                }
            }
        }
        background: Rectangle {
            radius: 8
            color: action.highlight ? screen.accent : action.selected || action.down ? screen.faint : screen.control
            border.width: action.activeFocus ? 2 : 1
            border.color: action.activeFocus && action.highlight ? screen.ink
                : action.hovered || action.activeFocus || action.selected || action.highlight ? screen.accent : screen.edge
        }
    }

    Rectangle {
        id: toolbar
        width: parent.width; height: 46
        color: screen.light ? "#fcfdfe" : "#1a1f24"
        Rectangle { width: parent.width; height: 1; y: parent.height - 1; color: screen.edge }
        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: screen.tiny ? 10 : 18
            anchors.rightMargin: anchors.leftMargin
            spacing: screen.tiny ? 6 : 10
            DesktopGlyph {
                kind: "logo"; ink: screen.accent
                Layout.preferredWidth: 24; Layout.preferredHeight: 24
            }
            Copy8 {
                text: screen.t("GameSir für Linux", "GameSir for Linux")
                font.weight: Font.DemiBold
                font.pixelSize: screen.tiny ? 12 : 13
            }
            Rectangle {
                implicitWidth: badge.implicitWidth + 12; implicitHeight: 20
                color: "transparent"; border.color: screen.edge; radius: 4
                Copy8 {
                    id: badge
                    objectName: screen.prefix + "Stage"
                    anchors.centerIn: parent
                    text: desktopModel.releaseStage
                    color: screen.muted; font.pixelSize: 10
                    font.weight: Font.DemiBold; font.letterSpacing: 0.7
                }
            }
            Item { Layout.fillWidth: true }
            Copy8 {
                visible: !screen.tiny
                text: screen.nativeMode ? screen.info.appVersion : screen.info.version
                font.pixelSize: 12; color: screen.muted
            }
            Action8 {
                objectName: screen.prefix + "De"
                text: "DE"; Accessible.name: "Deutsch"
                implicitWidth: 34; implicitHeight: 28
                selected: screen.de
                onClicked: (screen.nativeMode ? desktopModel : screen.api).setLanguage("de")
            }
            Action8 {
                objectName: screen.prefix + "En"
                text: "EN"; Accessible.name: "English"
                implicitWidth: 34; implicitHeight: 28
                selected: !screen.de
                onClicked: (screen.nativeMode ? desktopModel : screen.api).setLanguage("en")
            }
        }
    }

    Column {
        id: body
        x: screen.inset; y: toolbar.height + 14
        width: screen.width - 2 * x
        spacing: screen.gap
        Grid {
            columns: screen.small ? 1 : 2
            spacing: screen.gap
            Card8 {
                id: hero
                width: screen.small ? body.width : body.width - instruments.width - screen.gap
                height: screen.small ? Math.max(164, headline.height + 24) : Math.max(190, headline.height + 20)
                clip: true
                gradient: Gradient {
                    orientation: Gradient.Horizontal
                    GradientStop { position: 0; color: screen.faint }
                    GradientStop { position: 1; color: screen.light ? "#d5eee4" : "#24483e" }
                }
                Repeater {
                    model: 6
                    Rectangle {
                        required property int index
                        width: 54 + index * 56; height: width; radius: width / 2
                        x: hero.width * 0.78 - radius; y: hero.height / 2 - radius
                        color: "transparent"; border.color: screen.accent; opacity: 0.08
                    }
                }
                DesktopGlyph {
                    visible: !screen.identified
                    anchors.verticalCenter: parent.verticalCenter
                    width: Math.min(74, parent.width * 0.18)
                    x: parent.width * 0.76 - width / 2
                    kind: "usb"; ink: screen.accent
                    sourceSize: Qt.size(192, 192)
                }
                DesktopPad {
                    visible: screen.identified
                    anchors.verticalCenter: parent.verticalCenter
                    width: parent.width * 0.42; height: parent.height * 0.83
                    x: parent.width * 0.55
                    lx: screen.live ? screen.info.lx : 0; ly: screen.live ? screen.info.ly : 0
                    rx: screen.live ? screen.info.rx : 0; ry: screen.live ? screen.info.ry : 0
                }
                Column {
                    id: headline
                    x: screen.tiny ? 13 : 20
                    width: hero.width * 0.56 - x
                    spacing: 6
                    anchors.verticalCenter: parent.verticalCenter
                    Row {
                        spacing: 7
                        Rectangle {
                            width: 8; height: 8; radius: 4
                            anchors.verticalCenter: parent.verticalCenter
                            color: screen.live || screen.info.linuxMotion === true ? screen.accent : screen.alert
                        }
                        Copy8 {
                            objectName: screen.prefix + "Status"
                            width: headline.width - 15
                            text: screen.info.status
                            color: screen.live || screen.info.linuxMotion === true ? screen.accent : screen.alert
                            font.weight: Font.DemiBold
                            wrapMode: Text.Wrap
                        }
                    }
                    Copy8 {
                        objectName: screen.prefix + "Product"
                        width: parent.width
                        text: screen.device
                        font.pixelSize: 30; font.weight: Font.DemiBold
                        minimumPixelSize: 16; fontSizeMode: Text.HorizontalFit
                        font.letterSpacing: -0.75
                    }
                    Copy8 {
                        width: parent.width
                        readonly property string linkNameNative: screen.t("Funk", "2.4 GHz")
                        readonly property string linkName: screen.info.kind === "receiver" || screen.info.hidReceiver ? screen.t("Funk", "2.4 GHz")
                            : screen.info.kind === "wired" ? screen.t("Kabel", "Cable") : "USB"
                        objectName: screen.prefix + "ReceiverDetail"
                        visible: !!text
                        readonly property string edition: screen.nativeMode ? screen.info.edition : screen.info.name === "Black" ? screen.t("Schwarz", "Black")
                            : screen.info.name === "White" ? screen.t("Weiß", "White") : screen.info.name
                        text: screen.nativeMode
                            ? screen.info.receiverDetail || (screen.live ? [edition, linkNameNative, screen.info.pid ? "3537:" + screen.info.pid : ""].filter(Boolean).join(" · ") : "")
                            : [edition === "GameSir USB" ? "" : edition, linkName,
                               screen.info.pid ? "3537:" + screen.info.pid : ""].filter(Boolean).join(" · ")
                        color: screen.muted; font.pixelSize: 12; wrapMode: Text.Wrap
                    }
                    Copy8 {
                        objectName: screen.prefix + "Firmware"
                        visible: !!text
                        width: parent.width
                        text: screen.nativeMode || (!screen.live && !screen.direct) ? "" : screen.info.firmware || ""
                        color: screen.muted; font.pixelSize: 12; wrapMode: Text.Wrap
                    }
                    Copy8 {
                        objectName: screen.prefix + "Battery"
                        visible: screen.live && !screen.direct
                        width: parent.width
                        text: screen.t("Akku ", "Battery ") + (screen.info.battery < 0 ? "—" : screen.info.battery + " %")
                            + (screen.info.charging ? screen.t(" · lädt", " · charging") : "")
                        color: screen.info.battery >= 0 && screen.info.battery <= 15 ? screen.alert : screen.accent
                        font.weight: Font.DemiBold; wrapMode: Text.Wrap
                    }
                    Action8 {
                        objectName: "eightSetup"
                        visible: !screen.nativeMode && !screen.direct && !!screen.info.canSetup && (!screen.info.canRead || !!screen.info.needsAccess)
                        enabled: visible && !screen.working
                        highlight: true
                        text: screen.t("USB einrichten", "Set up USB")
                        onClicked: screen.editor.begin("phantom")
                    }
                    Action8 {
                        objectName: "eightConnect"
                        visible: !screen.nativeMode && !screen.live && !!screen.info.canGrant
                        enabled: visible && !screen.working
                        highlight: true
                        text: screen.t("Zugriff erlauben", "Allow access")
                        onClicked: screen.editor.begin("grant")
                    }
                }
            }
            LiveInstruments {
                id: instruments
                theme: screen; de: screen.de; prefix: screen.prefix
                width: screen.small ? body.width : Math.round(body.width * 0.374)
                height: screen.small ? 190 : hero.height
            }
        }

        LiveButtons {
            id: inputStrip
            width: body.width
            visible: !screen.nativeMode || screen.live
            theme: screen; prefix: screen.prefix
            AbstractButton {
                objectName: "compactInputs"
                visible: screen.nativeMode
                anchors.fill: parent
                activeFocusOnTab: true
                enabled: visible && screen.info.canTest && !screen.working
                hoverEnabled: true
                Accessible.name: screen.t("Eingaben testen", "Test inputs")
                ToolTip.visible: hovered && enabled
                ToolTip.delay: 500
                ToolTip.text: Accessible.name
                background: Rectangle {
                    color: "transparent"; radius: 14
                    border.color: parent.activeFocus || parent.hovered ? screen.accent : "transparent"
                }
                onClicked: screen.api.action("inputs")
            }
        }

        Grid {
            visible: screen.showProfiles
            columns: screen.small ? 1 : 2
            spacing: screen.gap
            Card8 {
                width: screen.small ? body.width : Math.round(body.width * 0.34)
                height: 70
                Column {
                    anchors.centerIn: parent
                    width: parent.width - 24; spacing: 6
                    Copy8 {
                        objectName: screen.prefix + "ProfileLabel"
                        text: !screen.nativeMode && screen.info.shift ? screen.t("Shift aktiv", "Shift active")
                            : screen.physicalProfile ? screen.t("Profil bearbeiten", "Edit profile")
                            : screen.t("Aktives Profil", "Active profile")
                        font.weight: Font.DemiBold
                    }
                    Row {
                        id: profiles
                        spacing: 5
                        Repeater {
                            model: 4
                            Action8 {
                                required property int index
                                objectName: screen.prefix + "Profile" + (index + 1)
                                width: Math.floor((profiles.parent.width - 15) / 4)
                                height: 29
                                text: String(index + 1)
                                selected: (screen.nativeMode ? screen.profile.bank : screen.config.profile) === index + 1
                                enabled: !screen.working && (screen.nativeMode ? screen.profile.dashboardRead : screen.editable)
                                ToolTip.visible: screen.nativeMode && hovered
                                ToolTip.text: screen.t("Profil zum Bearbeiten lesen. Wechseln mit der Profiltaste am Controller.",
                                                       "Read profile for editing. Switch with the profile button on the controller.")
                                Accessible.name: screen.t("Profil ", "Profile ") + text
                                onClicked: {
                                    if (screen.nativeMode) screen.api.openSection("bank", index + 1)
                                    else if (!selected) screen.editor.begin("profile", index + 1)
                                }
                            }
                        }
                    }
                }
            }
            Card8 {
                width: screen.small ? body.width : body.width - Math.round(body.width * 0.34) - screen.gap
                height: 70
                Column {
                    anchors.centerIn: parent
                    width: parent.width - 24; spacing: 6
                    Copy8 {
                        text: screen.t("Abfragerate in Hz", "Polling rate in Hz")
                        font.weight: Font.DemiBold
                    }
                    Row {
                        id: rates
                        spacing: 4
                        Repeater {
                            model: screen.ratesHz
                            Action8 {
                                required property int modelData
                                objectName: screen.prefix + "Rate" + modelData
                                width: Math.floor((rates.parent.width - (screen.ratesHz.length - 1) * 4) / screen.ratesHz.length)
                                height: 29
                                text: String(modelData)
                                selected: screen.config.rate === modelData
                                enabled: screen.editable && screen.config.rate > 0
                                Accessible.name: text + " Hz"
                                onClicked: if (!selected) {
                                    if (screen.nativeMode) screen.api.openSection("rate", modelData)
                                    else screen.editor.begin("rate", modelData)
                                }
                            }
                        }
                    }
                }
            }
        }

        Card8 {
            id: directMotion
            objectName: "eightDirectMotion"
            visible: screen.direct && screen.live && !!screen.info.canGyro
            width: body.width
            height: directBody.implicitHeight + 24
            GridLayout {
                id: directBody
                columns: screen.tiny ? 1 : 2
                anchors.centerIn: parent
                width: parent.width - 30
                rowSpacing: 10
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 5
                    Copy8 {
                        text: screen.t("Gyro · Linux-Sensor", "Gyro · Linux sensor")
                        font.weight: Font.DemiBold
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 4
                        Repeater {
                            model: ["X", "Y", "Z"]
                            Copy8 {
                                required property int index
                                required property string modelData
                                objectName: "eightDirect" + modelData
                                Layout.fillWidth: true
                                Layout.preferredWidth: 1
                                minimumPixelSize: 10; fontSizeMode: Text.HorizontalFit
                                color: screen.accent
                                text: modelData + "  " + (screen.direct && screen.info.gyro?.length === 3
                                    ? screen.info.gyro[index].toLocaleString(Qt.locale(screen.de ? "de" : "en"), "f", 1) + " °/s"
                                    : "—")
                            }
                        }
                    }
                }
                Action8 {
                    objectName: screen.direct ? "eightEditgyro" : ""
                    enabled: directMotion.visible && !screen.working && !!screen.editor && screen.editor.canGyro
                    text: screen.t("Gyro testen", "Test gyro")
                    symbol: "gyro"
                    highlight: true
                    Layout.fillWidth: screen.tiny
                    onClicked: screen.editor.begin("gyro")
                }
            }
        }

        Grid {
            id: configuration
            visible: screen.showTiles
            columns: screen.tiny ? 2 : screen.small ? 3 : 6
            spacing: screen.gap
            Repeater {
                model: screen.direct ? [] : ["sticks", "triggers", "paddles", "vibration", screen.nativeMode ? "dock" : "light", "gyro"]
                Button {
                    id: tile
                    required property string modelData
                    required property int index
                    objectName: screen.prefix + "Edit" + modelData
                    readonly property string heading: screen.nativeMode
                        ? ["Sticks", screen.t("Trigger", "Triggers"), screen.t("Zusatztasten", "Extra buttons"),
                           "Vibration", screen.t("Ladestation", "Dock"), "Gyro"][index]
                        : screen.editor ? screen.editor.titleFor(modelData) : ""
                    height: 78
                    width: Math.floor((body.width - (configuration.columns - 1) * configuration.spacing) / configuration.columns)
                    enabled: screen.tileEnabled(modelData)
                    opacity: enabled ? 1 : 0.55
                    hoverEnabled: true
                    Accessible.name: heading
                    Keys.onReturnPressed: clicked()
                    Keys.onEnterPressed: clicked()
                    onClicked: {
                        if (screen.nativeMode) screen.api.openSection(modelData, 0)
                        else screen.editor.begin(modelData)
                    }
                    background: Card8 {
                        border.color: tile.hovered || tile.activeFocus ? screen.accent : screen.edge
                        border.width: tile.activeFocus ? 2 : 1
                        color: tile.down ? screen.faint : screen.flat
                    }
                    contentItem: Column {
                        spacing: 4
                        topPadding: 5
                        DesktopGlyph {
                            anchors.horizontalCenter: parent.horizontalCenter
                            kind: ["target", "keys", "paddles", "wave", "logo", "gyro"][tile.index]
                            ink: screen.accent; width: 19
                        }
                        Copy8 {
                            width: parent.width; horizontalAlignment: Text.AlignHCenter
                            text: tile.heading
                            font.weight: Font.DemiBold
                            minimumPixelSize: 11; fontSizeMode: Text.HorizontalFit
                        }
                        Copy8 {
                            width: parent.width; horizontalAlignment: Text.AlignHCenter
                            text: screen.subtitle(tile.modelData)
                            color: screen.muted; font.pixelSize: 12
                            minimumPixelSize: 10; fontSizeMode: Text.HorizontalFit
                        }
                    }
                }
            }
        }

        Row {
            spacing: 8
            width: body.width
            visible: !!hint.text || (screen.nativeMode && screen.info.feedback)
            Copy8 {
                id: hint
                objectName: screen.prefix + "Hint"
                text: screen.message()
                visible: !!text
                width: body.width - (feedback.visible ? feedback.width + 8 : 0)
                color: screen.nativeMode
                    ? screen.profile.problem || screen.info.managerPhase === "blocked" ? screen.alert
                      : screen.info.hint ? screen.muted : screen.accent
                    : screen.info.message ? screen.accent : screen.muted
                wrapMode: Text.Wrap
            }
            Action8 {
                id: feedback
                objectName: "compactFeedback"
                visible: screen.nativeMode && screen.info.feedback
                enabled: !screen.working
                selected: true
                text: screen.t("GitHub öffnen ↗", "Open GitHub ↗")
                Accessible.description: hint.text
                implicitHeight: 29
                onClicked: screen.api.openFeedback()
            }
        }
    }

    Rectangle {
        id: foot
        width: parent.width
        height: footerControls.height + 24
        y: Math.max(screen.Window.height - height, body.y + body.height + 12)
        color: screen.flat
        Rectangle { width: parent.width; height: 1; color: screen.edge }
        Flow {
            id: footerControls
            x: screen.inset; y: 12
            width: body.width; spacing: 6
            enabled: !screen.working
            Action8 {
                objectName: "compactRecover"
                visible: screen.nativeMode && screen.info.canRecover
                symbol: "refresh"; highlight: true
                text: screen.t("GameSir wieder verbinden", "Reconnect GameSir")
                onClicked: screen.api.action("recover")
            }
            Action8 {
                objectName: "compactCheckStatus"
                visible: screen.nativeMode && screen.info.checkOnly
                symbol: "scan"
                text: screen.t("Status prüfen", "Check status")
                onClicked: desktopModel.refresh()
            }
            Action8 {
                objectName: "compactResume"
                visible: screen.nativeMode && !screen.info.checkOnly && (screen.info.paused
                    || !screen.info.managerPhase && !screen.live && screen.info.canPause)
                enabled: visible && screen.info.canPause
                text: screen.t("Fortsetzen", "Resume")
                symbol: "play"; highlight: true
                onClicked: screen.api.action("resume")
            }
            Action8 {
                objectName: "g7Settings"
                visible: screen.nativeMode && screen.info.wiredConfig
                enabled: visible && screen.info.canSettings
                text: screen.t("Controller-Einstellungen", "Controller settings")
                symbol: "sliders"
                onClicked: screen.api.action("settings")
            }
            Action8 {
                objectName: screen.prefix + "Reload"
                visible: screen.showProfiles
                text: screen.t("Neu lesen", "Reload")
                symbol: "refresh"
                enabled: screen.nativeMode ? screen.profile.dashboardRead :
                    !screen.working && screen.info.canRead && !screen.info.canGrant
                    && (["receiver","wired"].includes(screen.info.kind)
                        || (!screen.live && screen.info.kind === "preview"))
                onClicked: {
                    if (screen.nativeMode) screen.api.openSection("reload", 0)
                    else screen.api.reload()
                }
            }
            Action8 {
                objectName: "compactSteam"
                visible: screen.nativeMode && !screen.restricted
                symbol: "steam"; text: "Steam Input"
                selected: !!screen.info.steam
                enabled: !!screen.info.canSteam
                Accessible.checkable: true; Accessible.checked: selected
                ToolTip.visible: hovered
                ToolTip.text: selected ? screen.t("Steam Input ausschalten", "Turn Steam Input off")
                    : screen.t("Steam Input einschalten", "Turn Steam Input on")
                onClicked: screen.api.action("steam")
            }
            Action8 {
                objectName: "compactGamescope"
                visible: screen.nativeMode && !screen.restricted
                symbol: "screen"; text: "Gamescope"
                selected: !!screen.info.gamescope
                enabled: !!screen.info.canGamescope
                Accessible.checkable: true; Accessible.checked: selected
                ToolTip.visible: hovered
                ToolTip.text: selected ? screen.t("Gamescope ausschalten", "Turn Gamescope off")
                    : screen.t("Gamescope einschalten", "Turn Gamescope on")
                onClicked: screen.api.action("gamescope")
            }
            Action8 {
                objectName: screen.prefix + "Updates"
                text: screen.t("Updates prüfen", "Check for updates")
                onClicked: {
                    if (screen.nativeMode) screen.api.action("updates")
                    else screen.api.updates()
                }
            }
            Action8 {
                objectName: screen.nativeMode ? "compactCopyDiagnostics" : "eightDiagnostics"
                visible: screen.nativeMode ? screen.info.canCopy && !screen.info.wiredConfig : !!screen.info.pid
                text: copied.running ? screen.t("Kopiert", "Copied") : screen.t("Diagnose kopieren", "Copy diagnostics")
                onClicked: {
                    if (screen.nativeMode) {
                        if (screen.api.copyDiagnostics()) copied.restart()
                    } else screen.api.copyDiagnostics()
                }
                onVisibleChanged: if (!visible) copied.stop()
                Timer { id: copied; interval: 2200 }
            }
            Action8 {
                objectName: "compactManage"
                visible: screen.nativeMode
                symbol: "wrench"
                text: screen.t("Treiber verwalten", "Manage driver")
                onClicked: driverPanel.item.open()
            }
            Action8 {
                objectName: "eightSetupFooter"
                visible: !screen.nativeMode && !!screen.info.canSetup && (screen.direct || !!screen.info.canRead && !screen.info.needsAccess)
                enabled: visible && !screen.working
                text: screen.direct ? screen.t("XInput einrichten", "Set up XInput") : screen.t("USB einrichten", "Set up USB")
                onClicked: screen.editor.begin("phantom")
            }
            Action8 {
                objectName: "eightRevoke"
                visible: !screen.nativeMode && screen.info.canRevoke === true
                text: screen.t("Zugriff entfernen", "Remove access")
                onClicked: screen.editor.begin("revoke")
            }
            Action8 {
                objectName: "eightSwitch"
                visible: !screen.nativeMode && screen.info.canSwitch
                highlight: screen.direct && !!screen.info.hidReceiver && screen.info.kind === "fallback"
                text: screen.t("Treiber & G7 Pro", "Driver & G7 Pro")
                onClicked: screen.api.switchDevice()
            }
        }
    }

    Loader {
        id: driverPanel
        active: screen.nativeMode
        sourceComponent: Popup {
            id: manager
            objectName: "compactDriverPanel"
            modal: true; focus: true
            anchors.centerIn: Overlay.overlay
            padding: 18
            width: Math.min(458, Overlay.overlay.width - 24)
            height: Math.min(content.implicitHeight + 36, Overlay.overlay.height - 24)
            closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside
            background: Card8 {}
            contentItem: ScrollView {
                id: driverScroll
                contentWidth: availableWidth
                clip: true
                ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
                ColumnLayout {
                    id: content
                    width: driverScroll.availableWidth
                    spacing: 10
                    Copy8 {
                        objectName: "compactDriverState"
                        font.pixelSize: 18; font.weight: Font.DemiBold
                        Layout.fillWidth: true; wrapMode: Text.Wrap
                        text: screen.info.managerPhase === "blocked" ? screen.t("Empfänger gesperrt", "Receiver locked")
                            : screen.info.paused ? screen.t("Treiber pausiert", "Driver paused")
                            : screen.info.checkOnly || ["repair", "newer"].includes(desktopModel.view.state)
                              ? screen.t("Treiber installiert", "Driver installed") : screen.t("Treiber aktiv", "Driver active")
                    }
                    Copy8 {
                        text: screen.info.distro + "  ·  " + screen.info.installed
                        color: screen.muted
                    }
                    Copy8 {
                        Layout.fillWidth: true; wrapMode: Text.Wrap
                        visible: !!text
                        text: screen.info.hint
                        color: screen.muted
                    }
                    Action8 {
                        objectName: "compactPause"
                        Layout.fillWidth: true
                        visible: !screen.info.checkOnly
                        symbol: screen.info.paused ? "play" : "pause"
                        text: screen.info.paused ? screen.t("Fortsetzen", "Resume") : screen.t("Pausieren", "Pause")
                        enabled: screen.info.canPause && !screen.working
                        onClicked: {
                            manager.close()
                            screen.api.action(screen.info.paused ? "resume" : "pause")
                        }
                    }
                    Action8 {
                        objectName: "compactRepair"
                        Layout.fillWidth: true
                        symbol: "wrench"; text: screen.t("Reparieren", "Repair")
                        enabled: !screen.working && !screen.info.checkOnly && desktopModel.view.canRepair && !desktopModel.view.busy
                        onClicked: {
                            manager.close()
                            desktopModel.request("repair")
                        }
                    }
                    Action8 {
                        objectName: "compactRemove"
                        Layout.fillWidth: true
                        symbol: "delete"; text: screen.t("Deinstallieren", "Uninstall")
                        enabled: !screen.working && !screen.info.checkOnly && desktopModel.view.canRemove && !desktopModel.view.busy
                        onClicked: {
                            manager.close()
                            desktopModel.request("remove")
                        }
                    }
                    Action8 {
                        objectName: "compactCloseManager"
                        Layout.fillWidth: true
                        text: screen.t("Schließen", "Close")
                        onClicked: manager.close()
                    }
                }
            }
        }
    }
}
