# GameSir Native Linux

[Deutsch](README.de.md) | [Downloads](#downloads) | [Setup](#setup) | [Compatibility](#compatibility) | [Report an issue](https://github.com/RetroGamerGER/gamesir-native-linux/issues/new/choose)

An independent Linux kernel driver and graphical Control Center for the GameSir G7 Pro over its 2.4 GHz USB receiver.

**ALPHA.1** · Control Center alpha33 · driver `0.1.0.alpha3-37`  
The app installs the driver on CachyOS and Garuda Linux (x86-64).

![GameSir Control Center showing a connected G7 Pro, battery and driver status on CachyOS](docs/images/gamesir-alpha1-dashboard.png)

*Captured on CachyOS with a standard G7 Pro connected and driver `-37` running.*

[More screenshots](docs/SHOWCASE.md)

> **Experimental kernel software.** Use a recoverable test system and keep a keyboard available. Crashes, boot failures and data loss are possible. Not for production-critical systems.

## What you can test

- Four individually accessible extra buttons (L4, R4, L5, R5), assignable in Steam Input
- Gyroscope data in supported applications, including Steam Input and Eden
- Battery level and charging status through UPower/KDE
- Live stick, trigger and button tests with guided stick calibration
- Independent testing of both grip motors and both trigger motors
- Graphical installation, signed updates, repair, Pause/Resume and removal

In **Test gyro**, a cube turns as you rotate the controller. **Recenter** resets the view only. The visualization is experimental and may drift. Trigger effects depend on the game. See [controller tests and limitations](docs/DESKTOP_SETUP.md) and [Steam Input and Eden](docs/SDL_EDEN_GYRO.md).

## Downloads

| Release | Control Center | Driver |
| --- | --- | --- |
| [ALPHA.1](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.16) | alpha33 | `0.1.0.alpha3-37` |

**[Download the ALPHA AppImage](https://github.com/RetroGamerGER/gamesir-native-linux/releases/download/v0.1.0-pre-alpha.16/GameSir-Control-Center-ALPHA-0.1.0.alpha33-x86_64.AppImage)** · [SHA256SUMS](https://github.com/RetroGamerGER/gamesir-native-linux/releases/download/v0.1.0-pre-alpha.16/SHA256SUMS) · [Release history](https://github.com/RetroGamerGER/gamesir-native-linux/releases)

One AppImage includes the driver and calibration helper. The identical PRE-ALPHA asset and technical release tag exist for compatibility with earlier updaters. Download just one file.

[Verify the download and read the release notes](docs/RELEASE_ALPHA_1.md#english) before installation.

<a id="installation-verification-and-complete-removal"></a>
<a id="optional-control-center--pre-alpha"></a>

## Setup

1. Close games and other controller tools. Exit Gaming Mode and use your local Wayland or X11 desktop.
2. Verify the AppImage checksum, enable execution in its file properties and launch it as a normal user.
3. Review the system authorization prompt. It installs the driver and calibration helper and enables programs on your account to control the four motors. Restart if prompted.
4. Connect one 2.4 GHz receiver, turn on the controller and check both sticks and the battery display.

The driver continues running after the Control Center closes. See [installation and recovery](docs/DESKTOP_SETUP.md), including [system requirements](docs/DESKTOP_SETUP.md#build-and-policy).

Starting with alpha25, the app checks the signed update catalog at startup by default. Under **Check for updates**, you can turn **Update automatically at startup** on or off. For older versions, [replace the AppImage manually](docs/COMPACT_UPDATES.md#which-update-do-i-need) once. [What happens to my menu shortcut?](docs/COMPACT_UPDATES.md#what-happens-to-my-menu-shortcut)

### Receiver status

If GameSir is paused on `109c/xpad` or `106b/xpad`, choose **Resume** before updating or repairing the driver.

**Pause** hands the receiver to `xpad`. The USB ID can stay the same. A pause persists across reboots. Choose **Resume** to return to GameSir. If the receiver status is unclear, choose **Check status** and leave the saved state intact. [Receiver status and recovery](docs/DESKTOP_SETUP.md#receiver-status)

Use **Uninstall** in the Control Center. Deleting the AppImage does not remove the driver. On `109c` and `106b`, removal requires a confirmed return to `100a/xpad` or physical removal of the receiver. [Complete removal](docs/INSTALLATION.md#7-complete-removal).

<a id="confirmed-hardware-results"></a>
<a id="project-status-and-supported-scope"></a>

## Compatibility

The current release recognizes 20 G7 Pro wireless receiver profiles. Four were supported previously, and the 16 newly added profiles have only been tested in simulation. The app marks them as **Preview**. [Full list and USB IDs](docs/G7_PRO_VARIANTS.md).

| Edition | Receiver ID | Hardware evidence |
| --- | --- | --- |
| Standard | `3537:109c` | Live input, gyro, battery and Pause/Resume verified. Upgraded from `-36` to `-37` with the receiver plugged in and no reboot. |
| Dragon’s Dogma 2 | `3537:106b` | [Independent user tests](https://github.com/RetroGamerGER/gamesir-native-linux/issues/2#issuecomment-8064232639) on `-36` confirmed handoff to `106b/xpad` and resume without unplugging. Earlier tests covered all four motors. |
| Sunset BLVD | `3537:0924` | Verified upgrade, stick, trigger, gyro and battery readings. Full travel, motor and calibration tests are still pending. |
| Zenless Zone Zero | `3537:105e` | Limited hardware testing so far. |

White and T4 Kaleid share USB ID `3537:1004`. The driver also checks the product name and interfaces. If inputs disappear after pausing White, choose Resume. No claims are made for wired, Bluetooth, 8K or Championship variants.

CachyOS is the primary hardware test platform. Garuda has isolated installation checks. A clean physical installation remains to be verified. Other distributions, including Bazzite and SteamOS, are not currently supported by the installer. Long idle/reconnect and full suspend/wake remain open test cases. Firmware updates are not supported.

[Hardware evidence and known limitations](docs/RELEASE_AUDIT.md) · [Roadmap](docs/ROADMAP.md)

## Help and development

**Does your edition work?** [Report your test](https://github.com/RetroGamerGER/gamesir-native-linux/issues/new?template=controller.yml) with the edition, receiver USB ID and features you tried. For preview profiles, **Open GitHub** leads to the same form. For unknown devices, **Copy USB diagnostics** puts the details on your clipboard for review.

[Report a problem](https://github.com/RetroGamerGER/gamesir-native-linux/issues/new/choose) in English or German. Include the distribution, kernel, app and driver versions, and what happened. Remove private details and serial numbers.

[Architecture](docs/ARCHITECTURE.md) · [Tests](docs/TESTING.md) · [Recovery](docs/INSTALLATION.md#6-release-ownership-and-recover-safely) · [Rebuild guide](docs/COMPACT_REBUILD.md) · [Maintenance and security reporting](MAINTENANCE.md)

## Why I built this driver

When I switched from Windows to Linux, I wanted to use all four extra buttons on my G7 Pro in Steam Input and the gyro in Eden. I started this project to make that possible. I use the driver myself and intend to maintain it for the long term.

## Development and maintenance

I’m [RetroGamerGER](https://github.com/RetroGamerGER). I developed this driver entirely with AI using ChatGPT and Codex. Dot helps me follow issues and pull requests. Astra and Codex help investigate bugs, prepare patches and run tests. As the maintainer, I review changes, test on real hardware and take responsibility for what I merge, sign and release.

<a id="project-goals"></a>

The long-term goal is maintainable native support suitable for consideration in the Linux kernel. [Maintenance policy](MAINTENANCE.md)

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


## License

GNU GPL Version 2 only (`GPL-2.0-only`). See [COPYING](COPYING), [third-party notices and source credits](docs/LICENSING.md) and the [Linux UAPI exception](LICENSES/exceptions/Linux-syscall-note).
