# Dragon’s Dogma 2 Edition · Direct xpad pause and stock return

## Optional direct pause comparison on driver -35

Use the precautions and read-only identity checks below. Start with one
active, paired controller and note the original claim ID, current USB ID,
bus, address and IF0 owner. Run `sudo gamesir-native pause` once. Record
elapsed time, `return_state`, `end_confirmed`, `xpad_confirmed` and the
new USB observations. With `106b/xpad`, verify the **same** USB instance
and try both sticks, triggers, D-pad and face buttons in a local input
viewer. Record missing inputs separately. A natural `100a/xpad` return
answers a different question. Close the viewer, then use
`sudo gamesir-native resume` only after a confirmed pause and check the
native connection again. Stop on any uncertainty. Do not retry an
unconfirmed handoff, delete state or force a USB mode. Keep personal
paths, serial numbers and raw tokens private.

## Original stock-return comparison on drivers -33 and -34

Does [the difference between `100a` and `106b` starts](https://github.com/RetroGamerGER/gamesir-native-linux/issues/2#issuecomment-8032370321)
persist with the controller on and the manager `active` in both cases?

## Before starting

This optional PRE-ALPHA test interrupts input and can leave management paused.
Use a recoverable test system with a keyboard and an already running `-33` or `-34`
service. Close games, Steam and controller tools. Use the same single receiver,
USB port, paired controller and kernel throughout. Keep the controller on in
2.4 GHz mode. Use only the command line on Arch.

```sh
pacman -Q gamesir-native-dkms
uname -r
systemctl is-active gamesir-native.service
```

Use the following **read-only checks** before the claim, just before release
and immediately afterwards. Match the bus and device number from `lsusb` to
**If 0** in the USB tree. Device numbers can change.

```sh
sudo /usr/bin/gamesir-native status
lsusb -d 3537:
lsusb -t
```

## One observation per starting ID

Either order is fine. Skip unavailable cases. Do not force a mode change,
reboot or restart the service to produce an ID.

| Case | Immediately before `resume`, while safely paused |
| --- | --- |
| A | `3537:100a`, interface 0 on `xpad` |
| B | `3537:106b`, interface 0 free or on `xpad` |

1. Stop on errors, blocked devices, maintenance or unexpected hardware.
   For A or B require `paused=true` and `returned=true`, then run
   `sudo /usr/bin/gamesir-native resume` once. If already active, skip resume
   and report separately with the pre-claim ID marked unknown.
2. After startup, repeat the checks. Require `phase=active` and
   `106b/gs_native`. In A or B, `origin_pid` and `claim_driver` must match
   the ID and binding recorded before resume. Stop on any mismatch.
3. Keep the controller still for five seconds and leave all buttons untouched.
   Run **once** and let the command finish, even if the return times out.

   ```sh
   time sudo /usr/bin/gamesir-native release
   echo "$?"
   ```

4. Repeat the checks **before** touching the receiver. Record the command's
   duration separately from the service's 30-second return deadline. Count a
   confirmed return only with `returned=true` and independent `100a/xpad`
   observations. Leave management paused between cases.

## If return fails

End the comparison and keep management paused. A `blocked` phase remains
unresolved even with `return_state=native`. Never retry release, clear state,
force a driver bind or use `release-upgrade`.

On `-34`, after recording the failed result, you can separately choose
[native recovery](INSTALLATION.md#reconnect-for-native-play-on-driver--34)
if status still says `recoverable`. Keep the same receiver plugged in.
Record the result of this one attempt separately, including the phase,
observed ID, driver, claim reason and whether actual gamepad input works.
Stop here if native play resumes. This does not count as an Xbox return.

For a known stuck receiver with
confirmed pause, unplug only that receiver. Wait at least ten seconds and use
the checks to verify absence, no retained device, no errors and `returned=true`.
Reconnect to the same port and recheck while paused. Record
`physically_absent` separately from any later `100a/xpad` observation.
Stop if uncertain. Resume only by choice after [safe recovery](INSTALLATION.md#6-release-ownership-and-recover-safely).

## Reply template

Copy only the fields below. Omit raw logs, paths, serials, hostnames, tokens
and unrelated USB devices. Use `unknown` for missing values.

```text
Driver / kernel / bcdDevice / controller power:
Case and order / starting USB ID and If 0 driver:
Before release: origin_pid, claim_reason, claim_driver, phase, observed_pid, observed_driver
Bootstrap: state, pad, imu, handover
Release: exit code, elapsed seconds, paused, returned, phase, end_confirmed, return_state
After release: USB ID and If 0 driver, observed_pid, observed_driver
Any recovery steps and observations, in order:
```

Read `paused`, `returned` and `return_state` at the top level, per-device
values under `devices` and startup flags under
`bootstrap_diagnostic.reported_kernel_status`. `pad` and `handover` describe
startup only. For recovery, match each `recent_failures` record to its
`source_instance` locally. Keep those identifiers private.
