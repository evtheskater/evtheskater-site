# evtheskater.com

The public website: link hub, live counts, timeline, merch and brand partnerships. It's one static page
(`index.html`) plus images and video in `assets/`, served by GitHub Pages at evtheskater.com (`CNAME`).

This folder is its own git repository so that only the website is published. The iOS app, its backend
and `Config/Secrets.xcconfig` in the parent folder are never part of it.

## Live counts

The page reads `counts.json` on load and every minute after, and rolls the numbers when they change:

```json
{ "updated": "2026-12-02T16:36:27Z", "youtube": 547123, "tiktok": 113772, "instagram": 66671 }
```

A count set to `null` falls back to the rounded number written in `index.html` (YouTube shows a
"rounded count" label then).

An hourly Claude scheduled task reads the exact numbers (YouTube Studio, the TikTok profile, the
Instagram profile) and runs:

```bash
python3 update-counts.py --youtube 547123 --tiktok 113772 --instagram 66671
```

which rewrites `counts.json`, commits it and pushes it; GitHub Pages republishes in about a minute.
The script refuses values that aren't whole numbers or that fall more than 10% at once, and does
nothing when the numbers haven't changed. Add `--no-push` to try it without publishing.

Pushes use a deploy key that only has access to this repository (`git config core.sshCommand`).

## Rink map (`rinks.json`)

The Map page reads `rinks.json`. To add a place, copy one of the entries in `places` and change it:

```json
{
  "name": "Rockefeller Center Rink",
  "where": "Rockefeller Center",
  "city": "New York City",
  "country": "United States",
  "lat": 40.7587,
  "lon": -73.9787,
  "when": "Dec 2025",
  "note": "One line about skating there.",
  "video": "https://www.youtube.com/shorts/VIDEO_ID"
}
```

- `lat` / `lon`: in Google Maps, right-click the rink and click the numbers at the top of the menu to copy them.
  The first number is `lat`, the second is `lon`. Leave both out and the place is listed but gets no pin.
- Places with the same `city` share one pin. `where`, `when`, `note` and `video` can be left empty.
- A country listed in `countries` lights up on the map even before it has places. `code` is the two-letter
  country code used for its flag (US, CA, DE, ...).

The map outlines come from Natural Earth (via the `world-atlas` package on jsDelivr), loaded when someone opens
the Map page.

## Learn to skate

The tutorials are the `FIRST` and `LEVELS` lists in the script in `index.html`: YouTube video id, title, length
and view count. Thumbnails and the player load from YouTube. Ticked-off lessons are saved in the visitor's own
browser only.

## Clips (`assets/video/clips`)

The "Out on the ice" shelf on Home plays short silent clips: `NAME.mp4` (540×960 H.264, about 1 MB for 6 s)
plus `NAME.jpg` (the poster shown before it loads). Each clip is one `<figure class="clip">` in `index.html`.
A clip only downloads when it scrolls near the screen, plays while it is mostly in view, and pauses when it
leaves. Strip location and camera data from anything added here (`exiftool -all= --icc_profile:all FILE`).

## Preview locally

```bash
python3 -m http.server 8765
```

then open http://localhost:8765.
