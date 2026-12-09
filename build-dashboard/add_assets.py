#!/usr/bin/env python3
"""Batch-add images to the social-asset-library repo and update manifest.json.

How it works (plain version):
  1. You drop image files into an "inbox" folder, inside the right brand/category
     sub-folder, e.g.  inbox/por/software-screenshots/rental-dashboard-overview.png
  2. This script moves each file into the repo's assets/{brand}/{category}/ folder,
     tidies the file name, and adds a matching entry to manifest.json.

It never overwrites an existing file and never deletes anything except the inbox
copy of a file it has successfully moved. Use --dry-run to preview.

Only needs Python 3 (no extra installs).

Examples:
  python3 add_assets.py --init --inbox ~/social-asset-inbox
  python3 add_assets.py --inbox ~/social-asset-inbox --repo ~/social-asset-library --dry-run
  python3 add_assets.py --inbox ~/social-asset-inbox --repo ~/social-asset-library \
      --source magnific --rights generated-internal --tags "mobile,2026"
  python3 add_assets.py --check --repo ~/social-asset-library
"""
import argparse
import datetime
import json
import os
import re
import shutil
import sys
from pathlib import Path

BRANDS = ("por", "r360")
CATEGORIES = (
    "software-screenshots",
    "equipment",
    "vehicles",
    "people",
    "backgrounds",
    "logos-badges",
    "icons",
)
SOURCES = ("magnific", "chatgpt", "other")
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".svg", ".gif"}
REQUIRED_FIELDS = ("id", "brand", "category", "path", "tags", "source_tool", "usage_rights", "date_added")


def slugify(stem):
    s = stem.lower().strip()
    s = re.sub(r"[\s_]+", "-", s)
    s = re.sub(r"[^a-z0-9-]", "", s)
    s = re.sub(r"-{2,}", "-", s).strip("-")
    return s


def tags_from_stem(slug, category, extra):
    words = [w for w in slug.split("-") if w and not w.isdigit() and len(w) > 1]
    tags = []
    for t in words + [category] + extra:
        t = t.strip().lower()
        if t and t not in tags:
            tags.append(t)
    return tags


def load_manifest(repo):
    mpath = repo / "manifest.json"
    if not mpath.is_file():
        sys.exit(f"Can't find {mpath}. Is --repo pointing at the social-asset-library folder?")
    try:
        data = json.loads(mpath.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        sys.exit(f"manifest.json isn't valid JSON ({e}). Fix it before adding assets.")
    if not isinstance(data, dict) or not isinstance(data.get("assets"), list):
        sys.exit('manifest.json must look like {"assets": [ ... ]}.')
    return mpath, data


def write_manifest(mpath, data):
    tmp = mpath.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, mpath)


def cmd_init(inbox):
    for brand in BRANDS:
        for cat in CATEGORIES:
            (inbox / brand / cat).mkdir(parents=True, exist_ok=True)
    print(f"Inbox ready at {inbox}")
    print("Drop images into the matching brand/category folders, then run the script again with --repo.")


def cmd_check(repo):
    mpath, data = load_manifest(repo)
    problems = 0
    seen_ids, seen_paths = set(), set()
    for i, a in enumerate(data["assets"], 1):
        label = a.get("id", f"entry #{i}")
        for f in REQUIRED_FIELDS:
            if f not in a:
                print(f"PROBLEM  {label}: missing field '{f}'"); problems += 1
        if a.get("id") in seen_ids:
            print(f"PROBLEM  {label}: duplicate id"); problems += 1
        seen_ids.add(a.get("id"))
        if a.get("path") in seen_paths:
            print(f"PROBLEM  {label}: duplicate path"); problems += 1
        seen_paths.add(a.get("path"))
        if a.get("brand") not in BRANDS:
            print(f"PROBLEM  {label}: brand should be one of {BRANDS}"); problems += 1
        if a.get("category") not in CATEGORIES:
            print(f"PROBLEM  {label}: unknown category '{a.get('category')}'"); problems += 1
        p = a.get("path")
        if p and not (repo / p).is_file():
            print(f"PROBLEM  {label}: file not found at {p}"); problems += 1
    on_disk = set()
    for brand in BRANDS:
        for cat in CATEGORIES:
            d = repo / "assets" / brand / cat
            if d.is_dir():
                for f in d.iterdir():
                    if f.is_file() and not f.name.startswith("."):
                        on_disk.add(f"assets/{brand}/{cat}/{f.name}")
    for p in sorted(on_disk - seen_paths):
        print(f"NOTE     {p} is in the repo but has no manifest entry (Claude won't find it by tag)")
        problems += 1
    print(f"Checked {len(data['assets'])} manifest entries: " + ("all good." if not problems else f"{problems} thing(s) to look at."))
    return 0 if not problems else 1


