#!/usr/bin/env python3
# SPDX-License-Identifier: MIT. Copyright (c) 2026 Sai Akash Neela. https://github.com/SaiAkashNeela/cartoon-short-skill
"""Assemble a long-form story episode from a project folder.

    python3 build.py <project_dir> timeline|visuals|audio|subs|final|share|srt|check|cards|all

Project folder layout (see ../SKILL.md):
    project.json            titles, cards, music cues, output name
    shots.json              {"shots": [{n, v, say, sub, img, clip, counter, pause, ...}]}
    img/NNN.jpg             one still per shot (16:9, ideally 2K)
    clips/NNN.mp4           AI clips for shots with "clip" (any fps / length; audio is ignored)
    gen/vo_NNN.mp3          narration per shot (shots with v == "-" have none)
    music/<cue>.wav         music cues named in project.json
Writes build/ (segments, timeline, mix, subs) and the final MP4 into the project folder.
Segments are cached per item: delete build/seg_* for a shot to re-render it.
"""
import json, os, re, subprocess, sys, math
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from concurrent.futures import ProcessPoolExecutor

if len(sys.argv) < 3:
    sys.exit(__doc__)
R = os.path.abspath(sys.argv[1])
OUT = f'{R}/build'; os.makedirs(OUT, exist_ok=True)
SKILL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = json.load(open(f'{R}/project.json'))
SH = json.load(open(f'{R}/shots.json'))['shots']

W, H, FPS = 1920, 1080, 30
LEAD, FADE = 0.35, 0.25          # silence before each line; dip-to-black between shots
SR = 48000
YELLOW = tuple(P.get('accent', [242, 194, 48]))
TC, EC = P['title_card'], P['end_card']
TITLE_D, END_D = TC.get('duration', 8.0), EC.get('duration', 12.0)

def fontfile(name):
    for d in (f'{R}/fonts', f'{SKILL}/fonts'):
        if os.path.exists(f'{d}/{name}'): return f'{d}/{name}'
    sys.exit(f'font {name} missing: run scripts/fetch_fonts.sh')
F_TITLE, F_SANS = fontfile('Cinzel.ttf'), fontfile('Montserrat.ttf')

def probe(p):
    return float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                                          '-of', 'csv=p=0', p]).strip())

def nframes(p):
    return int(subprocess.check_output(['ffprobe', '-v', 'error', '-select_streams', 'v', '-count_packets',
                                        '-show_entries', 'stream=nb_read_packets', '-of', 'csv=p=0', p]).strip())

def fr(t):  # round to whole frames
    return round(t * FPS) / FPS

# ---------------------------------------------------------------- timeline
def timeline():
    items = []
    for s in SH:
        n = s['n']
        vo = f'{R}/gen/vo_{n:03d}.mp3'
        vd = probe(vo) if (s.get('v', 'M') != '-' and os.path.exists(vo)) else 0.0
        clip = f'{R}/clips/{n:03d}.mp4' if s.get('clip') else None
        if clip and not os.path.exists(clip):
            sys.exit(f'missing clip for shot {n}: {clip}')
        cd = probe(clip) if clip else 0.0
        dur = LEAD + vd + s.get('pause', 0.9) if vd else 0.0
        if clip:
            dur = max(dur, cd)
        if dur <= 0:
            sys.exit(f'shot {n} has no narration and no clip')
        items.append(dict(kind='shot', n=n, D=fr(dur), vd=vd, cd=fr(cd), clip=clip,
                          img=f'{R}/img/{n:03d}.jpg', counter=s.get('counter'), sub=s.get('sub') or s.get('say'),
                          v=s.get('v', 'M')))
        if n == TC.get('after_shot'):
            items.append(dict(kind='title', D=TITLE_D))
    items.append(dict(kind='end', D=END_D))
    t = 0.0
    for i, it in enumerate(items):
        it['t0'] = round(t, 4); it['i'] = i; t += it['D']
    return items, t

# ---------------------------------------------------------------- fonts / text helpers
def font(path, size, var=None):
    f = ImageFont.truetype(path, size)
    if var:
        try:
            for nm in f.get_variation_names():
                if (nm.decode() if isinstance(nm, bytes) else nm).lower() == var.lower():
                    f.set_variation_by_name(nm); break
        except Exception:
            pass
    return f

