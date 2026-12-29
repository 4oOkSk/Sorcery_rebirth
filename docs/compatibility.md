# Launcher compatibility

The application exposes standard ADW/Nova/Apex icon pack discovery, resource XML and assets copies of appfilter/drawable metadata, and ADW/Nova/Lawnchair icon-picker intents. The pack applies dedicated art to mapped launcher components. Dynamic calendar icons require a launcher that supports `<calendar>` entries. Launchers control their own cache, fallback rendering and theme selection.

The dashboard provides offline browsing and search. **All** searches both collections by name, resource ID and package; region filters include the modern direct mappings to originals. The picker opens on **All** and returns both the shortcut resource and a 192 px bitmap. Its **Apply** instructions leave theme selection to the user. The pack requests no permissions and disables backup. The build copies the XML sources from `app/res/xml` into APK assets as well as compiling them into Android resources.

## Global Icon Pack

Global Icon Pack uses the first mapping for a package as its default icon. The [override table](../catalog/mapping-overrides.json) freezes all 22 ambiguous static package defaults and holds legacy repairs, aliases and OEM calendar fallbacks. The [generated appfilter](../app/res/xml/appfilter.xml) places dynamic calendars first, retaining the Google prefix for AOSP and Google Calendar. The added Xiaomi and Samsung aliases each have a later static item for launchers without calendar support.

The [generator](../tools/generate.py) combines [upstream XML](../catalog/original-appfilter.xml), [Rebirth](../catalog/icons.json) and [modern mappings to originals](../catalog/original-mappings.json). Google defaults to `google`; Gemini, Lens, Assistant and Weather retain their own activities. WeChat uses a drawable alias to the original `tencent_wechat.png`. Existing manual selections of removed duplicate IDs may require reselecting the corresponding original. The historical IDs `rebirth_qbittorrent`, `rebirth_speedtest`, `rebirth_meta` and `rebirth_deutschetelekom` remain available for Flud, nPerf, Boundo and T-Mobile.

Select Sorcery_rebirth as the icon pack. For fallback icons, the pack provides a shadowed paper background (`iconback`), an inverse alpha mask (`iconmask`), a subtle paper sheen overlay (`iconupon`) and scale `0.70`. Square dedicated artwork has a paper face of approximately 79% of the canvas width. Global Icon Pack can override pack-supplied fallback options. The sizing of other silhouettes is covered in [Artwork direction](art-direction.md#source-and-launcher-sizes).

When using its custom shape override, the following 100 × 100 path aligns the fallback outline with the paper face of dedicated Sorcery icons:

```text
M16.4063,10.4167H83.5937A5.9896,5.9896,0,0,1,89.5833,16.4063V83.5937A5.9896,5.9896,0,0,1,83.5937,89.5833H16.4063A5.9896,5.9896,0,0,1,10.4167,83.5937V16.4063A5.9896,5.9896,0,0,1,16.4063,10.4167Z
```

The fallback face spans 79.1666% of the canvas, with an 11.5 px corner radius at the 192 px artwork scale (matching original Sorcery square tiles such as `aida64.png`). Use foreground scale `0.70`, non-adaptive scale `1.00`, foreground-only scaling enabled and the white shape background `#ffffffff`. Enable generated fallback icons, conversion to adaptive and fallback override. Keep “Fallback background as Adaptive background” disabled. These are user-controlled Global Icon Pack settings; the APK does not modify them.

Select the pack again or use the launcher's own icon refresh operation if cached images remain after changing themes. Keep existing desktop layouts and unrelated theme settings when refreshing icons.

If Global Icon Pack's database still shows an old icon after you update an edited pack, restore just the affected app in Global Icon Pack. This reloads its mappings from the installed pack and replaces any custom mappings for that app.

## Report a missing mapping

Include the app's display name, Android package ID, launcher activity, launcher name and app version. A package may have several launcher aliases, regional variants or work-profile installations. The catalog can hold multiple verified activity names for the same icon.
