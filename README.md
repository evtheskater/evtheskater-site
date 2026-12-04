# evtheskater.com

The public website: link hub, live counts, videos, timeline, merch and brand partnerships. It's one static
page (`index.html`) plus images and video in `assets/` and the poll script in `api/`, hosted on SiteGround at
evtheskater.com.

This folder is its own git repository so that only the website is published. The iOS app, its backend
and `Config/Secrets.xcconfig` in the parent folder are never part of it.

## Publishing (SiteGround)

```bash
python3 upload.py --go-live   # the first time: switches uploads on and sends the whole site
python3 upload.py             # the whole site again, after a change (only changed files are sent)
python3 upload.py index.html  # just one file
python3 upload.py --dry-run   # list what would be sent, send nothing
python3 upload.py --check     # test the connection, send nothing
python3 upload.py --flush     # only empty SiteGround's page cache, send nothing
```

`upload.py` copies only the site's own files (`index.html`, `assets/`, `api/`, `counts.json`, `videos.json`,
`rinks.json`) into `public_html` over SSH, never the scripts or this README, and never deletes anything there.
Until `--go-live`, every upload (including the hourly counts) is skipped.

SiteGround's dynamic cache keeps serving the old homepage at `/` after `index.html` changes, so every upload that
sends more than the JSON files empties it afterwards (`site-tools-client` over SSH). The hourly counts upload doesn't
need to: the page fetches the JSON with `?t=<now>`, which the cache never serves. SiteGround also tells browsers to
keep static files for 180 days, so give a changed photo or clip a new file name instead of replacing it in place.

Done already: the empty site for evtheskater.com on SiteGround (Virginia), the key
`~/.ssh/evtheskater_siteground.pub` imported in Site Tools > Devs > SSH Keys Manager, and this folder's settings
(`git config --get-regexp siteground`: user and host from the key's SSH Credentials, port 18765,
`www/evtheskater.com/public_html`).

Going live:

1. `python3 upload.py --go-live`.
2. In GoDaddy's DNS for evtheskater.com, replace the two `A @` records with one `A @` record holding the site's IP
   (Site Tools dashboard). `www` already points at `@`. Keep GoDaddy's nameservers and leave the MX and TXT
   records alone: they run the Zoho email.
3. Site Tools > Devs > Cron Jobs: run the YouTube backup (below) every 15 minutes (`*/15 * * * *`):
   ```bash
   php /home/customer/www/evtheskater.com/public_html/api/youtube-count.php >> /home/customer/www/evtheskater.com/youtube-count.log 2>&1
   ```
4. Once evtheskater.com reaches SiteGround: Site Tools > Security > SSL Manager, get a Let's Encrypt certificate,
   then turn on HTTPS Enforce.
5. Check `/api/poll?id=next-video` and `/youtube-count.json` answer, and remove SiteGround's placeholder
   `public_html/Default.html`.

## YouTube backup count (`youtube-count.json`)

The exact YouTube count comes from Studio, read on the computer that runs the hourly task. So the YouTube number
keeps moving while that computer is off, a SiteGround cron job runs `api/youtube-count.php` every 15 minutes. It
asks YouTube's official Data API for the subscriber count, which YouTube rounds down to three digits (549,000), and
writes `youtube-count.json` into `public_html`. The page uses it only when it's higher than the exact count in
`counts.json`, and then labels it "YouTube's rounded count" (and the trophy shows `549,000+`). It never adds or
estimates anything.

- The API key is in `youtube-api-key.txt` in `www/evtheskater.com`, next to `public_html` (not reachable from the
  web, never in git). Make it in Google Cloud: a project with the YouTube Data API v3 enabled, then an API key
  restricted to that API. The free quota (10,000 a day) is far more than the 96 a day this uses.
- Errors (no key, key refused) go to `youtube-count.log` next to it. Run it by hand with `-v` to see what it writes.
- `youtube-count.json` is made on the server only; it isn't in this folder or uploaded from here.

`CNAME` and `.nojekyll` are left over from GitHub Pages and aren't uploaded.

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

which rewrites `counts.json`, uploads it and `videos.json` to SiteGround (through `upload.py`) and commits
it. The script refuses values that aren't whole numbers or that fall more than 10% at once. Add `--no-push`
to try it without uploading or committing.

The commits are also pushed to GitHub as a history, with a deploy key that only has access to this
repository (`git config core.sshCommand`). The site doesn't depend on that push.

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

## Videos page (`videos.json`)

The Videos page shows the newest upload, the biggest Shorts, and the videos sorted into categories (Lake & wild
ice, Tutorials, Levels & sprays, ...). It reads `videos.json`. The hourly task runs

```bash
python3 update-videos.py
```

which reads YouTube's public feed (the 15 newest uploads, with exact views), makes them the "latest", files any
new upload into the first category whose title rule matches (`CATEGORIES` in the script), and refreshes view
counts. `update-counts.py` uploads `videos.json` along with the counts.

## Poll

The "What should I film next?" poll on Home sends votes to `api/poll.php` on SiteGround (`/api/poll` and
`/api/vote`, through `api/.htaccess`). One vote per person: a voter is a salted hash of their IP address, never the
address itself. The votes (SQLite) and the salt are kept in `poll-data/`, next to `public_html`, where the web
can't reach them; the script creates both on its first request.

- The option keys in `POLLS` at the top of `api/poll.php` must match the buttons' `data-opt` in `index.html`.
  For a new poll, add a key there and change `data-poll`, the question and the buttons to match.
- Setting `POLL_API` in `index.html` to `''` closes the poll ("Voting opens soon").
- The local preview has no PHP, so it uses the test server in `../poll`, which gives the same answers:
  `../backend/node_modules/.bin/wrangler dev --local --port 8787` from that folder.

## Clips (`assets/video/clips`)

The "Out on the ice" shelf on Home plays short silent clips: `NAME.mp4` (540×960 H.264, about 1 MB for 6 s)
plus `NAME.jpg` (the poster shown before it loads). Each clip is one `<figure class="clip">` in `index.html`.
A clip only downloads when it scrolls near the screen, plays while it is mostly in view, and pauses when it
leaves. Strip location and camera data from anything added here (`exiftool -all= --icc_profile:all FILE`).

## Preview locally

```bash
python3 -m http.server 8766
```

then open http://localhost:8766 (the poll's test server only answers pages on port 8766).
