# Sorcery_rebirth

A continuation of [SorceryIconPack](https://github.com/sorcererxw/SorceryIconPack), with newly illustrated icons for modern Android apps. Vivid Material colors, paper layers and directional shadows follow the original Sorcery design language.

**[Download APK](https://github.com/4oOkSk/Sorcery_rebirth/releases/latest)** · **[Browse artwork](https://4ooksk.github.io/Sorcery_rebirth/)** · [中文说明](#中文) · [日本語](#日本語)

![Sorcery_rebirth artwork overview](docs/preview.png)

## What's included

- **676 Rebirth + 1,683 original Sorcery icons**. The [124 direct mappings](catalog/original-mappings.json) add modern packages, labels and activities to existing originals. In [stats](catalog/stats.json), `packages` counts packages in both modern catalogs; `appfilter_packages` includes legacy and calendar mappings. `component_mappings` counts static items, including action keys; `calendar_mappings` counts dynamic entries separately.
- A searchable, offline Android dashboard and launcher icon picker. Android 8.0 or newer, no permissions. Use **All** to search across collections; the picker starts there. Tap a dashboard icon for the resource name and packages.
- A [GitHub Pages gallery](https://4ooksk.github.io/Sorcery_rebirth/docs/gallery.html) with 144 px lossless WebP thumbnails. Open a card to see the full source. An extracted source archive also works offline.

Each new illustration draws its concept and silhouette from the application's function and recognizable brand, using Sorcery's thin paper layers, edge highlights and directional shadows. Designs are reviewed together for repeated constructions and at 48 px on light and dark backgrounds. Public app-store listings and upstream artwork supply identity references; original Sorcery artwork supplies the style. Individual sources and artwork hashes are recorded in [catalog/icons.json](catalog/icons.json) and [third-party notices](THIRD_PARTY_NOTICES.md).

Batch 1 replaces **18 of 675** GPT illustrations with custom layered SVG artwork. The remaining 657 illustrations and the optically adjusted Snapchat are 384 px transparent PNGs. The APK packages all Rebirth designs as **192 × 192 PNGs** for launcher compatibility. The inherited collection retains its original PNG bytes. Building uses checked-in artwork and runs offline.

## Apply

Install the APK, then select **Sorcery_rebirth** in your launcher's icon pack settings or in Global Icon Pack. The package ID is `io.github.user4ooksk.sorceryrebirth`; it can coexist with the original Sorcery pack. Applying the theme is an explicit user action.

The pack supplies appfilter metadata (including dynamic `<calendar>` entries such as Google Calendar), drawable metadata, an icon picker and a shadowed fallback paper background, inverse mask and subtle surface sheen (`iconupon`) with a `0.70` foreground scale. Launcher implementations differ; unsupported applications can use their launcher's fallback rendering. For Global Icon Pack's custom mask and sizing settings, see [compatibility](docs/compatibility.md).

Mappings are sourced from public application metadata and include multiple launcher activities where available. Release checks resolve all mapped resources; this does not mean every third-party app version has been tested on a device. Report a missing icon with its package and launcher activity.

## Build

Requirements: Python 3.11+, Pillow with WebP, Liberation Sans, `rsvg-convert` and JDK 17 (`--release 8 -Xlint:all -Werror`). Renderer versions for byte reproducibility are pinned in [sources.json](catalog/sources.json). Debian 13 packages include `librsvg2-bin python3-pil fonts-liberation`. Install the SDK platform (`target_sdk`) and `build_tools` specified by [version.json](version.json). Use `--build-tools` to test another toolchain.

```sh
export ANDROID_SDK_ROOT=/path/to/android-sdk
python3 -B tools/generate.py --check
python3 -B tools/validate.py
python3 -B tools/build.py --jobs 4
```

The default [build](tools/build.py) creates a locally signed development APK. `--cache-dir` enables a trusted local render cache. For releases, export a reviewed commit to a clean workspace and verify the snapshot against an independently collected Git manifest. Keep signing inputs outside that workspace. Disable the cache, build and inspect the aligned unsigned package first:

```sh
python3 -OB tools/build.py --unsigned --jobs 3
python3 -OB tools/verify_release.py --sdk "$ANDROID_SDK_ROOT" --apk dist/*-unsigned.apk --unsigned --prev-version-code 15
```

In a separate trusted environment, verify the unsigned digest and use the official `apksigner` with v2/v3 enabled and v1/v4 disabled. Remove temporary signing inputs immediately, including on failure. Recheck the signed APK with `--certificate-sha256` in place of `--unsigned` on both the builder and delivery host. Supply the actual preceding version code. Stop on mismatches and retain the last verified release.

## Contribute artwork

Keep exactly one `.svg` or `.png` per Rebirth ID in `artwork/icons/`. Update `format`, `source_sha256`, `authoring`, attribution and the sorted package and component lists in `catalog/icons.json`. Keep referenced glyphs in `artwork/glyphs/`. Review [Artwork direction](docs/art-direction.md) and regenerate metadata and thumbnails with `python3 -B tools/generate.py`.

Open `docs/gallery.html` from an extracted source archive to review the collection offline, or serve the repository with `python3 -B -m http.server`. Run `python3 -B tools/preview.py` to regenerate `docs/preview.png`, the contact sheet shown above. `python3 -B tools/validate.py` checks artwork integrity, launcher mappings and generated metadata.

## License

New project code is licensed under **GPL-2.0-only**. Original Sorcery material follows its upstream **GPL-2.0** terms, with the upstream license text preserved. Simple Icons references retain CC0, the F-Droid adaptation retains CC-BY-SA-3.0, and public application marks remain subject to their owners' rights. Original Sorcery artwork is credited to sorcererxw and contributors. Maintenance and art direction are by 4oOkSk. See [LICENSE](LICENSE) and [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## 中文

Sorcery_rebirth 收录 676 张 Rebirth 与 1,683 张原版图标。首批已将 675 张 GPT 插画中的 18 张重绘成剪纸 SVG，其余 657 张和单独调整过大小的 Snapchat 保留 384 像素 PNG。APK 使用 192 像素 Rebirth 图标，原版 PNG 保持原始字节。124 组现代应用映射直接复用原版，选择“全部”即可跨集搜索支付宝、微信和包名。

安装 Release 中的 APK，在桌面或 Global Icon Pack 中选择 **Sorcery_rebirth**。独立包名支持与原包共存。包内有离线搜索和图标选择界面，支持 Android 8.0 及以上。具体数量见 `catalog/stats.json`，来源按图标登记。

## 日本語

Sorcery_rebirth は Rebirth 676 点と原版 1,683 点を収録しています。GPT イラスト 675 点のうち、最初の 18 点を切り絵風の SVG に描き直しました。残りの 657 点とサイズ調整済みの Snapchat は 384 px PNG です。APK 内の Rebirth は 192 px PNG で、原版の画像データはそのままです。124 件の対応には原版を直接使用し、「すべて」で両方のコレクションを検索できます。

Release の APK をインストールし、ランチャーまたは Global Icon Pack で **Sorcery_rebirth** を選択してください。Android 8.0 以降に対応し、元の Sorcery と共存できます。SVG・PNG 原画、対応アプリ一覧、出典、ギャラリー、ビルドツールを公開しています。
