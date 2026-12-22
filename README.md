# XR Asset Studio

XR asset management, 3D render verification, and agent collaboration — in one local web studio.

Extracted from *Pocket Worlds* (《盒中世界》), a PICO Spatial contest entry, where it was the workbench for managing GLB habitats, checking how they render, and handing precise visual fix-up tasks to coding agents.

![Asset gallery with XR compliance checks](docs/screenshots/gallery.png)

![3D viewer with portal cage and budget panel](docs/screenshots/viewer.png)

![Agent collaboration prompt builder and task inbox](docs/screenshots/agent.png)

## What it does

- **Asset catalog** — browse and organize GLB models and scene assets, with metadata kept in `preview/studio-meta.json` / `preview/catalog.json`.
- **3D inspection** — inspect models in the browser (Three.js), pick exact node names and local coordinates on a model's surface (Shift+click).
- **Viewport snapshots** — capture the current 3D view to `screenshots/_tmp/` as evidence for a fix-up task.
- **Agent collaboration queue** — compose a task from a picked node + snapshot + scene template, drop it into `preview/agent-inbox.json`, and copy a ready-to-paste brief for any coding-agent session.
- **LookDev prototypes** — a set of standalone HTML prototypes for spatial look development (particles, NPR shading, gaze effects, Full Space concepts) under `preview/`.

## Quick start

Full read/write mode (live asset scan, snapshots, agent inbox):

```bash
python3 tools/asset_studio_server.py --port 8080
```

Then open <http://127.0.0.1:8080/preview/>.

- Python 3 standard library only — nothing to install.
- Binds to `127.0.0.1` only. Writes are confined by a `realpath` whitelist sandbox (`preview/studio-meta.json`, `preview/agent-inbox.json`, `preview/catalog.json`, `screenshots/_tmp/studio-*.png`, GLB uploads under `app/src/main/assets/models/`).
- Do not expose the write mode to a network without an authentication layer in front of it.

Read-only static fallback (browse, inspect, assemble prompts):

```bash
python3 -m http.server 8080
```

Then open <http://localhost:8080/preview/>. Refresh the static index after adding models:

```bash
python3 tools/asset_studio_server.py --export-catalog
```

## Structure

- `preview/` — web studio frontend, scene data, sample assets, LookDev prototypes
- `tools/` — local server, asset generation and export tools
- `app/src/main/assets/models/` — GLB models the studio references (original Pocket Worlds path kept so catalog references stay intact)
- `screenshots/_tmp/` — viewport snapshot output

## Origin

Extracted 2026-12-22 from the Pocket Worlds project. The original repo's ~80 MB screenshot archive was not carried over.

## Hot-push to the headset / emulator

The studio can push a changed asset bundle into a running debug build in
seconds — no rebuild, no reinstall:

1. `POST /api/emulator/hot-push` validates the bundle manifest, then pushes
   only changed files (SHA256 incremental skip) plus `manifest.json` into the
   app's `live_preview/<bundleId>/` external files directory over adb.
2. It broadcasts a debug reload intent; the app re-resolves the bundle from
   `live_preview/` (falling back to packaged assets), unmounts and remounts
   the scene, and logs `LIVE_RELOAD_OK` / `LIVE_RELOAD_ERR`.
3. The studio waits for that acknowledgement (4s cap) and can auto-capture a
   spatial screenshot for side-by-side comparison with the web viewport.

The receiver is debug-only (gated on `FLAG_DEBUGGABLE`, dynamically
registered, zero manifest changes; release builds never see it). The Kotlin
reference implementation lives in
[`client-reference/`](client-reference/README.md); the server side is
`tools/emulator_bridge.py`.

## License

MIT — see [LICENSE](LICENSE).
