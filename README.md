# jump-jump-go.com

The website about **Jump Jump Go**, checkers on a board with no edges, served by GitHub Pages from `main` at **https://jump-jump-go.com/** (`CNAME`).

Plain static files, no build step: `index.html`, `style.css` and `assets/` (screenshots of the game, piece images rendered from the game's 3D models, the app icon and a share image). The "Play in your browser" button is a placeholder until the web version has its address; "Get the app" links to https://jump-jump-go.app/.

## Everything game-related comes from core

`jump-jump-go-core` is the single source of the game's images and text. This site takes its icons, screenshots, piece pictures, the list of level types and the piece descriptions from it, as listed in `core-sync.json`, and `tools/sync_from_core.py` rebuilds them. **Don't edit those files by hand: change them in core.**

The **Sync from core** workflow runs the script and commits any change to `main` when core changes (core's "Notify consumers" workflow sends `core-updated`), once a day, and from its Run workflow button. It needs the `CORE_READ_TOKEN` secret (Contents: read on core). To run it locally: `python3 tools/sync_from_core.py <path to core>` (needs Pillow).
