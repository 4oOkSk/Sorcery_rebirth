#!/usr/bin/env python3
"""Check source artwork and actual launcher references before packaging."""

import json
import re
import unicodedata
import xml.etree.ElementTree as ET
from collections import defaultdict

from PIL import Image

from appfilter import ALIASES, PACKAGE_DEFAULTS, catalog_mappings, normalize_component
from artwork import (FALLBACKS, RESERVED_DRAWABLES, RESOURCE, ROOT, check_renderers, digest,
                     helpers, icon_path, render, require, validate_svg)
from generate import generate_outputs, original_component, stale_outputs
from preview import render_preview

REGIONS = ('CN', 'JP', 'Global')
GOOGLE = 'com.google.android.googlequicksearchbox'
GOOGLE_CALENDAR = 'com.google.android.calendar'
ALIPAY = 'com.eg.android.AlipayGphone'


def inventory(directory, expected):
    actual = set(directory.iterdir())
    require(actual == expected, f'Unexpected/missing files: {sorted(actual ^ expected)}')
    require(not directory.is_symlink() and all(f.is_file() and not f.is_symlink() for f in actual),
            f'Only regular files allowed in {directory}')


def check_label(label):
    require(isinstance(label, str) and label.strip() and label == label.strip() and
            all(unicodedata.category(c) not in ('Cc', 'Cf', 'Zl', 'Zp') for c in label), f'Invalid label: {label!r}')


def validate_originals(direct, upstream):
    baseline = ROOT / 'catalog/original-manifest.json'
    require(digest(baseline) == upstream['manifest_sha256'], 'Original resource baseline changed')
    manifest = json.loads(baseline.read_bytes())
    directory = ROOT / 'artwork/original'
    inventory(directory, {directory / name for name in manifest})
    require(len(manifest) == upstream['originals'] == 1683, 'Original inventory changed')
    names = set()
    for name, expected in manifest.items():
        path = directory / name
        require(path.suffix == '.png' and RESOURCE.fullmatch(path.stem) and digest(path) == expected,
                f'Unexpected original: {name}')
        names.add(path.stem)
    require(len(direct) == len({item['id'] for item in direct}) == upstream['direct_mappings'] == 124,
            'Direct original mappings changed')
    for item in direct:
        check_label(item['label'])
        require(item['id'] in names and item['region'] in REGIONS, f'Bad original mapping: {item["id"]}')
    require(set(ALIASES.values()) <= names and len(set(ALIASES.values())) == len(ALIASES), 'Bad resource aliases')
    return names


