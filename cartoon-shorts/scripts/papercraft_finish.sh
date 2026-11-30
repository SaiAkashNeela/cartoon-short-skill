#!/usr/bin/env bash
# SPDX-License-Identifier: MIT — Copyright (c) 2026 Sai Akash Neela — https://github.com/SaiAkashNeela/cartoon-short-skill
# Finish a papercraft film for upload: scale it to 1080x1920, add the project's soundtrack (audio.wav from audio.py),
# burn in its captions (captions.srt from captions.py) above the Shorts UI, and stamp the channel handle.
#
#   papercraft_finish.sh <film.mp4> <project dir> <out.mp4> [@Handle]
#
# Captions sit at ~62 % of the height (clear of the title, buttons and description a Shorts player lays over the
# bottom third); bold white with a thick dark outline, the same look as the engine's own captions.
set -euo pipefail
film="${1:?film.mp4}"; proj="${2:?project dir}"; out="${3:?out.mp4}"; handle="${4:-}"
[ -f "$proj/audio.wav" ] && [ -f "$proj/captions.srt" ] || { echo "need $proj/audio.wav and $proj/captions.srt"; exit 1; }
font=$(fc-match -f '%{family}' 'Inter:black' 2>/dev/null || echo 'DejaVu Sans')
style="FontName=${font},Bold=1,FontSize=17,PrimaryColour=&H00FFFFFF,OutlineColour=&H00101014,BorderStyle=1,Outline=3.2,Shadow=0,Alignment=2,MarginV=110"
srt="$(cd "$(dirname "$proj/captions.srt")" && pwd)/captions.srt"
vf="scale=1080:1920:flags=lanczos,subtitles='${srt//:/\\:}':force_style='${style}'"
if [ -n "$handle" ]; then
  vf="$vf,drawtext=text='${handle}':font='${font}':fontsize=34:fontcolor=white@0.85:borderw=3:bordercolor=0x101014@0.8:x=w-tw-40:y=70"
fi
ffmpeg -y -loglevel error -i "$film" -i "$proj/audio.wav" -vf "$vf" -map 0:v -map 1:a \
  -c:v libx264 -preset medium -crf 20 -pix_fmt yuv420p -c:a aac -b:a 192k -shortest -movflags +faststart "$out"
ffprobe -v error -show_entries format=duration,size:stream=codec_name,width,height -of compact "$out"
