# Production notes and pitfalls

## Images (ArivuStudio `arivustudio_generate_image`)

- Character shots: `editOf` = the character's sheet id (cast.md). `assets.py prompts` builds the prompt: "Turn this
  into ONE single cinematic film frame … SCENE: <scene> … STYLE: VERY DARK …". Mention every family member present
  with their description string.
- Crowds, places, objects, space: **text-only**, with the full style sentence and the grey-people sentence (the
  `TEXT_PREFIX` + `PEOPLE` in assets.py). `editOf` on the background-cast line-up sheet leaked the line-up of 8
  figures into scenes, often in colour (17 of ~95 images had to be redone). An `editOf` from an already-good scene
  also works when you need the same place again.
- Continuity: if a character has died, say "<name> is NOT in this image" (a 30-years-later shot showed Bobble alive).
- Review every image on a contact sheet (`assets.py sheet`) before making clips from it.
- Thumbnail pictures: `editOf` the sheet + "Create a NEW image, a YouTube thumbnail composition, 16:9 … Do NOT include
  the character sheet layout … large empty dark area at top/left for a title. No text."

## Clips (`arivustudio_generate_video`, Omni Flash 1.2)

- `fromImage` = the approved still's id, `resolution` 1080p, `sound` false, 8 or 10 s.
- They come back **with an audio track anyway**: build.py drops it (`-an`, picture-only map). Never mix clip audio.
- They are **24 fps**: converting to 30 fps loses one frame per clip; build.py pads with `tpad` and cuts to the exact
  length, then `check` compares frame counts. Without that, picture drifted 0.37 s behind the voice by the end.
- Crowd clips: add "all people stay grey with plain grey ball heads, no colour" or the model recolours them.
- Check each clip's frames. The model invents things: a moving star got a wavy smoke ribbon. Simple, precise motion
  (one star drifting, a light switching on) is better done in code over a cleaned still (PIL + ffmpeg, ~30 s render).
- If the clip is shorter than its narration, build.py continues on the still (no fade at the join).

## Narration (Cartesia connector)

model `sonic` (latest), speed 0.9, `emotion` from the shot, output mp3 44.1 kHz 128 kbps, one file per shot
`gen/vo_NNN.mp3`. Numbers as words in `say`. ~1,550 words ≈ 10.3 min of voice ≈ 13.6 min of video.

## Music (`arivustudio_generate_music`, Lyria)

Lyria composes 30 s and loops anything longer, so ask for 30 s cues and let build.py loop them with 3 s equal-power
crossfades. Prompts: instrument + mood + "slow, sparse, cinematic, no vocals, no drums" (drums fight the voice).
Needed per episode: `02_title` (15 s, a bold theme), `11_end` (20 s), 8–12 story cues. Levels are set in code:
narration -16 LUFS, story music -14 dB under it (bed ≈ -30..-34 LUFS) with a further -6 dB duck under speech,
cards at -7 dB. ~£0.05 a cue; a cue sometimes isn't saved: check the library before paying twice.

## Assembly (build.py)

LEAD 0.35 s before each line, `pause` after (0.6–2.5 s; long pauses after emotional lines). Title card after the
cold open (`title_card.after_shot`), end card last. Day counters sit high (`counter_y` 0.22) so they don't cover faces.
Subtitles: DejaVu Sans 32 px, max 2 lines × 46 chars, timed by character share of the line.

## Files and limits

- SendUserFile limit is 500 MB: send the `share` copy (CRF 23). The CRF 19 master goes to YouTube.
- GitHub rejects files over 100 MB and this kind of session cannot create GitHub releases; host big files on R2
  (youtube.md).
- The cloud container can be cleared when idle: back up anything not regenerable (narration mp3s, final MP4) to R2
  before ending a session. ArivuStudio keeps every image, clip and music cue in its library (fresh links via
  `arivustudio_get_generation`).

## Costs (Part 1, 13.6 min)

Images ~£6 (≈120 incl. redos) · clips ~£11 (14 incl. 3 rejected) · music ~£0.75 · thumbnails £0.20 → ≈ £18, plus
Cartesia credits for ~1,550 words.
