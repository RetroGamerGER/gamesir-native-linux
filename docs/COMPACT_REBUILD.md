# Rebuilding Control Center alpha47 for ALPHA.4

[Release and download verification](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/RELEASE_ALPHA_3.md#english)

The build uses the alpha47 project snapshot from commit
`e944c0b181618f7848e4730f9ebc08bb5439a5d1`. Use the corresponding
source archive from `v0.1.0-pre-alpha.19` for an exact rebuild. Later
documentation and catalog changes are outside that snapshot. The kit's
`project/COMPACT_REBUILD.md` still describes alpha46. Follow this page
for alpha47 and leave the extracted sources unchanged.
The image builder produces the ALPHA filename. To serve older clients, the
release also includes the identical bytes under the PRE-ALPHA name. The
source archive retains the technical filename in the distribution lock.
For ALPHA.3 use the [alpha46 instructions](https://github.com/RetroGamerGER/gamesir-native-linux/blob/67e9836789694378a0463297401e9b872a90c48c/docs/COMPACT_REBUILD.md).
For ALPHA.2 use the [alpha37 instructions](https://github.com/RetroGamerGER/gamesir-native-linux/blob/58cedcddb08f538734490fdd0c3bc15800759f96/docs/COMPACT_REBUILD.md).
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

Use a disposable, unprivileged x86-64 build environment with an Arch toolchain,
Python 3.14, makepkg, the declared build dependencies, bubblewrap, zstd
and SquashFS tools. Use a single Bash session, real absolute paths without
symlinks and new output directories. A regular launch can check GitHub for updates and request
system changes. Use only the self-tests below during build checks.

## Source kit

Set `DOWNLOADS` to the directory containing the verified release files
and `W` to an empty build directory. Use absolute paths throughout.
The kit includes a complete project manifest. Git history is optional.

```sh
set -euo pipefail
umask 022
KIT="$W/kit"
archive="GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha47-Corresponding-Sources.tar.zst"
(cd "$DOWNLOADS" && sha256sum --strict -c - <<'SUMS'
0b653505bdd1a469434aa6698196f8d01744d046bc1e3ebd176875528bc0f6fc  GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha47-Corresponding-Sources.tar.zst
SUMS
)
mkdir "$KIT"
tar --zstd -xf "$DOWNLOADS/$archive" -C "$KIT"
(cd "$KIT" && sha256sum --strict -c - <<'SUMS'
a876dc8d6807cfd08824ef5625548a1cc6542e7a8f2ab6809bf058b0cabc1a6d  DISTRIBUTION_LOCK.json
SUMS
)
mkdir -p "$W/src"
tar --zstd -xf "$KIT/project/build-and-project-sources.tar.zst" -C "$W/src"
cd "$W/src"
sha256sum --strict --quiet -c SHA256SUMS
```

`project/driver-44` contains the 232 exact source inputs in an archive
alongside its base recipe. They come from commit
`de5bdf7abb1b41aef082005770698f463d8d4fe9` and include that revision's
documentation. Preserve these files when rebuilding the accepted package.
The driver builder checks their digests, selects the generic startup objects
and applies the same compiler options as the original.
Set `GLIBC` to the verified generic Arch
`glibc-2.44+r95+ga19add984c22-1-x86_64.pkg.tar.zst`. The script pins its
digest. The separate `project/companions/README.md` describes all three
companion builds and the unchanged PRE-ALPHA.3 Gamescope package. Set
`RELEASE3` to the directory containing that verified Gamescope archive.

```sh
(cd "$KIT/project/driver-44" && sha256sum --strict --quiet -c SHA256SUMS)
(cd "$KIT/project/companions" && sha256sum --strict --quiet -c SHA256SUMS)
python3 -B scripts/desktop_driver.py --sources "$KIT/project/driver-44" --glibc "$GLIBC" --dest "$W/packages"
python3 -B scripts/desktop_companion.py --dest "$W/helper"
cp "$W/helper/tmr.pkg.tar.gz" "$W/packages/"
python3 -I -B "$KIT/project/companions/rebuild-steam.py" --project "$W/src" --dest "$W/packages"
cp "$RELEASE3/gamesir-native-steam-gamescope-0.1.0.alpha1-1-any.pkg.tar.zst" "$W/packages/gamescope.pkg.tar.zst"
(cd "$W/packages" && sha256sum --strict -c - <<'SUMS'
ad5d25aa791903d3ab8af84b3605a82a7b0ee73ac53bffa80648482b91efd76f  gamesir-native-dkms-0.1.0.alpha3-44-x86_64.pkg.tar.gz
d6a5fdd7bad7f4c50392ae078bc12114390d9a495bd2271f82d99a40239dfec9  tmr.pkg.tar.gz
ad622b355711b4348285b5717dbceef5eb977bb3b942cc094613f60dbe27a7de  steam.pkg.tar.zst
33a77a04c46c74220e42a5c84e777c4f3316fdf53f61387f0fde3d019b9f3058  gamescope.pkg.tar.zst
SUMS
)
python3 -B scripts/package_control_center.py stage --desktop-driver "$W/packages/gamesir-native-dkms-0.1.0.alpha3-44-x86_64.pkg.tar.gz" --dest "$W/overlay"
```

Use the unchanged Gamescope binary for this build. Rebuilt Gamescope
package metadata may differ even if every installed file matches. A changed
digest requires a separate review. The alpha47 AppImage uses epoch
1798723640. Driver `-44` uses epoch 1798660545. The calibration
helper `0.1.0.alpha1-10` and Steam package `0.1.0.alpha3-4` both use
epoch 1798207200.

## Runtime and image

The previous AppDir, source kit and distribution lock come from the
[corrected ALPHA.3 build](https://github.com/RetroGamerGER/gamesir-native-linux/blob/67e9836789694378a0463297401e9b872a90c48c/docs/RELEASE_ALPHA_3.md#checksums).
Set `IMAGE46` to its verified AppImage and `KIT46` to its extracted source
kit. For the runtime prefix, set `IMAGE2` to the verified alpha2 AppImage
from PRE-ALPHA.4. Check its digest in
`docs/evidence/PRE_ALPHA4_PUBLICATION_20261022.json`.
Set `SQUASH` to the absolute path of a trusted
mksquashfs 4.7.5. The bundled source kit's `REBUILD.md` covers dependency
builds and license information.

```sh
(cd "$W" && "$IMAGE46" --appimage-extract >/dev/null)
python3 -B scripts/prepare_control_center_distribution.py --previous "$W/squashfs-root" --sources "$KIT46" --lock "$KIT46/DISTRIBUTION_LOCK.json" --current "$W/overlay/GameSir-Control-Center.AppDir" --desktop-sources "$KIT/project" --dest "$W/release"
python3 -B scripts/package_control_center.py image --appdir "$W/release/GameSir-Control-Center.AppDir" --runtime-container "$IMAGE2" --container-sha256 dba3419349b4a7efb6ed3969f062a8d7ba97c13ec47a78bfe06f17ea4f0a9214 --mksquashfs "$SQUASH" --epoch 1798723640 --dest "$W/image"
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
ad5d25aa791903d3ab8af84b3605a82a7b0ee73ac53bffa80648482b91efd76f  packages/gamesir-native-dkms-0.1.0.alpha3-44-x86_64.pkg.tar.gz
57b89dca9b89e64b18a2776c38562e6dff59f4f6dbc6513302cc16349a170c9f  image/GameSir-Control-Center-ALPHA-0.1.0.alpha47-x86_64.AppImage
0b653505bdd1a469434aa6698196f8d01744d046bc1e3ebd176875528bc0f6fc  release/GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha47-Corresponding-Sources.tar.zst
SUMS
  image="$W/image/GameSir-Control-Center-ALPHA-0.1.0.alpha47-x86_64.AppImage"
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

The revision 17 catalog stays outside the AppImage to avoid a
self-referential digest. The build stages the compact public key and
the signed catalogs from revisions 9 through 16 as historical receipts.
These identify older menu launchers during an upgrade. No private
signing input is needed for these steps.
