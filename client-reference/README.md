# Client reference: hot-push receiver (Kotlin / Android)

Reference implementation of the app-side receiver for Studio hot-push,
extracted from Pocket Worlds. It is debug/lab-only by design and depends on
that app's artifact interfaces (, bundle sanitizers, registry
reload), so treat it as a protocol reference to adapt, not a drop-in library.

-  — resolves bundle assets from
   first, falls back to
  packaged assets; canonical-path checks block traversal.
-  — dynamically registers a broadcast
  receiver for , gated on
  ; release builds never register it, zero manifest changes.
-  — unit test for path handling.

Protocol: Studio pushes changed files (SHA256 incremental) plus
 into , broadcasts the reload
intent with bundleId + nonce, and waits for  /
 in logcat (4s cap), optionally capturing a screenshot.
