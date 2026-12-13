#!/usr/bin/env bash
# SPDX-License-Identifier: MIT. Copyright (c) 2026 Sai Akash Neela. https://github.com/SaiAkashNeela/cartoon-short-skill
# Download the three OFL fonts the story pipeline uses into story-videos/fonts/ (raw.githubusercontent.com works
# where github.com is blocked).
set -euo pipefail
d="$(cd "$(dirname "$0")/.." && pwd)/fonts"; mkdir -p "$d"
base=https://raw.githubusercontent.com/google/fonts/main/ofl
get() { [ -s "$d/$2" ] || curl -sfL -o "$d/$2" "$base/$1"; echo "$d/$2"; }
get 'cinzel/Cinzel%5Bwght%5D.ttf' Cinzel.ttf              # title cards
get 'montserrat/Montserrat%5Bwght%5D.ttf' Montserrat.ttf  # card subtitles, day counters
get 'anton/Anton-Regular.ttf' Anton-Regular.ttf           # thumbnail headlines
