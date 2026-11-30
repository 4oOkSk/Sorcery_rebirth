# Sorcery_rebirth

A continuation of [SorceryIconPack](https://github.com/sorcererxw/SorceryIconPack), with newly illustrated icons for modern Android apps. Vivid Material colors, paper layers and directional shadows follow the original Sorcery design language.

**[Download APK](https://github.com/4oOkSk/Sorcery_rebirth/releases/latest)** · **[Browse artwork](https://4ooksk.github.io/Sorcery_rebirth/)** · [中文说明](#中文) · [日本語](#日本語)

![Sorcery_rebirth artwork overview](docs/preview.png)

## What's included

- **Rebirth icons** covering publicly distributed Chinese, Japanese and global Android apps, paired with the **original Sorcery collection**. In [catalog/stats.json](catalog/stats.json), `component_mappings` counts `<item>` entries and `calendar_mappings` counts dynamic `<calendar>` entries separately. `packages` counts Rebirth catalog packages. The full appfilter covers additional original packages.
- A searchable, offline Android dashboard and launcher icon picker. Android 8.0 or newer; no network or root permissions.
- A searchable [GitHub Pages gallery](https://4ooksk.github.io/Sorcery_rebirth/docs/gallery.html), transparent PNG artwork, component mappings and a packaging script. The source archive includes `docs/gallery.html` for offline browsing.

Each new illustration draws its concept and silhouette from the application's function and recognizable brand, using Sorcery's thin paper layers, edge highlights and directional shadows. Designs are reviewed together for repeated constructions and at 48 px on light and dark backgrounds. Public app-store listings and upstream artwork supply identity references; original Sorcery artwork supplies the style. Individual sources and artwork hashes are recorded in [catalog/icons.json](catalog/icons.json) and [third-party notices](THIRD_PARTY_NOTICES.md).

New source artwork is stored as transparent **384 × 384 PNGs**, normalized to Sorcery's optical sizes. The APK packages **192 × 192 PNGs** for launcher compatibility. The inherited collection retains its original PNG bytes. Building uses the checked-in artwork and does not call an image-generation service.

## Apply

Install the APK, then select **Sorcery_rebirth** in your launcher's icon pack settings or in Global Icon Pack. The package ID is `io.github.user4ooksk.sorceryrebirth`; it can coexist with the original Sorcery pack. Applying the theme is an explicit user action.

The pack supplies appfilter metadata (including dynamic `<calendar>` entries such as Google Calendar), drawable metadata, an icon picker and a shadowed fallback paper background, inverse mask and subtle surface sheen (`iconupon`) with a `0.70` foreground scale. Launcher implementations differ; unsupported applications can use their launcher's fallback rendering. For Global Icon Pack's custom mask and sizing settings, see [compatibility](docs/compatibility.md).

Mappings are sourced from public application metadata and include multiple launcher activities where available. Release checks resolve all mapped resources; this does not mean every third-party app version has been tested on a device. Report a missing icon with its package and launcher activity.

## Build

Requirements include Python 3 with Pillow, JDK 17 or newer, `rsvg-convert` from librsvg, Android SDK Platform 35, and Build Tools 37.0.0. On Debian, install the image tools with `apt install librsvg2-bin python3-pil`. Builds use the official SDK tools directly and can run offline.

```sh
export ANDROID_SDK_ROOT=/path/to/android-sdk
python3 -B tools/generate.py --check
python3 -B tools/validate.py
python3 -B tools/build.py --jobs 4
```

The build reads the SDK from `ANDROID_HOME`, then `ANDROID_SDK_ROOT`, or an explicit `--sdk /path/to/android-sdk` override. It checks that the generated files are current before packaging. The default build uses a locally generated development key in `.local/` and writes `dist/Sorcery_rebirth-{version}-debug.apk`. A release build writes `dist/Sorcery_rebirth-{version}.apk` and reads `SORCERY_STORE_PASSWORD` from the environment. Both record the verified APK checksum in `dist/SHA256SUMS`.

```sh
python3 -B tools/build.py --keystore /path/to/release.p12 --alias sorcery
```

## Contribute artwork

Edit the transparent PNG in `artwork/icons/` and its entry in `catalog/icons.json`, then regenerate metadata with `python3 -B tools/generate.py`. Each entry needs a label, packages, actual launcher components, region, artwork format and source/license information. Update `generation.source_sha256` to match the edited PNG. Keep logos readable at 48 px. Symbol SVGs in `artwork/glyphs/` are retained artwork references. Follow the sizing, style and generation prompt in [Artwork direction](docs/art-direction.md).

Open `docs/gallery.html` from an extracted source archive to review the collection offline, or serve the repository with `python3 -B -m http.server`. Run `python3 -B tools/preview.py` to regenerate `docs/preview.png`, the contact sheet shown above. `python3 -B tools/validate.py` checks artwork integrity, launcher mappings and generated metadata.

## License

New project code is licensed under **GPL-2.0-only**. Original Sorcery material follows its upstream **GPL-2.0** terms, with the upstream license text preserved. Simple Icons references retain CC0, the F-Droid adaptation retains CC-BY-SA-3.0, and public application marks remain subject to their owners' rights. Original Sorcery artwork is credited to sorcererxw and contributors. Maintenance and art direction are by 4oOkSk. See [LICENSE](LICENSE) and [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## 中文

Sorcery_rebirth 延续原 Sorcery 的鲜明配色、纸片层次和阴影，为公开发行的 Android 应用持续补充 Rebirth 图标，并与原版 Sorcery 图标一并收录。设计保留应用原有标志、字形和配色关系，以公开商店和上游素材核对辨识度。新图标以 384 像素透明 PNG 公开，APK 使用 192 像素版本；原版图标保持原始 PNG。图标清单、来源、预览与构建脚本全部公开。

安装 Release 中的 APK，在桌面或 Global Icon Pack 中选择 **Sorcery_rebirth**。独立包名支持与原包共存。包内有离线搜索和图标选择界面，支持 Android 8.0 及以上。具体数量见 `catalog/stats.json`，来源按图标登记。

## 日本語

Sorcery_rebirth は Sorcery の鮮やかな配色、紙の質感と影を受け継ぐアイコンパックです。公開配布されている Android アプリ向けに、元のロゴ・文字・配色を尊重した Rebirth アイコンを従来の Sorcery アイコンと併せて収録しています。新作は透明な 384 px PNG、APK 内では 192 px PNG です（収録数は `catalog/stats.json` を参照）。

Release の APK をインストールし、ランチャーまたは Global Icon Pack で **Sorcery_rebirth** を選択してください。Android 8.0 以降に対応し、元の Sorcery と共存できます。PNG 原画、対応アプリ一覧、出典、ギャラリー、ビルドツールを公開しています。
