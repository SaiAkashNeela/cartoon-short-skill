#!/usr/bin/env python3
# SPDX-License-Identifier: MIT. Copyright (c) 2026 Sai Akash Neela. https://github.com/SaiAkashNeela/cartoon-short-skill
"""Thumbnail compositor: AI picture + code-drawn headline (Anton, white + one accent word), 1280x720 JPEG < 2 MB.

    python3 thumbs.py <project_dir>            # renders every entry of thumbnails/thumbs.json + an overview sheet

thumbnails/thumbs.json:
{
  "A_nosun": {"src": "raw/A_nosun.jpg", "size": 165, "align": "right", "x": -60, "y": 36,
              "lines": [[["NO ", "white"], ["SUN?", "accent"]]]},
  ...
}
x < 0 means "from the right edge". Keep the bottom-right corner clear: YouTube puts the duration badge there.
"part": 2 (per entry, or once at the top level as "_part") adds a medium "PART 2" badge under the headline. Every
Part 2+ thumbnail must have it (the user's rule); it is skipped where the headline already says PART.
"""
import json, os, sys
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance

W, H = 1280, 720
COLOURS = {'white': (245, 245, 240), 'accent': (242, 194, 48)}
SKILL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def grade(im):
    im = im.convert('RGB').resize((W, H), Image.LANCZOS)
    im = ImageEnhance.Contrast(im).enhance(1.12)
    im = ImageEnhance.Color(im).enhance(1.18)
    v = Image.new('L', (W, H), 0)
    ImageDraw.Draw(v).ellipse((-W * 0.25, -H * 0.3, W * 1.25, H * 1.3), fill=255)
    v = v.filter(ImageFilter.GaussianBlur(120))
    return Image.composite(im, Image.blend(im, Image.new('RGB', (W, H)), 0.55), v)

def headline(im, lines, size, align, x, y, fontpath, part=None):
    f = ImageFont.truetype(fontpath, size)
    lh = int(size * 1.08)
    txt = Image.new('RGBA', (W, H), (0, 0, 0, 0)); shadow = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d, ds = ImageDraw.Draw(txt), ImageDraw.Draw(shadow)
    if x < 0: x = W + x
    for li, words in enumerate(lines):
        total = sum(d.textlength(w, font=f) for w, _ in words)
        cx = x - total if align == 'right' else x
        cy = y + li * lh
        for w, col in words:
            ds.text((cx + 4, cy + 6), w, font=f, fill=(0, 0, 0, 230))
            d.text((cx, cy), w, font=f, fill=COLOURS.get(col, COLOURS['white']) + (255,), stroke_width=2,
                   stroke_fill=(10, 10, 10, 255))
            cx += d.textlength(w, font=f)
    if part and not any('PART' in w.upper() for ln in lines for w, _ in ln):
        bf = ImageFont.truetype(fontpath, max(60, int(size * 0.46)))
        label = f'PART {part}'
        bottom = max(d.textbbox((0, y + li * lh), ''.join(w for w, _ in ln), font=f)[3] for li, ln in enumerate(lines))
        l, t, r, b = d.textbbox((0, 0), label, font=bf)
        px, py = int(bf.size * 0.32), int(bf.size * 0.16)
        bw, bh = (r - l) + 2 * px, (b - t) + 2 * py
        bx = x - bw if align == 'right' else x
        by = bottom + int(size * 0.16)
        ds.rounded_rectangle((bx + 4, by + 6, bx + bw + 4, by + bh + 6), radius=int(bh * 0.2), fill=(0, 0, 0, 200))
        d.rounded_rectangle((bx, by, bx + bw, by + bh), radius=int(bh * 0.2), fill=COLOURS['accent'] + (255,),
                            outline=(10, 10, 10, 255), width=3)
        d.text((bx + px - l, by + py - t), label, font=bf, fill=(18, 18, 20, 255))
    out = im.convert('RGBA')
    out.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(9)))
    out.alpha_composite(txt)
    return out.convert('RGB')

if __name__ == '__main__':
    R = os.path.abspath(sys.argv[1]); T = f'{R}/thumbnails'
    spec = json.load(open(f'{T}/thumbs.json'))
    part = spec.pop('_part', None)
    fontpath = next(p for p in (f'{R}/fonts/Anton-Regular.ttf', f'{SKILL}/fonts/Anton-Regular.ttf') if os.path.exists(p))
    for name, c in spec.items():
        im = headline(grade(Image.open(f"{T}/{c['src']}")), c['lines'], c.get('size', 150), c.get('align', 'left'),
                      c.get('x', 56), c.get('y', 36), fontpath, c.get('part', part))
        im.save(f'{T}/{name}.jpg', quality=92)
        print(name, os.path.getsize(f'{T}/{name}.jpg') // 1024, 'KB')
    names = list(spec)
    sheet = Image.new('RGB', (W * 2 + 30, ((len(names) + 1) // 2) * (H + 30)), (20, 20, 22))
    for k, n in enumerate(names):
        sheet.paste(Image.open(f'{T}/{n}.jpg'), ((k % 2) * (W + 30), (k // 2) * (H + 30)))
    sheet.save(f'{T}/THUMBNAIL_OPTIONS.jpg', quality=88)
    # phone-feed check: every headline must still read at 320 px wide
    w, h = 320, 180
    feed = Image.new('RGB', (len(names) * (w + 10), h), (15, 15, 15))
    for k, n in enumerate(names):
        feed.paste(Image.open(f'{T}/{n}.jpg').resize((w, h), Image.LANCZOS), (k * (w + 10), 0))
    feed.save(f'{T}/feed_check.jpg')
