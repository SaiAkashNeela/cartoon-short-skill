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
Bucket: `bobble-uploads`, lifecycle rule "uploads/ expire after 1 day" (+ abort incomplete multipart after 1 day),
so every hosted video deletes itself about a day after it lands, whether or not anyone remembers.

1. Mint short-lived credentials with the Cloudflare connector (`mcp__CloudFlare__execute`):
   `POST /accounts/{account_id}/r2/temp-access-credentials` with `{bucket: "bobble-uploads", parentAccessKeyId:
   <the user's R2 token's Access Key ID>, permission: "object-read-write", prefixes: ["uploads/"], ttlSeconds: 43200}`.
2. `pip install boto3`, then run `scripts/r2_upload.py <master.mp4> uploads/<slug>-<random>.mp4 10` with the three
   values in that command's environment only.
3. `upload_video` with `source` = the printed link, `privacy_status` private, `publish_at` the slot, the metadata
   above, `thumbnail` = thumbnail A (host it the same way), playlist id.
4. Upload captions, check `get_video` processing status, give the user the Studio link for Test & Compare.