def draw_spaced(layer, text, f, sp, cx, y, fill):
    d = ImageDraw.Draw(layer)
    w = sum(d.textlength(c, font=f) for c in text) + sp * (len(text) - 1)
    x = cx - w / 2
    for c in text:
        d.text((x, y), c, font=f, fill=fill)
        x += d.textlength(c, font=f) + sp

def text_layer(text, f, sp, fill, shadow=True):
    """Full-width RGBA strip with centred, letter-spaced text and a soft shadow."""
    tmp = Image.new('RGBA', (W, 400), (0, 0, 0, 0))
    h = f.getbbox(text)[3] + 10
    if shadow:
        sh = Image.new('RGBA', (W, 400), (0, 0, 0, 0))
        draw_spaced(sh, text, f, sp, W / 2 + 3, 13, (0, 0, 0, 220))
        tmp = Image.alpha_composite(tmp, sh.filter(ImageFilter.GaussianBlur(6)))
    draw_spaced(tmp, text, f, sp, W / 2, 10, fill)
    return tmp.crop((0, 0, W, h + 30))

def ease(x):
    x = min(max(x, 0.0), 1.0)
    return 1 - (1 - x) ** 3

def apply_alpha(layer, a):
    if a >= 0.999: return layer
    l = layer.copy()
    l.putalpha(l.getchannel('A').point(lambda v: int(v * a)))
    return l

# ---------------------------------------------------------------- Ken Burns stills
MOVES = ['in', 'right', 'out', 'left', 'in_up', 'out', 'in', 'right_slow']

def kb_box(move, p, iw, ih):
    """p in [0,1] -> crop box on a 16:9 source image."""
    p = 0.5 - 0.5 * math.cos(math.pi * p)
    Z = 1.09
    if move == 'in':      z = 1 + (Z - 1) * p; cx, cy = 0.5, 0.5
    elif move == 'out':   z = Z - (Z - 1) * p; cx, cy = 0.5, 0.5
    elif move == 'in_up': z = 1 + (Z - 1) * p; cx, cy = 0.5, 0.5 - 0.03 * p
    elif move == 'right': z = 1.08; cx, cy = 0.46 + 0.08 * p, 0.5
    elif move == 'left':  z = 1.08; cx, cy = 0.54 - 0.08 * p, 0.5
    else:                 z = 1.06; cx, cy = 0.48 + 0.04 * p, 0.5
    w, h = iw / z, ih / z
    x0 = min(max(cx * iw - w / 2, 0), iw - w)
    y0 = min(max(cy * ih - h / 2, 0), ih - h)
    return (x0, y0, x0 + w, y0 + h)

def ffmpeg_writer(path, extra_inputs=(), vf='format=yuv420p', fc=None):
    cmd = ['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}',
           '-r', str(FPS), '-i', '-']
    for x in extra_inputs: cmd += x
    if fc: cmd += ['-filter_complex', fc, '-map', '[v]']
    else:  cmd += ['-vf', vf]
    cmd += ['-c:v', 'libx264', '-preset', 'medium', '-crf', '18', '-pix_fmt', 'yuv420p', '-r', str(FPS), path]
    return subprocess.Popen(cmd, stdin=subprocess.PIPE)

