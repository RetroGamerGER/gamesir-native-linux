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

**English** · [Deutsch](README.de.md) · [Downloads](#downloads) · [Setup](#setup) · [Compatibility](#compatibility) · [AI and maintenance](#development-and-maintenance) · [Report a problem](https://github.com/RetroGamerGER/gamesir-native-linux/issues/new/choose)

Use the **GameSir G7 Pro** on Linux over its **2.4 GHz USB receiver**. Map L4, R4, L5 and R5 separately in Steam Input, check the battery and use motion data in supported games and emulators.

**PRE-ALPHA.15** · Control Center alpha32 · Driver `0.1.0.alpha3-36` · CachyOS and Garuda Linux on x86-64

## Why I built this driver

When I moved from Windows to Linux, I wanted to give each extra button its own job in Steam Input and use the gyro directly in Eden. That’s why I started working on a native driver for my G7 Pro.

The Control Center lets me check what Linux sees when I press a button, move a stick or tilt the controller, all before I start a game.

## Downloads

**[Download the alpha32 AppImage](https://github.com/RetroGamerGER/gamesir-native-linux/releases/download/v0.1.0-pre-alpha.15/GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha32-x86_64.AppImage)** · [Checksums](https://github.com/RetroGamerGER/gamesir-native-linux/releases/download/v0.1.0-pre-alpha.15/SHA256SUMS) · [All files and release notes](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.15)

**New in alpha32** · After an interrupted suspend, the GameSir service could delay shutdown or reboot by 75 seconds. Driver `-36` now recognizes when the receiver has switched from `109c` to `0575` on the same port. During a [reboot with a red G7 Pro](#compatibility), the service stopped in about one second.

Once a verified update starts successfully, a supported shortcut opens the current version directly at `~/Applications/GameSir-Control-Center.AppImage`. The app keeps one working predecessor in its update folder. [Which shortcuts qualify?](docs/COMPACT_UPDATES.md#what-happens-to-my-menu-shortcut)

**Start with the AppImage.** It includes the driver and calibration helper. You can skip the separate DKMS package. [Verify the download](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/RELEASE_PRE_ALPHA_15.md#english) before opening it. The guide uses `sha256sum`. Compare the full value against a trusted copy and stop if it differs.

**Using alpha25, alpha26, alpha27, alpha28 or alpha31?** Open GameSir as usual. You can update directly to alpha32, even if you skipped a release. By default, the app checks the signed catalog at startup, verifies the download and opens it. You can cancel the download. Under **Check for updates** you can also update manually or turn off **Update automatically at startup**. Driver changes require system authorization and can interrupt input.

**Using alpha24 or earlier?** Finish any pending update. Leave the driver installed and the receiver plugged in. Download and verify alpha32 once. Put it in `~/Applications` and point your menu shortcut at it. If you use alpha2, this download also switches you to the current [update key](docs/COMPACT_UPDATES.md).

<details>
<summary>Release history and older installation guides</summary>

| Version | Setup and older downloads |
| --- | --- |
| Control Center alpha32 with driver `-36` | [PRE-ALPHA.15](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.15) · [Setup and recovery](docs/DESKTOP_SETUP.md) |
| Control Center alpha31 with driver `-35` | [PRE-ALPHA.14](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.14) · [Earlier release](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/RELEASE_PRE_ALPHA_14.md) |
| Control Center alpha28 with driver `-32` | [PRE-ALPHA.13](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.13) · [Earlier release](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/RELEASE_PRE_ALPHA_13.md) |
| Control Center alpha27 with driver `-32` | [PRE-ALPHA.12](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.12) · [Earlier release](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/RELEASE_PRE_ALPHA_12.md) |
| Control Center alpha26 with driver `-32` | [PRE-ALPHA.11](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.11) · [Earlier release](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/RELEASE_PRE_ALPHA_11.md) |
| Control Center alpha25 with driver `-31` | [PRE-ALPHA.10](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.10) · [Earlier release](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/RELEASE_PRE_ALPHA_10.md) |
| Control Center alpha23 with driver `-30` | [PRE-ALPHA.9](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.9) · [Earlier release](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/RELEASE_PRE_ALPHA_9.md) |
| Control Center alpha21 with driver `-28` | [PRE-ALPHA.8](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.8) · [Earlier release](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/RELEASE_PRE_ALPHA_8.md) |
| Control Center alpha19 with driver `-26` | [PRE-ALPHA.7](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.7) · [Earlier release](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/RELEASE_PRE_ALPHA_7.md) |
| Control Center alpha18 with driver `-25` | [PRE-ALPHA.6](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.6) · [Earlier release](docs/RELEASE_PRE_ALPHA_6.md) |
| Earlier driver `-20.1` | [PRE-ALPHA.5](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.5) · [Manual installation and verification](docs/INSTALLATION.md) |
| Older Garuda app `alpha2` | [PRE-ALPHA.4 archive](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.4) · Its signed package list has expired. |

</details>

<a id="installation-verification-and-complete-removal"></a>
<a id="optional-control-center--pre-alpha"></a>

## Setup

Use a test system you can recover and keep a keyboard available. Run setup from a **local Wayland or X11 desktop**. Exit Gaming Mode first. Setup requires a graphical authorization prompt and matching kernel headers. See [system requirements](docs/DESKTOP_SETUP.md#build-and-policy) for the required Python, glibc and Pacman versions.

1. Close games and other controller tools. In the file manager, open the verified AppImage’s **Properties**, allow execution and launch it as your normal desktop user.
2. Review the system prompt. It may show Python as the program. Enter your password only in that prompt. Setup installs the calibration helper and grants programs on your account access to all four vibration motors.
3. For a first installation, plug in one receiver and turn on the G7 Pro. Restart the PC yourself if prompted.
4. Move both sticks and check the battery reading. The driver keeps running after you close the Control Center. Calibration requires a separate confirmation.

<details>
<summary>What happens to my installed driver?</summary>

| Installed driver | What alpha32 offers |
| --- | --- |
| Public `-20.1` | If the checks pass, choose **Repair** and review the plan. This route still needs a complete hardware test. |
| Verified local `-23` or `-24` | Upgrade to `-36`. The app may prepare the change for the next boot. |
| Verified `-25` through `-30` | Upgrade to `-36`. The connection may drop briefly. |
| Verified `-31`, `-32` or local `-33` and `-34` | Approve the upgrade to `-36`. The app updates the calibration helper and any eligible Steam integration already installed as needed. |
| Verified `-35` | Approve the upgrade to `-36`. If paused on `109c/xpad` or `106b/xpad`, choose **Resume** first. Then reopen the app or choose **Repair**. |
| Current `-36` | Test inputs, pause the driver, **Repair** or **Uninstall**. |

If Steam mappings change, sign out and back in once. [Setup and recovery](docs/DESKTOP_SETUP.md)

</details>

### Receiver status

Choose **Pause** to hand the receiver directly to the Xbox driver (`xpad`). The receiver can keep its USB ID. Choose **Resume** to switch back to GameSir.

- **Waiting for controller** means the receiver is present. Turn on the controller.
- **Paused** persists across reboots. Choose **Resume** when you want to play.
- **Returning receiver** means the service is checking the handoff to the stock driver. Leave the receiver plugged in.
- **Xbox driver active** or **xpad active · Preview** means you can check inputs under `xpad`. For `109c/xpad` and `106b/xpad`, choose **Resume** before a driver update or repair. Uninstalling on those two models requires **Xbox mode confirmed** (`100a/xpad`) or **Receiver removed**.
- **Waiting for Xbox mode** may offer **Reconnect GameSir**. You can use it to switch back to GameSir with the receiver plugged in. [Recovery instructions](docs/DESKTOP_SETUP.md#receiver-status)
- **Receiver return failed** means the handoff is unconfirmed. Follow the on-screen instructions and use **Check status**. Only unplug the identified receiver if the app asks you to. Keep the saved state intact.
- **Receiver status unknown** means changes are temporarily disabled. Choose **Check status** to refresh the reading.

**Removing the driver?** Choose **Uninstall** in the Control Center. Deleting the AppImage leaves the driver installed. See [complete removal](docs/INSTALLATION.md#7-complete-removal) for additional cleanup.

<a id="confirmed-hardware-results"></a>

## What you can test

![GameSir Control Center with stick positions, battery, input tests and driver controls](docs/images/gamesir-alpha17-en.png)

*The alpha17 dashboard with simulated input. The current download is alpha32.*

| Try this | What to look for |
| --- | --- |
| Press L4, R4, L5 and R5 | Each button should register independently. Open your Steam library from the app to assign them per game in Steam Input. |
| Move the sticks and squeeze the triggers | Watch the live values. Opening this view leaves calibration unchanged. Start guided stick calibration separately if needed. |
| Select **Test gyro** | Turn the controller to rotate the cube. **Recenter** resets the view only. Rotation is relative, the scale is experimental and the display can drift. |
| Test each motor | Try both grips and both triggers separately. [Trigger effects in games](docs/TRIGGER_BRIDGE.md) depend on game support. |

[Steam Input and Eden](docs/SDL_EDEN_GYRO.md) can receive motion data even if Steam’s display reads zero. [Gamescope integration](docs/STEAM_GAMESCOPE.md) is optional.

<a id="project-status-and-supported-scope"></a>

## Compatibility

**The test results below cover 2.4 GHz receivers.** Wired and Bluetooth operation remain unverified. Long wireless idle periods or reconnects can still lead to missing inputs. Alpha32 has no firmware updater.

| G7 Pro edition | Evidence and limits |
| --- | --- |
| Sunset BLVD (`0924`) | On CachyOS 7.4.0-2, the plugged-in receiver switched from `xpad` to `gs_native` when alpha26 upgraded the driver from `-31` to `-32` without a reboot. |
| Standard (`109c`) | On CachyOS 7.4.0-2, the upgrade from `-30` to `-31` completed without rebooting, with the receiver plugged in and the controller on. |
| Zenless Zone Zero (`105e`) | Experimental support with limited hardware coverage. |
| Dragon’s Dogma 2 (`106b`) | M1 and Share are separate. [Issue #2](https://github.com/RetroGamerGER/gamesir-native-linux/issues/2) is closed. On physical hardware with `-30`, tit4nnub reported a [successful service restart and all four motors working](https://github.com/RetroGamerGER/gamesir-native-linux/issues/2#issuecomment-8008822967). [Return to the stock driver can still fail](https://github.com/RetroGamerGER/gamesir-native-linux/issues/2#issuecomment-8013802431). The [hardware report for `-32`](https://github.com/RetroGamerGER/gamesir-native-linux/issues/2#issuecomment-8032370321) covers service stop and return. Tests with `-31`, direct handoff with `-35` and stick calibration on this edition used simulated devices. |

**Red G7 Pro (`109c`) after an interrupted suspend.** On CachyOS 7.4.0-4, the controller was off and the receiver stayed plugged in. After a USB reset the receiver appeared as `0575/usbhid`. With `-35` the service failed after 75.195 s during power-off. With `-36` it stopped successfully in 1.046 s during reboot. Both timings cover only the service stop. The cause of the interrupted suspend remains unknown.

**Red G7 Pro (`109c`) with `-35`.** On CachyOS 7.4.0-4 the upgrade from `-34` worked with the receiver plugged in, without a reboot. In one test, handoff to `xpad` took 1.24 s and the switch back to GameSir took 1.01 s. Both sticks, triggers, D-pad and buttons registered under `xpad`. Neither stick click was recorded. All 1,300 checks over 65 seconds passed after resuming. For ZZZ, Sunset BLVD and Dragon’s Dogma 2, this handoff with `-35` was simulated.

**Sunset BLVD.** All 50 checks returned valid stick, trigger and gyro readings. Battery reporting worked. The sticks stayed in one position. Full travel, sensor orientation and extra button assignments still need physical testing. We simulated stick calibration, all four motor channels and a service restart for this edition. The ZZZ service restart test also used a simulated receiver.

**Standard receiver with `-31`.** During a PC reboot, the service stopped in 1.25 s while waiting for the controller. Input was ready 1.13 s after the receiver reappeared as `109c`.

**Garuda Linux.** Testing so far covers isolated environments. A clean installation on physical hardware is still pending. [Full test results and limitations](docs/RELEASE_AUDIT.md)

## Help and development

[Report a setup or controller problem](https://github.com/RetroGamerGER/gamesir-native-linux/issues/new/choose) in English or German. Include the edition, receiver ID, distribution, kernel, app and driver versions. Tell me what happened immediately before the failure and what restored input. Remove names, private paths and serial numbers from logs or screenshots.

[Recovery](docs/INSTALLATION.md#6-release-ownership-and-recover-safely) · [Build and tests](docs/TESTING.md) · [Architecture](docs/ARCHITECTURE.md) · [Roadmap](docs/ROADMAP.md)

## Development and maintenance

I’m [RetroGamerGER](https://github.com/RetroGamerGER). I developed this driver with extensive help from ChatGPT and Codex. Dot helps me follow issues and pull requests. Astra and Codex help investigate bugs, prepare patches and run tests. As the maintainer, I review the changes, test on real hardware and take responsibility for what I merge, sign and release.

I use the G7 Pro myself and intend to maintain this project for the long term. Before moving beyond pre-alpha, I want to see repeatable installation, recovery and everyday input tests on the hardware I recommend.

| Project health | Current scope |
| --- | --- |
| Active development · Experimental | [Maintenance plan and security reporting](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/MAINTENANCE.md) |
| Hardware check · 24 Dec 2026 | [Red G7 Pro on CachyOS](docs/RELEASE_AUDIT.md) · Reboot after interrupted suspend with `-36` and direct handoff to `xpad` and back with `-35`. |
| Release verification | [Public download checks](docs/PUBLIC_RELEASE_CHECK.md) · [Signed update catalog](docs/COMPACT_UPDATES.md) |

For a complete rebuild, use **Corresponding Sources** from the [release assets](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.15) and the [alpha32 build guide](docs/COMPACT_REBUILD.md).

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
