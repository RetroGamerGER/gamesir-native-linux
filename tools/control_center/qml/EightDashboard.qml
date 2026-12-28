// SPDX-License-Identifier: GPL-2.0-only
import QtQuick

ControllerDashboard {
    id: screen
    nativeMode: false
    api: eightModel
    editor: profileEditor
    EightEditor { id: profileEditor; dashboard: screen }
}
