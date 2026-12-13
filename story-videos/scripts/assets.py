#!/usr/bin/env python3
# SPDX-License-Identifier: MIT. Copyright (c) 2026 Sai Akash Neela. https://github.com/SaiAkashNeela/cartoon-short-skill
"""Asset helpers for a story project.

    python3 assets.py <project_dir> prompts      # shots.json -> gen/image_jobs.json (ready for generate_image calls)
    python3 assets.py <project_dir> fetch        # download img/NNN.jpg and clips/NNN.mp4 from gen/img_NNN.json / gen/clip_NNN.json
    python3 assets.py <project_dir> status       # what is still missing (images, clips, narration, music)
    python3 assets.py <project_dir> sheet [a-b]  # labelled contact sheets of img/ for review (build/qa_sheet_*.jpg)
    python3 assets.py <project_dir> strip NNN    # 5-frame strip of clips/NNN.mp4 for review

gen/img_NNN.json and gen/clip_NNN.json hold {"n", "id", "url"} as returned by ArivuStudio. Links last 7 days:
when a download fails, call arivustudio_get_generation with the id for a fresh url and update the file.
"""
import json, os, subprocess, sys, glob

CHARACTER_PREFIX = ("Turn this into ONE single cinematic film frame (16:9): no labels, no text, no captions, no guide lines, "
                    "no model-sheet layout. Keep the exact hand-drawn graphic-novel ink-wash drawing style and the exact "
                    "character designs from this reference. SCENE: ")
TEXT_PREFIX = ("Cinematic film frame, hand-drawn graphic-novel illustration with fine black ink linework and soft grey "
               "ink-wash / watercolor shading, like a dark animated drama film. SCENE: ")
PEOPLE = (" PEOPLE (only where the scene mentions people): simple cartoon figures with perfectly round, smooth, matte "
          "LIGHT-GREY ball heads, two tiny black dot eyes, no nose, no mouth, no ears; simple bodies in plain GREY and "
          "charcoal clothes only, no colour at all. They stand naturally at different depths and angles, never lined up "
          "in a row facing the camera.")
SUFFIX = (" STYLE: VERY DARK moody lighting, deep blacks, muted cold palette; only the named family characters carry "
          "colour. No text, no labels, no captions.")

def run(*cmd): return subprocess.run(cmd, check=True)

def prompts(R):
    P = json.load(open(f'{R}/project.json')); S = json.load(open(f'{R}/shots.json'))['shots']
    jobs = []
    for s in S:
        if not s.get('img'): continue
        ref = s.get('ref')
        if ref in P['refs']:                       # a family member is in the shot: edit from their locked sheet
            jobs.append(dict(n=s['n'], editOf=P['refs'][ref], prompt=CHARACTER_PREFIX + s['img'] + SUFFIX))
        else:                                      # crowds / places / objects: TEXT ONLY (never edit the grey-cast sheet)
            jobs.append(dict(n=s['n'], editOf=None, prompt=TEXT_PREFIX + s['img'] + PEOPLE + SUFFIX))
    os.makedirs(f'{R}/gen', exist_ok=True)
    json.dump(jobs, open(f'{R}/gen/image_jobs.json', 'w'), indent=1)
    print(len(jobs), 'image jobs:', sum(1 for j in jobs if j['editOf']), 'from character sheets,',
          sum(1 for j in jobs if not j['editOf']), 'text-only')

def fetch(R):
    for kind, folder, ext in (('img', 'img', 'jpg'), ('clip', 'clips', 'mp4')):
        os.makedirs(f'{R}/{folder}', exist_ok=True)
        for j in sorted(glob.glob(f'{R}/gen/{kind}_[0-9][0-9][0-9].json')):
            d = json.load(open(j)); out = f"{R}/{folder}/{int(d['n']):03d}.{ext}"
            if os.path.exists(out) and os.path.getsize(out) > 0: continue
            r = subprocess.run(['curl', '-sfL', '-o', out, d['url']])
            print(('ok   ' if r.returncode == 0 else 'FAIL ') + out + ('' if r.returncode == 0 else '  (refresh url via get_generation)'))

def status(R):
    P = json.load(open(f'{R}/project.json')); S = json.load(open(f'{R}/shots.json'))['shots']
    miss = {'img': [], 'clip': [], 'vo': []}
    for s in S:
        n = s['n']
        if not os.path.exists(f'{R}/img/{n:03d}.jpg'): miss['img'].append(n)
        if s.get('clip') and not os.path.exists(f'{R}/clips/{n:03d}.mp4'): miss['clip'].append(n)
        if s.get('v', 'M') != '-' and not os.path.exists(f'{R}/gen/vo_{n:03d}.mp3'): miss['vo'].append(n)
    cues = {c[2] for c in P['cues']} | {P['title_card']['music'], P['end_card']['music']}
    miss['music'] = sorted(c for c in cues if not os.path.exists(f'{R}/music/{c}.wav'))
    for k, v in miss.items(): print(f'{k:6s} missing: {v if v else "none"}')

def sheet(R, rng=None):
    from PIL import Image, ImageDraw
    files = sorted(glob.glob(f'{R}/img/[0-9][0-9][0-9].jpg'))
    if rng:
        a, b = map(int, rng.split('-')); files = [f for f in files if a <= int(os.path.basename(f)[:3]) <= b]
    os.makedirs(f'{R}/build', exist_ok=True)
    W, H, per = 480, 270, 20
    for p in range(0, len(files), per):
        chunk = files[p:p + per]
        sh = Image.new('RGB', (W * 4, H * ((len(chunk) + 3) // 4)), (0, 0, 0))
        for k, f in enumerate(chunk):
            im = Image.open(f).convert('RGB').resize((W, H))
            d = ImageDraw.Draw(im); d.rectangle((0, 0, 44, 22), fill=(0, 0, 0)); d.text((5, 4), os.path.basename(f)[:3], fill=(255, 220, 0))
            sh.paste(im, ((k % 4) * W, (k // 4) * H))
        out = f'{R}/build/qa_sheet_{p // per + 1}.jpg'; sh.save(out, quality=85); print(out)

def strip(R, n):
    out = f'{R}/build/clip_{n}.jpg'; os.makedirs(f'{R}/build', exist_ok=True)
    run('ffmpeg', '-v', 'error', '-y', '-i', f'{R}/clips/{n}.mp4', '-vf', 'fps=0.5,scale=480:-1,tile=5x1', '-frames:v', '1', out)
    print(out)

if __name__ == '__main__':
    R = os.path.abspath(sys.argv[1]); cmd = sys.argv[2]
    {'prompts': lambda: prompts(R), 'fetch': lambda: fetch(R), 'status': lambda: status(R),
     'sheet': lambda: sheet(R, sys.argv[3] if len(sys.argv) > 3 else None),
     'strip': lambda: strip(R, sys.argv[3])}[cmd]()