def validate_artwork(catalog, metadata):
    config = metadata['authoring']
    require(config['source_size'] == 384 and config['packaged_size'] == 192, 'Unexpected rendering sizes')
    glyphs, models, libraries, optical = set(), set(), set(), set()
    ids = set()
    labels = set()
    sources = set()
    for item in catalog:
        name = item['id']
        require(re.fullmatch(r'rebirth_[a-z0-9_]+', name), f'Invalid resource name: {name}')
        require(name not in ids, f'Duplicate artwork id: {name}')
        require(item['region'] in REGIONS, f'Invalid region for {name}')
        check_label(item['label'])
        label = item['label'].casefold()
        require(label not in labels, f'Duplicate artwork label: {item["label"]}')
        labels.add(label)
        ids.add(name)
        source = icon_path(ROOT, item)
        sources.add(source)
        require(item['collection'] == 'rebirth' and digest(source) == item['source_sha256'], f'Source mismatch: {name}')
        ref, author = item['reference'], item['authoring']
        require(ref['source'].startswith('https://') and ref['library'] and ref['license'] and item['license']
                and author['method'], f'Incomplete attribution: {name}')
        require(('glyph' in ref) == ref['library'].startswith('Simple Icons '), f'Invalid reference: {name}')
        if 'glyph' in ref:
            require(RESOURCE.fullmatch(ref['glyph']), name)
            glyphs.add(ROOT / 'artwork/glyphs' / (ref['glyph'] + '.svg'))
            libraries.add(ref['library'])
        if 'artwork' in ref:
            path = ROOT / ref['artwork']
            require(path.parent == ROOT / 'artwork/original' and path.is_file(), f'Missing reference for {name}')
        kind = author['kind']
        require(kind in ('optical', 'gpt', 'svg-redraw') and (kind == 'svg-redraw') == (item['format'] == 'svg'), name)
        if kind == 'optical':
            optical.add(name)
            require(ref['artwork'] == 'artwork/original/snapchat.png' and
                    ref['source'] == metadata['sorcery']['repository'] and ref['license'] == metadata['sorcery']['license'], name)
        else:
            provenance = author['previous'] if kind == 'svg-redraw' else author
            if kind == 'svg-redraw':
                require(author['batch'] >= 1 and re.fullmatch('[a-f0-9]{64}', provenance['source_sha256']), name)
            models.add(provenance['model'])
            require(provenance['tool'] == config['tool'] and provenance['method'], f'Invalid provenance: {name}')
        if item['format'] == 'png':
            with Image.open(source) as image:
                require(image.format == 'PNG' and image.mode == 'RGBA' and image.size == (384, 384), name)
                alpha = image.getchannel('A')
        else:
            alpha = render(source, 384).getchannel('A')
        require(alpha.getextrema() == (0, 255), f'Expected transparent and opaque pixels: {name}')
        left, top, right, bottom = alpha.getbbox()
        require(left > 0 and top > 0 and right < 384 and bottom < 384, f'Artwork touches edge: {name}')
    require(len(ids - optical) == config['migration_total'] == 675 and sorted(optical) == config['optical']
            and sorted(models) == config['models'] and sorted(libraries) == metadata['brand_libraries']
            and len(glyphs) == config['glyphs'] and sorted({i['format'] for i in catalog}) == config['formats'],
            'Catalog and sources.json disagree')
    require({'rebirth_qbittorrent', 'rebirth_speedtest', 'rebirth_meta', 'rebirth_deutschetelekom'} <= ids,
            'Preserve manually selectable historical resources')
    require(next(i for i in catalog if i['id'] == 'rebirth_adaway')['reference']['source']
            == 'https://github.com/AdAway/AdAway', 'AdAway source changed')
    inventory(ROOT / 'artwork/icons', sources)
    inventory(ROOT / 'artwork/glyphs', glyphs)
    expected = glyphs | set(helpers(ROOT)) | {p for p in sources if p.suffix == '.svg'}
    directories = (p for p in ROOT.iterdir() if p.is_dir() and p.name not in ('.git', '.local', 'dist', 'build'))
    actual = {p for directory in directories for p in directory.rglob('*') if p.suffix.lower() == '.svg'}
    actual.update(p for p in ROOT.iterdir() if p.suffix.lower() == '.svg')
    require(actual == expected, f'SVG inventory mismatch: {actual ^ expected}')
    for path in expected:
        require(not path.is_symlink(), f'Symlinked SVG: {path}')
        validate_svg(path.read_bytes(), {'icons': 384, 'glyphs': 24}.get(path.parent.name, 256), path)
    return ids


def load_appfilter(root, drawables):
    require(root.tag == 'resources', 'appfilter.xml must have a resources root')
    items, calendars = {}, {}
    exact, defaults = {}, {}
    fallback_tags = set()
    for element in root:
        tag = element.tag
        if tag in FALLBACKS:
            require(tag not in fallback_tags, f'Duplicate fallback tag {tag}')
            require(element.attrib == {'img1': FALLBACKS[tag]}, f'Unexpected {tag} fallback resource')
            fallback_tags.add(tag)
            continue
        if tag == 'scale':
            require(tag not in fallback_tags, 'Duplicate fallback scale')
            require(0 < float(element.attrib['factor']) <= 1, 'Invalid fallback scale')
            fallback_tags.add(tag)
            continue

        require(tag in {'item', 'calendar'} and not list(element), f'Unexpected appfilter element {tag}')
        component = normalize_component(element.get('component', ''), from_xml=True, allow_action=tag == 'item')
        if tag == 'calendar':
            name = element.attrib['prefix']
            require(component not in calendars, f'Duplicate calendar component {component}')
            require(not items, f'Calendar follows a static item: {component}')
            require(name and all(f'{name}{day}' in drawables for day in range(1, 32)),
                    f'Missing days for calendar {component}: {name!r}')
            calendars[component] = name
        else:
            name = element.attrib['drawable']
            require(component not in items, f'Duplicate item component {component}')
            require(name in drawables, f'Missing drawable {name!r} for {component}')
            items[component] = name

        # LocalSource.loadIconPack skips action-only keys. An existing calendar
        # protects its exact key, and the first accepted entry sets the package icon.
        if component.startswith(':') or (component in exact and exact[component][0] == 'calendar'):
            continue
        exact[component] = tag, name
        defaults.setdefault(component.split('/')[0], (tag, name))

    require(fallback_tags == FALLBACKS.keys() | {'scale'}, 'Missing fallback entries in appfilter.xml')
    return items, exact, defaults