def counter_png(text, path):
    lay = text_layer(text, font(F_SANS, 104, 'Bold'), 14, (245, 245, 245, 240))
    full = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    full.alpha_composite(lay, (0, int(H * P.get('counter_y', 0.22)) - lay.height // 2))
    full.save(path)

def counter_filter(dur_avail):
    end = min(3.4, dur_avail - 0.3)
    return (f"[1:v]format=rgba,fade=t=in:st=0.35:d=0.5:alpha=1,fade=t=out:st={end-0.6:.2f}:d=0.6:alpha=1[c];"
            f"[0:v][c]overlay=0:0:shortest=0:eof_action=pass")

def render_still(img, dur, move, out, fade_in=True, fade_out=True, counter=None):
    src = Image.open(img).convert('RGB')
    iw, ih = src.size
    nfr = int(round(dur * FPS))
    fades = []
    if fade_in:  fades.append(f'fade=t=in:st=0:d={FADE}')
    if fade_out: fades.append(f'fade=t=out:st={dur-FADE:.3f}:d={FADE}')
    if counter:
        cp = out + '.counter.png'; counter_png(counter, cp)
        fc = counter_filter(dur) + '[o];[o]' + (','.join(fades) if fades else 'null') + ',format=yuv420p[v]'
        p = ffmpeg_writer(out, extra_inputs=[['-loop', '1', '-t', f'{dur:.3f}', '-i', cp]], fc=fc)
    else:
        p = ffmpeg_writer(out, vf=','.join(fades + ['format=yuv420p']))
    for k in range(nfr):
        p.stdin.write(src.resize((W, H), Image.BICUBIC, box=kb_box(move, k / max(nfr - 1, 1), iw, ih)).tobytes())
    p.stdin.close(); p.wait()
    assert p.returncode == 0, out

def render_clip(clip, dur, out, fade_in=True, fade_out=True, counter=None):
    fades = []
    if fade_in:  fades.append(f'fade=t=in:st=0:d={FADE}')
    if fade_out: fades.append(f'fade=t=out:st={dur-FADE:.3f}:d={FADE}')
    # AI clips are 24 fps: converting to 30 fps comes out one frame short, so hold the last frame (tpad) and
    # cut at the exact length. Without this the picture drifts behind the narration (~0.37 s over 11 clips).
    base = f'scale={W}:{H}:flags=lanczos,fps={FPS},setsar=1,tpad=stop_mode=clone:stop_duration=0.5'
    cmd = ['ffmpeg', '-y', '-loglevel', 'error', '-i', clip]
    if counter:
        cp = out + '.counter.png'; counter_png(counter, cp)
        cmd += ['-loop', '1', '-t', f'{dur:.3f}', '-i', cp,
                '-filter_complex', f'[0:v]{base}[b];' + counter_filter(dur).replace('[0:v]', '[b]') +
                '[o];[o]' + (','.join(fades) if fades else 'null') + ',format=yuv420p[v]', '-map', '[v]']
    else:
        cmd += ['-vf', ','.join([base] + fades + ['format=yuv420p'])]
    # -an: AI clips arrive WITH an audio track even when generated with sound off; it must never reach the mix
    cmd += ['-t', f'{dur:.3f}', '-an', '-c:v', 'libx264', '-preset', 'medium', '-crf', '18', '-pix_fmt', 'yuv420p',
            '-r', str(FPS), out]
    subprocess.run(cmd, check=True)

# ---------------------------------------------------------------- cards
def card_bg(img, blur=7, dark=0.38):
    im = Image.open(img).convert('RGB').resize((W + 200, H + 112), Image.LANCZOS)
    im = im.filter(ImageFilter.GaussianBlur(blur))
    im = Image.eval(im, lambda v: int(v * dark))
    vg = Image.new('L', im.size, 0)
    ImageDraw.Draw(vg).ellipse((-300, -250, im.size[0] + 300, im.size[1] + 250), fill=255)
    vg = vg.filter(ImageFilter.GaussianBlur(180))
    return Image.composite(im, Image.new('RGB', im.size, (0, 0, 0)), vg)

def card_layout(kind):
    brand = P.get('brand', 'BOBBLE EXPLAINS')
    white, grey = (245, 245, 245, 255), (200, 200, 200, 255)
    if kind == 'title':
        lines = TC['lines'][:2]
        off = 0 if len(lines) == 2 else 55
        L = [(text_layer(brand, font(F_SANS, 26, 'SemiBold'), 9, YELLOW + (255,)), 352 + off, 0.6, 14)]
        for k, ln in enumerate(lines):
            L.append((text_layer(ln, font(F_TITLE, 96, 'Bold'), 4, white), 420 + off + 110 * k, 1.0 + 0.45 * k, 22))
        ly = 420 + off + 110 * (len(lines) - 1) + 138
        if TC.get('sub'):
            L.append((text_layer(TC['sub'], font(F_SANS, 34, 'Medium'), 14, grey), ly + 32, 2.9, 12))
        return card_bg(f"{R}/{TC['bg']}"), TITLE_D, L, (ly, 2.4, 460), TITLE_D - 1.4
    L = [(text_layer(EC.get('big', 'THE END'), font(F_TITLE, 140, 'Bold'), 8, white), 330, 0.9, 26)]
    if EC.get('sub'):
        L.append((text_layer(EC['sub'], font(F_SANS, 38, 'Medium'), 16, (220, 220, 220, 255)), 545, 2.0, 12))
    if EC.get('note'):
        L.append((text_layer(EC['note'], font(F_SANS, 28, 'Regular'), 2, (190, 190, 190, 255)), 660, 3.6, 10))
    L.append((text_layer(brand, font(F_SANS, 24, 'SemiBold'), 9, YELLOW + (255,)), 930, 4.6, 8))
    return card_bg(f"{R}/{EC['bg']}", blur=5, dark=0.42), END_D, L, (520, 1.7, 360), END_D - 1.8

def render_card(kind, out):
    bg, dur, L, line, out_at = card_layout(kind)
    nfr = int(round(dur * FPS))
    p = ffmpeg_writer(out, vf=f'fade=t=in:st=0:d=0.8,fade=t=out:st={dur-1.4:.2f}:d=1.4,format=yuv420p')
    bw, bh = bg.size
    for k in range(nfr):
        t = k / FPS
        z = 1.0 + 0.05 * (t / dur)                     # slow push-in
        cw, ch = W / z, H / z
        x0, y0 = (bw - cw) / 2, (bh - ch) / 2
        frame = bg.resize((W, H), Image.BICUBIC, box=(x0, y0, x0 + cw, y0 + ch)).convert('RGBA')
        gout = 1.0 - ease((t - out_at) / 0.9) if t > out_at else 1.0
        for lay, y, tin, rise in L:                    # each line eases in while rising
            a = ease((t - tin) / 0.9) * gout
            if a <= 0: continue
            frame.alpha_composite(apply_alpha(lay, a), (0, y + int(rise * (1 - ease((t - tin) / 0.9)))))
        ly, ltin, lw = line                            # yellow rule draws outward, fades with the text
        lp = ease((t - ltin) / 0.8)
        if lp > 0:
            ll = Image.new('RGBA', (W, H), (0, 0, 0, 0))
            ww = lw * lp
            ImageDraw.Draw(ll).rectangle((W / 2 - ww / 2, ly, W / 2 + ww / 2, ly + 3), fill=YELLOW + (int(255 * gout),))
            frame.alpha_composite(ll)
        p.stdin.write(frame.convert('RGB').tobytes())
    p.stdin.close(); p.wait()
    assert p.returncode == 0

# ---------------------------------------------------------------- visuals stage
def seg_job(it):
    i = it['i']; base = f'{OUT}/seg_{i:03d}'
    if it['kind'] in ('title', 'end'):
        out = base + '.mp4'
        if not os.path.exists(out): render_card(it['kind'], out)
        return [out]
    n = it['n']; dur = it['D']; move = MOVES[n % len(MOVES)]
    outs = []
    if it['clip']:
        cpart = min(it['cd'], dur)
        rest = fr(dur - cpart)
        o1 = base + 'a.mp4'
        if not os.path.exists(o1):
            render_clip(it['clip'], cpart, o1, fade_in=True, fade_out=rest < 0.1, counter=it['counter'])
        outs.append(o1)
        if rest >= 0.1:                                 # narration longer than the clip: continue on the still
            o2 = base + 'b.mp4'
            if not os.path.exists(o2):
                render_still(it['img'], rest, move, o2, fade_in=False, fade_out=True)
            outs.append(o2)
    else:
        o = base + '.mp4'
        if not os.path.exists(o):
            render_still(it['img'], dur, move, o, counter=it['counter'])
        outs.append(o)
    return outs

def stage_visuals():
    items, total = timeline()
    json.dump(items, open(f'{OUT}/timeline.json', 'w'), indent=1)
    print(f'timeline: {len(items)} items, {total:.1f}s ({total/60:.2f} min)', flush=True)
    order = sorted(items, key=lambda x: -x['D'])
    with ProcessPoolExecutor(int(os.environ.get('WORKERS', 4))) as ex:
        res = dict(zip([x['i'] for x in order], ex.map(seg_job, order)))
    with open(f'{OUT}/concat.txt', 'w') as f:
        for it in items:
            for o in res[it['i']]: f.write(f"file '{o}'\n")
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', f'{OUT}/concat.txt',
                    '-c', 'copy', f'{OUT}/video_noaudio.mp4'], check=True)
    stage_check()

