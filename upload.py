#!/usr/bin/env python3
"""Upload the website to SiteGround over SSH, with rsync.

Usage:
    python3 upload.py --go-live                # first publish: switch uploads on and send the whole site
    python3 upload.py                          # the whole site again (after a change)
    python3 upload.py index.html               # only these files or folders
    python3 upload.py --dry-run                # list what would be sent, send nothing
    python3 upload.py --check                  # test the connection, send nothing

Only what's in SITE is ever sent: never README.md, the scripts, or .git. Nothing on SiteGround is deleted.
Uploads stay off until --go-live; before that only --check and --dry-run reach the server.

Where it goes is set in this folder's own git settings (they stay on this computer, never committed):
    git config siteground.ssh  USER@HOST     # Site Tools > Devs > SSH Keys Manager > key menu > SSH Credentials
    git config siteground.port 18765
    git config siteground.dir  www/evtheskater.com/public_html
    git config siteground.live true          # set by --go-live
It logs in with the key ~/.ssh/evtheskater_siteground.
"""
import argparse
import pathlib
import shlex
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
SITE = ["index.html", "assets", "api", "counts.json", "videos.json", "rinks.json"]
KEY = pathlib.Path.home() / ".ssh" / "evtheskater_siteground"


def setting(name: str) -> str:
    r = subprocess.run(["git", "-C", str(HERE), "config", "--get", f"siteground.{name}"], capture_output=True, text=True)
    return r.stdout.strip()


def target():
    """(user@host, port, dir) or None when SiteGround isn't set up yet."""
    ssh = setting("ssh")
    if not ssh:
        return None
    return ssh, setting("port") or "18765", setting("dir") or "www/evtheskater.com/public_html"


def ssh_cmd(port: str) -> list:
    return ["ssh", "-p", port, "-i", str(KEY), "-o", "IdentitiesOnly=yes", "-o", "StrictHostKeyChecking=accept-new",
            "-o", "ConnectTimeout=20", "-o", "BatchMode=yes"]


def check() -> int:
    t = target()
    if t is None:
        print("SiteGround isn't set up yet (git config siteground.ssh is empty)")
        return 1
    ssh, port, dest = t
    probe = f"cd {shlex.quote(dest)} && echo \"folder ok: $(pwd)\" && command -v rsync >/dev/null && echo 'rsync ok'"
    r = subprocess.run([*ssh_cmd(port), ssh, probe])
    print("connection ok" if r.returncode == 0 else f"connection failed (exit {r.returncode})")
    print("uploads are", "ON" if setting("live") == "true" else "off (python3 upload.py --go-live switches them on)")
    return r.returncode


def upload(items, dry_run=False) -> int:
    t = target()
    if t is None:
        print("SiteGround isn't set up yet (git config siteground.ssh is empty), nothing uploaded")
        return 0
    if not dry_run and setting("live") != "true":
        print("uploads to SiteGround are off until the site goes live (python3 upload.py --go-live), nothing uploaded")
        return 0
    ssh, port, dest = t
    for item in items:
        if item not in SITE:
            print(f"refusing {item}: only {', '.join(SITE)} are part of the site", file=sys.stderr)
            return 2
    items = [i for i in items if (HERE / i).exists()]
    if not items:
        print("nothing to upload")
        return 0
    # -r folders, -l links, -t times (so unchanged files are skipped next time), -p the 644/755 permissions
    cmd = ["rsync", "-rltp", "--exclude", ".DS_Store", "-e", shlex.join(ssh_cmd(port)), *items, f"{ssh}:{dest}/"]
    if dry_run:
        cmd[1:1] = ["--dry-run", "-v"]
    r = subprocess.run(cmd, cwd=HERE)
    if r.returncode == 0:
        print("dry run, nothing sent" if dry_run else "uploaded to SiteGround: " + ", ".join(items))
    else:
        print(f"upload to SiteGround failed (rsync exit {r.returncode})", file=sys.stderr)
    return r.returncode


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("items", nargs="*", help="files or folders from SITE (default: all of them)")
    ap.add_argument("--dry-run", action="store_true", help="list what would be sent, send nothing")
    ap.add_argument("--check", action="store_true", help="test the connection, send nothing")
    ap.add_argument("--go-live", action="store_true", help="switch uploads on, then send the whole site")
    args = ap.parse_args()
    if args.check:
        return check()
    if args.go_live:
        if target() is None:
            print("SiteGround isn't set up yet (git config siteground.ssh is empty)")
            return 1
        subprocess.run(["git", "-C", str(HERE), "config", "siteground.live", "true"], check=True)
        print("uploads to SiteGround are now on")
    return upload(args.items or SITE, args.dry_run)


if __name__ == "__main__":
    sys.exit(main())
