# Artwork and source notices

Sorcery_rebirth is a modified icon pack maintained by **4oOkSk**. All 675 former GPT illustrations have been replaced with custom layered SVG redraws (prior provenance is retained in `catalog/icons.json`); the optically adjusted Snapchat remains a PNG source. The catalog tools, Android dashboard and packaging code written for Sorcery_rebirth are licensed under GNU GPL version 2 only (`GPL-2.0-only`, historically `GPL-2.0`). Original Sorcery material follows the upstream terms below. Individual third-party artwork and gallery thumbnails retain their applicable rights and licenses.

## SorceryIconPack

- Project: <https://github.com/sorcererxw/SorceryIconPack>
- Author: sorcererxw and contributors.
- Upstream license: GNU General Public License version 2 (`GPL-2.0`). [LICENSE](LICENSE) preserves the upstream text, including its sample notice with the wording “or (at your option) any later version.” The original Sorcery material is redistributed under its upstream terms.
- Files: 1,683 `artwork/original/*.png` files, `catalog/original-appfilter.xml` and the optically adjusted `rebirth_snapchat` identified by its `SorceryIconPack` reference. `catalog/original-mappings.json` maps 124 modern records directly to original files. `catalog/original-manifest.json` lists the preserved filenames and digests.
- Artwork is extracted from the upstream repository's published APK. Uppercase PNG extensions are normalized to lowercase; image bytes are preserved. The upstream `contracts` drawable typo is corrected to `contacts` in generated launcher metadata.
- The original app's Java code, advertising/billing integrations, fonts and native components are not included. The dashboard is implemented with Android platform APIs.

## Simple Icons

- Project: <https://github.com/simple-icons/simple-icons>
- Authors: Simple Icons contributors.
- Imported releases: 11.15.0 and 16.37.0.
- License: [CC0 1.0 Universal](licenses/Simple-Icons-CC0.md).
- Files: `artwork/glyphs/si_*.svg`; derived compositions in `artwork/icons/`.
- Imported files use CC0, including the library's default CC0 license. Files declaring other licenses are excluded. Each catalog entry records its upstream brand source and library version under `reference`.
- Changes: 437 symbols serve as references for illustrations and SVG redraws, with new colors, geometry, layers, highlights and shadows.

## Public application artwork

Application identity references come from public store listings such as Google Play, Tencent App Store and Apple App Store, upstream open-source repositories, official brand sites, brand press releases and Wikimedia. Where official launcher artwork was unavailable, a functional reference informed the illustration. The `reference` field in `catalog/icons.json` records the source URL and any known terms for each icon. Adaptations use paper styling, optical sizing, transparency, edge treatment and shadows while preserving recognizable application geometry.

Fourteen Rebirth entries use the top-level `license` value `Third-party application artwork; see source`. See `reference.source` and `reference.license` for the relevant work and ownership notice. A public reference and the project code license grant no additional rights to those fourteen entries or to other third-party marks.

The F-Droid SVG adaptation, its PNG render and thumbnail retain the F-Droid project's Creative Commons Attribution-ShareAlike 3.0 license. The robot and emblem were redrawn in layers with directional shadows. See the [F-Droid artwork](https://f-droid.org/assets/fdroid-logo.svg) and the [CC BY-SA 3.0 terms](https://creativecommons.org/licenses/by-sa/3.0/).

## Application identifiers

Lawnicons supplies factual Android package and activity identifiers for interoperability. The Lawnchair team and contributors maintain Lawnicons under Apache-2.0. The catalog records the digest and commit of the [Lawnicons appfilter snapshot](https://github.com/LawnchairLauncher/lawnicons/blob/45b07fdbc6b5b06e2994cbfa226fcd7d659aeb51/app/assets/appfilter.xml).

Brand names and marks identify supported applications and remain the property of their respective owners. This project is independently maintained and does not imply endorsement by those owners.
