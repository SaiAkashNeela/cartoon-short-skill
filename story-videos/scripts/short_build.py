#!/usr/bin/env python3
# SPDX-License-Identifier: MIT. Copyright (c) 2026 Sai Akash Neela. https://github.com/SaiAkashNeela/cartoon-short-skill
"""Build a vertical 1080x1920 Bobble Short in the dark ink-wash story style from <project>/short.json.

    python3 short_build.py <project> prep     # trim narration silences, print line lengths and the estimated total
    python3 short_build.py <project> test     # overlay test frames -> build/test_sheet.jpg (look at it)
    python3 short_build.py <project> video    # render every shot (4 workers) and join; frame check
    python3 short_build.py <project> audio    # narration -15 LUFS, music bed under it with ducking, sound effects, -14 LUFS
    python3 short_build.py <project> final    # mux -> <project>/<output>.mp4, captions.srt, stills/ (one frame per shot)
    python3 short_build.py <project> all      # video + audio + final

Project folder: short.json, img/NN.jpg (9:16 stills), clips/NN.mp4 (optional 9:16 AI clips), gen/vo_NN.wav
(one Cartesia line per shot), music/<cue>.wav, music/<sfx>.wav. See ../references/shorts.md and
../examples/short-fall-through-ice/short.json.

Every shot is shown with a slow Ken Burns move and a small punch-in on the cut (or plays its clip), and carries:
the hook title (first shot), an optional stage bar + animated counter (the "1 MIN / 10 MIN / 1 HOUR" tracker),
an optional pop-up fact, word-by-word captions with the spoken word in yellow, and on the last shot an optional
recap of the stages and the animated "Follow for more what-ifs" end card.
"""
import json, math, os, random, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from concurrent.futures import ProcessPoolExecutor

if len(sys.argv) < 3:
    sys.exit(__doc__)
R = os.path.abspath(sys.argv[1]); STAGE = sys.argv[2]
B = f'{R}/build'; os.makedirs(B, exist_ok=True)
SKILL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CFG = json.load(open(f'{R}/short.json'))
SHOTS = CFG['shots']
W, H, FPS, SR = 1080, 1920, 30, 48000
YEL = tuple(CFG.get('accent', [242, 194, 48]))
RED = (235, 80, 70)
LEAD, GAP = CFG.get('lead', 0.10), CFG.get('gap', 0.22)
MAXLEN = 59.5                     # user rule: every Short is under one minute, end card included


def check_len(total):
    if total > MAXLEN:
        sys.exit(f'Short is {total:.2f}s: over the {MAXLEN}s limit (must stay under one minute). '
                 'Cut words, re-voice, run prep again.')


def fontpath(name):
    for d in (f'{R}/fonts', f'{SKILL}/fonts'):
        if os.path.exists(f'{d}/{name}'): return f'{d}/{name}'
    sys.exit(f'font {name} missing: run scripts/fetch_fonts.sh')


def font(name, size, var=None):
    f = ImageFont.truetype(fontpath(name), size)
    if var:
        try: f.set_variation_by_name(var)
        except Exception: pass
    return f


ANTON, MONT = 'Anton-Regular.ttf', 'Montserrat.ttf'
F_HOOK = font(ANTON, CFG.get('hook', {}).get('size', 156))
F_PILL = font(ANTON, 50)
F_COUNT = font(ANTON, 120)
F_LABEL = font(MONT, 30, 'Bold')
F_CAP = font(MONT, CFG.get('caption_size', 58), 'ExtraBold')
F_FACT = font(ANTON, 110)
F_END1 = font(MONT, 34, 'Bold')
F_END2 = font(ANTON, 92)


def probe(p):
    return float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                                          '-of', 'csv=p=0', p]).strip())


def fr(t): return round(t * FPS) / FPS


def nn(s): return f"{s['n']:02d}"


def vo_path(s): return f"{R}/gen/vo_{s.get('vo', nn(s))}_t.wav"


