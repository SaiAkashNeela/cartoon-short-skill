#!/usr/bin/env python3
"""Build (and optionally upload) the permanent R2 record of a story episode. No video goes in it.

  python3 -I archive.py <project_dir> <slug>            # stage into <project_dir>/archive/
  python3 -I archive.py <project_dir> <slug> --upload   # stage, then put everything under backups/<slug>/ and
                                                        # update backups/INDEX.md

Reads project.json, shots.json, build/timeline.json, gen/img_NNN.json, gen/clip_ids.json, thumbnails/{thumbs,ids}.json,
YOUTUBE_METADATA.md and the hand-written notes in record.md (summary, outline, rejects, spend, lessons, YouTube link).
Stages: README.md (the record), transcript.md, subs.srt, json files, images/NNN.jpg, thumbnails/, audio/ (narration
mp3s, music as mp3). Upload uses r2_gateway.py (needs R2_GATEWAY_URL and R2_GATEWAY_KEY_FILE, or a proxy-injected key).
"""
import datetime, glob, json, os, re, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))


def ts(t):
    t = int(round(t))
    return f"{t // 60}:{t % 60:02d}"


def load(p, default=None):
    try:
        with open(p) as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    proj, slug, upload = os.path.abspath(sys.argv[1]), sys.argv[2], "--upload" in sys.argv
    P = lambda *a: os.path.join(proj, *a)
    cfg = load(P("project.json"), {})
    shots = load(P("shots.json"), [])
    shots = shots if isinstance(shots, list) else shots.get("shots", [])
    tl = load(P("build", "timeline.json"), [])
    t0 = {x["n"]: x["t0"] for x in tl if x.get("kind") == "shot"}
    dur = (tl[-1]["t0"] + tl[-1]["D"]) if tl else None
    clips = load(P("gen", "clip_ids.json"), {})
    voices = cfg.get("voices", {})
    vname = lambda v: voices.get(v, {}).get("name", v)

    out = P("archive")
    shutil.rmtree(out, ignore_errors=True)
    for d in ("images", "thumbnails", "audio/narration", "audio/music"):
        os.makedirs(os.path.join(out, d), exist_ok=True)

    # transcript
    tr = [f"# Transcript: {cfg.get('title', slug)}\n", "| Time | Shot | Voice | Emotion | Line |", "|---|---|---|---|---|"]
    for s in shots:
        if s.get("say"):
            t = t0.get(s["n"])
            tr.append(f"| {ts(t) if t is not None else ''} | {s['n']:03d} | {vname(s.get('v'))} | {s.get('emo', '')} | "
                      f"{s['say'].replace('|', '/')} |")
    open(os.path.join(out, "transcript.md"), "w").write("\n".join(tr) + "\n")

    # shot table with prompts and generation ids
    rows = []
    for s in shots:
        n = f"{s['n']:03d}"
        g = load(P("gen", f"img_{n}.json"), {}) or {}
        clip = clips.get(n)
        rows.append(f"### Shot {n}  ({ts(t0[s['n']]) if s['n'] in t0 else '-'}, {vname(s.get('v'))}, {s.get('emo', '')})\n"
                    f"- Line: {s.get('say', '')}\n"
                    f"- Image: `images/{n}.jpg`, generation `{g.get('id', s.get('reuse') or '?')}`, "
                    f"ref `{s.get('ref') or 'text-only'}`{', counter ' + s['counter'] if s.get('counter') else ''}\n"
                    f"- Prompt: {s.get('img') or '(reuses shot ' + str(s.get('reuse')) + ')'}\n"
                    + (f"- Clip: `{clip}`" + (f", motion: {s['clip']}" if isinstance(s.get('clip'), str) else "") + "\n" if clip else ""))

    notes = open(P("record.md")).read().strip() if os.path.exists(P("record.md")) else "_No record.md notes yet._"
    meta = open(P("YOUTUBE_METADATA.md")).read().strip() if os.path.exists(P("YOUTUBE_METADATA.md")) else ""
    thumbs, tids = load(P("thumbnails", "thumbs.json"), {}), load(P("thumbnails", "ids.json"), {})
    cues = cfg.get("cues", [])
    readme = [
        f"# {cfg.get('title', slug)}",
        f"\nRecord updated {datetime.date.today().isoformat()}. Folder `backups/{slug}/`. "
        f"Duration {ts(dur) if dur else '?'} ({len(shots)} shots, {len(clips)} clips). The video itself is on YouTube, not here.",
        "\n## Notes (story, status, YouTube, spend, lessons)\n", notes,
        "\n## Cast sheets and voices\n",
        "\n".join(f"- {k}: `{v}`" for k, v in cfg.get("refs", {}).items()),
        "\n".join(f"- Voice {k}: {v.get('name')} `{v.get('id')}`" for k, v in voices.items()),
        "\n## Cards and music\n",
        f"- Title card: {json.dumps(cfg.get('title_card'), ensure_ascii=False)}",
        f"- End card: {json.dumps(cfg.get('end_card'), ensure_ascii=False)}",
        "- Cues: " + ", ".join(f"shots {a}-{b} `{c}`" for a, b, c in cues),
        "\n## Thumbnails\n",
        "\n".join(f"- {k}: generation `{tids.get(k, '?')}`, text {json.dumps(v.get('lines'), ensure_ascii=False)}"
                  for k, v in thumbs.items() if not k.startswith("_") and isinstance(v, dict)),
        "\n## YouTube metadata\n", meta,
        "\n## Files here\n",
        "README.md, transcript.md, subs.srt, shots.json, project.json, YOUTUBE_METADATA.md, images/NNN.jpg, "
        "thumbnails/, audio/narration/, audio/music/",
        "\n## Shots\n", "\n".join(rows),
    ]
    open(os.path.join(out, "README.md"), "w").write("\n".join(readme) + "\n")

    for f in ("shots.json", "project.json", "YOUTUBE_METADATA.md", "record.md"):
        if os.path.exists(P(f)):
            shutil.copy(P(f), out)
    if os.path.exists(P("build", "subs.srt")):
        shutil.copy(P("build", "subs.srt"), out)
    for f in sorted(glob.glob(P("img", "*.jpg"))):
        shutil.copy(f, os.path.join(out, "images"))
    for f in sorted(glob.glob(P("thumbnails", "*.jpg"))) + [P("thumbnails", "thumbs.json"), P("thumbnails", "ids.json")]:
        if os.path.exists(f):
            shutil.copy(f, os.path.join(out, "thumbnails"))
    for f in sorted(glob.glob(P("gen", "vo_*.mp3"))):
        shutil.copy(f, os.path.join(out, "audio", "narration"))
    for f in sorted(glob.glob(P("music", "*"))):
        dst = os.path.join(out, "audio", "music", re.sub(r"\.(wav|flac)$", ".mp3", os.path.basename(f)))
        if f.endswith((".wav", ".flac")):
            subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", f, "-b:a", "192k", dst], check=True)
        else:
            shutil.copy(f, dst)
    files = sorted(os.path.relpath(os.path.join(r, f), out) for r, _, fs in os.walk(out) for f in fs)
    print(f"staged {len(files)} files in {out}")
    if not upload:
        return

    gw = [sys.executable, "-I", os.path.join(HERE, "r2_gateway.py")]
    for rel in files:
        r = subprocess.run(gw + ["put", os.path.join(out, rel), f"backups/{slug}/{rel}"], capture_output=True, text=True)
        if r.returncode:
            sys.exit(f"upload failed for {rel}: {r.stderr[-300:]}{r.stdout[-300:]}")
    print(f"uploaded {len(files)} files to backups/{slug}/")


if __name__ == "__main__":
    main()
