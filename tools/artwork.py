"""Source inventory, safe SVG subset and deterministic artwork renders."""
import hashlib
import io
import json
import os
import re
import subprocess
import xml.etree.ElementTree as ET
from functools import lru_cache
from pathlib import Path

import PIL
from PIL import Image, features

ROOT = Path(__file__).resolve().parents[1]
RESOURCE = re.compile(r'[a-z][a-z0-9_]*')
FALLBACKS = {f'icon{x}': f'rebirth_fallback_{x}' for x in ('back', 'mask', 'upon')}
RESERVED_DRAWABLES = frozenset(['rebirth_app_icon', *FALLBACKS.values()])
ASSETS = {
    'catalog.tsv': 'app/assets/catalog.tsv',
    'appfilter.xml': 'app/res/xml/appfilter.xml',
    'drawable.xml': 'app/res/xml/drawable.xml',
    'LICENSE': 'LICENSE', 'THIRD_PARTY_NOTICES.md': 'THIRD_PARTY_NOTICES.md',
    'licenses/Simple-Icons-CC0.md': 'licenses/Simple-Icons-CC0.md',
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


@lru_cache(maxsize=1)
def renderer_versions():
    return dict(rsvg=subprocess.check_output(['rsvg-convert', '--version'], text=True).strip(),
                pillow=PIL.__version__, webp=features.version('webp'))


def check_renderers(project=ROOT):
    expected = json.loads((project / 'catalog/sources.json').read_bytes())['renderers']
    require(renderer_versions() == expected, f'Renderer mismatch: expected {expected}, got {renderer_versions()}')
    return expected


def icon_path(project, item):
    name = item['id']
    require(RESOURCE.fullmatch(name) and item['format'] in ('svg', 'png'), f'Invalid artwork: {name}')
    return project / 'artwork/icons' / f"{name}.{item['format']}"


def helpers(project):
    return [project / 'artwork/rebirth_app_icon.svg',
            *(project / f'artwork/fallback/{name}.svg' for name in FALLBACKS.values())]


SVG_NS = '{http://www.w3.org/2000/svg}'
GEOMETRY = {'path': 'd', 'rect': 'x y width height rx', 'circle': 'cx cy r', 'g': ''}
ATTRS = {'svg': 'width height viewBox role', 'title': '', 'defs': '', 'clipPath': 'id',
         'linearGradient': 'id x1 y1 x2 y2 gradientUnits', 'stop': 'offset stop-color stop-opacity',
         'filter': 'id x y width height', 'feGaussianBlur': 'stdDeviation'}
for tag, attrs in GEOMETRY.items():
    ATTRS[tag] = attrs + ' fill stroke stroke-width stroke-opacity fill-opacity fill-rule opacity filter clip-path transform'
CHILDREN = {'svg': {'title', 'defs', *GEOMETRY}, 'g': set(GEOMETRY), 'clipPath': {'path', 'rect', 'circle'},
            'defs': {'linearGradient', 'clipPath', 'filter'}, 'linearGradient': {'stop'}, 'filter': {'feGaussianBlur'}}
REF_TYPES = {'filter': 'filter', 'clip-path': 'clipPath', 'fill': 'linearGradient', 'stroke': 'linearGradient'}
NUMBER = r'-?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)'
IDENTIFIER = r'[A-Za-z][A-Za-z0-9_-]{0,63}'


def validate_svg(data, size, name):
    """No CSS, entities, scripts, fonts, images, use, URL schemes or foreign namespaces."""
    def check(ok):
        require(ok, f'Unsafe or invalid SVG: {name}')

    check(len(data) <= 65536 and b'<!' not in data and b'<?' not in data and b'\0' not in data)
    root = ET.fromstring(data.decode('utf-8'))
    check(root.tag == SVG_NS + 'svg' and root.get('viewBox') == f'0 0 {size} {size}')
    ids, refs = {}, []
    stack = [(root, 1, False)]
    count = 0
    while stack:
        element, depth, clipping = stack.pop()
        count += 1
        tag = element.tag.removeprefix(SVG_NS)
        check(depth <= 10 and count <= 256 and tag in ATTRS and element.tag == SVG_NS + tag)
        check((tag == 'title' or not (element.text or '').strip()) and not (element.tail or '').strip())
        for child in element:
            check(child.tag.removeprefix(SVG_NS) in CHILDREN.get(tag, ()))
            stack.append((child, depth + 1, clipping or tag == 'clipPath'))
        for key, value in element.attrib.items():
            check(key in ATTRS[tag].split())
            if key == 'id':
                check(re.fullmatch(IDENTIFIER, value) and value not in ids)
                ids[value] = tag
            elif key in REF_TYPES and value.startswith('url('):
                match = re.fullmatch(rf'url\(#({IDENTIFIER})\)', value)
                check(match and not clipping)
                refs.append((match[1], REF_TYPES[key]))
            elif key in ('fill', 'stroke', 'stop-color'):
                check(re.fullmatch(r'none|#(?:[a-fA-F0-9]{3}){1,2}', value))
            elif key == 'd':
                check(len(value) <= 32768 and re.fullmatch(r'[Mm][0-9 .,+AaCcHhLlMmQqSsTtVvZz-]+', value))
            elif key == 'transform':
                check(re.fullmatch(rf'(translate|rotate)\({NUMBER}(?:[ ,]+{NUMBER}){{0,2}}\)', value))
            elif key in ('role', 'gradientUnits', 'fill-rule'):
                check(value in {'role': ('img',), 'gradientUnits': ('objectBoundingBox', 'userSpaceOnUse'),
                                'fill-rule': ('evenodd', 'nonzero')}[key])
            elif key == 'viewBox':
                check(element is root)
            elif key in REF_TYPES:
                check(False)
            else:
                check(re.fullmatch(NUMBER + ('%?' if tag == 'filter' else ''), value))
                n = float(value.rstrip('%'))
                check(abs(n) <= 1024)
                if tag == 'svg':
                    check(n == size)
                if tag == 'filter':
                    check(value.endswith('%') and -50 <= n <= 200)
                if key == 'stdDeviation':
                    check(0 < n <= 12)
    check(len(refs) <= 48 and all(ids.get(key) == kind for key, kind in refs))


def render(path, size=192):
    require(path.is_file() and not path.is_symlink(), f'Expected regular artwork: {path}')
    if path.suffix == '.svg':
        data = path.read_bytes()
        validate_svg(data, 384 if path.parent.name == 'icons' else 256, path)
        # Render the very bytes scanned above, without a base URI or external file access.
        stream = io.BytesIO(subprocess.check_output(['rsvg-convert', '-w', '384', '-h', '384'], input=data,
                                                    timeout=15, env=dict(os.environ, RAYON_NUM_THREADS='1')))
    else:
        stream = path
    with Image.open(stream) as image:
        rgba = image.convert('RGBA')
    return rgba if rgba.size == (size, size) else rgba.resize((size, size), Image.Resampling.LANCZOS)


def packaged_png(path):
    out = io.BytesIO()
    render(path).save(out, 'PNG', optimize=True, compress_level=9)
    return out.getvalue()


def thumbnail(path):
    out = io.BytesIO()
    render(path, 144).save(out, 'WEBP', lossless=True, exact=True, method=2)
    return out.getvalue()
