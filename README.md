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

**[Download the alpha23 AppImage](https://github.com/RetroGamerGER/gamesir-native-linux/releases/download/v0.1.0-pre-alpha.9/GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha23-x86_64.AppImage)** · [Checksums](https://github.com/RetroGamerGER/gamesir-native-linux/releases/download/v0.1.0-pre-alpha.9/SHA256SUMS) · [All files and release notes](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.9)

For **CachyOS and Garuda Linux on x86-64**. The AppImage includes driver `-30`.
[Check its SHA-256 digest](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/RELEASE_PRE_ALPHA_9.md)
before opening it. This release adds a live gyro cube and fixes a bug
that could leave the receiver unresponsive after a service restart.

| Version | Setup and older downloads |
| --- | --- |
| Control Center alpha23 with driver `-30` | [PRE-ALPHA.9](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.9) · [Setup and recovery](docs/DESKTOP_SETUP.md) |
| Control Center alpha21 with driver `-28` | [PRE-ALPHA.8](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.8) · [Earlier release](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/RELEASE_PRE_ALPHA_8.md) |
| Control Center alpha19 with driver `-26` | [PRE-ALPHA.7](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.7) · [Earlier release](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/RELEASE_PRE_ALPHA_7.md) |
| Control Center alpha18 with driver `-25` | [PRE-ALPHA.6](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.6) · [Earlier release](docs/RELEASE_PRE_ALPHA_6.md) |
| Earlier driver `-20.1` | [PRE-ALPHA.5](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.5) · [Manual installation and verification](docs/INSTALLATION.md) |
| Older Garuda app `alpha2` | [PRE-ALPHA.4 archive](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.4) · Its signed package list has expired. |

**Using alpha18, alpha19 or alpha21?** Keep the driver installed.
**Check for updates** shows available versions. Download alpha23 and point your
desktop shortcut to the new AppImage. **Uninstall** removes the driver.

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

| Already installed? | What happens when you open alpha23 |
| --- | --- |
| Public `-20.1` | If the checks pass, choose **Repair** and review the change. |
| Verified local `-23` or `-24` | The app offers `-30` automatically. It can schedule the update for the next boot if needed. |
| Verified `-25` through `-29` | The app offers `-30` automatically. The connection may drop briefly. |
| Current `-30` | Check inputs, pause the driver, **Repair** or **Uninstall**. |

**Leave the receiver plugged in.** Restart the PC yourself if prompted.
If the Steam mapping changes, sign out and back in once.
[Update and recovery steps](docs/DESKTOP_SETUP.md)

<a id="confirmed-hardware-results"></a>

## What you can test

- **Buttons and sticks** · Check the D-pad, both triggers and both sticks.
  Guided calibration requires separate confirmation. Viewing the live values
  leaves calibration untouched.
- **Extra buttons** · Check L4, R4, L5 and R5 individually. Open the Steam
  library from the app to assign them for each game in Steam Input.
- **Vibration** · Test the two grips and two triggers individually.
  [Trigger effects in games](docs/TRIGGER_BRIDGE.md) depend on game support.
- **Test gyro** · Turn the controller to rotate the cube. **Recenter** resets
  only the view. The scale is experimental. [Steam Input or Eden](docs/SDL_EDEN_GYRO.md)
  can use gyro data even if Steam displays zero.

<a id="project-status-and-supported-scope"></a>

## Compatibility

| Device or system | Tested scope |
| --- | --- |
| Standard G7 Pro with 2.4 GHz receiver (`109c`) | Main test device. Wired and Bluetooth operation remain unverified. |
| G7 Pro Zenless Zone Zero Edition (`105e`) | Experimental support with limited hardware coverage. |
| G7 Pro Dragon’s Dogma 2 Edition (`106b`) | Experimental 2.4 GHz support. M1 and Share are separate. Tests of service restart, calibration and all four motors used simulated devices. Hardware validation is pending. [Issue #2](https://github.com/RetroGamerGER/gamesir-native-linux/issues/2) remains open. |
| CachyOS desktop, x86-64 | Updated `-29` to `-30` without rebooting, with the standard receiver plugged in and the controller on. The direct update from `-28` was simulated. |
| Garuda Linux desktop, x86-64 | Coverage is limited to isolated checks. A clean hardware installation is still pending. |
| Gamescope / Gaming Mode | Run setup from the desktop. [Gamescope integration](docs/STEAM_GAMESCOPE.md) is optional. |

**Standard receiver (`109c`) on CachyOS** · During a separate service restart,
the service stopped in 1.32 s. The gap between valid gyro readings was
2.564 s. During a later PC reboot, the service stopped in 1.28 s and
started automatically on boot. [Test details](docs/RELEASE_AUDIT.md)

Inputs may still drop out after long wireless idle periods or reconnects.
Alpha23 does not support firmware updates.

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
Thanks to [tit4nnub](https://github.com/RetroGamerGER/gamesir-native-linux/issues/2)
for the Dragon’s Dogma 2 Edition patch and USB captures.

## Project Goals

Our goal is to provide native, community-driven Linux support for GameSir controllers, including advanced features that are often unavailable through generic Xbox-compatible drivers.

The long-term ambition is to develop maintainable, upstream-quality support suitable for consideration in the Linux kernel.

## License

**GNU GPL Version 2 only (`GPL-2.0-only`)** — see [COPYING](COPYING).
Third-party notices and the existing
[Linux UAPI exception](LICENSES/exceptions/Linux-syscall-note) remain in place.
[Licensing and source credits](docs/LICENSING.md).
