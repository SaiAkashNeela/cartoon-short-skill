# Shorts in the dark Bobble style (from 14 Dec 2026)

The user switched all daily Shorts from the old code-drawn cartoon-shorts look to this style on 14 Dec 2026. A Short
is a vertical 1080×1920 / 30 fps "What happens if…?" film with the same Bobble as the stories, the same dark
hand-drawn ink-wash look, and Carl narrating. The worked example is `examples/short-fall-through-ice/short.json`
("What Happens If You Fall Through Ice?": 59.0 s, about £1.50).

## Rules (user)

- **Every Short is under one minute** (user, 14 Dec 2026). `short_build.py` refuses anything over 59.5 s,
  end card included. Aim for 50–58 s: about 120–135 spoken words at Carl's speed 1.05.
- Everything dark, even mornings (night, blue hour, or one warm lamp). Bobble looks identical in every shot
  (round white head, black oval eyes, mustard-yellow bobble hat, royal-blue hoodie, dark jeans, white sneakers
  with a red stripe; no scarf, no long coat). Background people are grey and faceless.
- Music low, captions small-ish (58 px words, never a big block of text), animated title and end card.
- Real facts only, from sources you are confident exist. Not made for kids.

## What makes it hold attention (copy the example's structure)

1. **0–3 s hook**: the most dramatic picture of the story plus a 2-line title (`hook.lines`, ≤ 14 characters a line,
   one word in yellow via `hook.yellow`). The first line asks the question and the very next words are the action
   ("What happens if you fall through ice?" then straight into the crack). NEVER narrate filler like "Bobble's about
   to find out", "Bobble is gonna find out", "let's find out" or "let's see": no line may announce that Bobble will
   find out. Every narration line says something that happens or a fact.
2. **The big moment by 4–6 s**: an AI clip (`clip`, with `flash` and `shake`) plus a sound effect (`sfx`) that peaks
   on it.
3. **A visible clock or counter that escalates**: the stage bar `stages.pills` (2–4 pills, e.g. 1 MIN / 10 MIN /
   1 HOUR, DAY 1 / DAY 3 / DAY 7, YEAR 1 / YEAR 10 / YEAR 30) with a `count` per shot (`keys` = [[shot time, value],
   ...], `fmt` mmss / hhmm / int / money / dec1, `red` = a value from which it turns red, or true). Make it tick,
   then spin forward at each jump; turn it red when it gets dangerous.
4. **A new picture every 2.5–5.5 s**: one narration line per shot (8–16 words), each with its own `move`.
5. **Pop-up facts** (`fact`: {"text": "15°C", "at": 1.2}) on the word that says the number, when no counter shows it.
6. **A recap and takeaway on the last shot** (`recap`: the pills light up on the words, then `big`), then the end
   card "Follow for more what-ifs" (keep `gap` 1.6–1.9 on the last shot so it shows for about 1.5 s).
7. Body and money what-ifs perform best on this channel; survival and everyday-science what-ifs fit the dark look.

## Workflow (about 40–60 minutes, about £1–2)