def stage_check():
    """Picture length must equal the timeline to the frame, or narration/subtitles drift."""
    items = json.load(open(f'{OUT}/timeline.json'))
    want = round((items[-1]['t0'] + items[-1]['D']) * FPS)
    got = nframes(f'{OUT}/video_noaudio.mp4')
    print(f'frames: video {got}, timeline {want}', 'OK' if abs(got - want) <= 1 else 'DRIFT: find the short segment')

# ---------------------------------------------------------------- audio stage
def decode(path, ch=1):
    raw = subprocess.check_output(['ffmpeg', '-loglevel', 'error', '-i', path, '-f', 'f32le', '-ac', str(ch),
                                   '-ar', str(SR), '-'])
    a = np.frombuffer(raw, dtype=np.float32)
    return a.reshape(-1, ch) if ch > 1 else a

def write_wav(path, arr):
    a = arr if arr.ndim == 2 else np.stack([arr, arr], 1)
    p = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'f32le', '-ac', '2', '-ar', str(SR), '-i', '-',
                          '-c:a', 'pcm_f32le', path], stdin=subprocess.PIPE)
    p.stdin.write(np.ascontiguousarray(a, dtype=np.float32).tobytes()); p.stdin.close(); p.wait()

def lufs_of(arr):
    tmp = f'{OUT}/_tmp.wav'; write_wav(tmp, arr)
    o = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', tmp, '-af', 'ebur128', '-f', 'null', '-'],
                       capture_output=True, text=True).stderr
    return float([l for l in o.splitlines() if l.strip().startswith('I:')][-1].split()[1])