def validate_resolution(original, rebirth, package_icons, items, exact, defaults):
    legacy_components = {original_component(element.attrib['component']) for element in original.findall('item')}
    missing = legacy_components - items.keys()
    require(not missing, f'Original appfilter components were removed: {sorted(missing)}')

    expected_calendars = {}
    calendar_defaults = {}
    for element in original.findall('calendar'):
        component = normalize_component(element.attrib['component'], from_xml=True)
        entry = 'calendar', element.attrib['prefix']
        expected_calendars.setdefault(component, entry)
        calendar_defaults.setdefault(component.split('/')[0], entry)
    for component, prefix in (
        ('com.xiaomi.calendar/com.android.calendar.homepage.AllInOneActivity', 'xiaomi_calendar_'),
        ('com.samsung.android.calendar/com.samsung.android.app.calendar.activity.MainActivity', 'samsung_calendar_'),
    ):
        entry = 'calendar', prefix
        require(items.get(component) == prefix.rstrip('_'), f'Missing static calendar fallback: {component}')
        expected_calendars[component] = entry
        calendar_defaults.setdefault(component.split('/')[0], entry)
    for component, expected in expected_calendars.items():
        require(exact.get(component) == expected, f'{component} must resolve to {expected}')
    require({component: entry for component, entry in exact.items() if entry[0] == 'calendar'} == expected_calendars,
            'Unexpected dynamic calendar mapping')
    for package, expected in calendar_defaults.items():
        require(defaults.get(package) == expected, f'Incorrect calendar package default for {package}: {defaults.get(package)}')

    for component, drawable in rebirth.items():
        require(items.get(component) == drawable, f'Catalog component is missing or mismapped: {component} → {drawable}')

    for package, icons in package_icons.items():
        if package in calendar_defaults:
            continue
        drawable = PACKAGE_DEFAULTS[package] if package in PACKAGE_DEFAULTS else next(iter(icons))
        expected = 'item', drawable
        require(defaults.get(package) == expected,
                f'Incorrect package default for {package}: {defaults.get(package)} instead of {expected}')

    for component, drawable in items.items():
        icons = package_icons.get(component.split('/')[0], ())
        require(len(icons) != 1 or drawable in icons, f'Legacy drawable overrides the Rebirth icon for {component}')

    # These checks also catch deletions from the catalog itself.
    required = {
        'alipay': (
            f'{ALIPAY}/com.alipay.mobile.quinox.LauncherActivity',
            f'{ALIPAY}/com.alipay.mobile.quinox.LauncherActivity.alias',
        ),
        'rebirth_com_google_android_apps_bard': (
            'com.google.android.apps.bard/com.google.android.apps.bard.shellapp.BardEntryPointActivity',
            'com.google.android.apps.bard/com.google.android.apps.bard.shellapp.VisualInterpreterShortcutActivity',
            f'{GOOGLE}/com.google.android.apps.search.assistant.surfaces.agentunderstander.magicactions.GeminiAppFunctionFallbackActivity',
            f'{GOOGLE}/com.google.android.apps.search.assistant.surfaces.voice.deeplinks.handlers.gateway.impl.GeminiGatewayActivity',
            f'{GOOGLE}/com.google.android.apps.search.assistant.surfaces.voice.deeplinks.handlers.gateway.impl.SharedConversationDeeplinkGateway',
            f'{GOOGLE}/com.google.android.apps.search.assistant.surfaces.voice.robin.launcher.NotebooksShortcutGatewayActivity',
            f'{GOOGLE}/com.google.android.apps.search.assistant.surfaces.voice.robin.launcher.ProcessTextGatewayActivity',
            f'{GOOGLE}/com.google.android.apps.search.assistant.surfaces.voice.robin.launcher.RobinEntryPointActivity',
            f'{GOOGLE}/com.google.android.apps.search.assistant.surfaces.voice.robin.main.MainActivity',
            f'{GOOGLE}/com.google.android.apps.search.assistant.surfaces.voice.robin.ui.floaty.activity.FloatyActivity',
            f'{GOOGLE}/com.google.android.apps.search.assistant.surfaces.voice.robin.ui.settings.ace.AceAgentSettingsGatewayActivity',
            f'{GOOGLE}/com.google.android.apps.search.assistant.surfaces.voice.robin.ui.settings.ace.AceSettingsGatewayActivity',
            f'{GOOGLE}/com.google.android.libraries.accountlinking.activity.gsa.gemini.GeminiAccountLinkingActivity',
            f'{GOOGLE}/com.google.android.libraries.search.integrations.notifications.gemini.entrypoints.GeminiSystemTrayActivity',
        ),
        'rebirth_googlelens': (
            'com.google.ar.lens/com.google.vr.apps.ornament.app.lens.LensLauncherActivity',
            f'{GOOGLE}/com.google.android.apps.lens.MainActivity',
            f'{GOOGLE}/com.google.android.apps.lens.SearchImageActivity',
            f'{GOOGLE}/com.google.android.apps.search.lens.LensActivity',
            f'{GOOGLE}/com.google.android.apps.search.lens.LensShareEntryPointActivity',
            f'{GOOGLE}/com.google.android.apps.search.lens.live.deeplink.LiveActivity',
        ),
        'google_weather': (
            'com.google.android.apps.weather/com.google.android.apps.weather.home.HomeActivity',
            f'{GOOGLE}/com.google.android.apps.search.weather.WeatherActivity',
            f'{GOOGLE}/com.google.android.apps.search.weather.entrypoints.appicon.WeatherAppIconActivity',
        ),
        'rebirth_googleassistant': (
            f'{GOOGLE}/com.google.android.apps.gsa.staticplugins.opa.EnterOpaActivityFromLauncher',
            f'{GOOGLE}/com.google.android.apps.gsa.staticplugins.opa.OpaActivity',
        ),
        'baidu_pan': (
            'com.baidu.netdisk.samsung/com.baidu.netdisk.ui.DefaultMainActivity',
            'com.baidu.netdisk.samsung/com.baidu.netdisk.ui.Navigate',
            'com.baidu.netdisk.samsung/com.baidu.netdisk.ui.OPLauncherActivity',
            'com.baidu.netdisk.samsung/com.baidu.netdisk.ui.SvipLauncherActivity',
        ),
        'contacts': (
            'com.android.contacts/com.android.contacts.activities.PeopleActivity',
            'com.android.contacts/com.android.contacts.mainlist.PeopleActivity',
        ),
        'dialer': ('com.android.contacts/com.android.contacts.dialer.DialerPhoneActivity',),
        'oneplus_dialer': ('com.android.contacts/com.oneplus.contacts.activities.OPDialtactsActivity',),
        'google_play_store': (
            'com.android.vending/com.android.vending.AssetBrowserActivity',
            'com.android.vending/com.android.vending.PlayLauncherActivity',
            'com.android.vending/com.google.android.finsky.activities.PlayLauncherActivity',
        ),
        'xda_labs_forum': ('com.xda.labs/com.xda.labs.ForumLauncher',),
        'camera': ('com.android.gallery3d/com.android.camera.CameraLauncher',),
        'gallery': ('com.android.gallery3d/com.android.gallery3d.app.GalleryActivity',),
        'download': (
            'com.android.providers.downloads/com.android.providers.downloads.ui.DownloadList',
            'com.android.providers.downloads.ui/com.android.providers.downloads.ui.TrampolineActivity',
            'com.google.android.documentsui/com.android.documentsui.LauncherActivity',
            'com.google.android.documentsui/com.android.documentsui.files.FilesActivity',
        ),
        'xiaomi_download': (
            'com.android.providers.downloads/xiaomi',
            'com.android.providers.downloads.ui/xiaomi',
        ),
        'sound_recorder': ('com.android.soundrecorder/com.android.soundrecorder.SoundRecorder',),
        'flyme_soundrecorder': ('com.android.soundrecorder/com.android.soundrecorder.MzRecorderActivity',),
        'google_play_music': (
            'com.google.android.music/com.android.music.activitymanagement.TopLevelActivity',
            'com.google.android.music/com.google.android.music.tombstone.LauncherActivity',
        ),
        'ookla_speedtest': ('org.zwanoo.android.speedtest/com.ookla.mobile4.screens.main.MainActivity',),
    }
    for drawable, components in required.items():
        for component in components:
            require(exact.get(component) == ('item', drawable), f'{component} must resolve to {drawable}')
    require(defaults.get(ALIPAY) == ('item', 'alipay'), 'Alipay package default changed')
    require(defaults.get(GOOGLE) == ('item', 'google'), 'Google package default changed')
    require(defaults.get('com.tencent.mm') == ('item', 'wechat') and ALIASES['wechat'] == 'tencent_wechat', 'WeChat changed')
    require(items.get(f'{GOOGLE_CALENDAR}/com.android.calendar.AllInOneActivity') == 'google_calendar', 'Calendar fallback changed')
    static = {}
    for key, name in items.items():
        static.setdefault(key.split('/')[0], name)
    require(all(static.get(k) == v for k, v in PACKAGE_DEFAULTS.items()), 'Multi-icon package default changed')
    for package, drawable in (
        ('com.android.contacts', 'contacts'),
        ('com.android.gallery3d', 'gallery'),
        ('com.android.providers.downloads', 'download'),
        ('com.android.providers.downloads.ui', 'download'),
        ('com.android.soundrecorder', 'sound_recorder'),
        ('com.android.vending', 'google_play_store'),
        ('com.google.android.documentsui', 'download'),
        ('com.google.android.music', 'google_play_music'),
        ('com.xda.labs', 'xda_labs'),
        ('org.zwanoo.android.speedtest', 'ookla_speedtest'),
    ):
        require(defaults.get(package) == ('item', drawable),
                f'Original package default changed for {package}: {defaults.get(package)} instead of {drawable}')
    calendar = 'calendar', 'google_calendar_'
    require(defaults.get(GOOGLE_CALENDAR) == calendar, 'Google Calendar package default must stay dynamic')
    require(exact.get(f'{GOOGLE_CALENDAR}/com.android.calendar.AllInOneActivity') == calendar,
            'Google Calendar main activity must stay dynamic')
    require(defaults.get('com.android.calendar') == calendar, 'AOSP Calendar package default must stay Google dynamic')
    for activity in ('AllInOneActivity', 'homepage.AllInOneActivity'):
        component = f'com.android.calendar/com.android.calendar.{activity}'
        require(exact.get(component) == calendar, f'{component} must keep the Google calendar prefix')
    require(list(exact)[:2] == [f'{GOOGLE_CALENDAR}/com.android.calendar.AllInOneActivity',
                                'com.android.calendar/com.android.calendar.AllInOneActivity'],
            'Google and AOSP Calendar must remain the first two launcher mappings in that order')


