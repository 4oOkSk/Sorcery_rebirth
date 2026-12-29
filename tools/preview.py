#!/usr/bin/env python3
"""Render a shareable contact sheet from the catalog artwork."""
import json
from PIL import Image, ImageDraw, ImageFont
from artwork import ROOT, icon_path, render

POPULAR = '''rebirth_com_google_android_apps_bard rebirth_1dot1dot1dot1 rebirth_1password rebirth_slack
rebirth_github rebirth_googlelens rebirth_netflix rebirth_notion rebirth_org_fdroid_fdroid rebirth_beats
rebirth_dropbox rebirth_gitlab rebirth_protonmail rebirth_syncthing rebirth_strava rebirth_homeassistant
rebirth_bandcamp rebirth_plex rebirth_com_openai_chatgpt rebirth_com_deepseek_chat rebirth_com_openchamber_app
rebirth_com_evozi_injector rebirth_com_catchingnow_andfiles_helper rebirth_com_google_android_apps_nbu_files
rebirth_com_agoda_mobile_consumer rebirth_jp_ne_paypay_android_app rebirth_org_localsend_localsend_app
rebirth_bilibili rebirth_signal rebirth_kernelsu'''.split()


def font(size):
    # A different fallback font would make preview verification host-dependent.
    return ImageFont.truetype('LiberationSans-Regular.ttf', size)


def render_preview():
    catalog = json.loads((ROOT / 'catalog/icons.json').read_text(encoding='utf-8'))
    by_id = {item['id']: item for item in catalog}
    icons = [by_id[name] for name in POPULAR]
    chosen = {item['id'] for item in icons}
    icons.extend(item for item in sorted(catalog, key=lambda item: item['label'].casefold()) if item['id'] not in chosen)
    icons = icons[:96]
    columns = 12
    rows = (len(icons) + columns - 1) // columns
    image = Image.new('RGBA', (1440, 178 + rows * 120), '#f4f0e8')
    draw = ImageDraw.Draw(image)
    draw.text((40, 28), 'Sorcery_rebirth', fill='#26352f', font=font(48))
    draw.text((42, 100), f'{len(catalog)} Rebirth icons · Recognizable app marks, Sorcery paper style', fill='#597062', font=font(20))
    for index, item in enumerate(icons):
        icon = render(icon_path(ROOT, item), 112)
        image.alpha_composite(icon, (index % columns * 120 + 4, index // columns * 120 + 156))
    return image.convert('RGB')


if __name__ == '__main__':
    image = render_preview()
    image.save(ROOT / 'docs/preview.png', optimize=True)
    print('Preview:', image.size)
