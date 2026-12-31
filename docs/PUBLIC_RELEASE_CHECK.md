# ALPHA.4 · Release checklist

[Release files and checksums](RELEASE_ALPHA_4.md) · [Hardware results](RELEASE_AUDIT.md)
· [Update policy](COMPACT_UPDATES.md) · [Download record](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/evidence/ALPHA4_PUBLICATION_20261231.json)

- Compare [tag v0.1.0-pre-alpha.19](https://github.com/RetroGamerGER/gamesir-native-linux/tree/v0.1.0-pre-alpha.19)
  with [the tested app snapshot](https://github.com/RetroGamerGER/gamesir-native-linux/actions/runs/52975194994)
  `e944c0b181618f7848e4730f9ebc08bb5439a5d1`. The 232 driver sources
  belong to `de5bdf7abb1b41aef082005770698f463d8d4fe9`.
- Check all eight anonymous downloads, both identical AppImages, all 77
  components, the embedded driver against the standalone package and six
  packaged self-tests. Preserve all 148 assets of the earlier 18 releases.
- Verify compact revision 18 against the pinned key and public files for
  alpha47, driver `0.1.0.alpha3-44` and corresponding sources. The catalog
  expires on 30 January 2027 at 13:41:32 UTC.
- Check 13 earlier readers, including nine automatic handoffs starting
  with alpha25. Verify offline menu migration and failed updates.
- Check that an eligible Steam package upgrades to `0.1.0.alpha3-4`
  without reinstalling a healthy driver. Preserve disabled integrations
  and custom mappings. Separate the real Plasma and nested Gamescope
  tests with the red G7 Pro from the simulated receiver profiles.

# ALPHA.3 · Release checklist

[Release files and checksums](RELEASE_ALPHA_3.md) · [Hardware results](RELEASE_AUDIT.md)
· [Update policy](COMPACT_UPDATES.md) · [Download record](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/evidence/ALPHA3_PUBLICATION_20261230.json)

- Compare [tag v0.1.0-pre-alpha.18](https://github.com/RetroGamerGER/gamesir-native-linux/tree/v0.1.0-pre-alpha.18) with the
  [tested corrected app snapshot](https://github.com/RetroGamerGER/gamesir-native-linux/actions/runs/52834999442)
  `9a10cef7a621b0aae6bea8716f99c979d9fab1f0`. The 232 driver source files
  come from `de5bdf7abb1b41aef082005770698f463d8d4fe9`. The earlier alpha46
  build with clipped toolbar buttons has the same version and size.
  Verify the SHA-256 digest before use.
- Check all eight anonymous downloads and the six packaged self-tests.
  Both AppImage filenames must contain the same bytes. Compare the
  embedded driver with the standalone package and verify all 77 components
  against the source archive. Preserve the 140 files of the earlier
  17 releases.
- Verify compact revision 17 against the pinned key and the downloaded
  assets for alpha46, driver `0.1.0.alpha3-44` and corresponding sources.
  It expires on 29 January 2027 at 20:34:17 UTC.
- Check all twelve earlier catalog readers. Test automatic handoff from
  alpha25, 26, 27, 28, 31, 32, 33 and 37. Alpha18, 19, 21 and 23 require
  a manual download. Test menu changes, offline starts and failures.
- Confirm the toolbar remains visible with 8K setup present. Distinguish
  the red G7 Pro tests with driver `-44` from the earlier Phantom Blade Zero
  hardware tests. Other 8K editions remain experimental and require XInput.

# ALPHA.2 · Release checklist

[Release files and checksums](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/RELEASE_ALPHA_2.md)
· [Hardware results](RELEASE_AUDIT.md) · [Update policy](COMPACT_UPDATES.md)
· [Download record](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/evidence/ALPHA2_PUBLICATION_20261228.json)

**G7 Pro 8K has only been simulated.** No physical 8K hardware was
used. The red G7 Pro results apply to the standard model.

- Verify [tag v0.1.0-pre-alpha.17](https://github.com/RetroGamerGER/gamesir-native-linux/tree/v0.1.0-pre-alpha.17)
  against [tested app snapshot](https://github.com/RetroGamerGER/gamesir-native-linux/actions/runs/52386164414)
  `bd4ce40cc1e08b8f8ed93bab28bc591cabdf7285`. The 218 driver source files
  come from `6d3ea3b757ba3d6fc77ef50c81a7b8c53e8746c7`.
- Check all eight anonymous downloads and the six packaged self-tests.
  Both AppImage filenames must contain the same bytes. Compare the
  embedded driver with the standalone package and verify all 77 components
  against the source archive. Preserve the 132 assets of the earlier
  16 releases.
- Verify compact revision 16 with the pinned public key, and compare the
  signed sizes and hashes with the downloads. It expires on 27 January 2027
  at 21:09:16 UTC. The signature covers alpha37, driver `0.1.0.alpha3-38`
  and the source archive. Preserve the existing download paths.
- Verify all eleven earlier catalog readers before updating the feed.
  Alpha25, 26, 27, 28, 31, 32 and 33 must start the verified download
  and confirm the handoff. Alpha18, 19, 21 and 23 require manual download.
  Check menu changes, offline reopening and interrupted updates separately.

# ALPHA.1 · Release checklist

[Download and verification](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/RELEASE_ALPHA_1.md) · [Hardware results](RELEASE_AUDIT.md)
· [Update policy](COMPACT_UPDATES.md) · [Download record](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/evidence/ALPHA1_PUBLICATION_20261225.json)

**GameSir Native Linux ALPHA.1 · 20 G7 Pro Receiver Profiles (Driver -37)**
pairs Control Center `0.1.0.alpha33` with `gamesir-native-dkms 0.1.0.alpha3-37`.

- The [tag](https://github.com/RetroGamerGER/gamesir-native-linux/tree/v0.1.0-pre-alpha.16)
  identifies the [tested](https://github.com/RetroGamerGER/gamesir-native-linux/actions/runs/51805257269)
  snapshot `42e25b8d8d236ab2e249e522a544c816093798e1`. The driver source
  matches `1c5b2d9ae08cdeeed1d0a1c6c353274d661c04b2`.
- All eight public downloads match their local builds. Both AppImage
  filenames serve the same bytes. The downloaded app passed six self-tests.
  The previous 15 releases retain their 124 assets.
- The signature on compact revision 15 binds the application, driver and
  source archive. The catalog expires on 24 January 2027 at 15:12:47 UTC.
  The original update clients need the technical tag and PRE-ALPHA filename.
- Before activating the feed, isolated clients from alpha25, 26, 27,
  28, 31 and 32 started the signed target and acknowledged the handoff.
  Fourteen launcher scenarios checked menu migration, retention of the
  previous image and reopening offline. Alpha18, 19, 21 and 23 can check
  the catalog and need a manual AppImage download.

# PRE-ALPHA.15 · Release checklist

[Download and verification](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/RELEASE_PRE_ALPHA_15.md)
· [Hardware results](RELEASE_AUDIT.md) · [Update policy](COMPACT_UPDATES.md)

**GameSir Native Linux PRE-ALPHA.15 · Shutdown Fix After Suspend (Driver -36)**
pairs Control Center `0.1.0.alpha32` with `gamesir-native-dkms 0.1.0.alpha3-36`.

- The [tag](https://github.com/RetroGamerGER/gamesir-native-linux/tree/v0.1.0-pre-alpha.15)
  identifies tested app snapshot `7faeb341492e0dd613ecfd81b4ef50e387ea6c27`.
  [GitHub checks](https://github.com/RetroGamerGER/gamesir-native-linux/actions/runs/51636428317)
  passed. The snapshot contains the previous guide and update catalog.
  Follow the [alpha32 rebuild instructions](COMPACT_REBUILD.md).
- Verify both the separate driver package and the copy in the AppImage
  against SHA-256 `d8ec67a45569977d237eb14dddb599c48ebc0fb59ed4d8a695ba6cd84492f95e`.
  Match all seven files to the release guide.
- The reviewed compact catalog received one local signature for revision 14.
  It expires on 23 January 2027 at 17:37:30 UTC. All ten published app
  versions from alpha18 to alpha32 accepted it in isolated tests. They
  rejected modified signatures, expired records and unsigned data.
  This release includes historical launcher receipts for revisions 9–13.
- Verify public downloads, independent signature checks, self-tests and
  updater behavior before deploying the signed catalog on `main`.
  Preserve the legacy catalog and all earlier release assets.

## Publication record for PRE-ALPHA.15

All [seven public downloads](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/evidence/PRE_ALPHA15_PUBLICATION_20261224.json)
of the [December 24 pre-release](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.15)
matched the reviewed sizes and SHA-256 digests. The downloaded AppImage
passed six self-tests. The archive, 77 components, distribution lock,
signing policy and driver matched the source build. All 205 files in
the driver source archive matched `f497ea0`. The 117 files from the
14 earlier releases retained their IDs, names, sizes and digests.

The automatic updaters in alpha25, alpha26, alpha27, alpha28 and alpha31
used the signed candidate catalog to download the public alpha32 AppImage
and check its startup response. These tests stopped before driver setup.
Twelve separate tests covered menu updates and offline reopening in
temporary homes. Package checks covered drivers -32, -35 and -36 using
the public packages and simulated installation records.

# PRE-ALPHA.14 · Release checklist

[Download and verification](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/RELEASE_PRE_ALPHA_14.md)
· [Hardware results](RELEASE_AUDIT.md) · [Update policy](COMPACT_UPDATES.md)

**GameSir Native Linux PRE-ALPHA.14 · Direct xpad Handoff (Driver -35)**
pairs Control Center `0.1.0.alpha31` with `gamesir-native-dkms 0.1.0.alpha3-35`.

- The [tag](https://github.com/RetroGamerGER/gamesir-native-linux/tree/v0.1.0-pre-alpha.14)
  points to tested snapshot `d49aa86f67a2e21f8dac0aa12d1d2d95d0eceb3d`.
  [GitHub checks](https://github.com/RetroGamerGER/gamesir-native-linux/actions/runs/51609829239)
  passed. The snapshot retains the older catalog and rebuild guide.
  Use the [alpha31 build instructions](COMPACT_REBUILD.md).
- Verify both the standalone driver and the copy in the AppImage against
  SHA-256 `acd1cd405cdc03d4d4800faf73823b48e9d1095275f2640054043459b2368f99`.
  Match all seven files to the release guide.
- The reviewed compact catalog received one local signature for revision 13.
  It expires on 23 January 2027 at 14:55:33 UTC. All nine published app
  versions from alpha18 to alpha31 accepted it in isolated tests. They
  rejected modified signatures, expired records and unsigned data.
  This build includes historical launcher receipts for revisions 9–12.
- Keep the existing public catalog until public downloads, independent
  signature verification, updater tests and self-tests succeed.
  Preserve the legacy catalog and all earlier release assets.

## Publication record for PRE-ALPHA.14

All [seven public downloads](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/evidence/PRE_ALPHA14_PUBLICATION_20261224.json)
of the [December 24 pre-release](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.14)
matched the reviewed sizes and SHA-256 digests. The downloaded AppImage
passed six self-tests. The archive, 77 components, distribution lock,
signing policy and driver matched the source build. All 205 files in the
driver source archive matched `738272e`. The 110 assets from the 13
earlier releases retained their IDs, names, sizes and digests.

Using the locally signed catalog, each of the alpha25 through alpha28
updaters downloaded the public alpha31 AppImage and verified its startup
response. These checks stopped before driver installation. Ten separate
tests used the public files in temporary homes to verify menu migration,
retention and offline reopening. The packaged app also checked the
driver package metadata and expected file hashes from -32 through -35
using simulated installation records.

# PRE-ALPHA.13 · Release checklist

[Download and verification](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/RELEASE_PRE_ALPHA_13.md)
· [Update tests](RELEASE_AUDIT.md) · [Update policy](COMPACT_UPDATES.md)

**GameSir Native Linux PRE-ALPHA.13 · Automatic Menu Updates (Driver -32)**
pairs Control Center `0.1.0.alpha28` with `gamesir-native-dkms 0.1.0.alpha3-32`.

- The [tag](https://github.com/RetroGamerGER/gamesir-native-linux/tree/v0.1.0-pre-alpha.13)
  points to tested snapshot `0e141179b40a73d3648783e5debaab9627097959`.
  [GitHub checks](https://github.com/RetroGamerGER/gamesir-native-linux/actions/runs/51574869509)
  passed. The snapshot retains the older catalog and rebuild guide.
  Use the [alpha28 build instructions](COMPACT_REBUILD.md).
- Check the seven release files together. The embedded and standalone driver
  packages match PRE-ALPHA.12, SHA-256
  `8e2515827d57670eeaa2c9d9d3d70e8e5351a9d445f7af8df02366d25796e94b`.
- One local signature was authorized for compact revision 12. It expires
  on 23 January 2027 at 11:21:59 UTC. Alpha18, alpha19, alpha21, alpha23,
  alpha25, alpha26, alpha27 and alpha28 accepted it offline. Modified
  signatures were rejected. Keep revisions 9 through 11 as authenticated
  evidence of historical menu launchers in this build.
- Confirm the public files before advancing the channel. Preserve the
  legacy catalog and all earlier release assets.

## Publication record for PRE-ALPHA.13

All [seven public downloads](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/evidence/PRE_ALPHA13_PUBLICATION_20261224.json)
of the [December 24 pre-release](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.13)
matched the reviewed sizes and SHA-256 digests. The downloaded AppImage
passed six self-tests. The archive, 77 components, distribution lock,
signing policy and driver matched the source build. All 103 assets from
the 12 earlier releases retained their IDs, names, sizes and digests.

Using the locally signed catalog, the alpha25, alpha26 and alpha27
updaters each downloaded the public alpha28 AppImage and checked its
readiness response. The test stopped before driver setup. Separate
[menu migration tests](RELEASE_AUDIT.md) exercised the acknowledged
handoff in disposable directories with the public files.

# PRE-ALPHA.12 · Release checklist

[Download and verification](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/RELEASE_PRE_ALPHA_12.md)
· [Update tests](RELEASE_AUDIT.md) · [Update policy](COMPACT_UPDATES.md)

**GameSir Native Linux PRE-ALPHA.12 · Automatic AppImage Cleanup (Driver -32)**
pairs Control Center `0.1.0.alpha27` with `gamesir-native-dkms 0.1.0.alpha3-32`.

- The [tag](https://github.com/RetroGamerGER/gamesir-native-linux/tree/v0.1.0-pre-alpha.12)
  points to the tested build snapshot `11f297ff524b35677cdc5f00be882fe6449147a3`.
  [GitHub checks](https://github.com/RetroGamerGER/gamesir-native-linux/actions/runs/51560958528)
  passed. The snapshot includes the prior release's catalog and guide.
  Use the [alpha27 build instructions](COMPACT_REBUILD.md).
- The embedded driver and standalone package match PRE-ALPHA.11,
  SHA-256 `8e2515827d57670eeaa2c9d9d3d70e8e5351a9d445f7af8df02366d25796e94b`.
- One local signature was authorized for catalog revision 11. It expires
  on 23 January 2027 at 09:57:14 UTC. Offline tests used alpha18, alpha19,
  alpha21, alpha23, alpha25, alpha26 and alpha27 with empty and populated
  caches. All seven accepted revision 11 and rejected modified signatures.
  Both alpha25 and alpha26 could fetch the new app with the prior
  catalog cached. The test stopped before driver setup.
- Check every public download before advancing the compact channel.
  The original update channel and prior release files stay unchanged.

## Publication record for PRE-ALPHA.12

All [seven public downloads](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/evidence/PRE_ALPHA12_PUBLICATION_20261224.json)
of the [December 24 pre-release](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.12)
matched the reviewed sizes and SHA-256 digests. The downloaded AppImage
passed six self-tests. The source archive, distribution lock, signing policy,
embedded package and inventory of 77 components passed verification.
All 96 assets from the 11 prior releases retained their IDs, names, sizes
and digests.

With catalog revision 11 supplied locally, isolated alpha25 and alpha26
starters downloaded alpha27 from GitHub and verified its startup response.
The tests withheld permission for system setup. A separate simulation
with the three signed downloads covered the successful handoff and
cleanup. The [update audit](RELEASE_AUDIT.md) describes the error cases.

# PRE-ALPHA.11 · Release checklist

[Download and verification](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/RELEASE_PRE_ALPHA_11.md)
· [Driver validation](RELEASE_AUDIT.md) · [Update policy](COMPACT_UPDATES.md)

**GameSir Native Linux PRE-ALPHA.11 · G7 Pro Sunset BLVD (Driver -32)**
pairs Control Center `0.1.0.alpha26` with `gamesir-native-dkms 0.1.0.alpha3-32`.

- The [tag](https://github.com/RetroGamerGER/gamesir-native-linux/tree/v0.1.0-pre-alpha.11)
  points to the exact build snapshot `912d73c80e911a9a4672057935c128107925748e`.
  [GitHub checks](https://github.com/RetroGamerGER/gamesir-native-linux/actions/runs/51545140082)
  covered the public pages, licensing and source manifest. Use the
  [release build guide](COMPACT_REBUILD.md) and driver inputs `974482e`.
  The tested snapshot contains the previous signed catalog and local build
  instructions.
- The standalone package and the driver embedded in the AppImage match
  SHA-256 `8e2515827d57670eeaa2c9d9d3d70e8e5351a9d445f7af8df02366d25796e94b`.
  The source and runtime inventory covers 77 components. The AppImage
  includes the new calibration helper and Steam mapping.
- The explicit request to publish this version authorized one local
  signature of reviewed compact catalog revision 10. The signed catalog
  expires on 23 January 2027 at 08:23:31 UTC. Alpha18, alpha19, alpha21,
  alpha23, alpha25 and alpha26 accepted it with and without cached
  revisions 5 through 9. Damaged signatures and rollbacks were rejected.
  The original update channel and previous releases remain unchanged.
- Verify all seven public downloads before advancing the compact channel.
  The catalog authenticates the AppImage, corresponding source archive
  and driver. Kernel module trust remains separate.

## Publication record for PRE-ALPHA.11

The [December 24 pre-release](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.11)
has [seven verified downloads](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/evidence/PRE_ALPHA11_PUBLICATION_20261224.json).
Unauthenticated downloads matched all seven sizes and SHA-256 digests.
The downloaded AppImage passed its six self-tests, including simulated
installation and update flows for CachyOS and Garuda. Its embedded driver,
build inputs, source archive, signature policy and distribution lock
matched the tested build. All 89 previous assets kept their names,
identifiers, sizes and digests.

An isolated alpha25 updater with revision 9 cached used the locally signed
revision 10 to download the public alpha26 AppImage and verify its readiness
response. The test stopped before any system setup. The physical upgrade
described in the [driver audit](RELEASE_AUDIT.md) used the local alpha26
AppImage and an attached Sunset BLVD receiver.

# PRE-ALPHA.10 · Release checklist

[Download and verification](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/RELEASE_PRE_ALPHA_10.md)
· [Driver validation](RELEASE_AUDIT.md) · [Update policy](COMPACT_UPDATES.md)

**GameSir Native Linux PRE-ALPHA.10 · Automatic Updates & Receiver Status (Driver -31)**
pairs Control Center `0.1.0.alpha25` with `gamesir-native-dkms 0.1.0.alpha3-31`.

- The [source tag](https://github.com/RetroGamerGER/gamesir-native-linux/tree/v0.1.0-pre-alpha.10)
  points to the exact build snapshot `c289ee9c22f0b65916e716f64304162d5d99f73d`.
  [Tag checks](https://github.com/RetroGamerGER/gamesir-native-linux/actions/runs/51537842916)
  covered project pages, licensing and source checksums. The updated
  [build guide](COMPACT_REBUILD.md) identifies driver inputs `e22b9f6`.
  The archived snapshot retains its earlier documentation and catalog.
- Embedded and standalone driver packages match SHA-256
  `a73c16486a7de582364e87645a25e65310b037b3d200a48cdc673285f6f60fd7`.
  The source and runtime inventory covers 77 components. Keep all seven
  release files together and preserve the nine previous releases.
- The explicit request to publish this version authorized one local
  signature of reviewed compact catalog revision 9. The standing rule
  in AGENTS.md applies to future explicit publication requests. Preparation
  and tests alone confer no signing permission. Separate renewals, a
  replacement signature or a key change require fresh explicit approval.
- The signed catalog expires on 23 January 2027 at 07:35:00 UTC. Alpha18,
  alpha19, alpha21, alpha23 and alpha25 accepted it offline, including
  with revisions 5 through 8 cached. Check all public files before
  advancing the channel on `main`. Keep the legacy feed unchanged.

## Publication record for PRE-ALPHA.10

The [December 24 pre-release](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.10)
has [seven verified downloads](evidence/PRE_ALPHA10_PUBLICATION_20261224.json).
Unauthenticated downloads matched the sizes and SHA-256 digests of the
tested files. The downloaded AppImage passed its six self-tests. Its
embedded package matched the standalone driver. The distribution check
covered the source archive, build inputs, signing policy and distribution
lock. All 82 earlier assets retained their IDs, names, sizes and digests.

The review with the updated guides, tests and signed catalog passed
2,507 automated tests and 67 additional SDL cases. The kernel build and
static analysis passed. Hardware results and remaining checks are recorded
in the [release audit](RELEASE_AUDIT.md). The sign-off covers only this
release and reviewed catalog revision.

---

# PRE-ALPHA.9 · Release checklist

[Download and verification](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/RELEASE_PRE_ALPHA_9.md)
· [Driver validation](RELEASE_AUDIT.md) · [Update policy](COMPACT_UPDATES.md)

**GameSir Native Linux PRE-ALPHA.9 · Live Gyro Cube & Receiver Recovery (Driver -30)**
pairs Control Center `0.1.0.alpha23` with `gamesir-native-dkms 0.1.0.alpha3-30`.

- The [source tag](https://github.com/RetroGamerGER/gamesir-native-linux/tree/v0.1.0-pre-alpha.9)
  identifies the tested build snapshot `3eba7d2c035cf8a09f163e5f7fa28e88ebb37944`.
  [Source checks](https://github.com/RetroGamerGER/gamesir-native-linux/actions/runs/51370670632)
  and [tag checks](https://github.com/RetroGamerGER/gamesir-native-linux/actions/runs/51370672726)
  covered the public pages, licensing and source manifest.
- The [alpha23 build guide](COMPACT_REBUILD.md) identifies driver source
  `9580824`. The source archive includes the exact inputs and the earlier
  alpha21 guide. Both copies of the driver package have SHA-256
  `adaad8ae510a9ba01273fae42f0bd60690ba1d25c8a0d1dc6d7e81377a1b2aff`.
- One approved signature binds compact revision 8 to the AppImage,
  driver, corresponding source archive and build snapshot. It expires
  on 22 January 2027 at 15:32:53 UTC. Alpha18, alpha19, alpha21 and
  alpha23 verified the signature offline with revisions 5, 6 and 7 cached.
- Check every public download before deploying the catalog and download
  links on `main`. Preserve existing releases, the source tag and the
  legacy catalog. Exclude private signing inputs, logs and device captures.
  Further signatures and releases require separate approval.

## Publication record for PRE-ALPHA.9

The [December 23 pre-release](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.9)
has [seven verified downloads](evidence/PRE_ALPHA9_PUBLICATION_20261223.json).
All seven files downloaded without authentication matched the local sizes
and SHA-256 digests. The public AppImage passed its six self-tests.
The embedded package matched the standalone driver. The distribution
check covered the source archive, build inputs and distribution lock.
The eight earlier releases retained their asset IDs, names, sizes and digests.

# PRE-ALPHA.8 · Release checklist

[Download and verification](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/RELEASE_PRE_ALPHA_8.md)
· [Driver validation](RELEASE_AUDIT.md) · [Update policy](COMPACT_UPDATES.md)

**GameSir Native Linux PRE-ALPHA.8 · G7 Pro Family Support (Driver -28)**
pairs Control Center `0.1.0.alpha21` with `gamesir-native-dkms 0.1.0.alpha3-28`.

- The [source tag](https://github.com/RetroGamerGER/gamesir-native-linux/tree/v0.1.0-pre-alpha.8)
  identifies the tested build snapshot `b2a806691bbbdbcbedac9c021eb4630d842b3c36`.
  [GitHub checks on the tag](https://github.com/RetroGamerGER/gamesir-native-linux/actions/runs/51316150699)
  covered the public pages, licensing and source manifest.
- The [build guide](COMPACT_REBUILD.md) identifies driver source `a22c7a2`.
  The bundled and standalone packages have SHA-256
  `a6905f2aa786fcb42fa9f08a47cc489ab4bf9def0ab5deddd31fb8d8844f9639`.
  Keep earlier tags, downloads, the legacy catalog and historical driver
  inputs unchanged.
- Compact catalog revision 7 binds the AppImage, driver and source archive
  to the build commit. It uses the existing compact key and expires on
  22 January 2027 at 11:01:40 UTC. Alpha18, alpha19 and alpha21 accepted
  the new signature offline, including with previously cached metadata.
- Preserve the exact build snapshot when updating public links on `main`.
  Validate the public assets before deploying the signed catalog and the
  download links. Never publish signing inputs, private logs or local captures.
  Further signatures and releases require separate approval.

## Publication record for PRE-ALPHA.8

The [December 23 pre-release](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.8)
has [seven verified downloads](evidence/PRE_ALPHA8_PUBLICATION_20261223.json).
All seven were downloaded without authentication and matched the local
sizes and SHA-256 digests. The public AppImage passed its six self-tests.
The source archive, build inputs, distribution lock and bundled driver
matched the checked build. The seven earlier releases retained their
asset IDs, filenames, sizes and digests.

# PRE-ALPHA.7 · Release checklist

[Release guide](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/RELEASE_PRE_ALPHA_7.md) · [Driver validation](RELEASE_AUDIT.md) ·
[Catalog verification](COMPACT_UPDATES.md)

## Publication record

[PRE-ALPHA.7](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.7)
was published as a pre-release on 23 December 2026. The [tagged source](https://github.com/RetroGamerGER/gamesir-native-linux/commit/a547faf136bd88fd25cedc2e7197f429cc4a537a)
passed the [project checks](https://github.com/RetroGamerGER/gamesir-native-linux/actions/runs/51292955221).
All [seven public downloads](evidence/PRE_ALPHA7_PUBLICATION_20261223.json)
matched the reviewed files. The downloaded AppImage passed its six
self-tests. The delivered source archive passed the distribution check.
Asset IDs, names, sizes and digests for the six earlier releases were unchanged.

## Release titles and checks

Use the GitHub title format `GameSir Native Linux <release version> · <main change>`.
Name the affected component when it helps users choose a download. For
`v0.1.0-pre-alpha.7` use **GameSir Native Linux PRE-ALPHA.7 · Shutdown & Reboot Fix (Driver -26)**.
Keep Git tags in the established `v0.1.0-pre-alpha.N` format. State the
actual AppImage and driver versions in both languages in the release notes.

- Review public ancestry from `89dd12e`, the staged files, history and
  distribution inputs for private material. Preserve existing source
  attributions, the legacy catalog and all published assets.
- Check that the standalone `-26` package and the archive in alpha19
  match the accepted package SHA-256
  `6d425c2723e526a62548eaec406c52ea4fa02069689f20e35ae0fcb18e9f8183`.
  Its [build inputs](COMPACT_REBUILD.md) are frozen at `a7cae5e`. The
  application and current guides use the newer release source snapshot.
- Check the AppImage, corresponding sources, distribution lock, build
  inputs, driver package, bilingual release notes and checksums together.
  Keep hardware results separate from simulated receiver and installer tests.
- Obtain separate signing and publication approvals. Verify compact
  revision 6 against the final artifacts and the release source commit.
  Check the change from revision 5 with alpha18 and alpha19.
- Attach the reviewed files to the exact source tag. Verify the public
  downloads before deploying the signed catalog and download links on
  `main`. Keep private signing inputs, workstation logs and captures out
  of source and release assets.

# PRE-ALPHA.6 · 21 December 2026

The maintainer approved the [alpha18 release](RELEASE_PRE_ALPHA_6.md)
with driver `-25` and the signed compact catalog. The tag identifies the
reviewed build source. Publication links and the signed catalog follow
on `main` after download verification. The original alpha2 channel stays
unchanged. Further publications and signatures need separate approval.

The three new source commits descend directly from the public PRE-ALPHA.5
maintenance branch at `7764c36`. The source and release review covered the
new history, the seven release files, the embedded driver and the matching
source kit. Only the public key and signed metadata belong in the repository.
The [release audit](RELEASE_AUDIT.md) records remaining hardware test gaps.

## Compact release checklist

- Start from the public main ancestry. Check the exact staged tree and new
  history for private material. Keep the published alpha2 catalog intact.
- Use the pinned driver source revision in `scripts/desktop_driver.py` and
  verify the original package digest in `tools/control_center/desktop_plan.py`.
  Include those matching driver sources with the application sources.
- Rebuild from the approved snapshot with the [compact policy](COMPACT_UPDATES.md).
  The previous local alpha17 binary and source bundle include the old catalog.
  Exclude local launchers, private build paths, test logs and signing material.
- Recheck the new application, component licenses, corresponding sources,
  clean-system setup and boot behavior. Generate checksums for release files only.
- Review and approve the initial download and the separate update feed before
  signing or publishing. Keep earlier release assets immutable.

## Historical app publication records

# Current AppImage publication check — 21 October 2026

The maintainer authorizes the completed Control Center app and source/metadata
push before driver diagnosis. Preserve private development history and the
existing public main ancestry: publish one reviewed final-tree snapshot.
Current public tree and both project-source companion archives were scanned
for private home paths, machine/network identifiers and private key/token
patterns; no such findings were identified. Only the public release trust
anchor and the public GitHub noreply identity are included. Third-party
source author/license notices must remain. Raw evidence, custody/backup paths,
private keys and firmware remain outside the publication. This is a bounded
content review, not a guarantee against every possible disclosure.

[Distribution/source closure and exact evidence](CONTROL_CENTER_DISTRIBUTION.md)
cover the final AppImage and companion sources. Driver/kernel/source byte
changes are not part of this app publication. Older checks below retain their
historical scope.

# PRE-ALPHA publication check and artifact policy

Historical initial preparation: 2026-10-16. The counts, versions and pending
decisions below describe that checkpoint, not the present public repository.
The sanitized history was subsequently published as `v0.1.0-pre-alpha.1`.
For candidate `v0.1.0-pre-alpha.3`, see the [current release audit](RELEASE_AUDIT.md):
review all newly reachable public commits/blobs and the exact final source
commit, regenerate source-only assets and checksums, and test the frozen
export. Include the separately reviewed optional trigger-bridge source.
Never upload the private original history, captures, installed inventories,
local build logs or binary-package build metadata. Historical export manifests
remain historical; each release has its own exact artifact manifest.
Publication approval never authorizes system installation or hardware work.

## Current public-history checkpoint — 19 October 2026

The [latest audit](RELEASE_AUDIT.md#final-unpublished-source-check--19-october-2026)
checks the unpublished descendants of the already public repository, including
intermediate file contents and commit metadata. This is a different history
from the private original described below. No private original commits are to
be pushed. The current audit requests a new, explicit permission before any
source push; historical conditional approvals below are not current authority.
The Eden/Gamescope workaround remains a tested manual compatibility note.

## Historical private-source privacy decision

The complete reachable history through `3e620f3` was inspected: 93 commits,
1,515 reachable objects including 1,037 distinct file blobs, 18,670,815 blob
bytes and 237 distinct file paths. All author/committer records were checked
in addition to blob contents and filenames.

**The existing development history is NOT approved for publication.** All
93 commits contain a personal author/committer email address; five subjects
contain private machine references. Historical documents include personal
names, local home paths and host labels. A clean current README does not
remove information from earlier commits. No history was rewritten, deleted,
uploaded or placed in the release artifacts.

The current 237-file tree was also inspected (3,379,063 bytes). No real
credential, private key, authentication URL, email, MAC address, network IP,
USB serial or UID value was identified in its contents. Version numbers,
documented password prompts, synthetic session tokens and privacy-detection
expressions were reviewed as false positives. This is a bounded inspection,
not a guarantee that no possible sensitive information exists.

No raw captures, manufacturer executables, firmware, installed drivers,
ELF/PE files or files larger than 1 MiB were found among the tracked files.
The sole binary is the project's own IMU statistics plot: no private labels
or EXIF were identified, only a plotting-software metadata field. Source
authors, public upstream references and required license notices must remain
intact; the module's existing author attribution is intentionally retained.

## Conservative public-source preparation

Prepare a separate source snapshot without `.git`, ignored files, local
evidence, build logs, installed-package inventories or original captures.
Keep the development repository and original evidence unchanged locally.

For that snapshot only:

- Replace the private development-session `AGENTS.md` with public contributor
  rules containing the same project, license and hardware-safety boundaries.
- Replace private home/workspace paths and machine labels with neutral
  placeholders. Anonymize personal tester references in historical prose.
- Generalize the synthetic home paths in the guided-test fixture; do not
  change runtime logic, protocol constants, firmware assumptions or guards.
- Preserve historical evidence/source hashes as historical hashes. Record
  transformed file hashes separately and regenerate the snapshot's outer
  checksum manifest. An anonymized report is not the original evidence file.
- Keep all linked documents and package-allowlisted files. Removing historical
  files indiscriminately would break links and package generation.
- Record the original source commit, fixed archive timestamp, transformation
  categories and per-file hashes in public export metadata, without copying
  private replacement values or commit identities.

Do not represent this snapshot as an anonymization of the Git history.
Publishing the existing history, rewriting it, creating a replacement public
history or selecting a public author identity requires a separate decision.

## Historical first-release PRE-ALPHA artifacts

The intended source release candidate contains:

1. The complete sanitized development source, including tests, GPL-v2 text,
   UAPI exception and provenance documentation.
2. The existing DKMS build-source archive and PKGBUILD (`0.1.0.alpha3-5`).
3. The optional Steam build-source archive and PKGBUILD (`0.1.0.alpha2-1`).
4. The optional CachyOS Gamescope build-source archive and PKGBUILD
   (`0.1.0.alpha1-1`).
5. PRE-ALPHA release notes, an exact artifact inventory and SHA256 checksums.

All three component archives must be generated from the sanitized source,
not directly from the private working tree. Retaining old package versions
does not make old local binaries match the candidate. The collection is
explicitly PRE-ALPHA even though internal module versions contain `alpha`.
No tag is created by this preparation.

Unprivileged staging can verify installed paths without installing anything.
Run the full default offline suite in the sanitized source and compare two
independent generations of each component archive. Check license bytes,
links, modes, ownership metadata, archive paths, private data and checksums.

No Arch binary packages are offered by this source-only preparation.
Ordinary `makepkg` embeds local build/start paths, packager metadata and the
installed-package inventory in `.BUILDINFO`; these require a controlled
neutral build environment before a binary release. In addition, the current
build host lacks the optional Gamescope runtime dependencies required by its
normal dependency check. Do not install dependencies or use `--nodeps` as
part of this check. Source recipes remain buildable on a prepared target.

## Build-environment warning found during preparation

The first sanitized snapshot passed the full offline suite and produced a
module for `7.2.11-1-garuda`, but the local build helper then raised an
assertion on Kbuild's compiler-metadata warning: headers report Clang 23.1.1,
the available compiler is Clang 23.1.3. Kbuild itself returned success. This
must not be described as a warning-free or hardware-validated build.

The narrow offline correction recognizes only the complete known Kbuild
message with both compiler-version lines and matching compiler family. It
records an environment warning separately in the JSON report. Incomplete,
unexpected or additional warnings still fail the helper; Kbuild failure,
module identity and alias checks are preserved. `W=1` and `-Werror` remain
enabled. This is a build-reporting change, not a loaded-driver change.

## Historical approval and validation boundaries

The artifact inventory must record the actual source commit and results;
the source-only candidate is not an installed or hardware-tested build.
Any module build is offline and does not replace the loaded driver. Gyro
calibration remains paused. Existing limits for game-trigger integration,
ZZZ coverage, suspend/resume and repeated reconnect remain unchanged.

Before publication, review the exact candidate and choose repository
destination, visibility, history strategy and public contributor identity.
There is no permission to create a remote, tag, upload or push. The original
history remains a publication blocker even if the sanitized artifacts pass.

See [release audit](RELEASE_AUDIT.md), [installation/removal](INSTALLATION.md)
and [licensing/provenance](LICENSING.md).
