# Client reference: hot-push receiver (Kotlin / Android)

Reference implementation of the app-side receiver for Studio hot-push,
extracted from Pocket Worlds. It is debug/lab-only by design and depends on
that app's artifact interfaces (`ArtifactSource`, bundle sanitizers, registry
reload), so treat it as a protocol reference to adapt, not a drop-in library.

- `kotlin/LivePreviewArtifactSource.kt` — resolves bundle assets from
  `getExternalFilesDir(null)/live_preview/<bundleId>/` first, falls back to
  packaged assets; canonical-path checks block traversal.
- `kotlin/LivePreviewReloadBus.kt` — dynamically registers a broadcast
  receiver for `com.pico.contest.objectionxr.debug.LIVE_RELOAD`, gated on
  `FLAG_DEBUGGABLE`; release builds never register it, zero manifest changes.
- `kotlin/LivePreviewArtifactSourceTest.kt` — unit test for path handling.

Protocol: Studio pushes changed files (SHA256 incremental) plus
`manifest.json` into `live_preview/<bundleId>/`, broadcasts the reload
intent with bundleId + nonce, and waits for `LIVE_RELOAD_OK` /
`LIVE_RELOAD_ERR` in logcat (4s cap), optionally capturing a screenshot.