def validate_drawable_categories(root, rebirth, original):
    expected = [('category', 'Rebirth')]
    expected.extend(('item', name) for name in sorted(rebirth))
    expected.append(('category', 'Sorcery · Original'))
    expected.extend(('item', name) for name in sorted(original))
    actual = [(element.tag, element.get('title' if element.tag == 'category' else 'drawable')) for element in root]
    require(root.tag == 'resources' and actual == expected,
            'drawable.xml must list the complete Rebirth and Sorcery · Original categories in order')


def validate_tsv(catalog, direct, original, root):
    # Reconstruct expected rows independently from the resolved XML and authoring records.
    packages = defaultdict(set)
    for element in root:
        component = element.get('component', '')
        if not component.startswith('ComponentInfo{'):
            continue
        package = component[14:].split('/')[0]
        if element.tag == 'calendar':
            for day in range(1, 32):
                packages[element.get('prefix') + str(day)].add(package)
        else:
            name = element.get('drawable')
            packages[ALIASES.get(name, name)].add(package)
    lines = (ROOT / 'app/assets/catalog.tsv').read_text(encoding='utf-8').splitlines()
    records = {x['id']: x for x in catalog + direct}
    names = [i['id'] for i in catalog] + sorted(original)
    require(len(lines) == len(names), 'TSV row count mismatch')
    for name, line in zip(names, lines):
        item = records.get(name, {})
        expected = set(item.get('packages', []))
        if name in original:
            expected |= packages[name]
        require(line.split('\t') == [name, item.get('label', name.replace('_', ' ')), item.get('region', 'Original'),
                                    ' '.join(sorted(expected)), 'original' if name in original else 'rebirth'],
                f'TSV record differs: {name}')