0. **Topic check (MANDATORY, before writing or spending anything)**: `list_my_videos` shows only the newest 25, so it
   is NOT enough. Get the full list (`r2_gateway.py get backups/INDEX.md /tmp/INDEX.md`) and run
   `python3 -I scripts/topic_check.py /tmp/INDEX.md "<main phrase>" "<synonym>" "<synonym>"` (e.g. "cash under
   mattress" "cash at home" "inflation savings"). Exit 1 means the channel already did it: pick another topic and
   check again. (14 Dec 2026: a Short repeated "Keep Cash Under Your Mattress" from 4 Dec because this was skipped.)

1. **Script**: write `short.json` (copy the example). Lines in `say`, numbers as words. Check the total words
   (120–135).
2. **Anchor picture**: ONE text-only `arivustudio_generate_image`, `shape` 9:16, size 2K, count 2 (pick the better),
   prompt = "Tall vertical cinematic film frame (9:16), hand-drawn graphic-novel illustration with fine black ink
   linework and soft grey ink-wash / watercolor shading, like a dark animated drama film. SCENE: <the hook scene>.
   Bobble is a cartoon man: perfectly round matte white head, small black oval eyes, short thick black eyebrows, no
   nose, a mustard-yellow knitted bobble hat with a pom-pom, a royal-blue pullover hoodie with white drawstrings,
   dark jeans, white sneakers with a red stripe. No scarf, no coat. STYLE: VERY DARK moody lighting, deep blacks,
   muted cold palette; only Bobble carries colour. No text, no labels, no captions." Look at it: if Bobble is off
   model, make it again. (The cast sheets in cast.md are 16:9 and `editOf` keeps the source shape, so a vertical
   Short needs its own vertical anchor.) Put its id in `anchor_id`.
3. **Every other shot**: `editOf` = the anchor id, prompt "Make a NEW frame of the same film. Keep the exact
   hand-drawn ink-wash style, the exact Bobble character design (round white head, black oval eyes, mustard-yellow
   bobble hat, royal-blue hoodie, dark jeans, white sneakers) [and the same place]. NEW SCENE: <scene>. VERY DARK,
   deep blacks, only Bobble carries colour. No text." Other people: "simple cartoon figures with perfectly round
   smooth matte LIGHT-GREY ball heads, two tiny black dot eyes, no mouth, plain grey and charcoal clothes only".
   Run them all at once (parallel calls); about £0.05 each. Download with `curl -L` to `img/NN.jpg`, make a contact
   sheet and look at every one; redo any with the wrong Bobble, colour on extras, or text.
4. **Clips (1–2)**: `arivustudio_generate_video` `fromImage` = an approved still, `shape` 9:16, `resolution`
   1080p, `duration` 4 (Omni Flash 1.2 cannot do 5), `sound` false, £0.35 each. Prompt: "Hand-drawn ink-wash animated
   film style, keep the exact look of the image and the exact character. Locked-off static camera, no camera
   movement. <one simple action>. No new characters, no smoke clouds, no text." Check a frame strip
   (`ffmpeg -i clips/NN.mp4 -vf "fps=3,scale=270:-1,tile=6x2" -frames:v 1 strip.jpg`) and set `cs`/`ce` to the best
   part. A clip "blocked by safety filters" is not charged: reword once (plain verbs: crawls, kicks, falls), then use
   another shot or the still (a soaked character lying face-down was blocked twice).
5. **Narration**: Cartesia `text_to_speech`, voice Carl `ed82c17b-4704-4d34-be43-5d19065acdf1`, speed 1.05 (1.0 for
   the slow final line), `emotion` per line (scared / calm / sad / content), WAV pcm_s16le 44100, one call per shot
   (all in parallel) → `gen/vo_NN.wav`. Then `python3 scripts/short_build.py <project> prep`: it trims silences and
   prints the length. Over 59.5 s: cut words and re-voice those lines. Measure phrase starts you want to time
   overlays to with `ffmpeg -i gen/vo_NN_t.wav -af silencedetect=n=-38dB:d=0.12 -f null -`.
6. **Music and sound**: one `arivustudio_generate_music` cue, 30 s, "tense/curious cinematic underscore … no vocals,
   no drums" (£0.05) → `music/<name>.wav`; one `arivustudio_generate_sound_effect` for the big moment, 3–5 s
   (about £0.08–0.12) → `music/sfx_<name>.wav`. Find the effect's loudest moment (`peak`, seconds into the file)
   and put it on the clip's hit (`at`, seconds into the shot).
7. **Build**: `short_build.py <project> test` → look at `build/test_sheet.jpg` (one frame per shot with every overlay:
   nothing over Bobble's face or hat, captions readable, counters right). Then `short_build.py <project> all`. It
   prints `frames: ... OK`, about -14 LUFS, and writes `<output>.mp4`, `captions.srt` and `stills/NN.jpg`. Look at
   5–7 frames of the final video (hook, clip, a counter jump, the recap, the end card) before publishing.

## Costs (example)

13 images £0.65 (+ the second anchor option £0.05), 2 clips £0.70, music £0.05, sound effect £0.08 → about £1.50,
plus Cartesia credits for ~800 characters. Budget per Short: aim under £2, stop adding at £2.50, never over £3.50.
Without clips it is about £0.85.

## Layout notes

- Safe areas: the hook title sits at y 60–480 and the stage bar at y 120–570, above Bobble's head in most frames;
  captions sit at y 1330 (above YouTube's title/channel strip at the bottom); the end card text at y 1080–1500.
  If a picture puts Bobble's face high, move the hook with `hook.y` or choose a picture with headroom.
- Picture moves: `in`, `out`, `up`, `left`, `right`; every cut gets a small punch-in (`no_punch` to skip, e.g. right
  after a clip that starts on the same picture).

## Publishing: title, description, tags (the channel's proven Short format; keep it exactly)

Model: "What Happens If You Take Out a Payday Loan? 💸" (youtu.be/eOwwu4inkm0). Every Short gets all of this:

- **Title**: the search question people type, ≤ 60 characters, one emoji at the end:
  "What Happens If You Never Wash Your Bed Sheets? 🛏️", "What Happens If You Overeat? Hour by Hour 🦃".
- **Description**, in this order:
  1. Hook paragraph that starts with the exact title question as a keyword phrase, then the 2–3 most surprising
     numbers from the Short, ending on the emoji.
  2. "In this animated what-if Short, Bobble …": one or two sentences of what happens and the takeaway.
  3. `📌 Facts in this video` and 3–5 bullets (•), each one checkable, then `Sources:` naming real organisations
     and publications (NHS, CDC, WHO, CFPB, a named study with its year). Never invent a source.
  4. `💬 What should Bobble try next? Drop your what-if in the comments!`
     `🔔 Subscribe to @BobbleExplains for more what-ifs.`
     `▶️ All what-ifs: https://www.youtube.com/playlist?list=PLWZDX2CDz6R0`
  5. A one-line disclaimer that fits the topic ("An animated explainer for general education, not medical advice." /
     "… not financial advice.").
  6. 3–5 hashtags, `#shorts` first, then `#whatif` and 1–3 topic tags.
- **Tags**: 12–15: the exact title question, 3–5 variations people search ("how long can you …", "… explained"),
  the topic words, plus `Bobble Explains`, `what if`, `what if shorts`, `shorts`, `animated explainer`.
- **Settings**: category 27 (Education), `defaultLanguage` and `defaultAudioLanguage` "en", made_for_kids false,
  playlist PLWZDX2CDz6R0 ("What If…? Shorts"), `captions.srt` uploaded as "en".
- **Translations**: title + a SHORT description (the key numbers, the takeaway, the subscribe line, the disclaimer,
  3 hashtags in that language) for es, pt, hi, fr, de, id, ar, ru, ja, ko, in one `PUT /videos` call.
- No chapters: YouTube does not show chapters on Shorts. (Story episodes always get clickable chapters.)
