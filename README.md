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

**PRE-ALPHA.10** · Control Center alpha25 · Driver `0.1.0.alpha3-31` · CachyOS and Garuda Linux on x86-64

## Why I built this driver

When I moved from Windows to Linux, I wanted to give each extra button its own job in Steam Input and use the gyro directly in Eden. That’s why I started working on a native driver for my G7 Pro.

The Control Center lets me check what Linux sees when I press a button, move a stick or tilt the controller, all before I start a game.

## Downloads

**[Download the alpha25 AppImage](https://github.com/RetroGamerGER/gamesir-native-linux/releases/download/v0.1.0-pre-alpha.10/GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha25-x86_64.AppImage)** · [Checksums](https://github.com/RetroGamerGER/gamesir-native-linux/releases/download/v0.1.0-pre-alpha.10/SHA256SUMS) · [All files and release notes](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.10)

Starting with alpha25, the app can download and open verified updates from GitHub. It also shows when the receiver is waiting for the controller, paused or blocked after a failed return.

**Start with the AppImage.** It includes the driver and calibration helper. You can skip the separate DKMS package. [Verify the download](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/RELEASE_PRE_ALPHA_10.md#english) before opening it. The guide uses `sha256sum`. Compare the full value against a trusted copy and stop if it differs.

**Upgrading from an older AppImage?** Finish any pending update. Leave the driver installed and the receiver plugged in. Download and verify alpha25 once, then point your menu shortcut at it. If you use alpha2, this download also switches you to the current [update key](docs/COMPACT_UPDATES.md).

**Future updates.** On startup, alpha25 checks the signed catalog, downloads a newer AppImage if available, verifies it and opens it. Keep using your original alpha25 launcher. You can cancel a download or turn off **Update automatically at startup** under **Check for updates**. Manual checks can still download and launch updates. Driver changes require system authorization and can interrupt input.

<details>
<summary>Release history and older installation guides</summary>

| Version | Setup and older downloads |
| --- | --- |
| Control Center alpha25 with driver `-31` | [PRE-ALPHA.10](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.10) · [Setup and recovery](docs/DESKTOP_SETUP.md) |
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

| Installed driver | What alpha25 offers |
| --- | --- |
| Public `-20.1` | If the checks pass, choose **Repair** and review the plan. This route still needs a complete hardware test. |
| Verified local `-23` or `-24` | Upgrade to `-31`. The app may prepare the change for the next boot. |
| Verified `-25` through `-30` | Upgrade to `-31`. The connection may drop briefly. |
| Current `-31` | Test inputs, pause the driver, **Repair** or **Uninstall**. |

If Steam mappings change, sign out and back in once. [Setup and recovery](docs/DESKTOP_SETUP.md)

</details>

### Receiver status

- **Waiting for controller** means the receiver is present. Turn on the controller.
- **Paused** persists across reboots. Choose **Resume** when you want to play.
- **Returning receiver** means the service is checking the handoff to the stock driver. Leave the receiver plugged in.
- **Receiver return failed** means the handoff is unconfirmed. Follow the on-screen instructions and use **Check status**. Only unplug the identified receiver if the app asks you to. Keep the saved state intact.
- **Receiver status unknown** means changes are temporarily disabled. Choose **Check status** to refresh the reading.

**Removing the driver?** Choose **Uninstall** in the Control Center. Deleting the AppImage leaves the driver installed. See [complete removal](docs/INSTALLATION.md#7-complete-removal) for additional cleanup.

<a id="confirmed-hardware-results"></a>

## What you can test

![GameSir Control Center with stick positions, battery, input tests and driver controls](docs/images/gamesir-alpha17-en.png)

*The alpha17 dashboard with simulated input. The current download is alpha25.*

| Try this | What to look for |
| --- | --- |
| Press L4, R4, L5 and R5 | Each button should register independently. Open your Steam library from the app to assign them per game in Steam Input. |
| Move the sticks and squeeze the triggers | Watch the live values. Opening this view leaves calibration unchanged. Start guided stick calibration separately if needed. |
| Select **Test gyro** | Turn the controller to rotate the cube. **Recenter** resets the view only. Rotation is relative, the scale is experimental and the display can drift. |
| Test each motor | Try both grips and both triggers separately. [Trigger effects in games](docs/TRIGGER_BRIDGE.md) depend on game support. |

[Steam Input and Eden](docs/SDL_EDEN_GYRO.md) can receive motion data even if Steam’s display reads zero. [Gamescope integration](docs/STEAM_GAMESCOPE.md) is optional.

<a id="project-status-and-supported-scope"></a>

## Compatibility

**The test results below cover 2.4 GHz receivers.** Wired and Bluetooth operation remain unverified. Long wireless idle periods or reconnects can still lead to missing inputs. Alpha25 has no firmware updater.

| G7 Pro edition | Evidence and limits |
| --- | --- |
| Standard (`109c`) | On CachyOS 7.4.0-2, the upgrade from `-30` to `-31` completed without rebooting, with the receiver plugged in and the controller on. |
| Zenless Zone Zero (`105e`) | Experimental support with limited hardware coverage. |
| Dragon’s Dogma 2 (`106b`) | M1 and Share are separate. [Issue #2](https://github.com/RetroGamerGER/gamesir-native-linux/issues/2) is closed. On physical hardware with `-30`, tit4nnub reported a [successful service restart and all four motors working](https://github.com/RetroGamerGER/gamesir-native-linux/issues/2#issuecomment-8008822967). [Return to the stock driver can still fail](https://github.com/RetroGamerGER/gamesir-native-linux/issues/2#issuecomment-8013802431). Tests of `-31` and stick calibration on this edition used simulated devices. |

**Standard receiver after the update.** During a later PC reboot, the service stopped in 1.25 s while waiting for the controller. Input was ready 1.13 s after the receiver reappeared as `109c`. All 50 input and gyro checks passed.

**Simulated tests.** We simulated a failed return on `109c` and `106b`. When the service can confirm the same receiver session has ended, it can report the failure sooner. The pause and lock stay in place. We simulated the switch to a newer AppImage because no signed successor to alpha25 was available during testing.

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
| Hardware check · 24 Dec 2026 | [Standard receiver on CachyOS](docs/RELEASE_AUDIT.md) · Upgrade to `-31`, reboot and live input checks. |
| Release verification | [Public download checks](docs/PUBLIC_RELEASE_CHECK.md) · [Signed update catalog](docs/COMPACT_UPDATES.md) |

For a complete rebuild, use **Corresponding Sources** from the [release assets](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.10) and the [alpha25 build guide](docs/COMPACT_REBUILD.md). The guide inside that archive still describes alpha23.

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
