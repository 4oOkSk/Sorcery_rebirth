# Artwork direction

Use original Sorcery artwork for style and the verified application mark for identity. Compare a varied board of originals before drawing. Verify package and publisher against the official store or upstream project. Unrelated apps with the same display name need separate art and mappings.

## SVG migration

The [catalog](../catalog/stats.json) tracks 675 historical redraws. Keep the previous method, model and digest under `authoring.previous`; `authoring.kind` distinguishes `svg-redraw`, `gpt` and `optical`. Maintain one source per ID, its `format` and current `source_sha256`.

Use self-contained `0 0 384 384` SVGs, path lettering and local references within the [validator's supported shapes, gradients, clips and filters](../tools/artwork.py). Draw contours by hand and match the silhouette with separate contact and ambient Gaussian blurs.

## Style reference

将新旧图标并排，在 384、192 和 48 px 深浅背景上按表验收。SVG 源稿保持透明背景，构建栅格化输出透明 PNG。

| 检查 | 通过条件与反例 |
|---|---|
| 品牌与用途 | 保留轮廓、负形、点阵、字形和色彩关系。外形和折角表达具体物体或动作；避免换标即可复用的盾牌、多边形、圆章。同类应用也要能区分。品牌固有形状应保留。 |
| 配色与材质 | 清亮白色和饱满 Material 色，如支付宝和 Twitter 的蓝、AIDA64 的红、Evernote 和 LINE 的绿。正面薄纸层，左上微亮边，克制的 45° 投影，避免厚重亮面。 |
| 边角与阴影 | 只留一条外轮廓，直边与圆角自然衔接。检查 RGB 和 alpha，排除透明度未变、内部阴影却消失的情况。四边留透明间隙，勿裁切投影。 |
| 小尺寸 | 字样、内部层次和主体在 48 px 可辨，方形、圆形和自由轮廓视觉等重。避免自动描摹、非均匀拉伸或涂抹圆角。 |

## Source and launcher sizes

Square paper faces span `(40, 40, 344, 344)`: 304/384, or 152/192 in the APK. Source radius 23 px becomes 11.5 px, matching `aida64.png` and the [fallback mask](compatibility.md#global-icon-pack). Measure straight edges separately from shadows. Other silhouettes can extend to 332 px along the longest solid dimension. Scale uniformly and redraw defective corners.

- [extract_sheet.py](../tools/extract_sheet.py) splits transparent 3×3 sheets in row-major order, capping nearly square faces at 304 px and others at 332 px. Check crop margins.
- [compose_tile.py](../tools/compose_tile.py) places a reviewed transparent face on the 304 px grid and adds downward contact and soft shadows along its alpha contour. Start before corner filling or external shadows. Use `--background R G B` only for isolated marks needing paper; prepare baked-in backgrounds individually.

librsvg renders at 384 px; Lanczos produces 192 px APK PNGs. Original PNGs stay unchanged. Only the gallery uses 144 px lossless WebP. Record the method and hash, then [regenerate and validate](../README.md#contribute-artwork).
