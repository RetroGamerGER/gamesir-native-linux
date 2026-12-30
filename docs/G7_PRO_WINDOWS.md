# Classic G7 Pro · alpha46 offline verification

This local build pairs with driver revision 44. See [settings and limits](G7_PRO_SETTINGS.md).
The Windows observations concern the original G7 Pro on USB 3537:105d and
3537:105e. They do not identify a colour, prove identical internals across
editions or change support for the G7 Pro 8K.

## Evidence and limits

Seven Windows captures contained 17 complete profile snapshots. Each comprised
five 480-byte banks and 511 bytes of shared data. Matching 935 replies to their
requests and comparing 134 captured writes showed why a broad initialization
write is unsafe. After one early change and undo, 123 positions still differed
from the baseline. This happened before either firmware update. There is no
evidence that the updates themselves changed those positions.

* Only banks 1–4 can be edited. If the device reports bank 5, leave Shift and
  read again. Do not select another bank automatically.
* The 18 version replies cover controller 6.2.8 and 6.3.9, with receiver 6.0.7
  or 6.1.5 when present. The optional query is only for reads. The versions are
  display data. No update, bootloader or firmware transfer commands are provided.
* Stick resolution was changed at offset 50 in all six observed selections.
  Do not assume the meaning of offset 82 or write a second resolution there.
* A curve's shape number is insufficient to reconstruct its ten bytes. Use the
  full preset for the specific axis when restoring an earlier variant. An
  unrecognized or blank curve cannot be overwritten by the editor.
* The stick and trigger status masks differ. The successful wireless trigger
  sequence progressed through 0c/00, 0c/04 and 0c/0c. After the completion
  command, a fresh idle report on the same connection is required. In a separate
  run the connection ended before completion. A later connection cannot confirm
  that attempt. No separate trigger exit command was observed. On interruption
  release the local lease and ask the user to power-cycle the controller.
* Trigger calibration is limited to the supported native 105e receiver.
  A matching wired reference does not authorize claiming a cable device.
  Calibration can change persistent device state. No calibration backup format
  was identified. The Linux hardware path awaits a separate supervised test.

## Regression coverage

Use the repository's offline test targets. Synthetic tests cover the profile
allowlist, exact curve points, readback, controller replacement, privileged
request parsing, trigger start, cancellation, timeout, completion and UI.
The additional private capture comparison operates on in-memory copies.
It verifies the profile images and state transitions without opening USB
devices. Original captures, firmware and personal settings are excluded.
