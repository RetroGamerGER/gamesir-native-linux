# GameSir Native Linux

[Deutsch](README.de.md) | [Downloads](#downloads) | [Setup](#setup) | [Compatibility](#compatibility) | [Report an issue](https://github.com/RetroGamerGER/gamesir-native-linux/issues/new/choose)

**ALPHA.4** · Control Center alpha47 · driver `0.1.0.alpha3-44` · CachyOS and Garuda Linux (x86-64)

> [!WARNING]
> **G7 Pro 8K features require XInput over USB or 2.4 GHz.**
> If you see `3537:10b8`, follow the illustrated instructions in the app. We tested the Phantom Blade Zero over wireless XInput (`0928`) with alpha45 and `-43`. The 8K checks for alpha46 and `-44` used simulations. The other six 8K editions still need hardware tests.

This independent Linux driver supports the GameSir G7 Pro with its 2.4 GHz receiver and the G7 Pro 8K over USB or 2.4 GHz. Use the Control Center to check live inputs, view firmware versions and edit profiles.

**New in ALPHA.4** · After a firmware change, Steam Input could lose L4, R4, L5 and R5. The optional Steam integration now matches the USB revision for all 20 known classic G7 Pro receiver IDs. Driver `-44` and G7 Pro 8K support are unchanged.

![G7 Pro dashboard with live controls, profile selection and the full bottom toolbar](docs/images/gamesir-alpha3-dashboard.png)

*ALPHA.3 (alpha46) in German with simulated G7 Pro inputs.* [Screenshots from a red G7 Pro](docs/SHOWCASE.md)

> **Experimental kernel software.** Use a recoverable test system and keep a keyboard available. Crashes, boot failures and data loss are possible. Not for production-critical systems.

## What you can test

- **G7 Pro** · Click the button strip to test inputs. Open **Sticks** to calibrate or **Vibration** to test each of the four motors. Use **Buttons** to map L4, R4, L5 and R5 through Steam Input. UPower/KDE reports battery and charging status.
- **Profiles** · With [six receiver IDs](docs/G7_PRO_SETTINGS.md), the app reads the active profile without pausing. Select a profile (1–4) to edit it. Use the controller’s profile button to change the active profile.
- **Gyro** · A cube turns as you rotate the G7 Pro. **Recenter** resets the view only. The visualization may drift. [Steam Input and Eden](docs/SDL_EDEN_GYRO.md)
- **G7 Pro 8K** · The experimental [8K view](docs/G7_PRO_8K.md) reads the active profile and live inputs automatically. The native driver supplies gyro data and four extra buttons even with the app closed. You can select rates up to 8,000 Hz on supported models. Actual rates are unverified. Stick calibration is only available on the standard G7 Pro.

## Downloads

| Release | Control Center | Driver |
| --- | --- | --- |
| [ALPHA.4](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.19) | alpha47 | `0.1.0.alpha3-44` |

**[Download the ALPHA AppImage](https://github.com/RetroGamerGER/gamesir-native-linux/releases/download/v0.1.0-pre-alpha.19/GameSir-Control-Center-ALPHA-0.1.0.alpha47-x86_64.AppImage)** · [SHA256SUMS](https://github.com/RetroGamerGER/gamesir-native-linux/releases/download/v0.1.0-pre-alpha.19/SHA256SUMS) · [Release history](https://github.com/RetroGamerGER/gamesir-native-linux/releases)

AppImage SHA-256 · `57b89dca9b89e64b18a2776c38562e6dff59f4f6dbc6513302cc16349a170c9f`

One AppImage includes the driver and calibration helper. The identical PRE-ALPHA asset and technical release tag exist for compatibility with earlier updaters. Download just one file.

[Verify the download and read the release notes](docs/RELEASE_ALPHA_4.md#english) before installation.

<a id="installation-verification-and-complete-removal"></a>
<a id="optional-control-center--pre-alpha"></a>

## Setup

**G7 Pro 8K** · Close games and controller tools. Take the controller off the dock and connect only the 8K. Launch the verified AppImage as a normal user.

- Only if the app shows `10b8`, hold **View + Menu** together for two seconds, then release both. Leave M untouched.
- If prompted, select **Set up USB** or **Allow access**, then reconnect the cable or receiver once.
- For gyro and extra buttons with the app closed, install the driver under **Driver & G7 Pro**. For a pending driver update choose **Manage driver** → **Repair**. [8K setup and permissions](docs/DESKTOP_SETUP.md)

**Standard G7 Pro**

1. Close games and other controller tools. Exit Gaming Mode and use your local Wayland or X11 desktop.
2. Verify the AppImage checksum, enable execution in its file properties and launch it as a normal user.
3. Approve the driver and calibration helper installation in the system dialog. Programs running under your account can then control all four motors and read and change supported controller profiles. Restart if prompted.
4. Connect one 2.4 GHz receiver, turn on the controller and check both sticks and the battery display.

The driver continues running after the Control Center closes. See [installation and recovery](docs/DESKTOP_SETUP.md), including [system requirements](docs/DESKTOP_SETUP.md#build-and-policy).

Starting with alpha25, the app checks the signed update catalog (ALPHA.4 · revision 18) at startup by default. Under **Check for updates**, you can turn **Update automatically at startup** on or off. For older versions, [replace the AppImage manually](docs/COMPACT_UPDATES.md#which-update-do-i-need) once. [What happens to my menu shortcut?](docs/COMPACT_UPDATES.md#what-happens-to-my-menu-shortcut)

**Steam Input** · If you already use the [Steam integration](docs/STEAM_INTEGRATION.md), accept its update to `0.1.0.alpha3-4`. If no prompt appears, check **Manage driver → Repair**. Sign out and back in or restart your Gamescope session, then press each extra button in Steam’s input test. A disabled integration stays off.

### Receiver status

Open **Manage driver** for **Pause**, **Repair** and **Uninstall**. If GameSir is paused on `109c/xpad` or `106b/xpad`, choose **Resume** before updating or repairing the driver.

**Pause** hands the receiver to `xpad`. The USB ID can stay the same. A pause persists across reboots. Choose **Resume** to return to GameSir. If the receiver status is unclear, choose **Check status** and leave the saved state intact. [Receiver status and recovery](docs/DESKTOP_SETUP.md#receiver-status)

To remove the driver, choose **Uninstall** before deleting the AppImage. On `109c` and `106b`, removal requires a confirmed return to `100a/xpad` or physical removal of the receiver. [Complete removal](docs/INSTALLATION.md#7-complete-removal).

<a id="confirmed-hardware-results"></a>
<a id="project-status-and-supported-scope"></a>

## Compatibility

The driver recognizes 20 G7 Pro wireless receiver profiles. The table below lists the four editions tested on hardware. The other 16 profiles have only been tested in simulation and appear as **Preview**. [Full list and USB IDs](docs/G7_PRO_VARIANTS.md)

| Edition | Receiver ID | Hardware evidence |
| --- | --- | --- |
| Standard | `3537:109c` | Red G7 Pro with alpha46 and `-44`. We read all four profiles and checked inputs, gyro, battery and each motor separately. After a save and restore, all 991 bytes matched the original profile. |
| Dragon’s Dogma 2 | `3537:106b` | [Independent user tests](https://github.com/RetroGamerGER/gamesir-native-linux/issues/2#issuecomment-8064232639) on `-36` confirmed handoff to `106b/xpad` and resume without unplugging. Earlier tests covered all four motors. |
| Sunset BLVD | `3537:0924` | Verified upgrade, stick, trigger, gyro and battery readings. Full travel, motor and calibration tests are still pending. |
| Zenless Zone Zero | `3537:105e` | Limited hardware testing so far. Experimental trigger calibration still needs a Linux hardware test. |

White and T4 Kaleid share USB ID `3537:1004`. The driver also checks the product name and interfaces. If inputs disappear after pausing White, choose Resume. The separate wired profile connection for the standard G7 Pro has only been simulated. Bluetooth is unsupported.

CachyOS is the primary hardware test platform. Garuda has isolated installation checks. A clean physical installation remains to be verified. Other distributions, including Bazzite and SteamOS, are not currently supported by the installer. Long idle/reconnect and full suspend/wake remain open test cases. Firmware updates are not supported.

[Hardware evidence and known limitations](docs/RELEASE_AUDIT.md) · [Roadmap](docs/ROADMAP.md)

## Help and development

**Does your edition work?** [Report your test](https://github.com/RetroGamerGER/gamesir-native-linux/issues/new?template=controller.yml) with the edition, receiver USB ID and features you tried. For preview profiles, **Open GitHub** leads to the same form. For unknown devices, **Copy diagnostics** puts the details on your clipboard for review.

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