def timeline():
    t = 0.0
    for s in SHOTS:
        if s.get('say'):
            if not os.path.exists(vo_path(s)): sys.exit(f'missing {vo_path(s)}: run prep first')
            s['vd'] = probe(vo_path(s))
            s['D'] = fr(LEAD + s['vd'] + s.get('gap', GAP))
        else:
            s['vd'] = 0.0
            s['D'] = fr(s['ce'] - s.get('cs', 0.0))
        s['t0'] = round(t, 4); t += s['D']
    return t


# ---------------------------------------------------------------- helpers
def ease(x):
    x = min(max(x, 0.0), 1.0); return 1 - (1 - x) ** 3


def ease_io(x):
    x = min(max(x, 0.0), 1.0); return 0.5 - 0.5 * math.cos(math.pi * x)


def stroke(d, xy, text, f, fill, sw=6, anchor='mm'):
    a = fill[3] if len(fill) > 3 else 255
    d.text(xy, text, font=f, fill=fill, anchor=anchor, stroke_width=sw, stroke_fill=(0, 0, 0, a))


def faded(layer, a):
    if a >= 0.999: return layer
    l = layer.copy(); l.putalpha(l.getchannel('A').point(lambda v: int(v * a))); return l


def soft_plate(size, box, alpha=105, blur=28):
    p = Image.new('RGBA', size, (0, 0, 0, 0))
    ImageDraw.Draw(p).rounded_rectangle(box, radius=60, fill=(0, 0, 0, alpha))
    return p.filter(ImageFilter.GaussianBlur(blur))


# ---------------------------------------------------------------- hook title (first shot)
_HOOK = None


def hook_layer():
    hk = CFG['hook']; lines = hk['lines'][:3]; yellow = set(hk.get('yellow', []))
    lh = int(F_HOOK.size * 1.15); h = lh * len(lines) + 120
    L = Image.new('RGBA', (W, h), (0, 0, 0, 0))
    sh = Image.new('RGBA', L.size, (0, 0, 0, 0)); ds = ImageDraw.Draw(sh)
    for k, ln in enumerate(lines):
        ds.text((W / 2 + 6, 60 + lh * k + lh / 2 + 8), ln, font=F_HOOK, fill=(0, 0, 0, 200), anchor='mm')
    L = Image.alpha_composite(L, sh.filter(ImageFilter.GaussianBlur(10))); d = ImageDraw.Draw(L)
    for k, ln in enumerate(lines):
        words = ln.split(' '); widths = [d.textlength(w + ' ', font=F_HOOK) for w in words]
        x = W / 2 - (sum(widths) - d.textlength(' ', font=F_HOOK)) / 2; y = 60 + lh * k + lh / 2
        for w, ww in zip(words, widths):
            col = YEL if w.strip('?!.,') in yellow or w in yellow else (250, 250, 250)
            stroke(d, (x, y), w, F_HOOK, col + (255,), 7, anchor='lm'); x += ww
    return L


def draw_hook(img, t, D):
    global _HOOK
    if _HOOK is None: _HOOK = hook_layer()
    a = ease(t / 0.25) * (1 - ease((t - (D - 0.25)) / 0.2))
    sc = 1.0 + 0.35 * (1 - ease(t / 0.3))
    L = _HOOK
    if sc > 1.001: L = L.resize((int(L.width * sc), int(L.height * sc)), Image.BICUBIC)
    y_mid = CFG['hook'].get('y', 60) + _HOOK.height / 2
    img.alpha_composite(faded(L, a), (int(W / 2 - L.width / 2), int(y_mid - L.height / 2)))


# ---------------------------------------------------------------- stage bar + counter
ST = CFG.get('stages')          # {"pills": [...], "subs": [...], "label": "IN THE WATER"}


