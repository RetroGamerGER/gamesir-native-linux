// SPDX-License-Identifier: GPL-2.0-only
import QtQuick

// Local vector paths at the scale and colour of the surrounding control.
Image {
    id: glyph
    required property string kind
    required property color ink
    width: 22
    height: width
    Accessible.ignored: true
    sourceSize: Qt.size(66, 66)
    source: kind ? "data:image/svg+xml," + encodeURIComponent(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="'
        + ink + '" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round">'
        + paths(kind) + '</svg>') : ""

    function paths(key) {
        switch (key) {
        case "logo":
            return '<path d="M7.4 5.2c-2.5 0-3.6 1.5-4.1 3.8l-1.6 7.4c-.5 2.4 1.8 3.5 3.5 2.1l3.3-3.2h7l3.3 3.2c1.7 1.4 4 .3 3.5-2.1L20.7 9c-.5-2.3-1.6-3.8-4.1-3.8z"/><path d="M5.5 10.1h4.4m-2.2-2.2v4.4m7.2-1.2h.1m2.8-2.2h.1" stroke-width="2.1"/>'
        case "radio":
            return '<path d="M3 9a14 14 0 0 1 18 0M6 12.5a9.5 9.5 0 0 1 12 0m-9 3.2q3-2.6 6 0"/><circle cx="12" cy="19" r="1" fill="' + ink + '"/>'
        case "usb":
            return '<rect x="5" y="9" width="14" height="13" rx="3"/><path d="M7 9V2h10v7m-7-4v1m4-1v1m-5 9h6"/>'
        case "chevron":
            return '<path d="m9 6 6 6-6 6"/>'
        case "sliders":
            return '<path d="M3 5h3m5 0h10M3 12h10m5 0h3M3 19h5m5 0h8"/><circle cx="8.5" cy="5" r="2.5"/><circle cx="15.5" cy="12" r="2.5"/><circle cx="10.5" cy="19" r="2.5"/>'
        case "target":
            return '<circle cx="12" cy="12" r="8.2"/><circle cx="12" cy="12" r="3.2"/><path d="M12 1v5m0 12v5M1 12h5m12 0h5"/>'
        case "keys":
            return '<circle cx="12" cy="4.9" r="3.1"/><circle cx="4.9" cy="12" r="3.1"/><circle cx="19.1" cy="12" r="3.1"/><circle cx="12" cy="19.1" r="3.1"/>'
        case "paddles":
            return '<path d="M5 3H3.5a1 1 0 0 0-1 1v2.7c0 3.6.9 6.7 3.1 10.1l2.4 3.6c.8 1.2 2.5.7 2.2-.8L8.7 6.5C8.5 4 7.5 3 5 3Zm14 0h1.5a1 1 0 0 1 1 1v2.7c0 3.6-.9 6.7-3.1 10.1L16 20.4c-.8 1.2-2.5.7-2.2-.8l1.5-13.1C15.5 4 16.5 3 19 3Z"/><path d="M3.3 9.9H9m6 0h5.7"/>'
        case "wave":
            return '<path d="M2 10v4m4-8v12m4-15v18m4-13v8m4-11v14m4-9v4"/>'
        case "gyro":
            return '<ellipse cx="12" cy="12" rx="10" ry="4.4" transform="rotate(-32 12 12)"/><ellipse cx="12" cy="12" rx="10" ry="4.4" transform="rotate(58 12 12)"/><circle cx="12" cy="12" r="1" fill="' + ink + '"/>'
        case "steam":
            return '<circle cx="16.3" cy="7.9" r="5.1"/><circle cx="16.3" cy="7.9" r="2.4"/><path d="M11.5 6.6 7.3 13m10-.1-6.2 4.4M6.5 13.2A3.9 3.9 0 1 1 4.4 19M2 13.1l6.6 2.4a1.8 1.8 0 1 1-1.3 3.3L2 16.7"/>'
        case "screen":
            return '<rect x="2" y="3" width="20" height="14.5" rx="2.5"/><path d="M8 21h8m-4-3v3M5.8 9.6V7h3m9.4 4v2.7h-3"/>'
        case "tick":
            return '<circle cx="12" cy="12" r="9.3"/><path d="m7.8 12.1 2.8 2.9 5.7-6.1"/>'
        case "pause":
            return '<path d="M8.2 5v14m7.6-14v14" stroke-width="3.1"/>'
        case "refresh":
            return '<path d="M20 9A8.3 8.3 0 0 0 5 7m15-3v5h-5m-11 6a8.3 8.3 0 0 0 15 2M4 20v-5h5"/>'
        case "wrench":
            return '<path d="M20.9 6.2 17 10.1 13.9 7l3.9-3.9a6 6 0 0 0-7.9 7.4l-7 7a2.6 2.6 0 0 0 3.6 3.6l7-7a6 6 0 0 0 7.4-7.9Z"/>'
        case "delete":
            return '<path d="M3.5 6H21M9 5V2.8h6V5M5.5 6l1 13a2 2 0 0 0 2 2h7a2 2 0 0 0 2-2l1-13M10 10v7m4-7v7"/>'
        case "lock":
            return '<rect x="4" y="10" width="16" height="12" rx="3"/><path d="M7 10V7a5 5 0 0 1 10 0v3m-5 5v2"/>'
        case "down":
            return '<path d="M12 3v12m-5-5 5 5 5-5m-14 6v3q0 2 2 2h14q2 0 2-2v-3"/>'
        case "scan":
            return '<path d="M3 8V5q0-2 2-2h3m8 0h3q2 0 2 2v3M3 16v3q0 2 2 2h3m8 0h3q2 0 2-2v-3M8 12l3 3 5-6"/>'
        case "play":
            return '<path d="M6 3L20 12 6 21Z"/>'
        default:
            return ""
        }
    }
}
