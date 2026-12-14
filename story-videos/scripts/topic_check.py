#!/usr/bin/env python3
# SPDX-License-Identifier: MIT. Copyright (c) 2026 Sai Akash Neela. https://github.com/SaiAkashNeela/cartoon-short-skill
"""Stop a repeated topic BEFORE anything is spent.

    python3 -I topic_check.py /tmp/INDEX.md "cash under mattress" "keep cash at home" ...

Give the topic's key words (2-4 phrases: the main noun, synonyms). Every row of backups/INDEX.md (the full list of
every video the channel has published, old ones included) is checked; a row matches when ALL the words of one phrase
appear in its title. Exit 1 and print the matching rows if the topic was done before: pick another topic.
"""
import re, sys

STOP = {"a", "an", "the", "you", "your", "if", "what", "happens", "happen", "would", "do", "does", "to", "of", "in",
        "on", "for", "and", "or", "is", "are", "it", "day", "every", "never", "stop", "too", "much"}


def words(s):
    return {w for w in re.findall(r"[a-z0-9]+", s.lower()) if w not in STOP}


def stem(w):
    return w[:-1] if len(w) > 3 and w.endswith("s") else w


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    rows = [l for l in open(sys.argv[1], encoding="utf-8") if l.startswith("| 20")]
    hits = []
    for phrase in sys.argv[2:]:
        need = {stem(w) for w in words(phrase)}
        if not need:
            continue
        for r in rows:
            title = r.split("|")[3] if r.count("|") > 4 else r
            if need <= {stem(w) for w in words(title)}:
                hits.append((phrase, r.strip()))
    print(f"checked {len(rows)} published videos")
    if hits:
        print("ALREADY DONE (pick another topic):")
        for p, r in hits:
            print(f"  [{p}] {r}")
        sys.exit(1)
    print("OK: not done before")


if __name__ == "__main__":
    main()