def db(x): return 10 ** (x / 20)

M = P.get('mix', {})
MUSIC_GAIN_STORY = M.get('music_gain_story', -14.0)   # below the -16 LUFS narration => bed around -30..-34 LUFS
MUSIC_GAIN_CARD = M.get('music_gain_card', -7.0)      # title / end cards have no narration
DUCK_DB = M.get('duck_db', -6.0)                      # extra dip while someone speaks
XF = 3.0                                              # loop / cue crossfade seconds

def cue_audio(name):
    a = decode(f'{R}/music/{name}.wav', 2)
    return a * db(-16.0 - lufs_of(a))

def looped(a, length):
    n = int(length * SR); xf = int(XF * SR)
    out = np.zeros((n + len(a), 2), np.float32)
    pos = 0; first = True
    fin = np.sin(np.linspace(0, np.pi / 2, xf))[:, None].astype(np.float32)
    fout = np.cos(np.linspace(0, np.pi / 2, xf))[:, None].astype(np.float32)
    while pos < n:
        piece = a.copy()
        if not first: piece[:xf] *= fin
        piece[-xf:] *= fout
        out[pos:pos + len(piece)] += piece
        pos += len(piece) - xf; first = False
    return out[:n]

def env_fade(seg, fi, fo):
    n = len(seg); fi = min(int(fi * SR), n // 2); fo = min(int(fo * SR), n // 2)
    if fi: seg[:fi] *= np.linspace(0, 1, fi)[:, None]
    if fo: seg[-fo:] *= np.linspace(1, 0, fo)[:, None]
    return seg

def stage_audio():
    items = json.load(open(f'{OUT}/timeline.json'))
    total = items[-1]['t0'] + items[-1]['D']
    N = int(math.ceil(total * SR)) + SR
    narr = np.zeros(N, np.float32)
    for it in items:
        if it['kind'] != 'shot' or not it['vd']: continue
        a = decode(f"{R}/gen/vo_{it['n']:03d}.mp3", 1)
        s = int((it['t0'] + LEAD) * SR)
        narr[s:s + len(a)] += a
    g = -16.0 - lufs_of(narr); narr *= db(g)
    print(f'narration gain {g:+.1f} dB', flush=True)
    # ducking envelope: 10 ms hops, 120 ms look-ahead, 80 ms attack, 700 ms release
    hop = SR // 100
    rms = np.sqrt(np.convolve(narr ** 2, np.ones(hop) / hop, 'same')[::hop])
    active = (rms > 0.006).astype(np.float32)
    look = 12
    active = np.maximum(active, np.concatenate([active[look:], np.zeros(look, np.float32)]))
    tgt = np.where(active > 0, db(DUCK_DB), 1.0).astype(np.float32)
    env = np.empty_like(tgt); cur = 1.0
    a_att, a_rel = math.exp(-1 / (0.08 * 100)), math.exp(-1 / (0.7 * 100))
    for k, v in enumerate(tgt):
        coef = a_att if v < cur else a_rel
        cur = coef * cur + (1 - coef) * v; env[k] = cur
    duck = np.interp(np.arange(N) / hop, np.arange(len(env)), env).astype(np.float32)
    music = np.zeros((N, 2), np.float32)
    shot_t = {it['n']: it for it in items if it['kind'] == 'shot'}
    first_n = SH[0]['n']
    for a_n, b_n, name in P['cues']:
        t0 = shot_t[a_n]['t0']; t1 = shot_t[b_n]['t0'] + shot_t[b_n]['D']
        st = max(0.0, t0 - XF / 2); en = t1 + XF / 2
        seg = env_fade(looped(cue_audio(name), en - st), 0.5 if a_n == first_n else XF, XF) * db(MUSIC_GAIN_STORY)
        s = int(st * SR); music[s:s + len(seg)] += seg[:N - s]
    musicd = music * duck[:, None]
    for it in items:                                   # louder themes on the cards
        if it['kind'] not in ('title', 'end'): continue
        card = TC if it['kind'] == 'title' else EC
        a = cue_audio(card['music'])
        L = it['D'] + (1.5 if it['kind'] == 'title' else 0)
        a = a[:int(L * SR)] if len(a) >= int(L * SR) else np.concatenate([a, np.zeros((int(L * SR) - len(a), 2), np.float32)])
        a = env_fade(a, 0.3, 2.0 if it['kind'] == 'title' else 3.0) * db(MUSIC_GAIN_CARD)
        s = int(it['t0'] * SR); musicd[s:s + len(a)] += a[:N - s]
    mix = np.stack([narr, narr], 1) + musicd
    n_end = int(total * SR)
    mix = mix[:n_end]
    mix[-int(1.5 * SR):] *= np.linspace(1, 0, int(1.5 * SR))[:, None]
    write_wav(f'{OUT}/narration.wav', narr[:n_end])
    write_wav(f'{OUT}/music.wav', musicd[:n_end])
    write_wav(f'{OUT}/mix_raw.wav', mix)
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', f'{OUT}/mix_raw.wav', '-af',
                    'alimiter=limit=0.84:level=disabled', '-c:a', 'pcm_s16le', f'{OUT}/mix.wav'], check=True)
    print('music bed LUFS', round(lufs_of(musicd[:n_end]), 1), '  mix LUFS', round(lufs_of(mix), 1), flush=True)

