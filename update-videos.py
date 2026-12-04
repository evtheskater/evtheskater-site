#!/usr/bin/env python3
"""Refresh videos.json, which feeds the Videos page: the newest uploads and the videos sorted by category.

Usage:
    python3 update-videos.py              # refresh from YouTube's public feed
    python3 update-videos.py --dry-run    # show what would change, write nothing

YouTube's public feed (no key needed) lists the 15 newest uploads with exact view counts and upload times.
They become "latest". An upload not seen before is also filed into the first category whose rule matches its
title (rules below), and view counts of listed videos that are still in the feed are refreshed. Each category
keeps its 9 most-viewed Shorts plus its long videos. The script only writes; update-counts.py commits the file.
"""
import argparse
import datetime
import json
import pathlib
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET

HERE = pathlib.Path(__file__).resolve().parent
FILE = HERE / "videos.json"
CHANNEL = "UCFZ7tUfV-BXWeS7BLTthi_A"
FEED = f"https://www.youtube.com/feeds/videos.xml?channel_id={CHANNEL}"
NS = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015", "media": "http://search.yahoo.com/mrss/"}
KEEP = 9

# key, name on the page, title rule. A video goes in the first category that matches.
CATEGORIES = [
    ("lake", "Lake & wild ice", r"lake|frozen|wild ice|hudson|canal|river|pond|longest ice rink|thin ice|ice skating trail"),
    ("challenges", "Challenges", r"\bwho(se)? (can|will|was)\b|knock|which (dive|slide|moonwalk|stop)|how long (does|until|will)|challenge|rating|\brate\b|\btest\b|out-skate|crocs|can an ice skate|deadly|every surface|lunch break|land the trick|oldest skates|real or fake|\bvs\b"),
    ("levels", "Levels & sprays", r"level|spray"),
    ("types", "Types of skaters", r"types? of|annoying|which type|which skater|what %|stereotypes"),
    ("tutorials", "Tutorials", r"how to|learn|tips?\b|beginner|guide|mistake|safely|never do|must not|myths|what not|must know|can.t do|ways you can stop|look smoother|tricks|stops to try|tutorial|skills|hardest stops|rarest stops|crazy stops|creative|newbies|nonchalant skater|can.t skate|questions"),
    ("hockey", "Hockey vs figure", r"hockey|figure skater|freestyler"),
    ("fails", "Fails & falls", r"fail|fell|fall|crash|dive|slide"),
    ("nyc", "NYC & rinks", r"nyc|wollman|rink|meetup|halloween|bryant|subway|central park|rollerblad|times square"),
]
NAMES = dict((k, n) for k, n, _ in CATEGORIES) | {"long": "Long videos"}


def clean(title):
    title = re.sub(r"\s#\S+", "", title)                      # hashtags
    title = re.sub(r"[​-‏⁠﻿￼]", "", title)  # invisible characters
    return re.sub(r"\s+", " ", title).strip()


def category(title):
    for key, _, rule in CATEGORIES:
        if re.search(rule, title, re.I):
            return key
    return None


def read_feed():
    req = urllib.request.Request(FEED, headers={"User-Agent": "Mozilla/5.0 (evtheskater.com videos updater)"})
    root = ET.fromstring(urllib.request.urlopen(req, timeout=20).read())
    out = []
    for e in root.findall("a:entry", NS):
        stats = e.find("media:group/media:community/media:statistics", NS)
        out.append({
            "id": e.find("yt:videoId", NS).text,
            "title": clean(e.find("a:title", NS).text or ""),
            "views": int(stats.get("views")) if stats is not None and stats.get("views", "").isdigit() else None,
            "published": e.find("a:published", NS).text,
            "long": "/shorts/" not in (e.find("a:link", NS).get("href") or ""),
        })
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    data = json.loads(FILE.read_text())
    try:
        feed = read_feed()
    except Exception as e:  # offline or YouTube hiccup: keep what's there
        print("feed unavailable:", e, file=sys.stderr)
        return 1
    if not feed:
        print("feed was empty, nothing changed", file=sys.stderr)
        return 1

    known = {v["id"] for c in data["categories"] for v in c["videos"]} | set(data.get("seen", []))
    by_id = {v["id"]: v for v in feed}
    added = []
    for c in data["categories"]:
        for v in c["videos"]:
            f = by_id.get(v["id"])
            if f and f["views"] is not None:
                v["views"] = f["views"]
    for v in feed:
        if v["id"] in known:
            continue
        key = "long" if v["long"] else category(v["title"])
        if key:
            cat = next((c for c in data["categories"] if c["key"] == key), None)
            if cat:
                cat["videos"].append({"id": v["id"], "title": v["title"], "views": v["views"] or 0, "long": v["long"]})
                cat["count"] += 1
        added.append(v["title"])
    for c in data["categories"]:
        shorts = sorted((v for v in c["videos"] if not v["long"]), key=lambda v: -v["views"])[:KEEP]
        longs = [v for v in c["videos"] if v["long"]]
        c["videos"] = shorts + longs
    data["seen"] = sorted(set(data.get("seen", [])) | {v["id"] for v in feed})
    data["latest"] = feed[:4]
    data["updated"] = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    print("latest:", feed[0]["title"], f"({feed[0]['views']:,} views)" if feed[0]["views"] is not None else "")
    if added:
        print("new uploads filed:", "; ".join(added))
    if not args.dry_run:
        FILE.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n")
        print("wrote videos.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
