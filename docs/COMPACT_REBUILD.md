# Rebuilding Control Center alpha37 for ALPHA.2

[Release and download verification](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/RELEASE_ALPHA_2.md#english)

The build uses the alpha37 project snapshot from commit
`bd4ce40cc1e08b8f8ed93bab28bc591cabdf7285`. Use the corresponding
source archive from `v0.1.0-pre-alpha.17` for an exact rebuild. Later
documentation and catalog changes are outside that snapshot. The kit's
`project/COMPACT_REBUILD.md` still describes alpha33. Follow this page
for alpha37 and leave the extracted sources unchanged.
The image builder produces the ALPHA filename. To serve older clients, the
release also includes the identical bytes under the PRE-ALPHA name. The
source archive retains the technical filename in the distribution lock.
For ALPHA.1 use the [alpha33 instructions](https://github.com/RetroGamerGER/gamesir-native-linux/blob/03cde702435157a21bbfd9f710251da8fbfa4eeb/docs/COMPACT_REBUILD.md).
For PRE-ALPHA.15 use the [alpha32 instructions](https://github.com/RetroGamerGER/gamesir-native-linux/blob/42796ea7c963564969d83ee663a498d9c631cf56/docs/COMPACT_REBUILD.md).
For PRE-ALPHA.14
use the [alpha31 instructions](https://github.com/RetroGamerGER/gamesir-native-linux/blob/7c6517cbc1c46863b3174c0a0ada57d8ff482a46/docs/COMPACT_REBUILD.md).
For PRE-ALPHA.13
use the [alpha28 instructions](https://github.com/RetroGamerGER/gamesir-native-linux/blob/003e3dd384a9c4fb3572512abd5a37e559f9566f/docs/COMPACT_REBUILD.md).
For PRE-ALPHA.12
use the [alpha27 instructions](https://github.com/RetroGamerGER/gamesir-native-linux/blob/691edb6c20f42d72f1a7d9bb7ddbb98ef18b0d79/docs/COMPACT_REBUILD.md).
For PRE-ALPHA.11
use the [alpha26 instructions](https://github.com/RetroGamerGER/gamesir-native-linux/blob/d46fdbc7d95faa7d22c219a613f9d7865e2237bc/docs/COMPACT_REBUILD.md).
For PRE-ALPHA.10 use the
[alpha25 instructions](https://github.com/RetroGamerGER/gamesir-native-linux/blob/3b3845bc318014964f738913f81279382d278985/docs/COMPACT_REBUILD.md).

Use a disposable, unprivileged x86-64 build environment with an Arch toolchain.
Use a single Bash session, real paths without symlinks and new output
directories. A regular launch can check GitHub for updates and request
system changes. Use only the self-tests below during build checks.

## Source kit

Verify the outer checksum and the distribution lock first. From the extracted
kit set `KIT` to its absolute path. Use absolute paths throughout and set
`W` to a fresh build directory. The project archive contains a file
manifest, so Git history is optional.
The ALPHA.2 corresponding source archive has SHA-256
`f1f5e0f2db9de7e4f1b46925821864f2cc3cb06ef0a3f177399c44354615842e`.

```sh
set -euo pipefail
umask 022
(cd "$KIT" && sha256sum --strict -c - <<'SUMS'
5fbab37454c6502877e943df00f59711ac0835da852558d23476398ed567675a  DISTRIBUTION_LOCK.json
SUMS
)
mkdir -p "$W/src"
tar --zstd -xf "$KIT/project/build-and-project-sources.tar.zst" -C "$W/src"
cd "$W/src"
sha256sum --strict --quiet -c SHA256SUMS
```

`project/driver-38` contains the 218 exact source inputs in an archive
alongside its base recipe. They come from commit
`6d3ea3b757ba3d6fc77ef50c81a7b8c53e8746c7` and include that revision's
documentation. Preserve these files when rebuilding the accepted package.
The driver builder checks their digests, selects the generic startup objects
and applies the same compiler options as the original.
Set `GLIBC` to the verified generic Arch
`glibc-2.44+r95+ga19add984c22-1-x86_64.pkg.tar.zst`. The script pins its
digest. The separate `project/companions/README.md` describes all three
companion builds and the unchanged PRE-ALPHA.3 Gamescope package. Set
`RELEASE3` to the directory containing that verified Gamescope archive.

```sh
(cd "$KIT/project/driver-38" && sha256sum --strict --quiet -c SHA256SUMS)
(cd "$KIT/project/companions" && sha256sum --strict --quiet -c SHA256SUMS)
python3 -B scripts/desktop_driver.py --sources "$KIT/project/driver-38" --glibc "$GLIBC" --dest "$W/packages"
python3 -B scripts/desktop_companion.py --dest "$W/helper"
cp "$W/helper/tmr.pkg.tar.gz" "$W/packages/"
python3 -I -B "$KIT/project/companions/rebuild-steam.py" --project "$W/src" --dest "$W/packages"
cp "$RELEASE3/gamesir-native-steam-gamescope-0.1.0.alpha1-1-any.pkg.tar.zst" "$W/packages/gamescope.pkg.tar.zst"
python3 -B scripts/package_control_center.py stage --desktop-driver "$W/packages/gamesir-native-dkms-0.1.0.alpha3-38-x86_64.pkg.tar.gz" --dest "$W/overlay"
```

Use the unchanged Gamescope binary for this build. Rebuilt Gamescope
package metadata may differ even if every installed file matches. A changed
digest requires a separate review. The alpha37 AppImage uses epoch
1798491235. Driver `-38` uses epoch 1798489538. The calibration
helper and Steam package both use epoch 1798207200.

## Runtime and image

The reviewed GUI libraries and runtime are those from PRE-ALPHA.4.
Verify its alpha2 AppImage, source kit and distribution lock against
`docs/evidence/PRE_ALPHA4_PUBLICATION_20261022.json`. Set `IMAGE2` to the
verified executable and `KIT2` to that extracted source kit. The AppImage
runtime prefix is unchanged. Set `SQUASH` to the absolute path of a trusted
mksquashfs 4.7.5. The bundled source kit's `REBUILD.md` covers dependency
builds and license information.

```sh
(cd "$W" && "$IMAGE2" --appimage-extract >/dev/null)
python3 -B scripts/prepare_control_center_distribution.py --previous "$W/squashfs-root" --sources "$KIT2" --lock "$KIT2/DISTRIBUTION_LOCK.json" --current "$W/overlay/GameSir-Control-Center.AppDir" --desktop-sources "$KIT/project" --dest "$W/release"
python3 -B scripts/package_control_center.py image --appdir "$W/release/GameSir-Control-Center.AppDir" --runtime-container "$IMAGE2" --container-sha256 dba3419349b4a7efb6ed3969f062a8d7ba97c13ec47a78bfe06f17ea4f0a9214 --mksquashfs "$SQUASH" --epoch 1798491235 --dest "$W/image"
```

The release build used the verified companion packages. The steps above
regenerate the calibration helper and Steam integration. Different build
tools can change the bytes. Keep the hashes pinned and investigate any
difference before running the self-tests.

To reproduce the corresponding source archive as well, use the same
deterministic archive function and review the result against the lock.

```sh
PYTHONPATH=scripts python3 -B - "$W/release" <<'PYCODE'
import json
from pathlib import Path
import sys
from prepare_control_center_distribution import archive
release = Path(sys.argv[1])
lock = json.loads((release / 'DISTRIBUTION_LOCK.json').read_text())
kit = release / 'corresponding-sources'
files = (*lock['source_files'], 'DISTRIBUTION_LOCK.json')
archive(release / lock['source_archive_name'], [(name, kit / name) for name in files])
PYCODE
cmp "$KIT/DISTRIBUTION_LOCK.json" "$W/release/DISTRIBUTION_LOCK.json"
python3 -B scripts/check_control_center_distribution.py --appdir "$W/release/GameSir-Control-Center.AppDir" --sources "$W/release/corresponding-sources" --lock "$W/release/DISTRIBUTION_LOCK.json" --image "$W"/image/*.AppImage --source-archive "$W"/release/*.tar.zst
```

Verify the rebuilt driver, AppImage and source archive before starting the
six self-tests. Use a fresh home directory and the offscreen Qt backend,
then extract the image and check its contents against the source lock.

```sh
(
  cd "$W" || exit 1
  sha256sum --strict -c - <<'SUMS' || exit 1
cd9435c173dc110d30c51187a508c6f30ec900a033c17d94ec8084e43646fece  packages/gamesir-native-dkms-0.1.0.alpha3-38-x86_64.pkg.tar.gz
088ebd562db17ce431d533901ef37281c422ac450c4daebc7a563cb89dd535f0  image/GameSir-Control-Center-ALPHA-0.1.0.alpha37-x86_64.AppImage
f1f5e0f2db9de7e4f1b46925821864f2cc3cb06ef0a3f177399c44354615842e  release/GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha37-Corresponding-Sources.tar.zst
SUMS
  image="$W/image/GameSir-Control-Center-ALPHA-0.1.0.alpha37-x86_64.AppImage"
  mkdir -m 700 "$W/test" "$W/test/home" "$W/test/run"
  cd "$W/test" || exit 1
  export HOME="$W/test/home" XDG_RUNTIME_DIR="$W/test/run" LANG=C.UTF-8 LC_ALL=C.UTF-8
  export QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software PYTHONDONTWRITEBYTECODE=1
  unset DISPLAY WAYLAND_DISPLAY DBUS_SESSION_BUS_ADDRESS SSH_AUTH_SOCK XAUTHORITY
  unset XDG_CONFIG_HOME XDG_CACHE_HOME XDG_DATA_HOME
  for test_flag in --bundle-desktop-self-test --bundle-self-test --bundle-package-self-test \
                   --bundle-calibration-self-test --bundle-first-run-self-test --bundle-release-self-test
  do
    timeout 90 "$image" --appimage-extract-and-run "$test_flag"
  done
  "$image" --appimage-extract >/dev/null
  sources="$W/release/corresponding-sources"
  python3 -B "$sources/project/review-tools/check_control_center_distribution.py" --appdir "$W/test/squashfs-root" --sources "$sources" --lock "$sources/DISTRIBUTION_LOCK.json" --image "$image"
)
```

The revision 16 catalog stays outside the AppImage to avoid a
self-referential digest. The build stages the compact public key and
the signed catalogs from revisions 9 through 15 as historical receipts.
These identify older menu launchers during an upgrade. No private
signing input is needed for these steps.
