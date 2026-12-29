#!/usr/bin/env python3
"""Generate launcher metadata and a gallery for the catalog's source artwork."""
import argparse
import json
import xml.etree.ElementTree as ET
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor

from appfilter import ALIASES, COMPONENT_PREFIX, PACKAGE_DEFAULTS, RULES, catalog_mappings, normalize_component
from artwork import FALLBACKS, ROOT, check_renderers, icon_path, require, thumbnail

GALLERY_PLACEHOLDER = '/*CATALOG*/[]'


def add_mapping(root, tag, component, attribute, drawable):
    if not component.startswith(':'):
        component = f'{COMPONENT_PREFIX}{component}}}'
    ET.SubElement(root, tag, {'component': component, attribute: drawable})


def original_component(raw):
    return normalize_component(RULES['component_fixes'].get(raw, raw), from_xml=True, allow_action=True)


def appfilter(original, original_names, overrides, package_icons):
    root = ET.Element('resources')
    for tag, name in FALLBACKS.items():
        ET.SubElement(root, tag, img1=name)
    ET.SubElement(root, 'scale', factor='0.70')

    # Global Icon Pack protects calendar entries and uses the first entry for
    # each package as its default. Keep the first prefix for identical OEM keys.
    calendars = [(normalize_component(item.attrib['component'], from_xml=True), item.attrib['prefix'])
                 for item in original.findall('calendar')]
    calendars.extend((key, rule['prefix']) for key, rule in RULES['calendar_aliases'].items())
    seen = set()
    for component, prefix in calendars:
        if not prefix or not all(f'{prefix}{day}' in original_names for day in range(1, 32)):
            raise ValueError(f'Missing calendar resources for {component}: {prefix!r}')
        if component not in seen:
            add_mapping(root, 'calendar', component, 'prefix', prefix)
            seen.add(component)

    legacy = {}
    for item in original.findall('item'):
        component = original_component(item.attrib['component'])
        drawable = item.attrib['drawable']
        drawable = RULES['renames'].get(drawable, drawable)
        legacy.setdefault(component, RULES['drawable_fixes'].get(component, drawable))
    legacy.update(RULES['static_aliases'])
    legacy.update({key: rule['static'] for key, rule in RULES['calendar_aliases'].items()})
    resolved = overrides.copy()
    for component, drawable in legacy.items():
        if component in overrides:
            continue
        if drawable not in original_names:
            raise ValueError(f'Missing original drawable for {component}: {drawable!r}')
        package = component.split('/')[0]
        owners = package_icons.get(package, ())
        if len(owners) == 1:
            drawable = next(iter(owners))
        resolved[component] = drawable
    choices = defaultdict(set)
    for key, name in resolved.items():
        choices[key.split('/')[0]].add(name)
    ambiguous = {pkg: names for pkg, names in choices.items() if len(names) > 1}
    require(ambiguous.keys() == PACKAGE_DEFAULTS.keys() and all(PACKAGE_DEFAULTS[pkg] in names
            for pkg, names in ambiguous.items()), 'Update explicit defaults for ambiguous packages')

    def order(key):
        package = key.split('/')[0]
        return package, resolved[key] != PACKAGE_DEFAULTS.get(package), key

    for component in sorted(resolved, key=order):
        add_mapping(root, 'item', component, 'drawable', resolved[component])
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
            drawable = ALIASES.get(drawable, drawable)
            if drawable in original_names:
                packages[drawable].add(package)
    return {name: sorted(packages[name]) for name in sorted(original_names)}


def xml_bytes(root):
    ET.indent(root)
    return ET.tostring(root, encoding='utf-8', xml_declaration=True)


