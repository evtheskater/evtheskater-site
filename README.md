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

## Preview locally

```bash
python3 -m http.server 8765
```

then open http://localhost:8765.