def main():
    print('Renderers:', check_renderers())
    catalog = json.loads((ROOT / 'catalog/icons.json').read_text(encoding='utf-8'))
    direct = json.loads((ROOT / 'catalog/original-mappings.json').read_bytes())
    sources = json.loads((ROOT / 'catalog/sources.json').read_bytes())
    ids = validate_artwork(catalog, sources)
    rebirth, package_icons = catalog_mappings(catalog + direct)
    original = validate_originals(direct, sources['sorcery'])
    require(ids.isdisjoint(original), 'Original and Rebirth resource names collide')
    drawables = ids | original
    require(drawables.isdisjoint(RESERVED_DRAWABLES),
            f'Artwork uses reserved drawable names: {sorted(drawables & RESERVED_DRAWABLES)}')
    for name in FALLBACKS.values():
        svg = ET.parse(ROOT / 'artwork/fallback' / f'{name}.svg').getroot()
        require(svg.tag == '{http://www.w3.org/2000/svg}svg' and svg.get('viewBox') == '0 0 256 256',
                f'Invalid fallback artwork {name}')

    original_data = (ROOT / 'catalog/original-appfilter.xml').read_bytes()
    require(digest(ROOT / 'catalog/original-appfilter.xml') == sources['sorcery']['appfilter_sha256'],
            'Preserved original-appfilter.xml differs from the verified upstream snapshot')
    root = ET.parse(ROOT / 'app/res/xml/appfilter.xml').getroot()
    require(drawables.isdisjoint(ALIASES), 'Resource alias collides with artwork')
    items, exact, defaults = load_appfilter(root, drawables | ALIASES.keys())
    validate_resolution(ET.fromstring(original_data), rebirth, package_icons, items, exact, defaults)
    validate_drawable_categories(ET.parse(ROOT / 'app/res/xml/drawable.xml').getroot(), ids, original)
    inventory(ROOT / 'app/assets', {ROOT / 'app/assets/catalog.tsv'})
    validate_tsv(catalog, direct, original, root)
    with Image.open(ROOT / 'docs/preview.png') as preview:
        expected = render_preview()
        require(preview.format == 'PNG' and preview.size == expected.size and preview.tobytes() == expected.tobytes(),
                'Stale docs/preview.png; regenerate with tools/preview.py')
    stale = stale_outputs(ROOT, generate_outputs(ROOT))
    require(not stale, f'Stale generated files: {", ".join(stale)}')
    print(f'Validated {len(catalog)} Rebirth icons, {len(rebirth)} catalog components, '
          f'{len(items)} appfilter items, {len(drawables)} total icon resources, and Global Icon Pack defaults.')


if __name__ == '__main__':
    main()
