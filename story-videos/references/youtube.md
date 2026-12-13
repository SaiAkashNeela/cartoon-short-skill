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

**Test & Compare exists only in YouTube Studio, not in the API.** Upload with thumbnail A through the API, then the
user opens the video in Studio → Thumbnail → Test & Compare → adds B and C. YouTube shows each to part of the
audience and keeps the one with the most watch time. Do this for every video.

## Metadata

- Title: the question itself, e.g. "What If the Sun Went Out Tomorrow? (Part 1)".
- Description: 2-line hook, 1 paragraph of story (no spoilers), "Part 2 is coming soon. Subscribe…", chapters from
  `build/timeline.json` (first shot of each act; first chapter 0:00), one line saying it is fiction built on real
  science, 3–5 hashtags (#WhatIf #Space #AnimatedStory #BobbleExplains …).
- 12–15 tags; category 1 (Film & Animation); made_for_kids false (deaths); contains_synthetic_media false (clearly
  animated, not realistic), notify_subscribers true.
- Captions: upload `build/subs.srt` as "en".
- Playlist: a series playlist per story ("What If the Sun Went Out") so Part 2 autoplays after Part 1.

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
  multipart uploads are aborted after 1 day. `backups/` is kept (project tarballs, master copies, thumbnails, srt).
- Upload gateway: the Worker `bobble-uploads-gateway` (source `scripts/r2_gateway_worker.js`), at
  `https://bobble-uploads-gateway.mrsan.workers.dev`, with an R2 binding to the bucket. Writes, lists, deletes and
  `backups/` reads need the header `x-upload-key`. `GET /f/uploads/<key>` is public (Range supported) so YouTube can
  fetch it, and only works for `uploads/`, so give hosted files unguessable names.
- The Worker stores only the SHA-256 of the password (secret `UPLOAD_KEY_SHA256`). The password lives in a mode-600
  file in the session scratchpad and is never printed. If the file is gone (new container), rotate:
  `umask 077; openssl rand -hex 32 > <scratch>/r2_gateway.key`, print only `sha256sum` of it, then set the Worker
  secret with the Cloudflare connector: `PUT /accounts/{account_id}/workers/scripts/bobble-uploads-gateway/secrets`
  `{name: "UPLOAD_KEY_SHA256", text: <hash>, type: "secret_text"}`.
- Why not S3 keys: the R2 temp-credentials API must be called with the parent token's own value, which the
  Cloudflare connector does not have, and S3 secrets would have to pass through chat.

1. `export R2_GATEWAY_URL=https://bobble-uploads-gateway.mrsan.workers.dev R2_GATEWAY_KEY_FILE=<scratch>/r2_gateway.key`
2. `python3 -I scripts/r2_gateway.py put <master.mp4> uploads/<slug>-$(openssl rand -hex 8).mp4` (50 MB parts,
   retries, size check; prints `public_url`). Same for thumbnail A. Keep a copy of the master and the project tarball
   under `backups/<slug>/`.
3. `upload_video` with `source` = that `public_url`, `privacy_status` private, `publish_at` the slot, the metadata
   above, `thumbnail` = thumbnail A's `public_url`, playlist id.
4. Upload captions, check `get_video` processing status, give the user the Studio link for Test & Compare.
