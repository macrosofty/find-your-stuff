# Find Your Stuff

Plug in the drive from your old machine and this finds your documents, photos, music and browser bookmarks, and offers to copy them over.

A Macrosofty satellite project. Local-first, no telemetry, no
accounts. Apache-2.0.

## Status

Early days, but the whole spine works: find, copy, bookmarks.

- **Works now:** detects plugged-in drives; scans for documents, photos,
  music and videos (read-only); copies the found folders into the matching
  folders in your home (never overwriting); and exports Firefox / Chrome /
  Edge bookmarks to an HTML file your new browser can import. Usable from a
  window or the command line.
- **Next:** packaging it as an AppImage. See [`ROADMAP.md`](./ROADMAP.md).

## What it does

Point it at the drive from your old machine. It looks through the user
folders — Documents, Desktop, Pictures, Downloads, Music, Videos — counts
what's there, and offers to copy it into the matching folders in your home.
It also finds your browser bookmarks and exports them to a file your new
browser can import. It only ever reads the old drive; nothing over there
changes. No background indexer, no daemon: it looks when you ask and forgets
afterwards.

## Run from source

```sh
python3 -m venv .venv && . .venv/bin/activate
pip install -e .

find-your-stuff                 # open the window
find-your-stuff sources         # list drives worth scanning
find-your-stuff scan   /run/media/you/OLD-DRIVE             # report what's there
find-your-stuff copy   /run/media/you/OLD-DRIVE --dry-run   # show the copy plan
find-your-stuff bookmarks /run/media/you/OLD-DRIVE          # export bookmarks to HTML
```

The window needs PySide6 (pulled in by `pip install -e .`); the `scan` and
`sources` commands run without it.

## Honest limitations

- **Reads, never writes the source.** By design. If you want files moved
  rather than copied, that's your file manager's job, not ours.
- **No background indexing.** It scans on demand. A huge drive takes a
  little while; that's the trade for not running a daemon.
- **Heuristic, not magic.** It looks where stuff usually lives and skips
  the operating-system folders. Odd layouts may need the "Browse a folder…"
  button.
- **One architecture for now.** The packaged build targets x86-64.

## Related

- **Parent project:** [Macrosofty](https://github.com/macrosofty/macrosofty) — the Linux distribution this project ships inside.
- **Sibling project:** [AppHelperThingy](https://github.com/macrosofty/AppHelperThingy) — the reference implementation for what a Macrosofty satellite app looks like.

## License

Apache-2.0. See [`LICENSE`](./LICENSE).
