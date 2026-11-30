#!/usr/bin/env python3
"""Generate launcher metadata and a gallery for the catalog's source artwork."""
import argparse
import json
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path

from appfilter import COMPONENT_PREFIX, PACKAGE_DEFAULTS, catalog_mappings, normalize_component

ROOT = Path(__file__).resolve().parents[1]
GALLERY_PLACEHOLDER = '/*CATALOG*/[]'
RESERVED_DRAWABLES = frozenset({
    'rebirth_app_icon', 'rebirth_fallback_back', 'rebirth_fallback_mask', 'rebirth_fallback_upon',
})

# Compatibility fixes for the preserved Sorcery source XML.
ORIGINAL_COMPONENT_FIXES = {
    'ComponentInfo{com.Latour.Maestria/com.unity3d.player.UnityPlayerNativeActivity}'
    'com.Latour.Maestria/com.unity3d.player.UnityPlayerNativeActivit}':
        'ComponentInfo{com.Latour.Maestria/com.unity3d.player.UnityPlayerNativeActivity}',
}
ORIGINAL_DRAWABLE_FIXES = {
    'com.android.contacts/com.oneplus.contacts.activities.OPDialtactsActivity': 'oneplus_dialer',
}
ORIGINAL_PACKAGE_DEFAULTS = {
    'com.android.contacts': 'contacts',
    'com.android.gallery3d': 'gallery',
    'com.android.providers.downloads': 'download',
    'com.android.soundrecorder': 'sound_recorder',
    'com.xda.labs': 'xda_labs',
}
ORIGINAL_ALIASES = {
    'cn.wps.moffice_eng/cn.wps.moffice.documentmanager.ab.proxy.main': 'wps',
    'com.android.contacts/com.android.contacts.mainlist.PeopleActivity': 'contacts',
    'com.android.providers.downloads.ui/com.android.providers.downloads.ui.TrampolineActivity': 'download',
    'com.android.vending/com.android.vending.PlayLauncherActivity': 'google_play_store',
    'com.android.vending/com.google.android.finsky.activities.PlayLauncherActivity': 'google_play_store',
    'com.google.android.documentsui/com.android.documentsui.LauncherActivity': 'download',
    'com.google.android.documentsui/com.android.documentsui.files.FilesActivity': 'download',
    'com.google.android.music/com.google.android.music.tombstone.LauncherActivity': 'google_play_music',
    'com.tencent.androidqqmail/com.tencent.qqmail.launcher.desktop.LauncherActivity': 'tencent_qq_mail',
    'jp.dominos.android.orderapp/com.arizona.MainActivity': 'domino_pizza',
    'org.zwanoo.android.speedtest/com.ookla.mobile4.screens.main.MainActivity': 'ookla_speedtest',
}
ORIGINAL_CALENDAR_ALIASES = {
    'com.xiaomi.calendar/com.android.calendar.homepage.AllInOneActivity': 'xiaomi_calendar_',
    'com.samsung.android.calendar/com.samsung.android.app.calendar.activity.MainActivity': 'samsung_calendar_',
}


def add_mapping(root, tag, component, attribute, drawable):
    if not component.startswith(':'):
        component = f'{COMPONENT_PREFIX}{component}}}'
    ET.SubElement(root, tag, {'component': component, attribute: drawable})


def original_component(raw):
    return normalize_component(ORIGINAL_COMPONENT_FIXES.get(raw, raw), from_xml=True, allow_action=True)


def appfilter(original, original_names, overrides, package_icons):
    root = ET.Element('resources')
    for tag, attributes in [
        ('iconback', {'img1': 'rebirth_fallback_back'}),
        ('iconmask', {'img1': 'rebirth_fallback_mask'}),
        ('iconupon', {'img1': 'rebirth_fallback_upon'}),
        ('scale', {'factor': '0.70'}),
    ]:
        ET.SubElement(root, tag, attributes)

    # Global Icon Pack protects calendar entries and uses the first entry for
    # each package as its default. Keep the first prefix for identical OEM keys.
    calendars = [(normalize_component(item.attrib['component'], from_xml=True), item.attrib['prefix'])
                 for item in original.findall('calendar')]
    calendars.extend(ORIGINAL_CALENDAR_ALIASES.items())
    seen = set()
    for component, prefix in calendars:
        if not prefix or not all(f'{prefix}{day}' in original_names for day in range(1, 32)):
            raise ValueError(f'Missing calendar resources for {component}: {prefix!r}')
        if component not in seen:
            add_mapping(root, 'calendar', component, 'prefix', prefix)
            seen.add(component)

    def rebirth_order(component):
        package = component.split('/')[0]
        return package, overrides[component] != PACKAGE_DEFAULTS.get(package), component

    for component in sorted(overrides, key=rebirth_order):
        add_mapping(root, 'item', component, 'drawable', overrides[component])

    legacy = {}
    for item in original.findall('item'):
        component = original_component(item.attrib['component'])
        drawable = item.attrib['drawable']
        if drawable == 'contracts':
            drawable = 'contacts'
        legacy.setdefault(component, ORIGINAL_DRAWABLE_FIXES.get(component, drawable))
    legacy.update(ORIGINAL_ALIASES)

    def legacy_order(component):
        package = component.split('/')[0]
        return legacy[component] != ORIGINAL_PACKAGE_DEFAULTS.get(package)

    for component in sorted(legacy, key=legacy_order):
        if component in overrides:
            continue
        drawable = legacy[component]
        if drawable not in original_names:
            raise ValueError(f'Missing original drawable for {component}: {drawable!r}')
        package = component.split('/')[0]
        owners = package_icons.get(package, ())
        if len(owners) == 1:
            drawable = next(iter(owners))
        add_mapping(root, 'item', component, 'drawable', drawable)
    return root