def cmd_add(inbox, repo, source, rights, extra_tags, dry):
    if not inbox.is_dir():
        sys.exit(f"Inbox folder {inbox} doesn't exist. Run with --init first.")
    mpath, data = load_manifest(repo)
    assets = data["assets"]
    used_ids = {a.get("id") for a in assets}
    used_paths = {a.get("path") for a in assets}
    today = datetime.date.today().isoformat()
    added = skipped = 0

    for brand in BRANDS:
        for cat in CATEGORIES:
            folder = inbox / brand / cat
            if not folder.is_dir():
                continue
            for src in sorted(folder.iterdir()):
                if src.name.startswith(".") or src.is_dir():
                    continue
                if src.suffix.lower() not in IMAGE_EXTS:
                    print(f"SKIP  {src}  (not an image type I know: {sorted(IMAGE_EXTS)})")
                    skipped += 1
                    continue
                slug = slugify(src.stem)
                if not slug:
                    print(f"SKIP  {src}  (file name has no usable letters or numbers)")
                    skipped += 1
                    continue
                new_name = slug + src.suffix.lower()
                rel = f"assets/{brand}/{cat}/{new_name}"
                dest = repo / rel
                if dest.exists() or rel in used_paths:
                    print(f"SKIP  {src}  (already exists in the repo as {rel} — rename it to add as a new asset)")
                    skipped += 1
                    continue
                base_id = f"{brand}-{slug}"[:48].rstrip("-")
                new_id, n = base_id, 2
                while new_id in used_ids:
                    new_id = f"{base_id}-{n}"
                    n += 1
                entry = {
                    "id": new_id,
                    "brand": brand,
                    "category": cat,
                    "path": rel,
                    "tags": tags_from_stem(slug, cat, extra_tags),
                    "source_tool": source,
                    "usage_rights": rights,
                    "date_added": today,
                }
                print(f"{'WOULD ADD' if dry else 'ADD'}  {src.name}  ->  {rel}   tags={entry['tags']}")
                if not dry:
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    shutil.move(str(src), str(dest))
                assets.append(entry)
                used_ids.add(new_id)
                used_paths.add(rel)
                added += 1

    # Anything sitting loose in the inbox (not in a brand/category folder) is easy to miss.
    for stray in sorted(inbox.iterdir()):
        if stray.is_file() and not stray.name.startswith("."):
            print(f"NOTE  {stray.name} is loose in the inbox. Move it into a brand/category folder (e.g. por/equipment).")

    if added and not dry:
        write_manifest(mpath, data)
    verb = "would be added" if dry else "added"
    print(f"\nDone: {added} {verb}, {skipped} skipped." + (" (Dry run — nothing was changed.)" if dry else ""))
    if added and not dry:
        print("Next: open the repo folder, then run:  git add -A && git commit -m \"Add assets\" && git push")


def main():
    ap = argparse.ArgumentParser(description="Batch-add images to social-asset-library and update manifest.json.")
    ap.add_argument("--inbox", type=Path, help="Folder you drop images into (organised as brand/category/file)")
    ap.add_argument("--repo", type=Path, help="Path to your local social-asset-library folder")
    ap.add_argument("--init", action="store_true", help="Create the empty inbox folders and exit")
    ap.add_argument("--check", action="store_true", help="Check manifest.json against the files in the repo and exit")
    ap.add_argument("--dry-run", action="store_true", help="Show what would happen without changing anything")
    ap.add_argument("--source", choices=SOURCES, default="other", help="Where the images came from (default: other)")
    ap.add_argument("--rights", default="generated-internal", help="Short usage-rights note (default: generated-internal)")
    ap.add_argument("--tags", default="", help="Extra comma-separated tags to add to every file in this batch")
    args = ap.parse_args()

    if args.init:
        if not args.inbox:
            sys.exit("--init needs --inbox <folder>")
        cmd_init(args.inbox.expanduser())
        return
    if args.check:
        if not args.repo:
            sys.exit("--check needs --repo <folder>")
        sys.exit(cmd_check(args.repo.expanduser()))
    if not (args.inbox and args.repo):
        ap.error("need both --inbox and --repo (or use --init / --check)")
    extra = [t for t in (x.strip() for x in args.tags.split(",")) if t]
    cmd_add(args.inbox.expanduser(), args.repo.expanduser(), args.source, args.rights, extra, args.dry_run)


if __name__ == "__main__":
    main()
