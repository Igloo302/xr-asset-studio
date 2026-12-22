#!/usr/bin/env python3
"""Crop and edge-key habitat GLB preview thumbnails into transparent drawable PNGs."""

from collections import deque
import os
import struct
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIR = os.path.join(ROOT, "preview", "thumbnails")
OUT_DIR = os.path.join(ROOT, "app", "src", "main", "res", "drawable")

THUMB_MAP = [
    ("thumb-models_habitat_glacier_glb.png", "thumb_biome_polar.png"),
    ("thumb-models_habitat_watermill_glb.png", "thumb_biome_valley.png"),
    ("thumb-models_habitat_alpine_glb.png", "thumb_biome_alpine.png"),
    ("thumb-models_habitat_savanna_glb.png", "thumb_biome_savanna.png"),
    ("thumb-models_habitat_rainforest_glb.png", "thumb_biome_rainforest.png"),
    ("thumb-models_habitat_coralcove_glb.png", "thumb_biome_coral_bay.png"),
]


def _paeth(a: int, b: int, c: int) -> int:
    p = a + b - c
    pa = abs(p - a)
    pb = abs(p - b)
    pc = abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    if pb <= pc:
        return b
    return c


def decode_rgba_png(path: str) -> tuple[int, int, bytearray]:
    with open(path, "rb") as f:
        data = f.read()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"Not a PNG file: {path}")
    pos = 8
    w = h = 0
    idat = bytearray()
    while pos < len(data):
        ln, ctype = struct.unpack(">I4s", data[pos : pos + 8])
        chunk = data[pos + 8 : pos + 8 + ln]
        pos += 12 + ln
        if ctype == b"IHDR":
            w, h, bd, col, comp, flt, il = struct.unpack(">IIBBBBB", chunk)
            if bd != 8 or col != 6 or il != 0:
                raise ValueError(f"Unsupported PNG format in {path}: bd={bd} col={col} il={il}")
        elif ctype == b"IDAT":
            idat.extend(chunk)
        elif ctype == b"IEND":
            break

    raw = zlib.decompress(bytes(idat))
    bpp = 4
    stride = w * bpp
    out = bytearray(w * h * bpp)
    idx = 0
    for y in range(h):
        ftype = raw[idx]
        idx += 1
        row_off = y * stride
        prev_off = (y - 1) * stride
        for x in range(stride):
            val = raw[idx]
            idx += 1
            a = out[row_off + x - bpp] if x >= bpp else 0
            b = out[prev_off + x] if y > 0 else 0
            c = out[prev_off + x - bpp] if (y > 0 and x >= bpp) else 0
            if ftype == 0:
                recon = val
            elif ftype == 1:
                recon = (val + a) & 0xFF
            elif ftype == 2:
                recon = (val + b) & 0xFF
            elif ftype == 3:
                recon = (val + ((a + b) >> 1)) & 0xFF
            elif ftype == 4:
                recon = (val + _paeth(a, b, c)) & 0xFF
            else:
                raise ValueError(f"Unsupported filter {ftype} at row {y}")
            out[row_off + x] = recon
    return w, h, out


def encode_rgba_png(w: int, h: int, rgba: bytes) -> bytes:
    def chunk(ctype: bytes, payload: bytes) -> bytes:
        crc = zlib.crc32(ctype + payload) & 0xFFFFFFFF
        return struct.pack(">I", len(payload)) + ctype + payload + struct.pack(">I", crc)

    stride = w * 4
    raw = bytearray((stride + 1) * h)
    for y in range(h):
        src_start = y * stride
        dst_start = y * (stride + 1)
        raw[dst_start] = 0
        raw[dst_start + 1 : dst_start + 1 + stride] = rgba[src_start : src_start + stride]

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)
    compressed = zlib.compress(bytes(raw), level=9)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", compressed) + chunk(b"IEND", b"")