def generate_outputs(project=ROOT):
    check_renderers(project)
    catalog = json.loads((project / 'catalog/icons.json').read_text(encoding='utf-8'))
    direct = json.loads((project / 'catalog/original-mappings.json').read_bytes())
    mapped = {item['id']: item for item in direct}
    template = (project / 'docs/gallery.template.html').read_text(encoding='utf-8')
    if template.count(GALLERY_PLACEHOLDER) != 1:
        raise ValueError(f'docs/gallery.template.html must contain exactly one {GALLERY_PLACEHOLDER} placeholder')
    originals = {x.stem for x in (project / 'artwork/original').glob('*.png')}
    original_xml = ET.parse(project / 'catalog/original-appfilter.xml').getroot()
    overrides, package_icons = catalog_mappings(catalog + direct)
    root = appfilter(original_xml, originals, overrides, package_icons)
    filter_data = xml_bytes(root)

    drawable_root = ET.Element('resources')
    for category, names in [('Rebirth', sorted(item['id'] for item in catalog)),
                            ('Sorcery · Original', sorted(originals))]:
        ET.SubElement(drawable_root, 'category', {'title': category})
        for name in names:
            ET.SubElement(drawable_root, 'item', {'drawable': name})
    drawable_data = xml_bytes(drawable_root)

    aliases = ET.Element('resources')
    for alias, target in ALIASES.items():
        ET.SubElement(aliases, 'item', type='drawable', name=alias).text = '@drawable/' + target
    gallery = [dict(label=item['label'], region=item['region'], collection=item['collection'],
                    id=item['id'], packages=item['packages'], format=item['format'])
               for item in catalog]
    for name, packages in original_packages(root, originals).items():
        info = mapped.get(name, {})
        gallery.append(dict(label=info.get('label', name.replace('_', ' ')), region=info.get('region', 'Original'),
                            collection='original', id=name, packages=sorted(set(packages) | set(info.get('packages', [])))))
    data = json.dumps(gallery, ensure_ascii=False, separators=(',', ':')).translate(
        {ord(ch): f'\\u{ord(ch):04x}' for ch in '<>&'})
    rows = [(item['id'], item['label'], item['region'], ' '.join(item['packages']), item['collection'])
            for item in gallery]
    catalog_data = '\n'.join('\t'.join(row) for row in rows) + '\n'

    svg = sum(i['format'] == 'svg' for i in catalog)
    total = json.loads((project / 'catalog/sources.json').read_bytes())['authoring']['migration_total']
    completed = sum(i['authoring']['kind'] == 'svg-redraw' for i in catalog)
    packages = {e.get('component').split('{')[1].split('/')[0] for e in root if e.get('component', '').startswith(COMPONENT_PREFIX)}
    stats = dict(svg_icons=svg, png_icons=len(catalog) - svg, rebirth_icons=len(catalog), original_icons=len(originals),
                 original_mappings=len(direct), svg_migration=dict(total=total, completed=completed, remaining=total-completed),
                 total_icons=len(gallery), component_mappings=len(root.findall('item')),
                 calendar_mappings=len(root.findall('calendar')), packages=len(package_icons),
                 appfilter_packages=len(packages), catalog_components=len(overrides),
                 regions={region: sum(item['region'] == region for item in catalog) for region in ['CN', 'JP', 'Global']})
    outputs = {
        'app/res/xml/appfilter.xml': filter_data,
        'app/res/xml/drawable.xml': drawable_data,
        'app/res/values/aliases.xml': xml_bytes(aliases),
        'app/assets/catalog.tsv': catalog_data.encode('utf-8'),
        'docs/gallery.html': template.replace(GALLERY_PLACEHOLDER, data).encode('utf-8'),
        'catalog/stats.json': (json.dumps(stats, indent=2) + '\n').encode('utf-8'),
    }
    paths = [icon_path(project, item) for item in catalog]
    paths.extend(project / f'artwork/original/{name}.png' for name in sorted(originals))
    with ThreadPoolExecutor(max_workers=3) as pool:
        for path, blob in zip(paths, pool.map(thumbnail, paths)):
            outputs[f'docs/thumbs/{path.stem}.webp'] = blob
    return outputs


def stale_outputs(project, outputs):
    actual = {str(path.relative_to(project)) for path in (project / 'docs/thumbs').glob('*')}
    extra = actual - outputs.keys()
    require(not extra, f'Unregistered thumbnails: {sorted(extra)}')
    for name in outputs:
        require(not (project / name).is_symlink(), f'Symlinked output: {name}')
    return [name for name, data in outputs.items() if not (project / name).is_file() or (project / name).read_bytes() != data]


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