def original_packages(appfilter_root, original_names):
    packages = defaultdict(set)
    for element in appfilter_root:
        if element.tag not in {'item', 'calendar'}:
            continue
        component = normalize_component(element.attrib['component'], from_xml=True, allow_action=True)
        if component.startswith(':'):
            continue
        package = component.split('/')[0]
        if element.tag == 'calendar':
            prefix = element.attrib['prefix']
            for day in range(1, 32):
                packages[f'{prefix}{day}'].add(package)
        else:
            drawable = element.attrib['drawable']
            if drawable in original_names:
                packages[drawable].add(package)
    return {name: sorted(packages[name]) for name in sorted(original_names)}


def xml_bytes(root):
    ET.indent(root)
    return ET.tostring(root, encoding='utf-8', xml_declaration=True)


def generate_outputs(project=ROOT):
    catalog = json.loads((project / 'catalog/icons.json').read_text(encoding='utf-8'))
    template = (project / 'docs/gallery.template.html').read_text(encoding='utf-8')
    if template.count(GALLERY_PLACEHOLDER) != 1:
        raise ValueError(f'docs/gallery.template.html must contain exactly one {GALLERY_PLACEHOLDER} placeholder')
    if any(item.get('format') != 'png' for item in catalog):
        raise ValueError('All Rebirth catalog artwork must use PNG')
    originals = {x.stem for x in (project / 'artwork/original').glob('*.png')}
    original_xml = ET.parse(project / 'catalog/original-appfilter.xml').getroot()
    overrides, package_icons = catalog_mappings(catalog)
    root = appfilter(original_xml, originals, overrides, package_icons)
    filter_data = xml_bytes(root)

    drawable_root = ET.Element('resources')
    for category, names in [('Rebirth', sorted(item['id'] for item in catalog)),
                            ('Sorcery · Original', sorted(originals))]:
        ET.SubElement(drawable_root, 'category', {'title': category})
        for name in names:
            ET.SubElement(drawable_root, 'item', {'drawable': name})
    drawable_data = xml_bytes(drawable_root)

    gallery = [dict(label=item['label'], region=item['region'], collection=item['collection'],
                    id=item['id'], packages=item['packages'], source=f"../artwork/icons/{item['id']}.png")
               for item in catalog]
    gallery.extend(dict(label=name.replace('_', ' '), region='Original', collection='original',
                        id=name, packages=packages, source=f'../artwork/original/{name}.png')
                   for name, packages in original_packages(root, originals).items())
    data = json.dumps(gallery, ensure_ascii=False).replace('</', '<\\/')
    rows = [(item['id'], item['label'].replace('\t', ' '), item['region'], ' '.join(item['packages']))
            for item in gallery]
    catalog_data = '\n'.join('\t'.join(row) for row in rows) + '\n'

    stats = dict(svg_icons=0, png_icons=len(catalog), rebirth_icons=len(catalog), original_icons=len(originals),
                 total_icons=len(gallery), component_mappings=len(root.findall('item')),
                 calendar_mappings=len(root.findall('calendar')), packages=len(package_icons),
                 regions={region: sum(item['region'] == region for item in catalog) for region in ['CN', 'JP', 'Global']})
    return {
        'app/res/xml/appfilter.xml': filter_data,
        'app/res/xml/drawable.xml': drawable_data,
        'app/assets/appfilter.xml': filter_data,
        'app/assets/drawable.xml': drawable_data,
        'app/assets/catalog.tsv': catalog_data.encode('utf-8'),
        'docs/gallery.html': template.replace(GALLERY_PLACEHOLDER, data).encode('utf-8'),
        'catalog/stats.json': (json.dumps(stats, indent=2) + '\n').encode('utf-8'),
    }


def stale_outputs(project, outputs):
    return [name for name, data in outputs.items()
            if not (project / name).is_file() or (project / name).read_bytes() != data]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='Fail if a checked-in output differs from generation')
    args = parser.parse_args()
    try:
        outputs = generate_outputs(ROOT)
    except ValueError as exc:
        parser.exit(1, f'{exc}\n')
    stale = stale_outputs(ROOT, outputs)
    if args.check and stale:
        parser.exit(1, 'Stale generated files:\n' + '\n'.join(stale) + '\n')
    for name in stale:
        target = ROOT / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(outputs[name])
    print(outputs['catalog/stats.json'].decode('utf-8'), end='')


if __name__ == '__main__':
    main()
