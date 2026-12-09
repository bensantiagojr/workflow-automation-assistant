# Social System Build Tracker

A one-page checklist that tracks the remaining setup work for the Point of Rental + Record360
social content system. It does **not** build posts or touch Claude Design.

## Open it

Double-click `index.html` (it opens in your browser). Nothing to install, no server.

Prefer a local address? From this folder run:

```bash
python3 -m http.server 8000
```

That starts a tiny web server on your computer; then visit http://localhost:8000. Press Ctrl+C in the terminal to stop it.

Your checkmarks, decisions and notes are saved in your browser. Use **Save progress to file** for a backup.

## Batch-add assets (`add_assets.py`)

Files images into the `social-asset-library` repo and writes the `manifest.json` entries for you.
Needs only Python 3. Every step is also shown, with plain-language explanations, on checklist item 3.

```bash
python3 add_assets.py --init --inbox ~/social-asset-inbox          # one time: make the drop-in folders
python3 add_assets.py --inbox ~/social-asset-inbox --repo ~/social-asset-library --source magnific --dry-run
python3 add_assets.py --inbox ~/social-asset-inbox --repo ~/social-asset-library --source magnific
python3 add_assets.py --check --repo ~/social-asset-library        # sanity-check manifest vs files
```

Safe by design: it never overwrites an existing file, `--dry-run` changes nothing, and it only moves
files out of the inbox after validating `manifest.json`.
