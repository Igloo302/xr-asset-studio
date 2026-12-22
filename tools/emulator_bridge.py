"""
PICO emulator bridge for ObjectionXR Web Studio (studio-rw mode only).

All subprocess invocations use argv lists with shell=False.
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import tempfile
import threading
import time
import uuid
from pathlib import Path
from typing import Any

try:
    from tools.asset_studio_server import (
        SandboxError,
        ValidationError,
        _check_no_symlink_components,
        _ensure_within,
        _repo_real,
        resolve_writable_path,
        sanitize_bundle_id,
        sanitize_bundle_relative_path,
    )
except ImportError:
    from asset_studio_server import (  # type: ignore[no-redef]
        SandboxError,
        ValidationError,
        _check_no_symlink_components,
        _ensure_within,
        _repo_real,
        resolve_writable_path,
        sanitize_bundle_id,
        sanitize_bundle_relative_path,
    )

DEVICE_SERIAL_RE = re.compile(r"^[A-Za-z0-9._:-]{1,64}$")
APP_PACKAGE = "com.pico.contest.objectionxr"
LIVE_RELOAD_ACTION = "com.pico.contest.objectionxr.debug.LIVE_RELOAD"
RECIPE_TAGS = ("ArtifactLookDev", "DioramaLookDev", "RenderLabRecipe")
EXPORT_MARKERS = (
    "EXPORT_MANIFEST_JSON:",
    "EXPORT_RENDERLAB_RECIPE:",
)
CAPTURE_SIZE_RE = re.compile(r"^\d{2,5}x\d{2,5}$")
REMOTE_SHELL_PATH_RE = re.compile(r"^[A-Za-z0-9_./-]+$")
_LOGCAT_MSG_RE = re.compile(
    r"^[0-9-]+\s+[\d:.]+\s+\d+\s+\d+\s+[VDIWEF]\s+[^:]+:\s*(.*)$",
)

_deploy_lock = threading.Lock()
_jobs_lock = threading.Lock()
_jobs: dict[str, dict[str, Any]] = {}


def validate_capture_size(size: str) -> str:
    if not isinstance(size, str) or not CAPTURE_SIZE_RE.match(size.strip()):
        raise ValidationError(f"Invalid capture size (expected WIDTHxHEIGHT): {size!r}")
    return size.strip()


def _validate_remote_shell_path(path: str) -> str:
    normalized = path.replace("\\", "/")
    if not REMOTE_SHELL_PATH_RE.match(normalized) or ".." in normalized.split("/"):
        raise ValidationError(f"Unsafe adb remote path: {path}")
    return normalized


def _logcat_message_payload(raw: str) -> str:
    stripped = raw.strip()
    match = _LOGCAT_MSG_RE.match(stripped)
    return match.group(1) if match else stripped


def _balanced_json_object(text: str) -> str | None:
    start = text.find("{")
    if start < 0:
        return None
    depth = 0
    in_string = False
    escape = False
    for index in range(start, len(text)):
        char = text[index]
        if in_string:
            if escape:
                escape = False
            elif char == "\\":
                escape = True
            elif char == '"':
                in_string = False
            continue
        if char == '"':
            in_string = True
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return text[start : index + 1]
    return None


def validate_device_serial(serial: str) -> str:
    if not isinstance(serial, str):
        raise ValidationError("device serial must be a string")
    trimmed = serial.strip()
    if not trimmed or not DEVICE_SERIAL_RE.match(trimmed):
        raise ValidationError(f"Invalid device serial: {serial!r}")
    return trimmed


def find_pico_cli() -> str:
    found = shutil.which("pico-cli")
    if not found:
        raise ValidationError("pico-cli not found on PATH")
    return found


def run_argv(
    argv: list[str],
    *,
    cwd: Path | None = None,
    timeout: float | None = None,
) -> subprocess.CompletedProcess[str]:
    if not argv:
        raise ValidationError("empty argv")
    return subprocess.run(
        argv,
        cwd=str(cwd) if cwd else None,
        capture_output=True,
        text=True,
        timeout=timeout,
        shell=False,
        check=False,
    )


def _tail_lines(text: str, max_lines: int = 80) -> list[str]:
    lines = [ln for ln in (text or "").splitlines() if ln.strip()]
    return lines[-max_lines:]


def _job_snapshot(job: dict[str, Any]) -> dict[str, Any]:
    return {
        "ok": True,
        "jobId": job["id"],
        "kind": job["kind"],
        "status": job["status"],
        "stage": job.get("stage"),
        "startedAt": job.get("startedAt"),
        "finishedAt": job.get("finishedAt"),
        "error": job.get("error"),
        "logTail": list(job.get("logTail", [])),
        "result": job.get("result"),
    }


def create_job(kind: str) -> str:
    job_id = uuid.uuid4().hex
    with _jobs_lock:
        _jobs[job_id] = {
            "id": job_id,
            "kind": kind,
            "status": "queued",
            "stage": "queued",
            "startedAt": int(time.time()),
            "finishedAt": None,
            "error": None,
            "logTail": [],
            "result": None,
        }
    return job_id


def get_job(job_id: str) -> dict[str, Any] | None:
    with _jobs_lock:
        job = _jobs.get(job_id)
        return _job_snapshot(job) if job else None


def _append_job_log(job_id: str, line: str) -> None:
    with _jobs_lock:
        job = _jobs.get(job_id)
        if not job:
            return
        tail = job.setdefault("logTail", [])
        tail.append(line)
        del tail[:-120]


def _finish_job(job_id: str, *, status: str, error: str | None = None, result: Any = None) -> None:
    with _jobs_lock:
        job = _jobs.get(job_id)
        if not job:
            return
        job["status"] = status
        job["finishedAt"] = int(time.time())
        job["error"] = error
        job["result"] = result


def emulator_status(repo_root: Path, device: str) -> dict[str, Any]:
    serial = validate_device_serial(device)
    cli = find_pico_cli()
    proc = run_argv([cli, "device", "list", "--format", "json"], cwd=repo_root, timeout=30)
    devices: list[dict[str, Any]] = []
    online = False
    if proc.returncode == 0 and proc.stdout.strip():
        try:
            doc = json.loads(proc.stdout)
            data = doc.get("data")
            if isinstance(data, dict) and isinstance(data.get("devices"), list):
                devices = data["devices"]
        except json.JSONDecodeError:
            devices = []
    for d in devices:
        if not isinstance(d, dict):
            continue
        dev_id = d.get("serial") or d.get("id")
        if dev_id == serial and d.get("state") == "device":
            online = True
            break
    emu_proc = run_argv([cli, "emulator", "status", "--format", "json"], cwd=repo_root, timeout=30)
    emulator_doc: dict[str, Any] = {}
    if emu_proc.returncode == 0 and emu_proc.stdout.strip():
        try:
            emulator_doc = json.loads(emu_proc.stdout).get("data") or {}
        except json.JSONDecodeError:
            emulator_doc = {}
    return {
        "ok": True,
        "device": serial,
        "adbOnline": online,
        "emulator": emulator_doc,
        "package": APP_PACKAGE,
    }


def emulator_start(repo_root: Path, device: str | None = None) -> dict[str, Any]:
    cli = find_pico_cli()
    argv = [cli, "emulator", "start"]
    if device:
        argv.extend(["-d", validate_device_serial(device)])
    proc = run_argv(argv, cwd=repo_root, timeout=120)
    return {
        "ok": proc.returncode == 0,
        "exitCode": proc.returncode,
        "stdoutTail": _tail_lines(proc.stdout),
        "stderrTail": _tail_lines(proc.stderr),
    }


def _deploy_worker(repo_root: Path, job_id: str, device: str) -> None:
    serial = validate_device_serial(device)
    cli = find_pico_cli()
    gradlew = repo_root / "gradlew"
    if not gradlew.is_file():
        _finish_job(job_id, status="failed", error="gradlew missing")
        return
    apk_path = repo_root / "app" / "build" / "outputs" / "apk" / "lab" / "debug" / "app-lab-debug.apk"
    legacy_apk = repo_root / "app" / "build" / "outputs" / "apk" / "debug" / "app-debug.apk"
    try:
        with _deploy_lock:
            with _jobs_lock:
                job = _jobs.get(job_id)
                if job:
                    job["status"] = "running"
                    job["stage"] = "assemble"
            _append_job_log(job_id, "gradlew :app:assembleLabDebug")
            build = run_argv(
                [str(gradlew), ":app:assembleLabDebug"],
                cwd=repo_root,
                timeout=900,
            )
            _append_job_log(job_id, f"assemble exit={build.returncode}")
            if build.returncode != 0:
                _append_job_log(job_id, build.stderr[-2000:] if build.stderr else "")
                _finish_job(job_id, status="failed", error="assembleLabDebug failed")
                return
            if not apk_path.is_file() and legacy_apk.is_file():
                apk_path = legacy_apk
            if not apk_path.is_file():
                _finish_job(job_id, status="failed", error=f"APK missing: {apk_path}")
                return

            with _jobs_lock:
                job = _jobs.get(job_id)
                if job:
                    job["stage"] = "install"
            _append_job_log(job_id, f"pico-cli app install -d {serial}")
            install = run_argv(
                [cli, "app", "install", str(apk_path), "--replace", "-d", serial],
                cwd=repo_root,
                timeout=180,
            )
            _append_job_log(job_id, f"install exit={install.returncode}")
            if install.returncode != 0:
                _finish_job(job_id, status="failed", error="app install failed")
                return

            with _jobs_lock:
                job = _jobs.get(job_id)
                if job:
                    job["stage"] = "launch"
            _append_job_log(job_id, f"pico-cli app launch -d {serial}")
            launch = run_argv(
                [cli, "app", "launch", APP_PACKAGE, "-d", serial],
                cwd=repo_root,
                timeout=60,
            )
            _append_job_log(job_id, f"launch exit={launch.returncode}")
            if launch.returncode != 0:
                _finish_job(job_id, status="failed", error="app launch failed")
                return
            _finish_job(
                job_id,
                status="succeeded",
                result={"apk": str(apk_path.relative_to(repo_root))},
            )
    except Exception as exc:
        _finish_job(job_id, status="failed", error=str(exc))


def emulator_deploy(repo_root: Path, device: str) -> dict[str, Any]:
    job_id = create_job("deploy")
    threading.Thread(
        target=_deploy_worker,
        args=(repo_root, job_id, device),
        daemon=True,
    ).start()
    return {"ok": True, "jobId": job_id}


def emulator_capture(
    repo_root: Path,
    device: str,
    *,
    size: str = "1920x1080",
    camera_text: str | None = None,
) -> dict[str, Any]:
    serial = validate_device_serial(device)
    size = validate_capture_size(size)
    cli = find_pico_cli()
    ts = int(time.time() * 1000)
    filename = f"emu-{ts}.png"
    target = resolve_writable_path(repo_root, "emu_capture", filename=filename)
    target.parent.mkdir(parents=True, exist_ok=True)
    argv = [
        cli,
        "capture",
        "screenshot",
        "--spatial",
        "--size",
        size,
        "--replace",
        "-d",
        serial,
        "-o",
        str(target),
    ]
    if camera_text:
        argv.extend(["--text", camera_text])
    started = time.time()
    proc = run_argv(argv, cwd=repo_root, timeout=120)
    elapsed_ms = int((time.time() - started) * 1000)
    if proc.returncode != 0 or not target.is_file():
        raise ValidationError(
            f"capture failed (exit={proc.returncode}): {_tail_lines(proc.stderr, 5)}"
        )
    rel = target.relative_to(repo_root).as_posix()
    web_url = f"../{rel}"
    return {
        "ok": True,
        "device": serial,
        "path": rel,
        "webUrl": web_url,
        "previewUrl": web_url,
        "elapsedMs": elapsed_ms,
        "sizeBytes": target.stat().st_size,
    }


def _extract_recipes(log_text: str) -> dict[str, str]:
    recipes: dict[str, str] = {}
    active_tag: str | None = None
    chunks: list[str] = []

    def joined_blob() -> str | None:
        if not chunks:
            return None
        for joiner in ("", "\n", " "):
            blob = _balanced_json_object(joiner.join(chunks).strip())
            if blob:
                return blob
        return None

    def commit() -> None:
        nonlocal active_tag, chunks
        blob = joined_blob()
        if active_tag and blob:
            recipes[active_tag] = blob
        active_tag = None
        chunks = []

    for raw in log_text.splitlines():
        line_tag = next((tag for tag in RECIPE_TAGS if f" {tag}:" in raw), None)
        message = _logcat_message_payload(raw)

        if line_tag:
            payload = message
            saw_marker = False
            for marker in EXPORT_MARKERS:
                if marker in payload:
                    if active_tag:
                        commit()
                    active_tag = line_tag
                    chunks = []
                    tail = payload.split(marker, 1)[-1].strip()
                    if tail:
                        chunks.append(tail)
                    saw_marker = True
                    break
            if not saw_marker:
                if payload.startswith("{"):
                    if active_tag:
                        commit()
                    active_tag = line_tag
                    chunks = [payload]
                elif active_tag == line_tag and chunks:
                    chunks.append(payload)
            blob = joined_blob()
            if blob:
                commit()
            continue

        if active_tag and chunks:
            chunks.append(message)
            if joined_blob():
                commit()

    commit()
    return recipes


def _pull_log_text(repo_root: Path, serial: str, *, lines: int, tag: str | None = None) -> str:
    cli = find_pico_cli()
    argv = [cli, "log", "-d", serial, "-n", str(lines), "--format", "plain"]
    if tag:
        argv.extend(["-t", tag])
    proc = run_argv(argv, cwd=repo_root, timeout=60)
    if proc.returncode != 0:
        raise ValidationError(f"log pull failed: {_tail_lines(proc.stderr, 3)}")
    return proc.stdout or ""


def emulator_logs(repo_root: Path, device: str, *, lines: int = 400) -> dict[str, Any]:
    serial = validate_device_serial(device)
    safe_lines = max(50, min(int(lines), 2000))
    text = _pull_log_text(repo_root, serial, lines=safe_lines)
    live_text = _pull_log_text(repo_root, serial, lines=min(safe_lines, 120), tag="LivePreview")
    recipes = _extract_recipes(text)
    live_hits = [
        ln for ln in live_text.splitlines()
        if "LIVE_RELOAD_" in ln
    ][-20:]
    return {
        "ok": True,
        "device": serial,
        "lines": safe_lines,
        "logTail": _tail_lines(text, 120),
        "recipes": recipes,
        "livePreviewTail": live_hits,
    }


def _bundle_repo_dir(repo_root: Path, bundle_id: str) -> Path:
    optional = _optional_bundle_repo_dir(repo_root, bundle_id)
    if optional is None:
        safe = sanitize_bundle_id(bundle_id)
        raise ValidationError(f"bundle not found: {safe or bundle_id}")
    return optional


def _optional_bundle_repo_dir(repo_root: Path, bundle_id: str) -> Path | None:
    safe = sanitize_bundle_id(bundle_id)
    if not safe:
        raise SandboxError(f"Invalid bundleId: {bundle_id}")
    root = repo_root / "app" / "src" / "main" / "assets" / "artifacts" / safe
    return root if root.is_dir() else None


def _sandbox_repo_asset_file(repo_root: Path, candidate: Path) -> Path:
    try:
        from tools.studio_asset_sandbox import (
            StudioAssetSandboxError,
            sandbox_studio_asset_file,
        )
    except ImportError:
        from studio_asset_sandbox import (  # type: ignore[no-redef]
            StudioAssetSandboxError,
            sandbox_studio_asset_file,
        )

    try:
        return sandbox_studio_asset_file(repo_root, candidate)
    except StudioAssetSandboxError as exc:
        raise SandboxError(str(exc)) from exc
    except FileNotFoundError as exc:
        raise ValidationError(f"cannot resolve local file: {candidate}") from exc


def resolve_hot_push_local_file(
    repo_root: Path,
    bundle_dir: Path | None,
    rel: str,
    asset_path_map: dict[str, str] | None,
) -> Path:
    safe_rel = sanitize_bundle_relative_path(rel)
    if not safe_rel or safe_rel != rel:
        raise ValidationError(f"unsafe bundle relative path: {rel}")
    mapped = (asset_path_map or {}).get(safe_rel)
    if mapped:
        return _sandbox_repo_asset_file(repo_root, Path(mapped))
    repo_real = _repo_real(repo_root)
    candidates: list[Path] = []
    if bundle_dir is not None:
        candidates.append(bundle_dir / safe_rel)
    candidates.append(repo_real / "app" / "src" / "main" / "assets" / safe_rel)
    preview_root = repo_real / "preview" / "assets"
    candidates.append(preview_root / Path(safe_rel).name)
    if preview_root.is_dir():
        for preview_path in preview_root.rglob(Path(safe_rel).name):
            candidates.append(preview_path)
    for cand in candidates:
        if cand.is_file():
            return _sandbox_repo_asset_file(repo_root, cand)
    raise ValidationError(f"cannot resolve local file for {rel}")


def _collect_paths_from_manifest(manifest: dict[str, Any]) -> set[str]:
    paths: set[str] = {"manifest.json"}
    behaviors = manifest.get("behaviors")
    if isinstance(behaviors, list):
        for beh in behaviors:
            if not isinstance(beh, dict):
                continue
            params = beh.get("params")
            if not isinstance(params, dict):
                continue
            for key, val in params.items():
                if not isinstance(val, str):
                    continue
                if key == "asset" or key.endswith("Asset"):
                    rel = sanitize_bundle_relative_path(val)
                    if rel:
                        paths.add(rel)
    return paths


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _remote_sha256(adb: str, serial: str, remote_path: str) -> str | None:
    safe_remote = _validate_remote_shell_path(remote_path)
    proc = run_argv(
        [adb, "-s", serial, "shell", "sha256sum", safe_remote],
        timeout=30,
    )
    if proc.returncode != 0:
        return None
    line = (proc.stdout or "").strip().split()
    if not line:
        return None
    return line[0]


def _device_live_preview_base(serial: str) -> str:
    return f"/sdcard/Android/data/{APP_PACKAGE}/files/live_preview"


def emulator_hot_push(
    repo_root: Path,
    device: str,
    bundle_id: str,
    manifest: dict[str, Any] | None = None,
    *,
    auto_capture: bool = True,
    wait_log_seconds: float = 4.0,
    asset_path_map: dict[str, str] | None = None,
) -> dict[str, Any]:
    serial = validate_device_serial(device)
    safe_bundle = sanitize_bundle_id(bundle_id)
    if not safe_bundle:
        raise ValidationError(f"Invalid bundleId: {bundle_id}")
    bundle_dir = _optional_bundle_repo_dir(repo_root, safe_bundle)

    if manifest is None:
        if bundle_dir is None:
            raise ValidationError(f"bundle not found: {safe_bundle}")
        manifest_path = bundle_dir / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if not isinstance(manifest, dict):
        raise ValidationError("manifest must be an object")

    rel_paths = _collect_paths_from_manifest(manifest)
    for rel in list(rel_paths):
        if rel == "manifest.json":
            continue
        resolve_hot_push_local_file(repo_root, bundle_dir, rel, asset_path_map)

    adb = shutil.which("adb")
    if not adb:
        raise ValidationError("adb not found on PATH")

    remote_base = _validate_remote_shell_path(f"{_device_live_preview_base(serial)}/{safe_bundle}")
    run_argv([adb, "-s", serial, "shell", "mkdir", "-p", remote_base], timeout=30)

    pushed: list[str] = []
    skipped: list[str] = []
    started = time.time()

    manifest_bytes = json.dumps(manifest, ensure_ascii=False, indent=2).encode("utf-8")
    with tempfile.NamedTemporaryFile(mode="wb", suffix=".manifest.json", delete=False) as tmp_manifest:
        tmp_manifest.write(manifest_bytes)
        staging_manifest = Path(tmp_manifest.name)
    try:
        for rel in sorted(rel_paths):
            safe_rel = sanitize_bundle_relative_path(rel)
            if not safe_rel or safe_rel != rel:
                raise ValidationError(f"unsafe bundle relative path: {rel}")
            if rel == "manifest.json":
                local_file = staging_manifest
            else:
                local_file = resolve_hot_push_local_file(
                    repo_root,
                    bundle_dir,
                    rel,
                    asset_path_map,
                )
            remote_path = _validate_remote_shell_path(f"{remote_base}/{safe_rel}")
            remote_parent = _validate_remote_shell_path(remote_path.rsplit("/", 1)[0])
            run_argv([adb, "-s", serial, "shell", "mkdir", "-p", remote_parent], timeout=30)
            local_hash = _sha256_file(local_file)
            remote_hash = _remote_sha256(adb, serial, remote_path)
            if remote_hash == local_hash:
                skipped.append(rel)
                continue
            proc = run_argv([adb, "-s", serial, "push", str(local_file), remote_path], timeout=180)
            if proc.returncode != 0:
                raise ValidationError(f"adb push failed for {rel}: {_tail_lines(proc.stderr, 3)}")
            pushed.append(rel)
    finally:
        if staging_manifest.exists():
            staging_manifest.unlink()

    nonce = uuid.uuid4().hex[:12]
    broadcast = run_argv(
        [
            adb,
            "-s",
            serial,
            "shell",
            "am",
            "broadcast",
            "-a",
            LIVE_RELOAD_ACTION,
            "--es",
            "bundleId",
            safe_bundle,
            "--es",
            "nonce",
            nonce,
            "-p",
            APP_PACKAGE,
        ],
        timeout=30,
    )
    if broadcast.returncode != 0:
        raise ValidationError(f"broadcast failed: {_tail_lines(broadcast.stderr, 3)}")

    deadline = time.time() + wait_log_seconds
    reload_line = ""
    while time.time() < deadline:
        time.sleep(0.35)
        live_text = _pull_log_text(repo_root, serial, lines=120, tag="LivePreview")
        for ln in live_text.splitlines():
            if f"nonce={nonce}" not in ln:
                continue
            reload_line = ln.strip()
            if "LIVE_RELOAD_OK" in ln or "LIVE_RELOAD_ERR" in ln:
                deadline = 0
                break
        if reload_line and ("LIVE_RELOAD_OK" in reload_line or "LIVE_RELOAD_ERR" in reload_line):
            break

    capture_result = None
    reload_ok = "LIVE_RELOAD_OK" in reload_line
    reload_err = "LIVE_RELOAD_ERR" in reload_line
    if auto_capture and reload_ok:
        capture_result = emulator_capture(repo_root, serial)

    elapsed_ms = int((time.time() - started) * 1000)
    ok = reload_ok and not reload_err
    error = None
    if reload_err:
        error = reload_line
    elif not reload_line:
        error = f"live reload timed out after {wait_log_seconds}s"
    return {
        "ok": ok,
        "device": serial,
        "bundleId": safe_bundle,
        "nonce": nonce,
        "pushed": pushed,
        "skipped": skipped,
        "reloadLogLine": reload_line,
        "error": error,
        "elapsedMs": elapsed_ms,
        "capture": capture_result,
    }


def handle_emulator_get(repo_root: Path, path: str, query: dict[str, list[str]]) -> dict[str, Any]:
    if path == "/api/emulator/status":
        device = (query.get("device") or query.get("d") or [""])[0]
        if not device:
            raise ValidationError("device query parameter required")
        return emulator_status(repo_root, device)
    if path.startswith("/api/emulator/jobs/"):
        job_id = path[len("/api/emulator/jobs/") :].strip()
        if not job_id or "/" in job_id:
            raise ValidationError("invalid job id")
        job = get_job(job_id)
        if not job:
            raise ValidationError(f"unknown job: {job_id}")
        return job
    if path == "/api/emulator/logs":
        device = (query.get("device") or [""])[0]
        if not device:
            raise ValidationError("device query parameter required")
        lines = int((query.get("lines") or ["400"])[0])
        return emulator_logs(repo_root, device, lines=lines)
    raise ValidationError(f"Unknown emulator GET endpoint: {path}")


def handle_emulator_post(repo_root: Path, path: str, body: dict[str, Any]) -> dict[str, Any]:
    device = body.get("device") or body.get("deviceSerial") or body.get("serial")
    if path == "/api/emulator/start":
        return emulator_start(repo_root, device if isinstance(device, str) else None)
    if path == "/api/emulator/deploy":
        if not isinstance(device, str):
            raise ValidationError("device is required")
        return emulator_deploy(repo_root, device)
    if path == "/api/emulator/capture":
        if not isinstance(device, str):
            raise ValidationError("device is required")
        size_raw = body.get("size") if isinstance(body.get("size"), str) else "1920x1080"
        size = validate_capture_size(size_raw)
        camera_text = body.get("cameraText") or body.get("text")
        if camera_text is not None and not isinstance(camera_text, str):
            raise ValidationError("cameraText must be a string")
        return emulator_capture(
            repo_root,
            device,
            size=size,
            camera_text=camera_text,
        )
    if path == "/api/emulator/hot-push":
        if not isinstance(device, str):
            raise ValidationError("device is required")
        bundle_id = body.get("bundleId") or body.get("bundleDir")
        if not isinstance(bundle_id, str):
            raise ValidationError("bundleId is required")
        manifest = body.get("manifest")
        if manifest is not None and not isinstance(manifest, dict):
            raise ValidationError("manifest must be an object")
        auto_capture = bool(body.get("autoCapture", True))
        return emulator_hot_push(
            repo_root,
            device,
            bundle_id,
            manifest,
            auto_capture=auto_capture,
        )
    raise ValidationError(f"Unknown emulator POST endpoint: {path}")