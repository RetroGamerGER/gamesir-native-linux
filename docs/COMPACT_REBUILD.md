# Rebuilding the local alpha26 test image with driver -32

For PRE-ALPHA.10 use the [alpha25 instructions](https://github.com/RetroGamerGER/gamesir-native-linux/blob/3b3845bc318014964f738913f81279382d278985/docs/COMPACT_REBUILD.md).
For this test build set `ARTIFACTS` to the verified local output directory
containing `SHA256SUMS`, the AppImage, the package and `Quellen/`.
The unsigned local checksums compare builds. They do not authenticate a download.

Use a disposable, unprivileged x86-64 build environment with an Arch toolchain.
Use a single Bash session, real paths without symlinks and new output
directories. A regular launch can check GitHub for updates and request
system changes. Use only the self-tests below during build checks.

## Source kit

Verify the outer checksum and the distribution lock first. From the extracted
kit set `KIT` to its absolute path. Use absolute paths throughout and set
`W` to a fresh build directory. The project archive contains a file
manifest, so Git history is optional.

```sh
set -euo pipefail
umask 022
(cd "$ARTIFACTS" && sha256sum --strict -c SHA256SUMS)
cmp "$ARTIFACTS/Quellen/DISTRIBUTION_LOCK.json" "$KIT/DISTRIBUTION_LOCK.json"
mkdir -p "$W/src"
tar --zstd -xf "$KIT/project/build-and-project-sources.tar.zst" -C "$W/src"
cd "$W/src"
sha256sum --strict --quiet -c SHA256SUMS
```

`project/driver-32` contains the 204 exact source inputs in a source archive
and its base recipe. They come from commit
`974482e3312d4d2809c7d660c314e16a4d052427` and include that revision's
documentation. Preserve these files when rebuilding the accepted package.
The driver builder checks their digests, selects the generic startup objects
and applies the same compiler options as the original.
Set `GLIBC` to the verified generic Arch
`glibc-2.44+r95+ga19add984c22-1-x86_64.pkg.tar.zst`. The script pins its
digest. The separate `project/companions/README.md` describes all three
companion builds and the unchanged PRE-ALPHA.3 Gamescope package. Set
`RELEASE3` to the directory containing that verified Gamescope archive.

```sh
(cd "$KIT/project/driver-32" && sha256sum --strict --quiet -c SHA256SUMS)
(cd "$KIT/project/companions" && sha256sum --strict --quiet -c SHA256SUMS)
python3 -B scripts/desktop_driver.py --sources "$KIT/project/driver-32" --glibc "$GLIBC" --dest "$W/packages"
python3 -B scripts/desktop_companion.py --dest "$W/helper"
cp "$W/helper/tmr.pkg.tar.gz" "$W/packages/"
python3 -I -B "$KIT/project/companions/rebuild-steam.py" --project "$W/src" --dest "$W/packages"
cp "$RELEASE3/gamesir-native-steam-gamescope-0.1.0.alpha1-1-any.pkg.tar.zst" "$W/packages/gamescope.pkg.tar.zst"
python3 -B scripts/package_control_center.py stage --desktop-driver "$W/packages/gamesir-native-dkms-0.1.0.alpha3-32-x86_64.pkg.tar.gz" --dest "$W/overlay"
```

Use the unchanged Gamescope binary for this build. Rebuilt Gamescope
package metadata may differ even if every installed file matches. A changed
digest requires a separate review. The driver and AppImage use epoch
1798099928. The calibration helper retains epoch 1798099320 and the
Steam package uses 1798099320.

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
python3 -B scripts/package_control_center.py image --appdir "$W/release/GameSir-Control-Center.AppDir" --runtime-container "$IMAGE2" --container-sha256 dba3419349b4a7efb6ed3969f062a8d7ba97c13ec47a78bfe06f17ea4f0a9214 --mksquashfs "$SQUASH" --epoch 1798099928 --dest "$W/image"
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
  cmp "$ARTIFACTS"/gamesir-native-dkms-*.pkg.tar.gz packages/gamesir-native-dkms-*.pkg.tar.gz || exit 1
  cmp "$ARTIFACTS"/*.AppImage image/*.AppImage || exit 1
  cmp "$ARTIFACTS"/Quellen/*.tar.zst release/*.tar.zst || exit 1
  image="$W/image/GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha26-x86_64.AppImage"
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

The signed update catalog stays outside the AppImage to avoid
a self-referential digest. The source archive includes the public policies
and a historical catalog for compatibility tests. Only the compact public key is staged for
the application. No private signing input is needed for these steps.
