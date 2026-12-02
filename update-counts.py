#!/usr/bin/env python3
"""Save the site's live follower counts to counts.json and push them to GitHub, which republishes the site.

Usage:
    python3 update-counts.py --youtube 547123 --tiktok 113772 --instagram 66671
    python3 update-counts.py --tiktok 113800 --no-push      # write only, for testing

Any count left out keeps its previous value. A count that isn't a whole number, or that falls more than
10% below the previous value (almost always a misread page, not a real drop), is refused, so a bad read
never reaches the site. Nothing is committed when the numbers haven't changed.
"""
import argparse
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
    ap.add_argument("--no-push", action="store_true", help="write counts.json but don't commit or push")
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
    if all(new[k] == prev.get(k) for k in KEYS):
        print("no change:", ", ".join(f"{k} {new[k]}" for k in KEYS))
    else:
        out = {"updated": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), **new}
        FILE.write_text(json.dumps(out, indent=2) + "\n")
        print("wrote", ", ".join(f"{k} {new[k]}" for k in KEYS))
        if not args.no_push:
            git("add", "counts.json")
            git("commit", "-q", "-m", "Update live counts", "-m", "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>")

    if not args.no_push:
        # Always push, so a commit left behind by an earlier failed push still goes out.
        git("push", "-q", "-u", "origin", "main")
        print("pushed")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