# ---------------------------------------------------------------- subtitles (small, burned in)
def ass_time(t):
    t = max(t, 0); h = int(t // 3600); m = int(t % 3600 // 60); s = t % 60
    return f'{h}:{m:02d}:{s:05.2f}'

def chunks(text, maxc=84):
    sents = [x.strip() for x in re.findall(r'[^.!?]+[.!?]*', text) if x.strip()]
    out, cur = [], ''
    for s_ in sents:
        if len(s_) > maxc:
            parts, c = [], ''
            for w in s_.split(' '):
                if len(c) + len(w) + 1 > maxc * 0.62 and c: parts.append(c); c = w
                else: c = (c + ' ' + w).strip()
            parts.append(c)
        else:
            parts = [s_]
        for p_ in parts:
            if cur and len(cur) + 1 + len(p_) <= maxc: cur += ' ' + p_
            else:
                if cur: out.append(cur)
                cur = p_
    if cur: out.append(cur)
    return out

def two_lines(t, maxl=46):
    if len(t) <= maxl: return t
    words = t.split(' '); best = None
    for k in range(1, len(words)):
        a, b = ' '.join(words[:k]), ' '.join(words[k:])
        sc = max(len(a), len(b))
        if best is None or sc < best[0]: best = (sc, a, b)
    return best[1] + r'\N' + best[2]

def stage_subs():
    items = json.load(open(f'{OUT}/timeline.json'))
    size = P.get('subtitle_px', 32)
    hdr = ("[Script Info]\nScriptType: v4.00+\nPlayResX: 1920\nPlayResY: 1080\nWrapStyle: 2\nScaledBorderAndShadow: yes\n\n"
           "[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, "
           "Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
           f"Style: Sub,DejaVu Sans,{size},&H00F0F0F0,&H000000FF,&H50000000,&H64000000,0,0,0,0,100,100,0.3,0,1,1.3,1.6,2,80,80,81,1\n\n"
           "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n")
    ev = []
    for it in items:
        if it['kind'] != 'shot' or not it['vd'] or not it['sub']: continue
        cs = chunks(it['sub']); tot = sum(len(c) for c in cs)
        t = it['t0'] + LEAD
        for c in cs:                                   # time each chunk by its share of characters
            d_ = it['vd'] * len(c) / tot
            ev.append((t, min(t + d_ + 0.25, it['t0'] + it['D'] - 0.05), two_lines(c)))
            t += d_
    lines = []
    for k, (st, en, tx) in enumerate(ev):
        if k + 1 < len(ev): en = min(en, ev[k + 1][0] - 0.02)
        lines.append(f'Dialogue: 0,{ass_time(st)},{ass_time(en)},Sub,,0,0,0,,{{\\fad(120,120)\\blur0.6}}{tx}')
    open(f'{OUT}/subs.ass', 'w').write(hdr + '\n'.join(lines) + '\n')
    print(len(lines), 'subtitle events')
    stage_srt()

def stage_srt():
    """subs.ass -> subs.srt (upload as the YouTube caption track)."""
    def ts(s):
        h, m, r = s.split(':'); sec, cs = r.split('.')
        return f"{int(h):02d}:{int(m):02d}:{int(sec):02d},{int(cs) * 10:03d}"
    out = []
    for l in open(f'{OUT}/subs.ass'):
        if not l.startswith('Dialogue:'): continue
        p = l.rstrip('\n').split(',', 9)
        out.append(f"{len(out) + 1}\n{ts(p[1])} --> {ts(p[2])}\n{re.sub(r'{[^}]*}', '', p[9]).replace(chr(92) + 'N', chr(10))}\n")
    open(f'{OUT}/subs.srt', 'w').write('\n'.join(out))

# ---------------------------------------------------------------- final + share copy
def out_path(suffix=''):
    return f"{R}/{P['output'].replace('.mp4', suffix + '.mp4')}"

def stage_final():
    out = out_path()
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', f'{OUT}/video_noaudio.mp4', '-i', f'{OUT}/mix.wav',
                    '-vf', f"subtitles={OUT}/subs.ass", '-map', '0:v', '-map', '1:a',   # picture only from video
                    '-c:v', 'libx264', '-preset', 'medium', '-crf', '19', '-pix_fmt', 'yuv420p',
                    '-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-movflags', '+faststart', '-shortest', out], check=True)
    streams = subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'stream=codec_type', '-of', 'csv=p=0', out], text=True).split()
    print('final', out, round(probe(out), 2), 's', round(os.path.getsize(out) / 2**20), 'MB, streams:', streams)

def stage_share():
    """Smaller copy (~360 MB for 14 min) for chat file limits (500 MB). Upload the master to YouTube."""
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', out_path(), '-c:v', 'libx264', '-preset', 'medium',
                    '-crf', '23', '-pix_fmt', 'yuv420p', '-c:a', 'copy', '-movflags', '+faststart', out_path('_share')], check=True)
    print('share', out_path('_share'), round(os.path.getsize(out_path('_share')) / 2**20), 'MB')

if __name__ == '__main__':
    st = sys.argv[2]
    if st == 'cards':
        render_card('title', f'{OUT}/preview_title.mp4'); render_card('end', f'{OUT}/preview_end.mp4')
    elif st == 'timeline':
        items, total = timeline(); json.dump(items, open(f'{OUT}/timeline.json', 'w'), indent=1)
        print(f'timeline: {len(items)} items, {total:.1f}s ({total/60:.2f} min)')
    elif st == 'check': stage_check()
    elif st == 'srt': stage_srt()
    elif st == 'share': stage_share()
    else:
        if st in ('visuals', 'all'): stage_visuals()
        if st in ('audio', 'all'): stage_audio()
        if st in ('subs', 'all'): stage_subs()
        if st in ('final', 'all'): stage_final()