def process_thumbnail(src_path: str, dst_path: str) -> tuple[int, int]:
    w, h, rgba = decode_rgba_png(src_path)
    bg_r, bg_g, bg_b = rgba[0], rgba[1], rgba[2]

    def dist_to_bg(p_idx: int) -> int:
        o = p_idx * 4
        return abs(rgba[o] - bg_r) + abs(rgba[o + 1] - bg_g) + abs(rgba[o + 2] - bg_b)

    visited = bytearray(w * h)
    q: deque[int] = deque()

    def try_seed(x: int, y: int) -> None:
        p = y * w + x
        if not visited[p] and dist_to_bg(p) <= 24:
            visited[p] = 1
            q.append(p)

    for x in range(w):
        try_seed(x, 0)
        try_seed(x, h - 1)
    for y in range(h):
        try_seed(0, y)
        try_seed(w - 1, y)

    while q:
        p = q.popleft()
        rgba[p * 4 + 3] = 0
        x = p % w
        y = p // w
        if x > 0:
            try_seed(x - 1, y)
        if x + 1 < w:
            try_seed(x + 1, y)
        if y > 0:
            try_seed(x, y - 1)
        if y + 1 < h:
            try_seed(x, y + 1)

    # Also punch out enclosed sky pockets trapped between trees/vines (exact clear color #0B1220, dist <= 8).
    hole_seen = bytearray(w * h)
    for y in range(h):
        for x in range(w):
            p = y * w + x
            if visited[p] or hole_seen[p] or dist_to_bg(p) > 8:
                continue
            comp: list[int] = []
            hq: deque[int] = deque([p])
            hole_seen[p] = 1
            while hq:
                u = hq.popleft()
                comp.append(u)
                ux = u % w
                uy = u // w
                for nx, ny in ((ux - 1, uy), (ux + 1, uy), (ux, uy - 1), (ux, uy + 1)):
                    if 0 <= nx < w and 0 <= ny < h:
                        np = ny * w + nx
                        if not visited[np] and not hole_seen[np] and dist_to_bg(np) <= 8:
                            hole_seen[np] = 1
                            hq.append(np)
            if len(comp) >= 4:
                for u in comp:
                    visited[u] = 1
                    rgba[u * 4 + 3] = 0
                    ux = u % w
                    uy = u // w
                    for nx, ny in ((ux - 1, uy), (ux + 1, uy), (ux, uy - 1), (ux, uy + 1)):
                        if 0 <= nx < w and 0 <= ny < h:
                            np = ny * w + nx
                            if not visited[np] and dist_to_bg(np) <= 22:
                                visited[np] = 1
                                rgba[np * 4 + 3] = 0

    # 1-pixel edge anti-alias pass adjacent to flood-filled transparent pixels.
    for y in range(h):
        for x in range(w):
            p = y * w + x
            if visited[p]:
                continue
            adj_clear = (
                (x > 0 and visited[p - 1])
                or (x + 1 < w and visited[p + 1])
                or (y > 0 and visited[p - w])
                or (y + 1 < h and visited[p + w])
            )
            if not adj_clear:
                continue
            d = dist_to_bg(p)
            if d <= 54:
                rgba[p * 4 + 3] = max(0, min(255, int(255 * (d - 16) / 38.0)))

    min_x, min_y = w, h
    max_x, max_y = -1, -1
    for y in range(h):
        for x in range(w):
            if rgba[(y * w + x) * 4 + 3] > 20:
                if x < min_x:
                    min_x = x
                if x > max_x:
                    max_x = x
                if y < min_y:
                    min_y = y
                if y > max_y:
                    max_y = y

    if max_x < min_x or max_y < min_y:
        raise ValueError(f"Empty cutout in {src_path}")

    bw = max_x - min_x + 1
    bh = max_y - min_y + 1
    side = max(bw, bh)
    margin = max(6, int(round(side * 0.06)))
    crop_side = side + margin * 2
    cx = (min_x + max_x) * 0.5
    cy = (min_y + max_y) * 0.5
    x0 = int(round(cx - crop_side * 0.5))
    y0 = int(round(cy - crop_side * 0.5))

    cropped = bytearray(crop_side * crop_side * 4)
    for dy in range(crop_side):
        sy = y0 + dy
        if sy < 0 or sy >= h:
            continue
        for dx in range(crop_side):
            sx = x0 + dx
            if sx < 0 or sx >= w:
                continue
            s_off = (sy * w + sx) * 4
            if rgba[s_off + 3] == 0:
                continue
            d_off = (dy * crop_side + dx) * 4
            cropped[d_off : d_off + 4] = rgba[s_off : s_off + 4]

    os.makedirs(os.path.dirname(dst_path), exist_ok=True)
    with open(dst_path, "wb") as f:
        f.write(encode_rgba_png(crop_side, crop_side, bytes(cropped)))
    return crop_side, crop_side


def main() -> None:
    for src_name, dst_name in THUMB_MAP:
        src_path = os.path.join(SRC_DIR, src_name)
        dst_path = os.path.join(OUT_DIR, dst_name)
        cw, ch = process_thumbnail(src_path, dst_path)
        size_kb = os.path.getsize(dst_path) / 1024.0
        print(f"[OK] {dst_name}: {cw}x{ch} ({size_kb:.1f} KB)")


if __name__ == "__main__":
    main()
