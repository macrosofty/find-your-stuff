# Roadmap — Find Your Stuff

Status as of 2026-05-22. Newest at the top.

## Done

- [x] Project scaffolded from the Macrosofty template.
- [x] Stack picked: **PySide6 (Qt6)**, KIO used opportunistically when the host
      has it (copy dialogs / trash), Qt + stdlib fallback otherwise. Portable
      AppImage that runs on any desktop; reuses AppHelperThingy's
      python-build-standalone bundling.
- [x] **Scan engine** (`find_your_stuff/engine/`): source detection
      (`sources.py`, root-free via `/proc/mounts` + `/sys`), heuristic category
      scan (`scan.py` + `categories.py`) that finds user profiles, prunes the
      OS folders, counts by type, and records the familiar folders. Tested.
- [x] **CLI** (`find-your-stuff scan <path>`, `sources`, `--version`) — the
      engine, headless and scriptable, no Qt needed.
- [x] **GUI** (`find_your_stuff/gui/`): pick a source → watch it look → see what
      turned up → copy it over → done. Scan and copy each run on a cancellable
      worker thread.
- [x] **Copy engine** (`copy.py` + `destinations.py`): merge each found folder
      into the matching XDG folder in your home; skip look-alikes, keep
      differing files alongside under a "(from old drive)" name; honest tally.
      Read-only on the source. Tested. `find-your-stuff copy <path> [--dry-run]`.
- [x] **Bookmark engine** (`browsers.py`): read-only probe of Firefox
      (`places.sqlite`; sqlite imported lazily so it degrades to a no-op when
      absent) + Chrome/Edge/Chromium (`Bookmarks` JSON), dedup by URL, Netscape
      HTML export. Tested (Chrome path; Firefox cases skip without sqlite).
      `find-your-stuff bookmarks <path>`.
- [x] **AppImage build machinery** (`scripts/build-appimage.sh`,
      `packaging/AppRun` + `find-your-stuff.desktop`, reproducible
      `packaging/make-icons.py` → `branding/icons/`). Bundled-Python + PySide6
      layout; emits `FindYourStuff-x86_64.AppImage` + `SHA256SUMS`. Built and
      smoke-tested end-to-end on Ubuntu 24.04 (a non-KDE host): the 201 MB
      AppImage runs the CLI (`scan`/`sources`/`bookmarks`) and loads Qt offscreen
      from its bundled python-build-standalone runtime.

## Scope — what this project folds together

Two threads from the wider Macrosofty plan, in one tool. See
[`docs/concept.md`](docs/concept.md) for the full write-up.

- **Find your stuff** — the drive-import flow (primary).
- **Document import** — open old office files in LibreOffice (folded in).

## Tier 1 — minimum shippable

The full headline promise: plug in the old drive, find your stuff, copy it over
— bookmarks included. Ships when every box below is ticked.

- [x] Pick a source — list plugged-in drives, browse to a folder, honest no-op
      when nothing's attached.
- [x] Scan & preview — count documents / photos / music / videos and the
      familiar folders, read-only on the source.
- [x] Copy safely — copy the chosen folders into the matching folders in your
      home (XDG dirs); never overwrite (skip look-alikes, keep differing files
      alongside), progress, and an honest end report. We do the copy ourselves
      (merge semantics + this collision behaviour need full control); KIO, when
      present, opens the result afterwards (`kio.py`).
- [x] Bookmark migration — Firefox (`places.sqlite`), Chrome/Edge/Chromium
      (`Bookmarks` JSON) → a Netscape **HTML** export every browser can import.
      (Pushing straight into a running browser's profile → Tier 2.)
- [ ] Package — **built and smoke-tested**: `scripts/build-appimage.sh` ran
      end-to-end on Ubuntu 24.04 (a non-KDE host) → `FindYourStuff-x86_64.AppImage`
      (201 MB) + `SHA256SUMS`; CLI (`scan`/`sources`/`bookmarks`) and offscreen Qt
      both verified from the bundled runtime. Remaining: publish to
      `macrosofty/find-your-stuff-releases`, then flip the
      `config/satellites.toml` entry to `enabled = true`.

## Tier 2 — make it actually nice

> Quality-of-life and polish. The features that move it from "works"
> to "people want to use it."

- [ ] Choose what to copy — checkboxes per category and per folder before the copy.
- [ ] Bookmarks straight into the installed browser's profile (not just HTML export).
- [ ] **#12 Document import** — drag a folder of `.docx`/`.pptx`/`.xlsx` → open
      in LibreOffice with a plain-English compatibility note.
- [ ] Skip-what-you've-already-got — don't recopy files already in your home.
- [ ] Remember the last source; resume an interrupted copy.
- [ ] Branded icon + `.desktop` polish for the launcher.

## Tier 3 — stretch

> Things you'd love to ship but that are not on the critical path.

- [ ] Other layouts — a Linux `home/` backup, a Mac drive.
- [ ] Email / contacts / calendar export where a profile holds them.

## New ideas (brainstorm)

> Loose pile. Not committed; pull what feels right next session.

- A "what's this drive?" summary card before scanning (label, size, free space).
- Sticky-notes / wallpaper grab from a profile.

## Won't do

> The deliberate-no list. Worth writing down so the same proposals
> don't keep coming back.

- Telemetry / accounts / cloud sync. Local-first, period.
- An indexing daemon. We scan on demand and forget; nothing runs in the background.
- Writing to the source drive. We only ever read it.
- Naming the rival anywhere in user-facing copy.
