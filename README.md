# Sorcery_rebirth

A continuation of [SorceryIconPack](https://github.com/sorcererxw/SorceryIconPack) for modern Android apps. Vivid Material colors, paper layers and directional shadows follow the original Sorcery design language.

**[Download APK](https://github.com/4oOkSk/Sorcery_rebirth/releases/latest)** · **[Browse artwork](https://4ooksk.github.io/Sorcery_rebirth/)** · [中文说明](#中文) · [日本語](#日本語)

![Sorcery_rebirth artwork overview](docs/preview.png)

## What's included

- **676 Rebirth + 1,683 original Sorcery icons**. [124 modern mappings](catalog/original-mappings.json) reuse originals. In [stats](catalog/stats.json), `packages` covers both modern catalogs; `appfilter_packages` includes legacy and calendar mappings. Static items include action keys; calendar counts are separate.
- Offline Android dashboard and picker, Android 8.0+, no permissions. Search both collections under **All**. Tap a dashboard icon for its resource name and packages.
- [Gallery](https://4ooksk.github.io/Sorcery_rebirth/docs/gallery.html) with lossless previews and full sources. Open `docs/gallery.html` from an extracted archive to browse offline.

The 675 migrated illustrations are layered SVGs; the optically adjusted Snapchat remains a transparent PNG. The APK includes 192 px Rebirth PNGs and byte-identical original artwork. Sources, hashes and attribution: [catalog](catalog/icons.json) and [notices](THIRD_PARTY_NOTICES.md).

## Apply

Install the APK and select **Sorcery_rebirth** in your launcher or Global Icon Pack. Package `io.github.user4ooksk.sorceryrebirth` coexists with Sorcery. The launcher controls fallback rendering and dynamic calendars. See [compatibility](docs/compatibility.md) for custom masks, settings and missing mapping reports. Resource validation cannot guarantee support for every app version.

## Build

Use Python 3.11+, Pillow with WebP, Liberation Sans, `rsvg-convert` and JDK 17 (`--release 8 -Xlint:all -Werror`). Debian 13 packages include `librsvg2-bin python3-pil fonts-liberation`. Match [renderer versions](catalog/sources.json) and [SDK platform and build tools](version.json). With dependencies installed, builds use checked-in artwork offline.

```sh
export ANDROID_SDK_ROOT=/path/to/android-sdk
python3 -B tools/generate.py --check
python3 -B tools/validate.py
python3 -B tools/build.py --jobs 4
```

The [builder](tools/build.py) signs development APKs locally. Reserve `--cache-dir` for trusted local caches. For releases, export a reviewed commit to a clean workspace. Keep signing inputs and the independent Git inventory outside the snapshot. Replace `<PREV_VERSION_CODE>` with the preceding published code. Verify the source separately, then inspect the aligned unsigned APK:

```sh
python3 -OB tools/verify_release.py --manifest ../source-manifest.json --prev-version-code '<PREV_VERSION_CODE>'
python3 -OB tools/build.py --unsigned --jobs 3
python3 -OB tools/verify_release.py --sdk "$ANDROID_SDK_ROOT" --apk dist/*-unsigned.apk --unsigned --prev-version-code '<PREV_VERSION_CODE>'
```

In a separate trusted environment verify the unsigned digest, then use `apksigner` with v2/v3 enabled and v1/v4 disabled. Remove temporary signing inputs even on failure. Check the signed APK on builder and delivery host with `--certificate-sha256` and the trusted digest in place of `--unsigned`. Stop on mismatch and retain the last verified release.

## Contribute artwork

The [validator](tools/validate.py) locks the historical migration to 675 illustrations. This workflow edits existing icons. Adding IDs requires extending the catalog model and validation rules first.

Keep one `.svg` or `.png` per ID in `artwork/icons/`, with glyphs in `artwork/glyphs/`. Follow [art direction](docs/art-direction.md), update attribution, `format`, `source_sha256`, `authoring` and sorted packages/components in `catalog/icons.json`. Run `python3 -B tools/generate.py`, `python3 -B tools/preview.py` and `python3 -B tools/validate.py`.

## License

New code: **GPL-2.0-only**. Sorcery by sorcererxw and contributors retains upstream **GPL-2.0** terms. Simple Icons references retain CC0, the F-Droid adaptation CC-BY-SA-3.0. Marks belong to their owners. Maintenance and art direction: 4oOkSk. See [LICENSE](LICENSE) and [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## 中文

支持 Android 8.0 及以上。安装 APK 后在桌面或 Global Icon Pack 选择 **Sorcery_rebirth**，可与原版共存。选“全部”离线搜索两套图标；[兼容设置](docs/compatibility.md)与[构建说明](#build)见英文文档。

## 日本語

Android 8.0 以降に対応。APK をインストールし、ランチャーまたは Global Icon Pack で **Sorcery_rebirth** を選択します。[収録内容](#whats-included)・[ビルド手順](#build)（英語）。
