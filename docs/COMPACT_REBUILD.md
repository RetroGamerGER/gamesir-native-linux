# Rebuilding Control Center alpha23 for PRE-ALPHA.9

[Release and download verification](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/RELEASE_PRE_ALPHA_9.md)

The build uses the unchanged alpha23 project snapshot from commit
`3eba7d2c035cf8a09f163e5f7fa28e88ebb37944`. Use the corresponding
source archive from `v0.1.0-pre-alpha.9` for an exact rebuild. Later
documentation and catalog changes are outside that snapshot. The copy
of `project/COMPACT_REBUILD.md` in the source kit still describes alpha21.
Follow this page for alpha23 and leave the extracted sources unchanged.

Use a disposable, unprivileged x86-64 build environment with an Arch toolchain.
The commands below assume Bash and new output directories. Do not start the app
normally during build checks. A normal launch can request system changes.

## Source kit

Verify the outer checksum and the distribution lock first. From the extracted
kit set `KIT` to its absolute path. Use absolute paths throughout and set
`W` to a fresh build directory. The project archive contains a file
manifest, so Git history is optional.
The PRE-ALPHA.9 corresponding source archive has SHA-256
`688c4c21b2d97924ec2feed9d79c58b1e5aa6d42301b7d840145f862759e233d`.

```sh
mkdir -p "$W/src"
tar --zstd -xf "$KIT/project/build-and-project-sources.tar.zst" -C "$W/src"
cd "$W/src"
sha256sum --strict --quiet -c SHA256SUMS
```

`project/driver-30` contains the 204 exact source inputs in a source archive
and its base recipe. They come from commit
`95808244b15d9a958a9880c9cfbd593daf054723` and include that revision's
documentation. Preserve these files when rebuilding the accepted package.
The driver builder checks their digests, selects the generic startup objects
and applies the same compiler options as the original.
Set `GLIBC` to the verified generic Arch
`glibc-2.44+r95+ga19add984c22-1-x86_64.pkg.tar.zst`. The script pins its
digest. The separate `project/companions/README.md` describes all three
companion builds and the unchanged PRE-ALPHA.3 Gamescope package. Set
`RELEASE3` to the directory containing that verified Gamescope archive.

```sh
python3 -B scripts/desktop_driver.py --sources "$KIT/project/driver-30" --glibc "$GLIBC" --dest "$W/packages"
python3 -B scripts/desktop_companion.py --dest "$W/helper"
cp "$W/helper/tmr.pkg.tar.gz" "$W/packages/"
python3 -I -B "$KIT/project/companions/rebuild-steam.py" --project "$W/src" --dest "$W/packages"
cp "$RELEASE3/gamesir-native-steam-gamescope-0.1.0.alpha1-1-any.pkg.tar.zst" "$W/packages/gamescope.pkg.tar.zst"
python3 -B scripts/package_control_center.py stage --desktop-driver "$W/packages/gamesir-native-dkms-0.1.0.alpha3-30-x86_64.pkg.tar.gz" --dest "$W/overlay"
```

Use the unchanged Gamescope binary for this build. Rebuilt Gamescope
package metadata may differ even if every installed file matches. A changed
digest requires a separate review. The driver and AppImage use epoch
1798039167. The calibration helper retains epoch 1798019800 and the
Steam package uses 1798018200.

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
python3 -B scripts/package_control_center.py image --appdir "$W/release/GameSir-Control-Center.AppDir" --runtime-container "$IMAGE2" --container-sha256 dba3419349b4a7efb6ed3969f062a8d7ba97c13ec47a78bfe06f17ea4f0a9214 --mksquashfs "$SQUASH" --epoch 1798039167 --dest "$W/image"
```

Check both rebuilt artifacts before running the desktop self-test.

```sh
(
  cd "$W" || exit 1
  sha256sum --strict -c - <<'SUMS' || exit 1
adaad8ae510a9ba01273fae42f0bd60690ba1d25c8a0d1dc6d7e81377a1b2aff  packages/gamesir-native-dkms-0.1.0.alpha3-30-x86_64.pkg.tar.gz
bcc8b4f12673e3cce48a98362e6f4e19986a1f9ad2636cb19c81335bea5b7a21  image/GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha23-x86_64.AppImage
SUMS
  ./image/GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha23-x86_64.AppImage --appimage-extract-and-run --bundle-desktop-self-test
)
```

The revision 8 update catalog stays outside the AppImage to avoid
a self-referential digest. The source archive includes the public policies and public historical
catalog for compatibility tests. Only the compact public key is staged for
the application. No private signing input is needed for these steps.
