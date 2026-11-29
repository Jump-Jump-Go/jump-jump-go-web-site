#!/usr/bin/env python3
"""Rebuild everything this website takes from jump-jump-go-core, which is the single source of the
game's images, models and text. core-sync.json says what this site uses:

  icons        core/models/icons/<file>        -> assets/<file>
  screenshots  core/media/screenshots/<name>   -> assets/<file> (resized, WebP; optional crop)
  pieces       core/models/sprites/<look>-<side>@0.png -> assets/pieces/<look>.png (trimmed)
  og           a 1200x630 share image: a screenshot, the icon, a title and a line
  sections     HTML between <!-- core:NAME --> and <!-- /core:NAME --> in index.html, written from
               core's data: "levels" (the level types the campaign uses) and "pieces"

Usage: python3 tools/sync_from_core.py <path to a checkout of jump-jump-go-core>   (needs Pillow)
The "Sync from core" workflow runs it when core changes, daily, and from its Run button.
"""
import html
import json
import os
import re
import sys

from PIL import Image, ImageDraw, ImageFont

CORE = sys.argv[1] if len(sys.argv) > 1 else 'core-src'
CFG = json.load(open('core-sync.json'))
changed = []


def save_if_changed(path, data: bytes):
    os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
    if os.path.exists(path) and open(path, 'rb').read() == data:
        return
    open(path, 'wb').write(data)
    changed.append(path)


def encode(im: Image.Image, fmt: str, **kw) -> bytes:
    import io
    buf = io.BytesIO()
    im.save(buf, fmt, **kw)
    return buf.getvalue()


def core_json(rel):
    return json.load(open(os.path.join(CORE, rel)))


# ---------- images ----------

def sync_icons():
    for src, dst in CFG.get('icons', {}).items():
        save_if_changed(dst, open(os.path.join(CORE, 'models/icons', src), 'rb').read())


def sync_screenshots():
    for s in CFG.get('screenshots', []):
        im = Image.open(os.path.join(CORE, 'media/screenshots', s['from'])).convert('RGB')
        if 'crop' in s:  # fractions of the width and height: [left, top, right, bottom]
            l, t, r, b = s['crop']
            im = im.crop((round(l * im.width), round(t * im.height), round(r * im.width), round(b * im.height)))
        w = s.get('width', 1200)
        im = im.resize((w, round(im.height * w / im.width)), Image.LANCZOS)
        save_if_changed(s['to'], encode(im, 'WEBP', quality=s.get('quality', 80), method=6))


def sync_pieces():
    p = CFG.get('pieces')
    if not p:
        return
    for look in p['looks']:
        name = f'{look}@0.png' if look == 'chest' else f'{look}-crimson@0.png'
        im = Image.open(os.path.join(CORE, 'models/sprites', name)).convert('RGBA')
        im = im.crop(im.getbbox())
        h = p.get('height', 200)
        if im.height > h:
            im = im.resize((round(im.width * h / im.height), h), Image.LANCZOS)
        save_if_changed(os.path.join(p['dir'], f'{look}.png'), encode(im, 'PNG', optimize=True))


def sync_og():
    o = CFG.get('og')
    if not o:
        return
    bg = Image.open(os.path.join(CORE, 'media/screenshots', o['background'])).convert('RGB')
    # fill 1200x630 from the middle of the screenshot
    scale = max(1200 / bg.width, 630 / bg.height)
    bg = bg.resize((round(bg.width * scale), round(bg.height * scale)), Image.LANCZOS)
    left, top = (bg.width - 1200) // 2, (bg.height - 630) // 2
    bg = bg.crop((left, top, left + 1200, top + 630))
    bg = Image.blend(bg, Image.new('RGB', bg.size, (21, 26, 36)), 0.55)
    icon = Image.open(os.path.join(CORE, 'models/icons/rounded-512.png')).convert('RGBA').resize((220, 220), Image.LANCZOS)
    bg.paste(icon, (90, 205), icon)
    d = ImageDraw.Draw(bg)
    try:
        bold = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 76)
        reg = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 36)
    except OSError:
        bold = reg = ImageFont.load_default()
    d.text((350, 230), o['title'], font=bold, fill=(232, 235, 240))
    d.text((354, 330), o['subtitle'], font=reg, fill=(253, 230, 138))
    save_if_changed(o['to'], encode(bg, 'JPEG', quality=84, optimize=True))


# ---------- text sections ----------

WORDS = ['no', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten']
ORDER = ['captureAll', 'crowns', 'chests', 'flag', 'line', 'army', 'king', 'chessKing', 'capture', 'encircle']


def examples(strings, key):
    """A core STR function's examples, as {first argument: text}."""
    return {e['args'][0]: e['text'] for e in strings[key]['examples']}


def section_levels(ind: str) -> str:
    strings = core_json('data/strings.en.json')['strings']
    names, blurbs = examples(strings, 'goalName'), examples(strings, 'goalBlurb')
    used = {(lv.get('goal') or {}).get('kind', 'captureAll') for lv in core_json('data/campaign.json')['levels']}
    kinds = [k for k in ORDER if k in used] + sorted(used - set(ORDER))
    count = WORDS[len(kinds)].capitalize() if len(kinds) < len(WORDS) else str(len(kinds))
    e = html.escape
    lines = [f'<h2 id="levels">{count} kinds of levels</h2>',
             '<p class="sub">The campaign mixes them up. Every fifth level is a ★ challenge.</p>',
             '<ul class="goals">']
    lines += [f'  <li><b>{e(names[k])}</b><span>{e(blurbs[k])}</span></li>' for k in kinds]
    lines.append('</ul>')
    return '\n'.join(ind + l for l in lines)


def section_pieces(ind: str) -> str:
    p = CFG['pieces']
    helps = {h['kind']: h for h in core_json('data/help.en.json')['pieces']}
    e = html.escape
    lines = ['<div class="pieces">']
    for look in p['grid']:
        h = helps[look.split('-')[0]]
        name = re.sub(r'\s*\(.*\)$', '', h['name'])  # "Rook (Siege Tower)" -> "Rook"
        lines.append(f'  <figure><img src="{p["dir"]}/{look}.png" alt="" loading="lazy">'
                     f'<figcaption><b>{e(name)}</b>{e(h["blurb"])}</figcaption></figure>')
    lines.append('</div>')
    return '\n'.join(ind + l for l in lines)


SECTIONS = {'levels': section_levels, 'pieces': section_pieces}


def sync_sections():
    names = CFG.get('sections', [])
    if not names:
        return
    page = open('index.html', encoding='utf-8').read()
    for name in names:
        pat = re.compile(r'(?P<ind>[ \t]*)<!-- core:%s -->\n.*?<!-- /core:%s -->' % (name, name), re.S)
        m = pat.search(page)
        if not m:
            sys.exit(f'index.html has no <!-- core:{name} --> section')
        ind = m.group('ind')
        block = (f'{ind}<!-- core:{name} -->\n{SECTIONS[name](ind)}\n{ind}<!-- /core:{name} -->')
        page = page[:m.start()] + block + page[m.end():]
    save_if_changed('index.html', page.encode('utf-8'))


def main():
    sync_icons()
    sync_screenshots()
    sync_pieces()
    sync_og()
    sync_sections()
    print('changed:' if changed else 'nothing changed', *changed, sep='\n  ' if changed else '')


if __name__ == '__main__':
    main()
