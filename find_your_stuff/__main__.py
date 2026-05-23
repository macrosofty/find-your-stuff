"""Enable `python -m find_your_stuff` — the AppImage's AppRun launches this."""

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
