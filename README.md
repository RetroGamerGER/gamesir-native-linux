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

The **GameSir Control Center** brings setup and testing into one window
on CachyOS and Garuda Linux. Watch both sticks move, test a trigger or start
guided calibration without leaving the dashboard.

![English preview of the G7 Pro dashboard with live stick positions, battery, input tests and driver controls](docs/images/gamesir-alpha17-en.png)

*The screenshot shows the alpha17 dashboard with simulated input.*

## Downloads

**[Download the alpha19 AppImage](https://github.com/RetroGamerGER/gamesir-native-linux/releases/download/v0.1.0-pre-alpha.7/GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha19-x86_64.AppImage)** · [Checksums](https://github.com/RetroGamerGER/gamesir-native-linux/releases/download/v0.1.0-pre-alpha.7/SHA256SUMS) · [All files and release notes](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.7)

For **CachyOS and Garuda Linux on x86-64**. The AppImage includes driver `-26`.
You only need the AppImage for setup. [Check its SHA-256 digest](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/RELEASE_PRE_ALPHA_7.md)
before opening it.

| Version | Setup and older downloads |
| --- | --- |
| Control Center alpha19 with driver `-26` | [PRE-ALPHA.7](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.7) · [Setup and recovery](docs/DESKTOP_SETUP.md) |
| Control Center alpha18 with driver `-25` | [PRE-ALPHA.6](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.6) · [Earlier release](docs/RELEASE_PRE_ALPHA_6.md) |
| Earlier driver `-20.1` | [PRE-ALPHA.5](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.5) · [Manual installation and verification](docs/INSTALLATION.md) |
| Older Garuda app `alpha2` | [PRE-ALPHA.4 archive](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.4) · Its signed package list has expired. |

**Using alpha18?** Download alpha19 above. The update check reports
available versions. Keep driver `-25` installed. The new AppImage includes
the fix for long shutdown delays with the standard receiver plugged in.

**Already using alpha2?** Download the AppImage above once to switch to
the new update key. Keep your working installation in place.
[How the transition works](docs/COMPACT_UPDATES.md)

<a id="installation-verification-and-complete-removal"></a>
<a id="optional-control-center--pre-alpha"></a>

## Setup

1. Close games and controller tools. Open the executable AppImage as your
   normal user in a local desktop session.
2. On a supported system with no driver, the app requests permission to set
   it up. Enter your password only in the system prompt. It also installs
   the calibration helper and grants apps on your account access to all four motors.
3. Plug in the receiver and switch on the controller. Check the battery and
   move both sticks. The driver keeps running after you close the app.

| Already installed? | What happens when you open alpha19 |
| --- | --- |
| Public `-20.1` | If the checks pass, choose **Repair** and review the change. |
| Verified local `-23` or `-24` | The app offers the update to `-26` automatically. You can cancel. |
| Verified `-25` | The app offers `-26`. An in-place transfer briefly interrupts the connection with the receiver still plugged in. |
| Current `-26` | Check inputs, pause the driver, **Repair** or **Uninstall**. Removing the AppImage alone leaves the driver installed. |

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
| G7 Pro Dragon’s Dogma 2 Edition (`106b`) | Experimental 2.4 GHz support in local alpha20 with driver `-27`. Public alpha19 lacks this support. Calibration and vibration are disabled for this edition. [Issue #2](https://github.com/RetroGamerGER/gamesir-native-linux/issues/2) remains open. |
| CachyOS desktop, x86-64 | Verified `-25` → `-26` with the receiver attached. On two later reboots the service stopped in 1.21 and 1.26 seconds. [Test details](docs/RELEASE_AUDIT.md) |
| Garuda Linux desktop, x86-64 | Coverage is limited to isolated checks. A clean hardware installation is still pending. |
| Gamescope / Gaming Mode | Run setup from the desktop. [Gamescope integration](docs/STEAM_GAMESCOPE.md) is optional. |

A controller may still lose inputs after a long wireless idle period or a
reconnect. Alpha19 does not support firmware updates.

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