def draw_pills(d, active, y, scale=1.0, lit=None, pulse=0.0):
    pills = ST['pills']; f = F_PILL if scale == 1.0 else font(ANTON, int(50 * scale))
    pw = int((210 if len(pills) <= 3 else 170) * scale); ph = int(80 * scale); gap = int(26 * scale)
    x = W / 2 - (len(pills) * pw + (len(pills) - 1) * gap) / 2
    for k, txt in enumerate(pills):
        on = (k == active) if lit is None else (k in lit)
        if on:
            g = 6 * pulse if k == active else 0
            d.rounded_rectangle((x - g, y - g, x + pw + g, y + ph + g), radius=ph // 2, fill=YEL + (255,))
            d.text((x + pw / 2, y + ph / 2), txt, font=f, fill=(15, 15, 15, 255), anchor='mm')
        else:
            d.rounded_rectangle((x, y, x + pw, y + ph), radius=ph // 2, fill=(0, 0, 0, 120),
                                outline=(200, 200, 200, 170), width=3)
            d.text((x + pw / 2, y + ph / 2), txt, font=f, fill=(200, 200, 200, 200), anchor='mm')
        x += pw + gap


def fmt_count(v, c):
    f = c.get('fmt', 'int')
    if f == 'mmss': txt = f'{int(v // 60):02d}:{int(v % 60):02d}'
    elif f == 'hhmm': txt = f'{int(v // 3600):02d}:{int((v % 3600) // 60):02d}'
    elif f == 'money': txt = f'{c.get("cur", "$")}{v:,.0f}'
    elif f == 'dec1': txt = f'{v:.1f}'
    else: txt = f'{int(round(v)):,}'
    return c.get('prefix', '') + txt + c.get('suffix', '')


def count_value(c, t, D):
    """c = {"from", "to", "start" (s into the shot, default 0), "dur" (default: rest of shot), "ease": "io"|"linear"}
    or {"keys": [[t, value], ...]} (piecewise linear, shot time; for a clock that ticks, then spins)."""
    if 'keys' in c:
        ks = c['keys']
        if t <= ks[0][0]: return ks[0][1]
        for (t0, v0), (t1, v1) in zip(ks, ks[1:]):
            if t <= t1: return v0 + (v1 - v0) * (t - t0) / max(t1 - t0, 1e-6)
        return ks[-1][1]
    st = c.get('start', 0.0); du = c.get('dur', max(D - st, 0.01))
    x = (t - st) / du
    k = ease_io(x) if c.get('ease', 'io') == 'io' else min(max(x, 0.0), 1.0)
    return c['from'] + (c['to'] - c['from']) * k


def draw_tracker(img, s, t, first):
    L = Image.new('RGBA', (W, 560), (0, 0, 0, 0))
    L = Image.alpha_composite(L, soft_plate(L.size, (150, 40, W - 150, 450))); d = ImageDraw.Draw(L)
    st = s['stage'] - 1
    draw_pills(d, st, 70, pulse=(1 - ease(t / 0.5)) if first else 0.0)
    c = s.get('count')
    if c:
        if ST.get('label'): d.text((W / 2, 175), ST['label'], font=F_LABEL, fill=(210, 210, 210, 230), anchor='mm')
        v = count_value(c, t, s['D'])
        red = c.get('red') is True or (isinstance(c.get('red'), (int, float)) and v >= c['red'])
        stroke(d, (W / 2, 280), fmt_count(v, c), F_COUNT, (RED if red else (250, 250, 250)) + (255,), 6)
    elif s.get('counter'):
        stroke(d, (W / 2, 260), s['counter'], F_COUNT, (250, 250, 250, 255), 6)
    subs = ST.get('subs') or []
    if st < len(subs) and subs[st]:
        d.text((W / 2, 385), subs[st], font=F_LABEL, fill=YEL + (240,), anchor='mm')
    a = ease(t / 0.3) if first and s is SHOTS_WITH_STAGE[0] else 1.0
    img.alpha_composite(faded(L, a), (0, 120))


def draw_counter_only(img, s, t):
    """A shot with "count" or "counter" but no stage bar: big number high up."""
    L = Image.new('RGBA', (W, 400), (0, 0, 0, 0))
    L = Image.alpha_composite(L, soft_plate(L.size, (200, 40, W - 200, 330))); d = ImageDraw.Draw(L)
    c = s.get('count')
    if c and c.get('label'): d.text((W / 2, 95), c['label'], font=F_LABEL, fill=(210, 210, 210, 230), anchor='mm')
    txt = fmt_count(count_value(c, t, s['D']), c) if c else s['counter']
    red = bool(c and (c.get('red') is True or (isinstance(c.get('red'), (int, float)) and count_value(c, t, s['D']) >= c['red'])))
    stroke(d, (W / 2, 200), txt, F_COUNT, (RED if red else (250, 250, 250)) + (255,), 6)
    img.alpha_composite(faded(L, ease(t / 0.25)), (0, 140))


def draw_fact(img, s, t):
    """{"text": "15°C", "at": 1.2, "for": 2.5, "y": 1050}: a big yellow fact that pops in on the word."""
    fc = s['fact']; at = fc.get('at', 0.3); du = fc.get('for', 2.5)
    if not (at <= t < at + du): return
    a = ease((t - at) / 0.15) * (1 - ease((t - at - du + 0.2) / 0.2)); sc = 1 + 0.4 * (1 - ease((t - at) / 0.2))
    L = Image.new('RGBA', (W, 220), (0, 0, 0, 0)); d = ImageDraw.Draw(L)
    stroke(d, (W / 2, 110), fc['text'], F_FACT, YEL + (255,), 7)
    if sc > 1.001: L = L.resize((int(W * sc), int(220 * sc)), Image.BICUBIC)
    img.alpha_composite(faded(L, a), (int(W / 2 - L.width / 2), int(fc.get('y', 1050) - L.height / 2)))


def draw_recap(img, rc, tv):
    """Last shot: the stage pills light up on the words (rc["lit"] = [[t, k], ...]), then rc["big"] at rc["big_at"]."""
    lit = [k for t0, k in rc['lit'] if tv >= t0]
    if not lit: return
    L = Image.new('RGBA', (W, 520), (0, 0, 0, 0))
    L = Image.alpha_composite(L, soft_plate(L.size, (60, 60, W - 60, 330), 120, 30)); d = ImageDraw.Draw(L)
    last_t = max(t0 for t0, k in rc['lit'] if tv >= t0)
    draw_pills(d, lit[-1], 90, scale=1.25, lit=lit, pulse=1 - ease((tv - last_t) / 0.45))
    if rc.get('big') and tv >= rc.get('big_at', 99):
        a = ease((tv - rc['big_at']) / 0.4)
        stroke(d, (W / 2, 270), rc['big'], font(ANTON, 110), YEL + (int(255 * a),), 6)
    img.alpha_composite(L, (0, 150))


def draw_end(img, te):
    ec = CFG.get('end', {})
    a = ease(te / 0.5)
    img.alpha_composite(Image.new('RGBA', (W, H), (0, 0, 0, int(150 * a))))
    L = Image.new('RGBA', (W, 500), (0, 0, 0, 0)); d = ImageDraw.Draw(L)
    a2 = ease((te - 0.2) / 0.5); rise = int(30 * (1 - a2)); al = int(255 * a2)
    d.text((W / 2, 120 + rise), ec.get('brand', 'BOBBLE EXPLAINS'), font=F_END1, fill=YEL + (al,), anchor='mm')
    stroke(d, (W / 2, 230 + rise), ec.get('line1', 'FOLLOW FOR MORE'), F_END2, (250, 250, 250, al), 5)
    stroke(d, (W / 2, 335 + rise), ec.get('line2', 'WHAT-IFS'), F_END2, YEL + (al,), 5)
    lw = int(300 * ease((te - 0.5) / 0.6))
    if lw > 0: d.rectangle((W / 2 - lw / 2, 410, W / 2 + lw / 2, 414), fill=YEL + (al,))
    img.alpha_composite(L, (0, ec.get('y', 1080)))


# ---------------------------------------------------------------- captions
CAPS = []


def caption_chunks(s):
    words = s['say'].split(); total = sum(len(w) + 1 for w in words)
    t = s['t0'] + LEAD; timed = []
    for w in words:
        dt = s['vd'] * (len(w) + 1) / total; timed.append((w, t, t + dt)); t += dt
    chunks, cur = [], []
    for w in timed:
        cur.append(w)
        if len(cur) == 3 or sum(len(x[0]) for x in cur) >= 13 or w[0][-1] in '.,?!:':
            chunks.append(cur); cur = []
    if cur: chunks.append(cur)
    return chunks


def draw_caption(img, T):
    for ch in CAPS:
        if ch[0][1] <= T < ch[-1][2] + 0.12: break
    else:
        return
    d = ImageDraw.Draw(img)
    widths = [d.textlength(w + ' ', font=F_CAP) for w, _, _ in ch]
    x = W / 2 - (sum(widths) - d.textlength(' ', font=F_CAP)) / 2
    y = CFG.get('caption_y', 1330); pop = ease((T - ch[0][1]) / 0.12)
    for (w, a, b), ww in zip(ch, widths):
        col = YEL + (255,) if a <= T < b + 0.05 else (250, 250, 250, 255)
        d.text((x, y + int(10 * (1 - pop))), w, font=F_CAP, fill=col, anchor='lm', stroke_width=6, stroke_fill=(0, 0, 0, 255))
        x += ww


# ---------------------------------------------------------------- picture
MOVES = ['in', 'up', 'out', 'right', 'in', 'left']


def kb(move, p, iw, ih, punch):
    p = ease_io(p); Z = 1.10
    if move == 'in':      z, cx, cy = 1 + (Z - 1) * p, 0.5, 0.5
    elif move == 'out':   z, cx, cy = Z - (Z - 1) * p, 0.5, 0.5
    elif move == 'up':    z, cx, cy = 1.08, 0.5, 0.53 - 0.06 * p
    elif move == 'right': z, cx, cy = 1.10, 0.45 + 0.10 * p, 0.5
    else:                 z, cx, cy = 1.10, 0.55 - 0.10 * p, 0.5
    z *= 1 + 0.05 * punch
    w, h = iw / z, ih / z
    x0 = min(max(cx * iw - w / 2, 0), iw - w); y0 = min(max(cy * ih - h / 2, 0), ih - h)
    return (x0, y0, x0 + w, y0 + h)


def clip_frames(path, cs, dur):
    raw = subprocess.check_output(['ffmpeg', '-loglevel', 'error', '-ss', f'{cs:.3f}', '-i', path, '-t', f'{dur + 0.2:.3f}',
                                   '-vf', f'scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos,crop={W}:{H},fps={FPS}',
                                   '-an', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'])
    n = len(raw) // (W * H * 3)
    return [Image.frombuffer('RGB', (W, H), raw[k * W * H * 3:(k + 1) * W * H * 3]) for k in range(n)]


def shot_clip(s):
    c = s.get('clip')
    if c and os.path.exists(f'{R}/{c}'): return f'{R}/{c}'
    if c and not s.get('img'): sys.exit(f"shot {s['n']}: clip {c} missing and no img to fall back on")
    return None


SHOTS_WITH_STAGE = []


def ensure():
    if 'D' not in SHOTS[-1]: timeline()
    if not CAPS: CAPS.extend(c for s in SHOTS if s.get('say') and not s.get('nocap') for c in caption_chunks(s))
    if not SHOTS_WITH_STAGE: SHOTS_WITH_STAGE.extend(s for s in SHOTS if s.get('stage'))


def compose(f, s, i, t):
    """Overlays for shot s at shot time t on RGBA frame f."""
    T = s['t0'] + t
    if i == 0 and CFG.get('hook'): draw_hook(f, t, s['D'])
    if s.get('stage') and ST:
        prev = SHOTS[i - 1].get('stage') if i else None
        draw_tracker(f, s, t, prev != s['stage'])
    elif s.get('count') or s.get('counter'):
        draw_counter_only(f, s, t)
    if s.get('fact'): draw_fact(f, s, t)
    if i == len(SHOTS) - 1:
        if CFG.get('recap') and ST: draw_recap(f, CFG['recap'], t - LEAD)
        te = t - (LEAD + s['vd'] + 0.15)
        if te > 0: draw_end(f, te)
    draw_caption(f, T)
    return f


def render_shot(i):
    ensure()
    s = SHOTS[i]; out = f'{B}/seg_{nn(s)}.mp4'
    nfr = int(round(s['D'] * FPS))
    p = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}',
                          '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-preset', 'medium', '-crf', '18',
                          '-pix_fmt', 'yuv420p', '-r', str(FPS), out], stdin=subprocess.PIPE)
    clip = shot_clip(s); frames = clip_frames(clip, s.get('cs', 0.0), s['D']) if clip else None
    if not frames:
        src = Image.open(f"{R}/img/{s.get('img', nn(s))}.jpg").convert('RGB'); iw, ih = src.size
    move = s.get('move', MOVES[i % len(MOVES)]); rnd = random.Random(s['n'])
    for k in range(nfr):
        t = k / FPS; punch = 1 - ease(t / 0.35)
        if frames:
            f = frames[min(k, len(frames) - 1)]
            if punch > 0.01 and i > 0 and not s.get('no_punch'):
                z = 1 + 0.05 * punch; cw, ch = W / z, H / z
                f = f.resize((W, H), Image.BICUBIC, box=((W - cw) / 2, (H - ch) / 2, (W + cw) / 2, (H + ch) / 2))
        else:
            f = src.resize((W, H), Image.BICUBIC, box=kb(move, k / max(nfr - 1, 1), iw, ih, punch if i else 0))
        if 'shake' in s and t >= s['shake']:
            amp = 14 * math.exp(-(t - s['shake']) * 1.6)
            if amp > 0.8:
                dx, dy = rnd.uniform(-amp, amp), rnd.uniform(-amp, amp)
                f = f.resize((W, H), Image.BICUBIC, box=(20 + dx, 36 + dy, W - 20 + dx, H - 36 + dy))
        f = f.convert('RGBA')
        if s.get('flash') is not None:
            fa = 1 - abs(t - s['flash']) / 0.1
            if fa > 0: f.alpha_composite(Image.new('RGBA', (W, H), (255, 255, 255, int(150 * fa))))
        p.stdin.write(compose(f, s, i, t).convert('RGB').tobytes())
    p.stdin.close(); p.wait(); assert p.returncode == 0, out
    return out


