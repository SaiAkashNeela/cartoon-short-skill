---
name: story-videos
license: MIT (see ../LICENSE). Copyright (c) 2026 Sai Akash Neela
metadata:
  author: Sai Akash Neela
  homepage: https://github.com/SaiAkashNeela/cartoon-short-skill
description: Make long-form (two-part stories of 8–10 min per part, always under 10:00; single stories under 12:00) narrated "what if" STORY episodes for the Bobble Explains channel in a dark, hand-drawn ink-wash style. The same characters stay identical in every image: Bobble (yellow bobble hat, blue hoodie) and his family, with grey, faceless background people. Built from ArivuStudio images (Nano Banana 3), a few silent AI clips (Omni Flash), two Cartesia narrators (male, then female), Lyria music cues, Ken-Burns assembly in code with animated title/end cards, small burned-in subtitles and day counters, plus YouTube thumbnails (Test & Compare), metadata and an R2-hosted upload. Use it whenever the user wants a story episode, "Part 2", a long what-if story like "Would you board a ship to another star", or anything in this series. Also for the channel's daily YouTube Shorts (from 14 Dec 2026): vertical, under one minute, same dark Bobble, built with scripts/short_build.py (references/shorts.md). NOT for the 3–5 min explainers: those use ../cartoon-shorts.
---

# Story videos (Bobble Explains, long form)

A finished episode is a 1920×1080 / 30 fps MP4: a part of a two-part story is 8–10 minutes and **always under 10:00**,
a single story **always under 12:00** (user rules; Part 1 of the Sun
story ran 13:38, before the rule): about 65–75 shots, mostly stills held 5–15 s with a slow
Ken Burns move, and 10–12 silent AI clips of 8–10 s at the big moments. A male narrator (Bobble) tells the first part,
then a female narrator (his daughter Mira) takes over. Music stays far under the voice. Part 1 of the first story took
about 4 hours of work and cost about £18 (ArivuStudio) plus Cartesia narration credits.

Files in this skill:
- `scripts/build.py`: the assembler (timeline, Ken Burns, clips, cards, music mix, subtitles, final, share copy)
- `scripts/assets.py`: image prompts from the shot list, downloads, status, contact sheets and clip strips for review
- `scripts/thumbs.py`: thumbnail compositor (AI picture + Anton headline)
- `scripts/topic_check.py`: checks a topic against every published video in backups/INDEX.md (run before spending)
- `scripts/short_build.py`: the vertical Short builder (hook title, stage bar + counter, captions, recap, end card, mix)
- `scripts/archive.py`: builds and uploads the permanent R2 record of an episode (README, transcript, images, audio)
- `scripts/r2_gateway.py` + `scripts/r2_gateway_worker.js`: puts the finished MP4 on R2 through the upload Worker and prints the public link for the YouTube upload
- `scripts/fetch_fonts.sh`: downloads Cinzel, Montserrat and Anton into `fonts/` (run once per machine)
- `references/cast.md`: **the cast bible: locked reference-sheet ids, descriptions, voices. Read first.**
- `references/production.md`: prompt formulas, clip rules, narration and music settings, every pitfall met so far
- `references/youtube.md`: thumbnails, metadata, quota, upload slots, R2 hosting, Test & Compare
- `examples/sun-part1/`: the complete config and shot list of "The Day the Sun Went Out (Part 1)" (published title card said "What If…"; new episodes must not)
- `references/shorts.md` + `examples/short-fall-through-ice/short.json`: **daily Shorts in this style** (rules, workflow, costs)

## Project folder

```
<project>/project.json   titles, cards, cues, refs, voices        (copy examples/sun-part1/project.json)
<project>/shots.json     {"shots": [...]}                         (one entry per shot, see below)
<project>/img/NNN.jpg    still per shot      <project>/clips/NNN.mp4   clip per clip-shot
<project>/gen/vo_NNN.mp3 narration per shot  <project>/music/<cue>.wav music cues
<project>/thumbnails/    raw/ pictures + thumbs.json
```

A shot: `{"n": 14, "v": "M", "say": "spoken text", "sub": "subtitle text (digits allowed)", "emo": "calm",
"ref": "BOB|MIRA|FAM|CAST", "img": "scene description", "clip": "motion description or null",
"counter": "DAY 1 or null", "pause": 0.9, "reuse": null}`. `v` is `M` (Bobble), `F` (Mira) or `-` (silent shot:
needs a clip). Write numbers as words in `say` ("nine fourteen") and as digits in `sub` ("9:14").

## Workflow

