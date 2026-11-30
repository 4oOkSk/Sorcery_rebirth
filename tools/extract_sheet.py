#!/usr/bin/env python3
"""Extract transparent artwork from a 3×3 sheet and match Sorcery optical sizes."""
import argparse
from pathlib import Path
from PIL import Image, ImageChops, ImageFilter

GRID = 384
CELL = GRID // 3


def _box_distance(a, b):
    dx = max(0, a[0] - b[2], b[0] - a[2])
    dy = max(0, a[1] - b[3], b[1] - a[3])
    return (dx * dx + dy * dy) ** .5


def find_components(sheet):
    grid = GRID
    mask = sheet.getchannel('A').resize((grid, grid), Image.Resampling.BILINEAR).point(lambda x: 255 if x >= 80 else 0)
    pixels = bytearray(mask.tobytes())
    components = []
    for start in range(len(pixels)):
        if not pixels[start]:
            continue
        queue, component = [start], []
        pixels[start] = 0
        min_x = max_x = start % grid
        min_y = max_y = start // grid
        sum_x = sum_y = 0
        while queue:
            cur = queue.pop()
            component.append(cur)
            x, y = cur % grid, cur // grid
            sum_x += x
            sum_y += y
            if x < min_x:
                min_x = x
            if x > max_x:
                max_x = x
            if y < min_y:
                min_y = y
            if y > max_y:
                max_y = y
            if x and pixels[cur - 1]:
                pixels[cur - 1] = 0
                queue.append(cur - 1)
            if x < grid - 1 and pixels[cur + 1]:
                pixels[cur + 1] = 0
                queue.append(cur + 1)
            if y and pixels[cur - grid]:
                pixels[cur - grid] = 0
                queue.append(cur - grid)
            if y < grid - 1 and pixels[cur + grid]:
                pixels[cur + grid] = 0
                queue.append(cur + grid)
        if len(component) >= 6:
            components.append({
                'pixels': component,
                'len': len(component),
                'cx': sum_x / len(component),
                'cy': sum_y / len(component),
                'box': (min_x, min_y, max_x + 1, max_y + 1),
            })
    mains = {}
    for comp in components:
        key = (int(comp['cy'] // CELL), int(comp['cx'] // CELL))
        if key not in mains or comp['len'] > mains[key]['len']:
            mains[key] = comp
    return components, mains


def extract_cell(sheet, index, size, components, mains):
    if not 0 <= index < 9 or size < 1:
        raise ValueError('Expected a cell index from 0 to 8 and a positive output size')
    row, column = divmod(index, 3)
    grid = GRID
    for owner, comp in mains.items():
        left, top, right, bottom = comp['box']
        # Allow two analysis pixels for interpolation at a cell edge.
        if owner == (row, column):
            if (left < column * CELL - 2 or right > (column + 1) * CELL + 2
                    or top < row * CELL - 2 or bottom > (row + 1) * CELL + 2):
                raise ValueError(f'Cell {index + 1}: main connected artwork crosses a grid boundary')
        elif (left < (column + 1) * CELL - 2 and right > column * CELL + 2
              and top < (row + 1) * CELL - 2 and bottom > row * CELL + 2):
            if any(column * CELL + 2 <= pos % grid < (column + 1) * CELL - 2
                   and row * CELL + 2 <= pos // grid < (row + 1) * CELL - 2 for pos in comp['pixels']):
                raise ValueError(f'Cell {index + 1}: main connected artwork overlaps from neighboring cell '
                                 f'{3 * owner[0] + owner[1] + 1}')
    main = mains.get((row, column))
    if main is None:
        raise ValueError(f'Cell {index + 1}: empty cell')
    selected = [main]
    for comp in components:
        if comp is main or comp['len'] < max(6, main['len'] * .006):
            continue
        nearest = min(mains, key=lambda key: _box_distance(comp['box'], mains[key]['box']))
        if nearest == (row, column) and _box_distance(comp['box'], main['box']) <= 18:
            selected.append(comp)
    clean = bytearray(grid * grid)
    for comp in selected:
        for pos in comp['pixels']:
            clean[pos] = 255
    clean_mask = Image.frombytes('L', (grid, grid), bytes(clean)).filter(ImageFilter.MaxFilter(5))
    bx0 = min(comp['box'][0] for comp in selected)
    by0 = min(comp['box'][1] for comp in selected)
    bx1 = max(comp['box'][2] for comp in selected)
    by1 = max(comp['box'][3] for comp in selected)
    sx0 = max(0, int((bx0 - 6) * sheet.width / grid))
    sy0 = max(0, int((by0 - 6) * sheet.height / grid))
    sx1 = min(sheet.width, int((bx1 + 6) * sheet.width / grid))
    sy1 = min(sheet.height, int((by1 + 6) * sheet.height / grid))
    image = sheet.crop((sx0, sy0, sx1, sy1))
    sub_mask = clean_mask.resize(sheet.size, Image.Resampling.BILINEAR).crop((sx0, sy0, sx1, sy1))
    image.putalpha(ImageChops.multiply(image.getchannel('A'), sub_mask))
    solid = image.getchannel('A').point(lambda x: 255 if x >= 230 else 0)
    bounds = solid.getbbox()
    if bounds is None:
        raise ValueError(f'Cell {index + 1}: no artwork with alpha ≥ 230')
    width, height = bounds[2] - bounds[0], bounds[3] - bounds[1]
    if width <= sheet.width / 3 * .2 or height <= sheet.height / 3 * .2:
        raise ValueError(f'Cell {index + 1}: artwork is too small ({width}×{height} solid pixels)')
    filled = sum(solid.histogram()[1:]) / (width * height)
    solid_area = sum(solid.histogram()[1:])
    target_side = (152.0 if filled > .88 else 155.0) * size / 192
    max_span = (152 if filled > .94 and .95 <= width / height <= 1.05 else 166) * size / 192
    scale = min(max_span / max(width, height), target_side / (solid_area ** .5))
    padding = max(8, round(sheet.width / 3 * .025))
    padded = (max(0, bounds[0] - padding), max(0, bounds[1] - padding),
              min(image.width, bounds[2] + padding), min(image.height, bounds[3] + padding))
    image = image.crop(padded)
    image = image.resize((max(1, round(image.width * scale)), max(1, round(image.height * scale))),
                         Image.Resampling.LANCZOS)
    output = Image.new('RGBA', (size, size))
    output.alpha_composite(image, ((size - image.width) // 2, (size - image.height) // 2))
    return output


def extract(sheet, index, size=384):
    sheet = sheet.convert('RGBA')
    return extract_cell(sheet, index, size, *find_components(sheet))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('sheet', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('ids', nargs='+', help='Resource names in row-major order (up to nine)')
    args = parser.parse_args()
    if not 1 <= len(args.ids) <= 9:
        parser.error('Provide between one and nine resource names')
    if any(not name.replace('_', '').isalnum() for name in args.ids) or len(set(args.ids)) != len(args.ids):
        parser.error('Resource names must be unique and contain only letters, digits and underscores')
    with Image.open(args.sheet) as source:
        sheet = source.convert('RGBA')
    components, mains = find_components(sheet)
    outputs = [extract_cell(sheet, index, 384, components, mains) for index in range(len(args.ids))]
    args.output.mkdir(parents=True, exist_ok=True)
    for name, image in zip(args.ids, outputs):
        image.save(args.output / f'{name}.png')


if __name__ == '__main__':
    main()
