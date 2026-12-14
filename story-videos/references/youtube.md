# Publishing a story episode

## Thumbnails (every video: 3 options for Test & Compare)

The formula that works in this genre: ONE big picture + a 2–3 word question in huge condensed capitals, dark
background, one accent colour. Ours: Anton headline, white with one word in the channel yellow (the hat colour).

Make 3–4 concepts from different hooks and render them with `scripts/thumbs.py`:
- **Premise** (character small, from behind, facing something enormous): "NO SUN?"
- **Dilemma** (character's worried face at the decision): "OPEN IT?" (usually the most clickable)
- **Mystery number**: "8 MINUTES"
- **Time jump**: "30 YEARS LATER" (hints at the ending: keep it for the next part)

Pictures: ArivuStudio `editOf` the character sheet (production.md), leave empty dark space for the words, nothing
important bottom-right (duration badge). Check `feed_check.jpg`: words must read at 320 px wide.

**Part 2 and later (the user's rule): every thumbnail shows "PART N" under the headline in a medium yellow badge**,
so viewers see at a glance there is more story. Put `"_part": N` at the top of `thumbs.json`; `thumbs.py` draws it on
every option (skipped where the headline already says PART). Check the badge does not cover a face or the hat; move
the headline (`x`, `y`, `size`) if it does.

**Test & Compare exists only in YouTube Studio, not in the API.** Upload with thumbnail A through the API, then the
user opens the video in Studio → Thumbnail → Test & Compare → adds B and C. YouTube shows each to part of the
audience and keeps the one with the most watch time. Do this for every video.

## Metadata (story episodes)

- **Title: never "What If" (Sai's rule, 14 Dec 2026; Shorts may use it, story videos may not; videos already
  published keep their titles).** Just the story's name as a short dramatic statement with the main search keyword
  in it, plus the part, and nothing else (no genre tags like "Animated Survival Story", no "|" add-ons): "The Day
  the Sun Went Out (Part 1)", "The Night the Oceans Drained", "When Earth Stopped Spinning (Part 2)". ≤ 60
  characters; both parts of a story keep the same title apart from "(Part N)".
- Description: 2-line hook that uses the search phrase people type ("what if the sun went out", "what would happen
  if…": these belong in the description and tags, just not the title); 1 paragraph of story (no spoilers); "Part 2
  is coming soon. Subscribe…" (Part 1) or "Watch Part 1 first: https://youtu.be/<id>" near the top (Part 2);
  **clickable chapters** (see below); one line saying it is fiction built on real science; 3–5 hashtags with the topic
  first (#TheSun #Space #AnimatedStory #BobbleExplains #WhatIf): the first three show above the title, so #WhatIf
  goes last.
- **Chapters** (every story video): a `Chapters` block with one `M:SS Name` line per act from `build/timeline.json`
  (first shot of each act). YouTube only makes them clickable if: the first is `0:00`, there are at least 3, each is
  at least 10 s long, they go up in order, and the last is before the video ends. Check against ffprobe's duration.
  Short, curious names (Cold open, Day one, The cold, The door).
- 12–15 tags: the search phrases ("what if the sun went out", "what if the sun disappeared"), the topic words,
  "animated story", "survival story", "bobble explains". Category 1 (Film & Animation); made_for_kids false (deaths);
  contains_synthetic_media false (clearly animated, not realistic), notify_subscribers true.
- Captions: upload `build/subs.srt` as "en". Translations: title + description for es, pt, hi, fr, de, id, ar, ru,
  ja, ko (titles translated without "What If" too; chapters kept in the translated descriptions) in one
  `PUT /videos` call with part snippet,localizations (keep categoryId "1", defaultLanguage "en").
- Playlist: "Bobble Stories | Animated Science Stories", id **PLJUjhm18yyOY** (public; all stories in order, so Part 2
  autoplays after Part 1). Use this id; never create another stories playlist.
- Thumbnails: until the channel is phone-verified (youtube.com/verify), YouTube refuses custom thumbnails with 403
  "doesn't have permissions to upload and set custom video thumbnails". Carry on without it and send Sai all the
  options to set in Studio (A first, then B and C in Test & Compare).
- When Part 2 is uploaded, edit Part 1's description: replace "Part 2 is coming soon" with
  "▶️ Part 2: https://youtu.be/<id>" (one `update_video`, 50 units).

## Quota (YouTube Data API: 10,000 units a day, resets 08:00 UK)

An upload ≈ 1,600 units, captions 400, playlist 50, thumbnail 50, translations 50 → ≈ 2,150 per video (Short or
long). The daily scheduled Shorts spend ≈ 2,150 each. The API cannot report remaining quota (only the Google Cloud
console can), so estimate from the day's uploads (`list_my_videos`, 1 unit). Uploading in YouTube Studio uses no
API quota at all.

## Upload slots (target: India, Australia, US)

| UK time (winter) | India (IST) | Sydney (AEDT) | US East | US West |
|---|---|---|---|---|
| **01:30** | 07:00 | 12:30 | 20:30 (previous day) | 17:30 (previous day) |
| **09:00** | 14:30 | 20:00 | 04:00 | 01:00 |

01:30 UK catches US prime time (the most valuable audience for long videos), Australian lunchtime and India's
morning commute: story episodes and full videos go out here. 09:00 UK catches Australia's evening and India's
afternoon run-up to its evening peak: Shorts. Schedule with `publish_at` (RFC3339 UTC) and privacy "private"; the
upload itself can happen any time after the 08:00 quota reset.

## Hosting the file for `upload_video` (Cloudflare R2)

`upload_video` downloads from a URL, and the master MP4 is 600+ MB (GitHub refuses files over 100 MB).

- Bucket `bobble-uploads` (private). Lifecycle: `uploads/` deletes itself 1 day after upload; incomplete
  multipart uploads are aborted after 1 day. `backups/` is kept forever: the records (see "Records" below).
- Upload gateway: the Worker `bobble-uploads-gateway` (source `scripts/r2_gateway_worker.js`), at
  `https://bobble-uploads-gateway.mrsan.workers.dev`, with an R2 binding to the bucket. Writes, lists, deletes and
  `backups/` reads (`GET /b/<key>`) need the header `x-upload-key`. `GET /f/uploads/<key>` is public (Range
  supported) so YouTube can fetch it, and only works for `uploads/`, so give hosted files unguessable names.
- Keys: the cloud environment "full" has a network secret for that host (header `x-upload-key`), so every session
  and scheduled task gets it injected by the proxy. `r2_gateway.py` sends a placeholder and needs no setup. Never
  add, print or store a key. The Worker keeps only hashes: the admin password's hash in the secret
  `UPLOAD_KEY_SHA256`, and the injected key's hash in the bucket object `_auth/proxy-key.sha256` (unreachable through
  the routes). To change the injected key: change the network secret in the environment's settings, then
  `POST /enroll` with `x-admin-key: <admin password>` and a placeholder `x-upload-key`. To rotate the admin password
  instead: `umask 077; openssl rand -hex 32 > <scratch>/r2_gateway.key`, print only its `sha256sum`, then with the
  Cloudflare connector `PUT /accounts/{account_id}/workers/scripts/bobble-uploads-gateway/secrets`
  `{name: "UPLOAD_KEY_SHA256", text: <hash>, type: "secret_text"}`.
- Why not S3 keys: the R2 temp-credentials API must be called with the parent token's own value, which the
  Cloudflare connector does not have, and S3 secrets would have to pass through chat.

1. `python3 -I scripts/r2_gateway.py put <master.mp4> uploads/<slug>-$(openssl rand -hex 8).mp4` (50 MB parts,
   retries, size check; prints `public_url`). Same for thumbnail A.
2. Never put a video in `backups/`: once it is on YouTube the `uploads/` copy simply expires.
3. `upload_video` with `source` = that `public_url`, `privacy_status` private, `publish_at` the slot, the metadata
   above, `thumbnail` = thumbnail A's `public_url`, playlist id.
4. Upload captions, check `get_video` processing status, give the user the Studio link for Test & Compare.
5. Write the record (below) and fix the master list row with the YouTube link.

## Records (user rule: keep a record of everything, except the video)

Every video the channel makes, stories, explainers and Shorts alike, gets a permanent folder in R2, so nothing
depends on anyone's memory:

- `backups/INDEX.md`: the master list, newest first (date, type, title, YouTube link, record folder). Read it
  before picking any topic. Add or fix a row with `r2_gateway.py index-add "| date | type | title | link | folder |"`
  (a row with the same link or folder is replaced).
- `backups/<slug>/`: the story episodes (`sun-part1`, `sun-part2`, …). Shorts and explainers use
  `backups/<YYYY-MM-DD>-<short|video>-<slug>/`.
- For a story, `python3 -I scripts/archive.py <project> <slug> --upload` builds and uploads the folder from the project.
  Write `record.md` in the project first: status, YouTube id and publish time, story summary, beat outline, what was
  rejected and why, spend, lessons. It produces:
  - `README.md`: the record, with every shot's prompt, generation id, ref sheet and clip id
  - `transcript.md`: timed, with voice and emotion
  - `subs.srt`, `shots.json`, `project.json`, `YOUTUBE_METADATA.md`, `record.md`
  - `images/NNN.jpg` (every shot) and `thumbnails/`
  - `audio/narration/` and `audio/music/` (mp3)
- Never the MP4, the AI clips or a project tarball. The video lives on YouTube.
- After the YouTube upload, update `record.md` with the id and re-run `archive.py` (or re-put `README.md`), then
  run `index-add`.