# ---------------------------------------------------------------- stages
def stage_prep():
    tot = 0.0
    for s in SHOTS:
        if not s.get('say'): continue
        src = f"{R}/gen/vo_{s.get('vo', nn(s))}.wav"
        if not os.path.exists(src): sys.exit(f'missing {src}')
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', src, '-af',
                        'silenceremove=start_periods=1:start_threshold=-45dB,areverse,'
                        'silenceremove=start_periods=1:start_threshold=-45dB,areverse', '-ar', str(SR), '-ac', '1',
                        vo_path(s)], check=True)
        d = probe(vo_path(s)); tot += d
        print(f"shot {s['n']:2d}: {d:5.2f}s  {s['say'][:60]}")
    total = timeline()
    print(f'narration {tot:.1f}s -> Short {total:.1f}s (aim 50-58 s; the limit is {MAXLEN} s)')
    if total > MAXLEN: print(f'TOO LONG by {total - MAXLEN:.1f}s: cut words and re-voice those lines')


def stage_test():
    ensure()
    tiles = []
    for i, s in enumerate(SHOTS):
        t = min(s['D'] - 0.05, max(0.6, s['D'] * 0.55)) if i else 1.0
        if i == len(SHOTS) - 1: t = s['D'] - 0.4
        clip = shot_clip(s)
        if clip: f = clip_frames(clip, s.get('cs', 0.0) + t, 0.1)[0]
        else: f = Image.open(f"{R}/img/{s.get('img', nn(s))}.jpg").convert('RGB').resize((W, H))
        tiles.append(compose(f.convert('RGBA'), s, i, t).convert('RGB').resize((270, 480)))
    cols = min(7, len(tiles)); rows = math.ceil(len(tiles) / cols)
    S = Image.new('RGB', (270 * cols, 480 * rows))
    for k, im in enumerate(tiles): S.paste(im, ((k % cols) * 270, (k // cols) * 480))
    S.save(f'{B}/test_sheet.jpg', quality=85); print(f'{B}/test_sheet.jpg')


def stage_video():
    total = timeline(); check_len(total); ensure()
    print(f'{len(SHOTS)} shots, {total:.2f}s', flush=True)
    json.dump(SHOTS, open(f'{B}/timeline.json', 'w'), indent=1)
    order = sorted(range(len(SHOTS)), key=lambda i: -SHOTS[i]['D'])
    with ProcessPoolExecutor(int(os.environ.get('WORKERS', 4))) as ex:
        list(ex.map(render_shot, order))
    with open(f'{B}/concat.txt', 'w') as fh:
        for s in SHOTS: fh.write(f"file '{B}/seg_{nn(s)}.mp4'\n")
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', f'{B}/concat.txt',
                    '-c', 'copy', f'{B}/video.mp4'], check=True)
    got = int(subprocess.check_output(['ffprobe', '-v', 'error', '-select_streams', 'v', '-count_packets', '-show_entries',
                                       'stream=nb_read_packets', '-of', 'csv=p=0', f'{B}/video.mp4']).strip())
    want = round(total * FPS)
    print(f'frames: video {got}, timeline {want}', 'OK' if abs(got - want) <= 1 else 'DRIFT')


def decode(p, ch=2):
    a = np.frombuffer(subprocess.check_output(['ffmpeg', '-loglevel', 'error', '-i', p, '-f', 'f32le', '-ac', str(ch),
                                               '-ar', str(SR), '-']), np.float32).copy()
    return a.reshape(-1, ch)


def write(p, a):
    pr = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'f32le', '-ac', '2', '-ar', str(SR), '-i', '-',
                           '-c:a', 'pcm_f32le', p], stdin=subprocess.PIPE)
    pr.stdin.write(np.ascontiguousarray(a, np.float32).tobytes()); pr.stdin.close(); pr.wait()


