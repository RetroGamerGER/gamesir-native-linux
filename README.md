# GameSir Native Linux

> ⚠️ **PRE-ALPHA — experimental software.** For experienced Linux users.
> Crashes, freezes and data loss are possible. Do not use on critical systems.

<details>
<summary>Read the full warning</summary>

⚠️ **WARNING: EXPERIMENTAL SOFTWARE**

This project is in a **PRE-ALPHA** development stage.

Intended exclusively for experienced Linux users and developers with a solid understanding of kernel modules, system recovery and debugging.

The driver is incomplete, has not undergone comprehensive hardware validation and may cause:

- Kernel crashes, freezes or boot failures
- USB/HID driver conflicts and device malfunctions
- Data loss or system instability
- Unexpected behavior after kernel updates

**DO NOT use on production-critical systems.**

Installation and use are entirely at your own risk.

No stability, compatibility or safety guarantees are provided.

</details>

**English** · [Deutsch](README.de.md)　|　[Downloads](#downloads) · [Setup](#setup) · [Report a problem](https://github.com/RetroGamerGER/gamesir-native-linux/issues/new/choose)

Use the **GameSir G7 Pro** on Linux with its **2.4 GHz USB receiver**.
The native driver exposes the four extra buttons separately, reports battery
level and gives games access to motion data and vibration.

The new **GameSir Control Center** brings setup and testing into one window
on CachyOS and Garuda Linux. Watch both sticks move, test a trigger or start
guided calibration without leaving the dashboard.

![English preview of the G7 Pro dashboard with live stick positions, battery, input tests and driver controls](docs/images/gamesir-alpha17-en.png)

*Preview of alpha17 with simulated input. The compact AppImage is not yet available on GitHub.*

## Downloads

| What you need | Where to find it |
| --- | --- |
| Current public driver `-20.1` | [PRE-ALPHA.5](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.5) · [Manual installation and verification](docs/INSTALLATION.md) |
| The compact app shown above, with driver `-25` | [Development preview](docs/DESKTOP_SETUP.md) · No public download yet |
| Older Garuda app `alpha2` | [PRE-ALPHA.4 archive](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.4) · Its signed package list has expired |

**Already using alpha2?** Its online installer cannot use the expired list.
Keep a working installation in place. The compact app will use a new update
key, so you will need to download the new AppImage once when it is released.
[How the transition works](docs/COMPACT_UPDATES.md)

<a id="installation-verification-and-complete-removal"></a>
<a id="optional-control-center--pre-alpha"></a>

## Setup

These steps apply to the **compact preview**. Use the
[manual guide](docs/INSTALLATION.md) for the published driver.

1. Close games and controller tools. Open the executable AppImage as your
   normal user in a local desktop session.
2. On a supported system with no driver, the app requests permission to set
   it up. Enter your password only in the system prompt. It also installs
   the calibration helper and grants apps on your account access to all four motors.
3. Plug in the receiver and switch on the controller. Check the battery and
   move both sticks. The driver keeps running after you close the app.

| Already installed? | What happens when you open the preview |
| --- | --- |
| Public `-20.1` | If the checks pass, choose **Repair** and review the change. |
| Verified local `-23` or `-24` | The app offers the update to `-25` automatically. You can cancel. |
| Current `-25` | Check inputs, pause the driver, **Repair** or **Uninstall**. Removing the AppImage alone leaves the driver installed. |

**Leave the receiver plugged in.** If the old driver cannot release it, the
app can prepare the update for your next boot. Restart when convenient.
The app never reboots the PC on its own. [Update and recovery steps](docs/DESKTOP_SETUP.md)

<a id="confirmed-hardware-results"></a>

## What you can test

- **Buttons and sticks** · Check the D-pad, both triggers and both sticks.
  Guided calibration requires separate confirmation. Viewing the live values
  leaves calibration untouched.
- **Extra buttons** · Check L4, R4, L5 and R5 individually. Open the Steam
  library from the app to assign them for each game in Steam Input.
- **Vibration** · Test the two grips and two triggers individually.
  [Trigger effects in games](docs/TRIGGER_BRIDGE.md) depend on game support.
- **Motion** · Try the experimental gyro with [Steam Input or Eden](docs/SDL_EDEN_GYRO.md).
  The scale is uncalibrated. Steam may display zero even when motion works in a game.

<a id="project-status-and-supported-scope"></a>

## Compatibility

| Device or system | Tested scope |
| --- | --- |
| Standard G7 Pro with 2.4 GHz receiver | Main test device. Wired and Bluetooth operation remain unverified. |
| G7 Pro Zenless Zone Zero Edition | Experimental support with limited hardware coverage. |
| CachyOS desktop, x86-64 | Verified `-24` → `-25` with the receiver attached, one restart and live inputs afterward. |
| Garuda Linux desktop, x86-64 | The compact preview passed isolated checks. A clean hardware installation is still pending. |
| Gamescope / Gaming Mode | Run setup from the desktop. [Gamescope integration](docs/STEAM_GAMESCOPE.md) is optional. |

A controller may still lose inputs after a long wireless idle period or a
reconnect. Firmware updates are outside this preview.

## Help and development

[Recovery](docs/INSTALLATION.md#6-release-ownership-and-recover-safely) ·
[Complete removal](docs/INSTALLATION.md#7-complete-removal) ·
[Build and tests](docs/TESTING.md) · [Test results](docs/RELEASE_AUDIT.md) ·
[Architecture](docs/ARCHITECTURE.md) · [Roadmap](docs/ROADMAP.md)

[Report a problem](https://github.com/RetroGamerGER/gamesir-native-linux/issues/new/choose)
in English or German. Include the controller model, distribution and version
shown in the app. Remove personal information from screenshots and logs.

## Acknowledgements / Special Thanks

A special thank you to the developer of
**[Deadband](https://github.com/broroeror/gamesir-linux-tools)**.
Your work on GameSir configuration, gyroscope support and trigger vibration
gave this project a valuable starting point. Getting this far would have been
much harder without it. For additional controller settings, take a look at Deadband.

Thanks also to **[g7ctl](https://github.com/questionablesyntax/g7ctl)** for the open
research and documentation of GameSir G7 protocols.

These independent projects were technical references for our work.
Thanks to [Micael Dias](https://github.com/RetroGamerGER/gamesir-native-linux/pull/1) for the battery reporting contribution.

## Project Goals

Our goal is to provide native, community-driven Linux support for GameSir controllers, including advanced features that are often unavailable through generic Xbox-compatible drivers.

The long-term ambition is to develop maintainable, upstream-quality support suitable for consideration in the Linux kernel.

## License

**GNU GPL Version 2 only (`GPL-2.0-only`)** — see [COPYING](COPYING).
Third-party notices and the existing
[Linux UAPI exception](LICENSES/exceptions/Linux-syscall-note) remain in place.
[Licensing and source credits](docs/LICENSING.md).
