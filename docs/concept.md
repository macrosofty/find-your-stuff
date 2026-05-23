# Concept — Find Your Stuff

What this project folds together, and why.

## Find your stuff

Plug in the drive from your old machine — a disk pulled from the old
tower, an external, a USB stick, whatever you kept — and Find Your Stuff
looks through it for the things you actually care about: documents,
photos, music, videos, and browser bookmarks. It shows you what turned
up and offers to copy it into the matching folders in your home. It only
ever reads the old drive; nothing over there changes.

**What it ships:**

- Detect attached storage devices.
- Heuristic scanning: look for the familiar user folders — Documents,
  Desktop, Pictures, Downloads, Music, Videos — count what's there, and
  step around the operating-system folders.
- A plain preview: *"Found 1,240 documents and 3,000 photos. Copy them
  to your home folder?"*, with a per-category breakdown.
- Bookmark migration — Firefox, Chrome, Edge — exported to an HTML file
  any browser can import.

**Why it matters:** moving your stuff across is the friction point that
strands people on an OS they've outgrown. *"How do I get Mom's files onto
the new laptop?"* shouldn't mean dragging folders over one at a time.

**How it's built:** a Qt app, leaning on KIO file operations where the
desktop provides them. Bookmarks come from reading each browser's profile
folder, read-only.

## Document import

Drag a folder of `.docx` / `.pptx` / `.xlsx` files and open them in
LibreOffice, with any compatibility notes shown in plain English —
*"this one was made in another office suite, so the layout might shift a
little."* No jargon, no surprises.