def lufs(a):
    tmp = f'{B}/_l.wav'; write(tmp, a)
    o = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', tmp, '-af', 'ebur128', '-f', 'null', '-'],
                       capture_output=True, text=True).stderr
    return float([l for l in o.splitlines() if l.strip().startswith('I:')][-1].split()[1])


def db(x): return 10 ** (x / 20)


def stage_audio():
    total = timeline(); check_len(total); N = int(total * SR)
    narr = np.zeros((N, 2), np.float32)
    for s in SHOTS:
        if not s.get('say'): continue
        a = decode(vo_path(s)); st = int((s['t0'] + LEAD) * SR)
        narr[st:st + len(a)] += a[:N - st]
    narr *= db(-15.0 - lufs(narr))
    hop = SR // 100; mono = narr[:, 0]
    rms = np.sqrt(np.convolve(mono ** 2, np.ones(hop) / hop, 'same')[::hop])
    act = (rms > 0.01).astype(np.float32); act = np.maximum(act, np.concatenate([act[10:], np.zeros(10, np.float32)]))
    env = np.empty_like(act); cur = 1.0
    for k, v in enumerate(act):
        tg = db(-5.0) if v else 1.0; c = math.exp(-1 / 8) if tg < cur else math.exp(-1 / 50)
        cur = c * cur + (1 - c) * tg; env[k] = cur
    duck = np.interp(np.arange(N) / hop, np.arange(len(env)), env).astype(np.float32)[:, None]
    mc = CFG.get('music', {})
    music = np.zeros((N, 2), np.float32)
    if mc.get('file'):
        m = decode(f"{R}/music/{mc['file']}"); m *= db(-15.0 - lufs(m))
        xf = 2 * SR; buf = np.zeros((N + len(m), 2), np.float32); pos = 0
        fi = np.sin(np.linspace(0, np.pi / 2, xf))[:, None]; fo = np.cos(np.linspace(0, np.pi / 2, xf))[:, None]
        while pos < N:
            piece = m.copy()
            if pos: piece[:xf] *= fi
            piece[-xf:] *= fo; buf[pos:pos + len(piece)] += piece; pos += len(piece) - xf
        music = buf[:N]
        base = mc.get('gain', -15.0)                         # dB under the -15 LUFS voice level: keep it LOW
        gain = np.full((N, 1), db(base), np.float32)
        for n, g in mc.get('shot_gain', {}).items():        # e.g. {"2": -24} to let a splash hit
            s = next(x for x in SHOTS if str(x['n']) == str(n))
            gain[int(s['t0'] * SR):int((s['t0'] + s['D']) * SR)] = db(g)
        last = SHOTS[-1]; e0 = int((last['t0'] + LEAD + last['vd']) * SR)
        if e0 < N: gain[e0:] = np.linspace(db(base), db(base + 6), N - e0)[:, None]   # swell under the end card
        music *= gain * duck
        music[:int(0.3 * SR)] *= np.linspace(0, 1, int(0.3 * SR))[:, None]
        music[-int(0.8 * SR):] *= np.linspace(1, 0, int(0.8 * SR))[:, None]
    sfx = np.zeros((N, 2), np.float32)
    for fx in CFG.get('sfx', []):                            # {"file", "shot", "at", "peak", "lufs"}
        a = decode(f"{R}/music/{fx['file']}"); a *= db(fx.get('lufs', -13.0) - lufs(a))
        s = next(x for x in SHOTS if x['n'] == fx['shot'])
        st = int((s['t0'] + fx.get('at', 0.0) - fx.get('peak', 0.0)) * SR)
        if st < 0: a = a[-st:]; st = 0
        a = a[:N - st]; fl = min(int(0.4 * SR), len(a))
        a[-fl:] *= np.linspace(1, 0, fl)[:, None]; sfx[st:st + len(a)] += a
    write(f'{B}/mix_raw.wav', narr + music + sfx)
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', f'{B}/mix_raw.wav', '-af', 'loudnorm=I=-14:TP=-1.5:LRA=11',
                    '-ar', str(SR), '-c:a', 'pcm_s16le', f'{B}/mix.wav'], check=True)
    print(f'audio {N / SR:.2f}s, mix {lufs(decode(f"{B}/mix.wav")):.1f} LUFS')