1. **Story first, approval first.** Pitch 3–5 one-paragraph stories; the user picks. Then a beat outline: cold open
   (30–45 s, ends on a hook) → title card → 4–5 acts with an escalating counter (DAY 1, DAY 7 … 30 YEARS LATER) → a cliffhanger
   for the next part. The weekly plan (user, 14 Dec 2026; one story publishes every night at 01:30 UK, from 14 Dec): Mon +
   Tue and Thu + Fri are two-part stories (each part under 10:00); Wed, Sat and Sun are complete single stories under 12:00
   (10:00–11:45). The scheduled story task follows this. Every full video must be as gripping as the Sun story: cold
   open on the most dramatic moment, a new twist or choice every 60–90 s, warm specific family stakes. Real science only (check every number). The family must be warm and specific (names, habits, one
   object each: Lena knitted the hat, Theo's rabbit "Mister Buttons", Mira's telescope).
2. **Shot list** (`shots.json`): ~65–75 shots for ~9 min (about 1,050–1,100 words of narration at speed 0.9; cards and pauses take the rest). Mark 7–9
   clip shots at the turning points. Plan the voice handover (Mira takes over for the last act).
3. **Images.** `python3 scripts/assets.py <project> prompts` writes `gen/image_jobs.json`. Shots with a family member
   use `editOf` on their locked sheet; everything else is **text-only** (see production.md: editing the grey-cast
   sheet leaks the whole line-up into the scene). Run the generate_image calls in batches of ~25 through background
   agents (keeps this context small); save each result as `gen/img_NNN.json` `{n,id,url}`. Then `assets.py fetch` and
   **look at every image** with `assets.py sheet`: wrong character, extra colour on background people, text, a dead
   character alive later. Redo the failures (text-only for crowds). Budget ~£0.05 an image.
4. **Clips.** Only from approved stills: `generate_video` with `fromImage` = the still's id, 1080p, `sound: false`,
   8–10 s, prompt starting "Hand-drawn ink-wash animated film style, keep the exact look of the image" (+ "all people
   stay grey" when there is a crowd). Save `gen/clip_NNN.json`, fetch, check every clip with `assets.py strip NNN`.
   If a simple effect keeps failing (a star that moves), draw it in code instead (examples: the moving star in the
   Sun story). £0.69 (8 s) / £0.86 (10 s) each.
5. **Narration** with the Cartesia connector: model sonic, speed 0.9, the shot's `emo`, mp3 44.1 kHz 128 kbps →
   `gen/vo_NNN.mp3`. Voices in cast.md. One call per shot.
6. **Music** with `arivustudio_generate_music` (Lyria: 30 s pieces, looped by the assembler): one title theme (15 s),
   one end theme (20 s), and 8–12 story cues by mood. Name them in `project.json` `cues` as [first shot, last shot, file].
7. **Build** (stills render ~4/min on 4 CPUs; run long stages in the background):
   ```
   python3 scripts/build.py <project> visuals    # cards + every segment + frame-exact check
   python3 scripts/build.py <project> audio      # narration -16 LUFS, music bed ~-30..-34 LUFS, ducking, cards louder
   python3 scripts/build.py <project> subs       # small 32 px subtitles + subs.srt
   python3 scripts/build.py <project> final      # burn subs, mux, print streams (must be exactly 1 video + 1 audio)
   python3 scripts/build.py <project> share      # ~360 MB copy for sending in chat (limit 500 MB)
   ```
   Preview the cards alone with `build.py <project> cards`. QA: grab frames at the cold open, title card, a counter,
   a clip, the voice handover and the end card; confirm `frames: ... OK`, mix ≈ -16 LUFS.
8. **Thumbnails**: 3–4 concepts (see youtube.md), `python3 scripts/thumbs.py <project>`, check `feed_check.jpg`.
   Part 2 and later: `"_part": N` in `thumbs.json` puts a medium "PART N" badge under every headline (required).
9. **Publish** (youtube.md): R2 link → `upload_video` scheduled for the night slot, captions, thumbnail A; the user
   adds B and C in YouTube Studio → Test & Compare.
10. **Record** (youtube.md, Records): write `record.md`, run `scripts/archive.py <project> <slug> --upload`, and add
   the row to `backups/INDEX.md`. Do it again once the YouTube id is known. Everything but the video is kept forever.

## Non-negotiables (from the user)

- Every Short is under one minute (short_build.py stops at 59.5 s).
- Shorts narration never says "Bobble's about to find out", "Bobble is gonna find out", "let's find out" or similar:
  ask the question, then go straight into what happens (references/shorts.md).

- Everything dark, even mornings (blue hour + one warm lamp). Hand-drawn ink-wash look.
- The lead looks exactly the same in every image; no scarf, no long coat (that was another channel's look).
- Background people: light-grey round heads, dot eyes, grey clothes, never a line-up facing camera.
- Music low ("little to medium"), subtitles small, title and end cards animated with fades.
- Every Part 2+ thumbnail shows "PART N" in medium size under the title.
- Never repeat a topic: before any spend, run `scripts/topic_check.py /tmp/INDEX.md "<phrase>" ...` against the full
  backups/INDEX.md (list_my_videos only shows the newest 25).
- Story video titles and title cards never say "What If" (Shorts may). Every story description has clickable chapters (references/youtube.md).
- Ask before spending on a new story's images; show samples before big batches; never upload without the user's go.
