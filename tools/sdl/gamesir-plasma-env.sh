#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-only
# Optional session integration: source this before the desktop starts.
# No device access, Steam file edits or shell evaluation of
# mapping data. This hint also reaches other SDL applications in the session,
# using the native GameSir GUIDs. The 109c mapping is hardware-confirmed; the
# 105e GUID comes from saved native input metadata. The 106b candidate uses
# the button codes and USB version reported in issue #2. The Sunset BLVD
# candidate uses the 0924 receiver's observed USB version 0153 and the
# native gamepad name and layout. Its native SDL GUID needs a live check.
# Other receivers use a version-neutral candidate with the same button order
# as 106b/0924, including separate M and Share fields. This is especially
# important for 1004 which can also appear on the unrelated T4 Kaleid.
# SDL may also match other firmware versions; this is not a firmware-version
# or individual-device safety gate. Explicit crc:3545 restricts all added
# mappings to the native name CRC rather than matching a differently named xpad.
# Preserve any existing USB/evdev mapping for each supported PID independently,
# including a conflicting one with a different/zero name CRC or version.
# SDL normalizes CRC and has a
# version fallback, so exact GUID-string comparison would silently override
# some effective user mappings. This conservative guard does not parse fields;
# installation must report such conflicts instead of silently overriding them.
# A nonempty SDL_GAMECONTROLLERCONFIG_FILE disables this addition entirely:
# it may contain a user mapping that the session hint would otherwise override.
# Optional revision discovery reads only metadata and Steam mapping entries.

if [ "${GAMESIR_NATIVE_STEAM_DISABLE-}" != 1 ] &&
   [ -z "${SDL_GAMECONTROLLERCONFIG_FILE-}" ] &&
   ! command -v _gamesir_native_sdl_hint >/dev/null 2>&1 &&
   ! command -v _gamesir_native_sdl_table >/dev/null 2>&1 &&
   ! command -v _gamesir_native_sdl_extend >/dev/null 2>&1; then
    # Positional arguments are private to the function. $2 is a case pattern
    # from the static table below, never supplied by a user or device.
    _gamesir_native_sdl_hint() {
        case "
${SDL_GAMECONTROLLERCONFIG-}" in
            *"
0300"[[:xdigit:]][[:xdigit:]][[:xdigit:]][[:xdigit:]]"37350000"$2"0000"[[:xdigit:]][[:xdigit:]][[:xdigit:]][[:xdigit:]]"0000,"*)
                return 0 ;;
        esac
        SDL_GAMECONTROLLERCONFIG="${SDL_GAMECONTROLLERCONFIG:+${SDL_GAMECONTROLLERCONFIG}
}0300453537350000${1}0000${3}0000,GameSir G7 Pro,a:b0,b:b1,x:b2,y:b3,back:b6,guide:b8,start:b7,leftstick:b9,rightstick:b10,leftshoulder:b4,rightshoulder:b5,dpup:h0.1,dpdown:h0.4,dpleft:h0.8,dpright:h0.2,misc1:b16,${4}leftx:a0,lefty:a1,rightx:a3,righty:a4,lefttrigger:a2,righttrigger:a5,paddle1:b12,paddle2:b11,paddle3:b14,paddle4:b13,platform:Linux,crc:3545,"
    }
    _gamesir_native_sdl_table() {
        # Little-endian PID, case-insensitive pattern, little-endian version, M.
        _gamesir_native_sdl_hint 9c10 '9[cC]10' 5301 ''
        _gamesir_native_sdl_hint 5e10 '5[eE]10' 0706 ''
        _gamesir_native_sdl_hint 6b10 '6[bB]10' 5301 'misc2:b15,'
        _gamesir_native_sdl_hint 2409 '2409' 5301 'misc2:b15,'
        _gamesir_native_sdl_hint 0410 '0410' 0000 'misc2:b15,'
        _gamesir_native_sdl_hint bb10 '[bB][bB]10' 0000 'misc2:b15,'
        _gamesir_native_sdl_hint a810 '[aA]810' 0000 'misc2:b15,'
        _gamesir_native_sdl_hint 2609 '2609' 0000 'misc2:b15,'
        _gamesir_native_sdl_hint 3109 '3109' 0000 'misc2:b15,'
        _gamesir_native_sdl_hint 2f09 '2[fF]09' 0000 'misc2:b15,'
        _gamesir_native_sdl_hint e310 '[eE]310' 0000 'misc2:b15,'
        _gamesir_native_sdl_hint 2110 '2110' 0000 'misc2:b15,'
        _gamesir_native_sdl_hint 0c09 '0[cC]09' 0000 'misc2:b15,'
        _gamesir_native_sdl_hint f710 '[fF]710' 0000 'misc2:b15,'
        _gamesir_native_sdl_hint fa10 '[fF][aA]10' 0000 'misc2:b15,'
        _gamesir_native_sdl_hint c110 '[cC]110' 0000 'misc2:b15,'
        _gamesir_native_sdl_hint c310 '[cC]310' 0000 'misc2:b15,'
        _gamesir_native_sdl_hint 2009 '2009' 0000 'misc2:b15,'
        _gamesir_native_sdl_hint df10 '[dD][fF]10' 0000 'misc2:b15,'
        _gamesir_native_sdl_hint cc10 '[cC][cC]10' 0000 'misc2:b15,'
    }
    _gamesir_native_sdl_extend() {
        if [ -n "$1" ]; then
            SDL_GAMECONTROLLERCONFIG="${SDL_GAMECONTROLLERCONFIG:+${SDL_GAMECONTROLLERCONFIG}
}$1"
        fi
    }
    _gamesir_native_sdl_table
    export SDL_GAMECONTROLLERCONFIG
    # The isolated helper receives a clean copy of the static table on stdin.
    # Preserve the baseline if the optional metadata lookup is unavailable.
    if [ -n "${HOME-}" ] && [ -x /usr/bin/python3 ] &&
       [ -r /usr/share/gamesir-native-steam/revisions.py ]; then
        _gamesir_native_sdl_extend "$(
            ( SDL_GAMECONTROLLERCONFIG=; _gamesir_native_sdl_table; printf '%s\n' "$SDL_GAMECONTROLLERCONFIG" ) |
            /usr/bin/python3 -ISB /usr/share/gamesir-native-steam/revisions.py 2>/dev/null || :
        )"
    fi
    unset -f _gamesir_native_sdl_hint _gamesir_native_sdl_table _gamesir_native_sdl_extend
fi