def srt_time(t):
    ms = int(round(t * 1000)); return f'{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}'


def stage_final():
    check_len(timeline()); ensure()
    out = f"{R}/{CFG.get('output', 'short')}.mp4"
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', f'{B}/video.mp4', '-i', f'{B}/mix.wav', '-map', '0:v',
                    '-map', '1:a', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-shortest', '-movflags', '+faststart', out],
                   check=True)
    with open(f'{R}/captions.srt', 'w') as fh:              # one cue per caption chunk, like the burned-in words
        for k, ch in enumerate(CAPS, 1):
            fh.write(f"{k}\n{srt_time(ch[0][1])} --> {srt_time(ch[-1][2])}\n{' '.join(w for w, _, _ in ch)}\n\n")
    os.makedirs(f'{R}/stills', exist_ok=True)
    for s in SHOTS:                                          # one frame per shot, for the record
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-ss', f"{s['t0'] + s['D'] * 0.6:.2f}", '-i', out,
                        '-frames:v', '1', '-q:v', '3', f"{R}/stills/{nn(s)}.jpg"], check=True)
    print(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'stream=codec_type,width,height,duration',
                                   '-of', 'compact', out]).decode().strip())
    print(out)


if __name__ == '__main__':
    STAGES = {'prep': [stage_prep], 'test': [stage_test], 'video': [stage_video], 'audio': [stage_audio],
              'final': [stage_final], 'all': [stage_video, stage_audio, stage_final]}
    if STAGE not in STAGES: sys.exit(__doc__)
    for fn in STAGES[STAGE]: fn()
