# Installing and removing GameSir Native Linux

**PRE-ALPHA — for experienced Linux testers.** Keep a keyboard available and know the recovery
procedure before enabling this experimental out-of-tree driver. This guide describes commands; it
does not execute or authorize installation.

This guide covers manual installation of `gamesir-native-dkms` on Arch-family `x86_64`.
Open the [release you intend to install](https://github.com/RetroGamerGER/gamesir-native-linux/releases)
and read its upgrade notes and hardware scope. Under **Assets**, download the exact
`gamesir-native-dkms` package named in the release notes (a `.pkg.tar.gz` or `.pkg.tar.zst` file) and
the `SHA256SUMS` from the same release. After [checking the target system](#1-check-the-target-system),
go to [package verification and installation](#3-review-and-install-the-package-with-the-service-inactive).
[Section 2](#2-build-without-installing) is for building your own package from source.

**Public downloads.** For [PRE-ALPHA.9](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/RELEASE_PRE_ALPHA_9.md)
on CachyOS or Garuda, the [alpha23 AppImage](DESKTOP_SETUP.md) contains
the same driver as `gamesir-native-dkms-0.1.0.alpha3-30-x86_64.pkg.tar.gz`.
Choose one installation method. The AppImage also sets up the calibration
helper and motor access for the current desktop user. The standalone
driver package does not do that.

If you have `-28` from [PRE-ALPHA.8](RELEASE_PRE_ALPHA_8.md),
`-26` from [PRE-ALPHA.7](RELEASE_PRE_ALPHA_7.md) or `-25` from
[PRE-ALPHA.6](RELEASE_PRE_ALPHA_6.md), leave the driver installed.
Download and verify alpha23, close games and controller tools, then
open the AppImage to request the upgrade. [PRE-ALPHA.5](RELEASE_PRE_ALPHA_5.md)
contains the earlier `-20.1` driver. The alpha2 online installer depends
on an expired package list. See [Switching to alpha23](COMPACT_UPDATES.md).

**Hardware scope.** On CachyOS, the alpha23 AppImage upgraded local
`-29` to `-30` with an active standard receiver (`3537:109c`) connected.
The controller reconnected after a separate service restart and again
after a PC reboot. The direct `-28` to `-30` upgrade has simulated coverage.
The earlier `-26` to `-28` upgrade used an idle receiver (`3537:0575`)
that returned to `3537:109c` after reboot and controller power-on. See
the [release audit](RELEASE_AUDIT.md) and
[earlier receiver-wait checks](FUNCTIONAL_INTEGRATION_AUDIT.md).

The standard G7 Pro supports direct startup or a transition from
`3537:100a` to `3537:109c`. ZZZ `3537:105e` starts on the same USB
instance. Since `-28` the driver also supports the Dragon’s Dogma 2 receiver
`3537:106b` with shared stick calibration and four motor channels.
The `106b` paths have only been tested with simulated devices.
[Issue #2](https://github.com/RetroGamerGER/gamesir-native-linux/issues/2)
remains open for hardware validation. USB ports are discovered dynamically.
The scope is 2.4 GHz wireless. Bluetooth and wired operation remain
unverified. Garuda KDE and CachyOS Gamescope have limited hardware coverage.

The standard model has confirmed normal input and four independent extra buttons; ZZZ's four
physical extra buttons remain unconfirmed. Steam paddle recognition needs the optional integration
below. Standard `FF_RUMBLE` controls the grip motors; separate trigger motors
need an application adapter through the local API. Raw IMU remains available; revision 8 adds
an opt-in experimental SDL gyro path with limited Eden controller-settings acceptance.
Precise gyro calibration remains paused. See [gyro scope and activation](SDL_EDEN_GYRO.md) and
[project status](../README.md#project-status-and-supported-scope).

## 1. Check the target system

Close games and Deadband; do not run concurrent controller configuration tools. Use the full source
tree at the reviewed commit, not the smaller DKMS build archive, for development tests. Read
[licensing](LICENSING.md) before distributing packages. Do not build as root.

```sh
uname -r
pacman -Q dkms python systemd kmod clang llvm lld make gcc binutils
test -f "/usr/lib/modules/$(uname -r)/build/Module.symvers"
cat "/usr/lib/modules/$(uname -r)/build/include/generated/utsrelease.h"
```

Install headers matching **each exact target kernel**, using the distribution's package names.
Generic `linux-headers` cannot replace another variant's headers. Also provide normal Arch
package-building tools. Resolve missing prerequisites separately; do not use partial database
refreshes or bypass dependencies. Secure Boot/enforced module signatures require signing/enrolment;
no bypass is provided.

## 2. Build without installing

From the full source-tree root, with prerequisites already present:

```sh
make test
make kernel
make tools
python -B scripts/package_alpha.py source --dest build/package-source
cd build/package-source
sha256sum -c SHA256SUMS
makepkg --cleanbuild
makepkg --packagelist
```

Use a new empty output directory for another build; existing output is preserved. These commands do
not load/install modules. Do not add `--nodeps`, `-s`, or `-i`. The DKMS archive is a build subset,
not the full repository/test environment. Save commit ID, logs, and package hash together. A locally
computed hash checks recorded bytes; it does not authenticate an untrusted download.

<a id="3-review-and-install-the-package-with-the-service-inactive"></a>
## 3. Review and install the package

**Revisions 24 through 30** include a first-install activation hook. On a live
desktop it verifies the DKMS build, enables the service for boot and starts
it. A first installation can immediately take control of the receiver. Close
games before confirming. Updates preserve the existing guarded handoff.
The published PRE-ALPHA.5 package retains its original manual activation.

In a shell such as Bash, enter the directory containing the package. Replace both example
values below, including the archive extension. Use the exact filename, including its revision and architecture, and keep the
`./` prefix. For a download, copy the 64-character hash from the line in the release's
`SHA256SUMS` that names that exact file. For a local build, use the exact archive reported
by `makepkg --packagelist` and the hash recorded for that build in section 2.

```sh
GS_PACKAGE='./REPLACE-WITH-EXACT-PACKAGE.pkg.tar.zst'
GS_SHA256='REPLACE-WITH-THE-64-CHARACTER-SHA256-FOR-THAT-FILE'

printf '%s  %s\n' "$GS_SHA256" "$GS_PACKAGE" | sha256sum --strict -c - &&
    pacman -Qip -- "$GS_PACKAGE" &&
    pacman -Qlp -- "$GS_PACKAGE"
```

Continue only if the hash check prints `OK` and the metadata and file list match the
selected release or reviewed local build. Check `Name` (`gamesir-native-dkms`), the full
`Version` including the package revision, and `Architecture` (`x86_64`).
Check the result of `pacman -Q gamesir-native-dkms` if a copy is already installed. An
ordinary upgrade must not replace a newer build with an older one. Read the selected
release's rollback notes before any deliberate downgrade.

Once these checks pass, install the same archive from the same shell and directory:

```sh
sudo pacman -U -- "$GS_PACKAGE"
```

Review the complete transaction; stop for unexpected packages, conflicts, stale databases, or a
required system upgrade. Do not use `--noconfirm`. Review host hooks: DKMS, boot-image/initramfs
rebuilds, module dependencies, snapshots, and systemd metadata reloads can occur. Read the
activation policy above before approving a first installation.

After installation, verify the package and DKMS result:

```sh
pacman -Q gamesir-native-dkms
pacman -Qkk gamesir-native-dkms
dkms status
systemctl is-active gamesir-native.service
systemctl is-enabled gamesir-native.service
```

The version from `pacman -Q` must match the full archive version reviewed above. Require DKMS
`installed` for the intended kernel. Expect active and enabled on a successful
live first installation of revisions 24 through 30. A masked unit stays masked.
For the public PRE-ALPHA.5 package, expect inactive and disabled before
manual activation. Inspect any errors before continuing.

For a separate optional check of the module file for the running kernel:

```sh
modinfo -k "$(uname -r)" -F version gs_native
modinfo -k "$(uname -r)" -F vermagic gs_native
```

The first field of `vermagic` should match `uname -r`. The module
version can stay at `0.1.0.alpha3` across package revisions. For a loaded
module compare `cat /sys/module/gs_native/srcversion` with
`modinfo -F srcversion gs_native`. Check the package revision and build
provenance as well. Revisions 28 through 30 require `acquire_100a`, `acquire_105e`,
`acquire_106b` and `acquire_109c` under `/sys/bus/usb/drivers/gs_native/`
before device acquisition. Never force an old module out of use.

## 4. Enable normal automatic operation

Skip enablement when the service is already running and enabled. Close
the AppImage before manual service work. Never start a new manager against
an incompatible module. Revisions 24 through 30 also require matching `return_xpad_100a`
and `return_xpad_105e` attributes. Reboot if the old module is still loaded.

```sh
sudo systemctl enable --now gamesir-native.service
systemctl is-active gamesir-native.service
systemctl is-enabled gamesir-native.service
sudo gamesir-native status
journalctl -u gamesir-native.service -b --no-pager
```

The service loads the module and manages supported interfaces. Connect the dongle, turn on the
controller: routine play needs no Deadband, terminal, password or extra button
press to establish native readiness. Receiver-only waiting is a valid pending
state, not a ready gamepad; fresh native IMU enables the runtime handoff. Check `GameSir G7 Pro`, normal controls, and
four extra buttons in an input tester. Steam integration is separate.
Free supported interfaces need no prior xpad binding. If xpad probed first,
only the validated GameSir interface is handed over. Do not blacklist xpad
globally; other Xbox controllers and the documented fallback can still need it.
For the successful Gamescope gyro startup case, connect the controller before
Steam starts; late arrival remains a separate known limitation.

`gamesir-native status` reads the manager's cached state through its protected administrative
socket; it is not a new direct USB status probe. An active session normally reports `returned:
false`. A persisted maintenance pause needs an intentional `sudo gamesir-native resume` only after
checking the reported state. Do not repeat resume or restart the service in a failure loop.

Starting with **installed** revision 25, the upgrade guard uses
`gamesir-native release-upgrade`. It can park a supported `109c` interface
after END, including while waiting for the controller. Starting with
installed revision 27 this also applies to `106b`. It checks the device identity and waits for a stable release.
No port power cycle or forced detach is used. A busy control device,
calibration or an unverified transition blocks the transfer. Close the
competing client and check status before retrying. This path does not apply
to removal. Revision 23 and 24 still run their older guard on the first
upgrade. The desktop app can defer that change to the next regular boot.

For updates, the guard releases ownership, stops the service, and unloads only the verified unused
native module. Check the new DKMS build, then deliberately restart/resume management; its pause
persists. Kernel updates also need matching headers and a successful target DKMS build before
booting. DKMS does not guarantee compatibility with every future kernel.

### Packaged receiver-wait default and local overrides

Packages with the receiver-wait default own `/usr/lib/modprobe.d/91-gamesir-native-receiver-wait.conf`,
mode0644, with `options gs_native receiver_wait=1`. The kernel's direct-load
parameter default remains false; the package supplies this policy to the
existing service, whose bootstrap/output/persistent/deferred-input flags are
unchanged. Installing a configuration never changes an already loaded module.

A file of the **same basename** under `/etc/modprobe.d/` takes precedence.
The previously tested manual `/etc/modprobe.d/91-gamesir-native-receiver-wait.conf`
therefore stays untouched and causes no package-file conflict. Do not add a
second differently named options file to override the value: use the same-name
local file. Set `options gs_native receiver_wait=0` there to opt out for the
next separately controlled module load; do not reload a live controller merely
to apply it. Keep unrelated options in their own existing files.

After activation read the effective value, not just the file:

```sh
cat /sys/module/gs_native/parameters/receiver_wait
sudo gamesir-native status
```

A pending receiver should report `receiver_wait`; a ready gamepad reports
`active`. `session_ms` is the legacy finite-test parameter, not a time limit on
`persistent_mode`. A manual update keeps the guarded pause until an intentional Resume.

### Optional persistent experimental gyro

For a separately approved revision-8-or-later gyro activation, follow the
[checked persistent-opt-in procedure](SDL_EDEN_GYRO.md#persistent-opt-in-installed-after-acceptance).
The local file `/etc/modprobe.d/90-gamesir-native-gyro.conf` sets
`options gs_native experimental_gyro=1`. Inspect existing options and the boot
load path first; do not overwrite an existing file or reload a live driver
without approval. This is a per-host choice, not the package default. In the
recorded setup the option was already active, so persisting it required no
runtime interruption. On CachyOS the standard model reported all three
gyro axes after reboot with both `-28` and `-30`. In alpha23, **Test gyro**
shows a live cube when this sensor is available. **Recenter** resets the
view only. The scale and accuracy remain unverified.

## 5. Optional Steam and CachyOS Gamescope integration

The kernel driver has no Steam dependency. `gamesir-native-steam` adds a conservative SDL mapping in
a new Plasma login; it preserves existing mappings and individual game bindings. A running Steam
process keeps its old environment. Close Steam normally and start a new login session when testing
persistence.

Build optional packages separately from the full source-tree root:

```sh
python -B scripts/package_steam.py source --dest build/steam-package-source
python -B scripts/package_steam.py source --component gamescope --dest build/gamescope-package-source
```

In each selected generated directory, verify `SHA256SUMS`, run `makepkg --cleanbuild`, inspect the
resulting archive and dependencies, then install only the reviewed package with `sudo pacman -U --
<reviewed-package>`. The Gamescope package additionally requires the base Steam package and
`gamescope-session-cachyos`; it is not generic Gamescope or SteamOS support. Check `systemctl --user
cat steam-launcher.service` and existing drop-ins first. The integration replaces only its
`ExecStart` with a wrapper that delegates to `/usr/lib/steamos/steam-launcher`. Changes to the
vendor start contract require rechecking it; see [Gamescope integration](STEAM_GAMESCOPE.md).

The `0.1.0.alpha3-1` Steam package adds the experimental `106b` mapping.
Check the front M button (M1) separately from Share on this variant.
Test all four paddles separately, together, and on release. They are Steam Input sources, not
additional XInput output buttons; a game's input API can still prevent direct in-game assignment.
Existing SDL mapping/file overrides can block the addition. Do not erase those overrides
indiscriminately. Flatpak and other session arrangements need separate validation.

## 6. Release ownership and recover safely

### Pause for xpad on driver -35

Close games and controller tools. Use **Pause** in alpha31 or run
`sudo gamesir-native pause`. Check `sudo gamesir-native status` and the
USB bindings below. The same receiver can stay plugged in. For a single
receiver, `return_state: xpad` means that interface 0 is now on xpad
under its own ID (`109c`, `106b`, `105e` or `0924`). Check actual inputs
separately, especially on Dragon’s Dogma 2. A spontaneous switch to
`100a/xpad` is reported as `stock`. Leave a blocked receiver paused and
follow the recovery steps below. To return to native play after a verified
pause use **Resume** or `sudo gamesir-native resume`.

### Strict release before removal

With a paused `109c/xpad` or `106b/xpad` receiver, resume before updating or
repairing the driver. To uninstall, wait for `100a/xpad` or unplug only
that receiver and wait for confirmed absence. An ordinary pause alone
cannot satisfy the uninstaller. Do not delete the manager state.

```sh
sudo gamesir-native release
sudo gamesir-native status
```

Require `returned: true` with no unresolved managed ownership, plus an independent check of the
actual USB identity and interface bindings. Read these from sysfs; USB addresses and port names can
change. Standard-model fallback means observed `3537:100a` with interface 0 bound to `xpad`
(normally interface 1 `usbhid`). ZZZ and Sunset BLVD can return to `xpad`
under `3537:105e` and `3537:0924`, respectively.
For `109c` or `106b`, require an observed return to `100a/xpad`. An xpad
binding on the native ID does not establish that return. Confirm ordinary
inputs separately.

A confirmed shutdown or reboot may end a verified `109c` or `106b` session
with `shutdown_quiesced`. During a systemd service stop or restart, driver
`-30` can release one verified `109c` or `106b` interface, even if the
controller is asleep. The service logs `service_detached` and saves
`restart_detached`. It can reclaim only the same free interface after a
successful device scan and a matching boot ID. Neither result establishes
a stock return for pause, release or removal.

If the journal reports `shutdown_blocked`, an earlier return was already
blocked and a different instance of the same model was on xpad at that
port. The service kept the lock and reported failure. Check the service
status and current bindings after boot before attempting any changes.

Read-only identity/binding listing; stop if metadata changes during the check:

```sh
python -B - <<'PY'
from pathlib import Path
for vendor in sorted(Path('/sys/bus/usb/devices').glob('*/idVendor')):
    if vendor.read_text().strip() != '3537':
        continue
    device = vendor.parent
    print(device.name, '3537:' + (device / 'idProduct').read_text().strip())
    for interface in sorted(device.parent.glob(device.name + ':*')):
        driver = interface / 'driver'
        print(' ', interface.name, driver.resolve().name if driver.is_symlink() else 'unbound')
PY
```

### Reconnect for native play on driver -34

If release times out, preserve the error and check `sudo gamesir-native status`.
Leave the receiver plugged in. For Xbox mode keep management paused. A late
return to `100a/xpad` is still detected. Never repeat the release command.

To play through GameSir again, use **Reconnect GameSir** in alpha30 or run
`sudo gamesir-native recover` once **only** if the current status is
`paused=true`, `returned=false`, `return_state=recoverable`. Close games,
Steam and controller tools first. The same service must still be running.
Only one unchanged `109c` or `106b` receiver with a confirmed session end
qualifies. The driver checks the device again and attempts one native start.
Verify `claim_reason=recover`, `paused=false` and either `active` or
`receiver_wait`. In the latter case switch on the controller. Check live
inputs before playing. This action resumes native management and cannot
authorize package removal. If it fails, stop and inspect status again.

Do not reset USB, guess a mode command, force-unload a module or bypass
the package guards. If a verified stuck managed dongle cannot recover, keep automatic management
paused, physically unplug only that dongle, and wait for confirmed absence and cleared ownership.
Absence is not proof of normal gamepad function. After stopping management, reconnect and inspect
its new identity/bindings before testing input. An unexpected identity or unresolved ownership
requires diagnosis, not another bootstrap attempt.

## 7. Complete removal

Close games, Steam, Deadband and the Control Center. Inventory packages with
`pacman -Q` using each of the five names below. Check separately whether the
GUI installed a package executor or user desktop launcher. If the core is
absent, continue directly to the optional package inventory and removal steps.
When the core is installed, prevent its next automatic start, then release:

```sh
sudo systemctl disable gamesir-native.service
sudo gamesir-native release
```

Proceed only after the recovery checks above, then stop the service. If it was never started and has
no socket, skip the unavailable release call; the removal guard must still confirm empty ownership
and no native bindings.

```sh
sudo systemctl stop gamesir-native.service
```

Check each package with `pacman -Q <name>`. Remove **only installed packages**, in this order, one
reviewed transaction at a time; skip absent optional packages:

```sh
sudo pacman -R gamesir-native-steam-gamescope
sudo pacman -R gamesir-native-trigger-bridge
sudo pacman -R gamesir-native-tmr-helper
sudo pacman -R gamesir-native-steam
sudo pacman -R gamesir-native-dkms
```

The native package's `AbortOnFail` guard blocks removal for unresolved ownership, bindings, live
module references, or incomplete shutdown. Do not use force or `--nodeps`. Review DKMS and
boot-image hooks again. Read-only verification after removal:

```sh
pacman -Q gamesir-native-dkms
pacman -Q gamesir-native-steam
pacman -Q gamesir-native-steam-gamescope
pacman -Q gamesir-native-trigger-bridge
pacman -Q gamesir-native-tmr-helper
dkms status
test ! -d /sys/module/gs_native
systemctl show gamesir-native.service -p LoadState -p ActiveState -p MainPID -p ControlPID
test ! -e /usr/bin/gamesir-native-steam
test ! -e /etc/xdg/plasma-workspace/env/90-gamesir-native-steam.sh
test ! -e /usr/share/gamesir-native-steam/session.sh
test ! -e /usr/lib/gamesir-native-steam/gamescope-launcher
test ! -e /usr/lib/systemd/user/steam-launcher.service.d/50-gamesir-native.conf
test ! -e /usr/bin/gamesir-native-trigger-bridge
test ! -e /usr/lib/gamesir-native/trigger_bridge/libgamesir-trigger-sdl2.so
test ! -e /usr/lib/gamesir-control-center/tmr-maintenance/execute
test ! -e /usr/share/polkit-1/actions/io.github.RetroGamerGER.gamesir_native.control_center.tmr.policy
test ! -e /usr/lib/modprobe.d/91-gamesir-native-receiver-wait.conf
test ! -e /run/gamesir-native/control.sock
test ! -e /run/gamesir-native-haptics/control.sock
systemctl --user cat steam-launcher.service
```

The five package queries should now report “not found”; absence checks should succeed. Require
no GameSir DKMS entry, no loaded native module, no running service processes, no remaining native
bindings, and no project Steam override in the merged user unit. Recheck sysfs and normal `xpad`
inputs on reconnected hardware. Do not remove `xpad`, `usbhid`, or unrelated DKMS modules.

For the Steam integrations, check that their packaged wrappers/drop-in are gone, then reload user
systemd metadata and start a fresh session. Existing processes or a lingering user manager may
retain the old mapping. Remove only the exact project-added mapping if necessary; preserve unrelated
SDL values, Steam names, and game profiles. Package removal alone does not erase inherited
environments.

If the experimental gyro opt-in was added separately, package removal does
not own or remove `/etc/modprobe.d/90-gamesir-native-gyro.conf`. Review its
contents and remove only that deliberately added file when opting out or
completing removal; preserve other modprobe configuration. Removing the file
does not alter an already loaded module. If a later boot-image rebuild copied
it into an early-load path, review that image as well before declaring removal
complete. The recorded activation itself did not rebuild boot images.

The vendor receiver-wait file is package-owned and removed with
the core package. A separately created same-name `/etc/modprobe.d/` override
is user-owned and is intentionally retained. Inspect and remove only that
explicitly added override when completing removal; preserve unrelated options
and record its prior contents. Its removal does not alter a loaded module.
Never remove or overwrite the vendor path by hand while its package is installed.

Remove a game-specific Trigger Bridge launch option if you added it. Use the
[TMR removal steps](TMR_SETUP.md#remove-the-optional-feature) for a separately
created `/etc/modprobe.d/92-gamesir-native-tmr.conf`. Controller-stored
calibration survives removal.

### Separate Control Center files

The standalone AppImage and its desktop entry belong to the user who placed
them. Close the application and inspect the launcher's `Exec` path before
removing those exact files. The first-run package executor is installed
separately from the five packages. Inventory
`/usr/lib/gamesir-control-center/package-executor/`, its
`io.github.RetroGamerGER.gamesir_native.control_center.packages.policy` in
`/usr/share/polkit-1/actions/`, the executor COPYING file under
`/usr/share/licenses/gamesir-control-center-executor/` and the dedicated
`/var/cache/gamesir-control-center/`. Compare each file, mode and owner
against the matching reviewed AppImage's `helper-payload/`. Check package
ownership using `pacman -Qo` before any manual removal.

For a matching, inactive first-run setup, remove its verified policy first,
then its reviewed executor files and COPYING. Use `rmdir` for the resulting
empty project directories. Check that the package policy action and executable
are absent. The cache may contain protected catalog state and the executor
parent can contain retained migration backups or the separate TMR helper.
Review these individually before any deliberate cleanup. A partial setup,
changed file or interrupted migration needs the recovery instructions before
deletion. If the earlier authorization-only helper was installed, review its
own policy and file inventory as well. See [first-run setup and recovery](CONTROL_CENTER_FIRST_RUN.md)
and [authorization helper](CONTROL_CENTER_AUTHORIZATION.md).

### Optional retained-state cleanup

Removal intentionally leaves `/var/lib/gamesir-native/state.json`, the dedicated haptics group,
and deliberate memberships. No service socket means no motor access. These cleanup steps are
optional: first prove all five packages absent, the service stopped, the module absent, and all
ownership resolved. Preserve any desired private evidence before deleting state.

The manager normally writes only `state.json`; an interrupted save can leave `state.new`. Do not
discard that file or any unexpected entry automatically. This bounded command checks the private
directory and empty leases, deletes only `state.json`, then removes only the empty directory:

```sh
sudo python -B - <<'PY'
import json, stat, subprocess
from pathlib import Path
directory = Path('/var/lib/gamesir-native')
for package in ('gamesir-native-dkms', 'gamesir-native-steam', 'gamesir-native-steam-gamescope',
                'gamesir-native-trigger-bridge', 'gamesir-native-tmr-helper'):
    result = subprocess.run(['pacman', '-Q', package], capture_output=True)
    if result.returncode != 1:
        raise SystemExit('STOP: package present or package query failed')
result = subprocess.run(['systemctl', 'show', 'gamesir-native.service',
                         '-p', 'LoadState', '-p', 'ActiveState', '-p', 'MainPID', '-p', 'ControlPID'],
                        capture_output=True, text=True)
properties = dict(line.split('=', 1) for line in result.stdout.splitlines() if '=' in line)
if (properties.get('LoadState') != 'not-found' or properties.get('ActiveState') != 'inactive'
        or properties.get('MainPID') != '0' or properties.get('ControlPID') != '0'):
    raise SystemExit('STOP: service absence/stop not verified')
if Path('/sys/module/gs_native').exists():
    raise SystemExit('STOP: native module still loaded')
metadata = directory.lstat()
if not stat.S_ISDIR(metadata.st_mode) or metadata.st_uid != 0 or metadata.st_mode & 0o077:
    raise SystemExit('STOP: unexpected state directory ownership/type/permissions')
entries = {entry.name for entry in directory.iterdir()}
if entries == {'state.json'}:
    state = directory / 'state.json'
    metadata = state.lstat()
    if (not stat.S_ISREG(metadata.st_mode) or metadata.st_uid != 0
            or metadata.st_mode & 0o077 or metadata.st_size > 1024 * 1024):
        raise SystemExit('STOP: unexpected state file')
    data = json.loads(state.read_text())
    if type(data) is not dict or data.get('leases') != {}:
        raise SystemExit('STOP: invalid state or unresolved ownership')
    state.unlink()
elif entries:
    raise SystemExit('STOP: unexpected state entries; investigate before cleanup')
directory.rmdir()
print('Removed only verified state.json and its empty directory')
PY
```

If the directory is already absent, skip this command. No recursive deletion or recovery-state
bypass is intended. Stop if the preconditions cannot be independently confirmed.

After checking ownership and emptiness, remove only existing empty runtime directories if desired:

```sh
sudo rmdir -- /run/gamesir-native-haptics
sudo rmdir -- /run/gamesir-native
```

Skip absent directories. Unexpected remaining files or sockets require investigation; `rmdir`
refuses a nonempty directory. These runtime paths also normally disappear at shutdown.

Inspect the dedicated group and primary/supplementary users before changing it:

```sh
getent group gamesir-native-haptics
getent passwd
id -nG "$USER"
```

Only if **you deliberately added your own membership for this project**, remove that membership:

```sh
sudo gpasswd -d "$USER" gamesir-native-haptics
```

Recheck group membership, passwd GIDs, and other uses. Only if the group has no remaining users
or unrelated purpose, remove this specific group:

```sh
sudo groupdel gamesir-native-haptics
```

Preserve shared configuration, journals, snapshots, other groups, and unrelated SDL values.
Package removal/cleanup does not reverse host hooks byte for byte: rebuilt boot images, snapshots,
journal records, and already inherited process environments are not automatically undone.
