# Maintaining GameSir Native Linux

I wanted to use my G7 Pro on Linux with the controls I relied on under Windows. Today I can map the four extra buttons separately and use motion data directly in games and emulators that support it. I use this driver myself and intend to maintain it for the long term.

**This is experimental kernel software for experienced testers.** A failure can interrupt input, prevent startup or cause data loss. Use a recoverable test system and keep a keyboard available. Read the [setup and recovery guide](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/DESKTOP_SETUP.md) before installing.

## Project health

| Area | Status on 30 December 2026 |
| --- | --- |
| Maintainer | [RetroGamerGER](https://github.com/RetroGamerGER) · Active development and maintenance |
| Release | [ALPHA.3](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.18) · Control Center alpha46 · driver `0.1.0.alpha3-44` |
| Real hardware | [30 December 2026](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/RELEASE_AUDIT.md) · Red G7 Pro `3537:109c`, CachyOS 7.4.0-6. Driver `-44` handled both sticks and triggers, 21 buttons and directions, motion, all four motors and a verified profile edit and restore. One read of profile 3 timed out. A later pass read all four profiles. |
| G7 Pro 8K | **XInput required.** The Phantom Blade Zero was tested with Steam and Eden on `-39` and over 2.4 GHz on `-43`. Coverage on `-44` is simulated. Other editions remain experimental. See [8K results](docs/G7_PRO_8K.md). |
| Community tests | On the [Dragon’s Dogma 2 Edition](https://github.com/RetroGamerGER/gamesir-native-linux/issues/2#issuecomment-8064232639), tit4nnub confirmed pause, input under `106b/xpad` and resume without unplugging the receiver on `-36`. Earlier tests confirmed all four motors. |
| Still to verify | [16 new receiver profiles](docs/G7_PRO_VARIANTS.md) on hardware, especially White and T4 Kaleid on `1004`, full suspend and shutdown, full control travel on Sunset BLVD, direct xpad input on `105e` and `0924`, and fresh Garuda installation. |
| Update channel | [Catalog revision 17](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/COMPACT_UPDATES.md) expires on 29 January 2027 at 20:34:17 UTC. New updates require a valid catalog. The last activated AppImage can still run offline after verification. |
| Security review | The [publication checks](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/PUBLIC_RELEASE_CHECK.md) cover release integrity. No separate security review date is recorded here for ALPHA.3. |

For each result, I record the date, receiver, kernel, app, driver, method and limits. Before moving beyond alpha, I want repeatable hardware results for installation, recovery and everyday input on the configurations I recommend.

## Who makes decisions

I developed this driver with extensive help from ChatGPT and Codex. Dot helps me follow reports and pull requests. Astra and Codex help analyze failures, prepare patches and run tests. I set priorities, review changes and test on real hardware. I decide when to install a test build, merge changes and publish a release.

My explicit request to publish a specific release authorizes one local signature for that release’s reviewed update catalog. Building or testing alone never authorizes signing. Any additional signature, including a separate catalog renewal, requires my approval.

## Reporting problems

[Report a setup or controller problem](https://github.com/RetroGamerGER/gamesir-native-linux/issues/new/choose) in English or German. Include the controller edition, receiver ID, distribution, kernel, app and driver versions. Describe what happened before the failure, whether it followed sleep, an update or a restart, and what restored input. Remove personal data and device serial numbers from logs.

For a suspected vulnerability, use private reporting when available. Otherwise, request a private contact without publishing sensitive details. I prioritize boot failures, unsafe privileged operations, data loss and loss of input. I document affected builds and recovery options before recommending an update.

## Maintenance schedule

These are my review targets. Hardware availability can affect timing.

- **Weekly** — Review reports, pull requests, security notices and catalog expiry. Prepare and test any renewal before the deadline.
- **Monthly and after kernel changes** — Check DKMS builds, module loading, receiver ownership and input after reboot. Record the kernel actually booted.
- **Quarterly** — Follow the [build guide](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/COMPACT_REBUILD.md) from the published source kit and verify that the instructions work without private chat history.

## Before a release

- [ ] Run [offline tests](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/TESTING.md). Record simulated, virtual-machine and physical results separately.
- [ ] Check the public upgrade path, cancellation, repair, removal and return to the stock driver on the affected receivers. List any untested paths.
- [ ] Test shutdown, reboot, sleep, long wireless idle and reconnection. Check buttons, battery, gyro and each motor separately. Keep calibration writes opt-in.
- [ ] Match the AppImage, embedded and standalone packages, source kit, build guide, [licenses](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/LICENSING.md) and checksums. Verify public downloads and the signed catalog with packaged clients.
- [ ] Publish known limits and recovery steps. Link the release from affected reports. Keep any outstanding hardware checks visible after an issue closes.

If I need to pause maintenance, I will update the README with the last tested release, known risks and a contact route. Build instructions, test evidence and recovery notes stay in the repository so another maintainer can pick up the work.

## Community credits

For every README edit, compare **Acknowledgements / Special Thanks** in [English](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/README.md) and **Dank und Lizenz** in [German](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/README.de.md) with their previous versions. Keep both sections in full, including the personal thanks, links and license references. Preserve the credit to Deadband and g7ctl as independent technical references, Micael Dias for battery reporting and tit4nnub for the Dragon’s Dogma 2 Edition patch and USB captures. Add new contributors in both languages.
