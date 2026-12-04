#!/usr/bin/env python3
"""Save the site's live follower counts to counts.json, upload it (and videos.json) to the site on SiteGround,
and keep a history of them in git.

Usage:
    python3 update-counts.py --youtube 547123 --tiktok 113772 --instagram 66671
    python3 update-counts.py --tiktok 113800 --no-push      # write only, for testing

The upload goes through upload.py and does nothing until SiteGround is set up there (git config siteground.ssh).

Any count left out keeps its previous value. A count that isn't a whole number, or that falls more than
10% below the previous value (almost always a misread page, not a real drop), is refused, so a bad read
never reaches the site. Nothing is committed when the numbers haven't changed.
"""
import argparse
import importlib.util
import datetime
import json
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
FILE = HERE / "counts.json"
KEYS = ("youtube", "tiktok", "instagram")
MAX_DROP = 0.10


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for k in KEYS:
        ap.add_argument(f"--{k}", type=str, help=f"exact {k} count")
    ap.add_argument("--no-push", action="store_true", help="write counts.json but don't upload, commit or push")
    args = ap.parse_args()

    prev = json.loads(FILE.read_text()) if FILE.exists() else {}
    new = {k: prev.get(k) for k in KEYS}
    problems = []
    for k in KEYS:
        raw = getattr(args, k)
        if raw is None:
            continue
        digits = raw.replace(",", "").strip()
        if not digits.isdigit():
            problems.append(f"{k}: '{raw}' is not a whole number")
            continue
        n = int(digits)
        old = prev.get(k)
        if isinstance(old, int) and old > 0 and n < old * (1 - MAX_DROP):
            problems.append(f"{k}: {n:,} is more than {MAX_DROP:.0%} below the last value {old:,}, refusing it")
            continue
        new[k] = n

    for p in problems:
        print("skipped", p, file=sys.stderr)

    git = lambda *a: subprocess.run(["git", "-C", str(HERE), *a], check=True)
    quiet = lambda *a: subprocess.run(["git", "-C", str(HERE), *a], capture_output=True).returncode
    files = []
    if all(new[k] == prev.get(k) for k in KEYS):
        print("no change:", ", ".join(f"{k} {new[k]}" for k in KEYS))
    else:
        out = {"updated": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), **new}
        FILE.write_text(json.dumps(out, indent=2) + "\n")
        print("wrote", ", ".join(f"{k} {new[k]}" for k in KEYS))
        files.append("counts.json")
    # videos.json (written by update-videos.py) rides along, but only once it is part of the published site
    if quiet("ls-files", "--error-unmatch", "videos.json") == 0 and quiet("diff", "--quiet", "videos.json") != 0:
        files.append("videos.json")
    if files and not args.no_push:
        git("add", *files)
        git("commit", "-q", "-m", "Update live counts" if files == ["counts.json"] else "Update live counts and latest videos",
            "-m", "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>")

    if args.no_push:
        return 1 if problems else 0

    # Upload every time (two small files), so one that failed earlier still reaches the site.
    spec = importlib.util.spec_from_file_location("upload", HERE / "upload.py")
    up = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(up)
    failed = up.upload(["counts.json", "videos.json"]) != 0

    # The git history also goes to GitHub, but the site doesn't depend on it, so a failed push is only reported.
    r = subprocess.run(["git", "-C", str(HERE), "push", "-q", "-u", "origin", "main"], capture_output=True, text=True)
    if r.returncode == 0:
        print("pushed to GitHub")
    else:
        lines = r.stderr.strip().splitlines()
        print("GitHub push failed:", lines[0] if lines else f"exit {r.returncode}")
    return 1 if problems or failed else 0


if __name__ == "__main__":
    sys.exit(main())
