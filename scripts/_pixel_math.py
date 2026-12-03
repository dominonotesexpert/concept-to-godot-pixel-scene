#!/usr/bin/env python3
"""Shared pure-Python + Pillow math primitives for concept-to-godot-pixel-scene.

Zero heavy native dependencies (no numpy/scipy/opencv required).
Implements exact OKLab color conversion, exact Felzenszwalb-Huttenlocher O(N) 2D EDT
(with nearest-feature coordinates), separable Gaussian blur, and binary morphology.
"""

from __future__ import annotations

import math
from collections import deque
from typing import Iterable, List, Sequence, Tuple

from PIL import Image

INF = 1e20


# ---------------------------------------------------------------------------
# OKLab color space (Bjorn Ottosson exact formulation)
# ---------------------------------------------------------------------------

def _srgb_to_linear(c: float) -> float:
    if c <= 0.04045:
        return c / 12.92
    return ((c + 0.055) / 1.055) ** 2.4


def _linear_to_srgb(c: float) -> float:
    if c <= 0.0:
        return 0.0
    if c >= 1.0:
        return 1.0
    if c <= 0.0031308:
        return 12.92 * c
    return 1.055 * (c ** (1.0 / 2.4)) - 0.055


def _cbrt(x: float) -> float:
    if x < 0.0:
        return -((-x) ** (1.0 / 3.0))
    return x ** (1.0 / 3.0)


def rgb_to_oklab(rgb: Tuple[int, int, int]) -> Tuple[float, float, float]:
    r = _srgb_to_linear(rgb[0] / 255.0)
    g = _srgb_to_linear(rgb[1] / 255.0)
    b = _srgb_to_linear(rgb[2] / 255.0)

    l = 0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b
    m = 0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b
    s = 0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b

    l_ = _cbrt(l)
    m_ = _cbrt(m)
    s_ = _cbrt(s)

    L = 0.2104542553 * l_ + 0.7936177850 * m_ - 0.0040720468 * s_
    a = 1.9779984951 * l_ - 2.4285922050 * m_ + 0.4505937099 * s_
    b_ = 0.0259040371 * l_ + 0.7827717662 * m_ - 0.8086757660 * s_
    return (L, a, b_)


def oklab_to_rgb(L: float, a: float, b_: float) -> Tuple[int, int, int]:
    l_ = L + 0.3963377774 * a + 0.2158037573 * b_
    m_ = L - 0.1055613458 * a - 0.0638541728 * b_
    s_ = L - 0.0894841775 * a - 1.2914855480 * b_

    l = l_ * l_ * l_
    m = m_ * m_ * m_
    s = s_ * s_ * s_

    r = +4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s
    g = -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s
    b = -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s

    return (
        max(0, min(255, int(round(_linear_to_srgb(r) * 255.0)))),
        max(0, min(255, int(round(_linear_to_srgb(g) * 255.0)))),
        max(0, min(255, int(round(_linear_to_srgb(b) * 255.0)))),
    )


def hex_to_rgb(h: str) -> Tuple[int, int, int]:
    s = h.strip().lstrip("#")
    if len(s) != 6:
        raise ValueError(f"Invalid hex color: {h}")
    return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))


def rgb_to_hex(rgb: Tuple[int, int, int]) -> str:
    return f"#{rgb[0]:02x}{rgb[1]:02x}{rgb[2]:02x}"


def rgb_to_hsv_deg(rgb: Tuple[int, int, int]) -> Tuple[float, float, float]:
    r, g, b = rgb[0] / 255.0, rgb[1] / 255.0, rgb[2] / 255.0
    mx, mn = max(r, g, b), min(r, g, b)
    df = mx - mn
    if df == 0.0:
        h = 0.0
    elif mx == r:
        h = (60.0 * ((g - b) / df) + 360.0) % 360.0
    elif mx == g:
        h = (60.0 * ((b - r) / df) + 120.0) % 360.0
    else:
        h = (60.0 * ((r - g) / df) + 240.0) % 360.0
    s = 0.0 if mx == 0.0 else (df / mx)
    return (h, s, mx)


def luminance(rgb: Tuple[int, int, int]) -> float:
    return 0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2]


def pick_safe_chroma_key(palette_rgb: Sequence[Tuple[int, int, int]]) -> Tuple[int, int, int]:
    """Choose a saturated flat chroma backdrop maximally distant from palette_rgb in OKLab."""
    candidates = [
        (255, 0, 255),
        (0, 255, 0),
        (0, 255, 255),
        (255, 0, 128),
        (128, 0, 255),
        (0, 128, 255),
    ]
    if not palette_rgb:
        return candidates[0]
    pal_lab = [rgb_to_oklab(c) for c in palette_rgb]
    best = candidates[0]
    best_min_d = -1.0
    for cand in candidates:
        cl = rgb_to_oklab(cand)
        min_d = min(
            (cl[0] - pl[0]) ** 2 + (cl[1] - pl[1]) ** 2 + (cl[2] - pl[2]) ** 2
            for pl in pal_lab
        )
        if min_d > best_min_d:
            best_min_d = min_d
            best = cand
    return best


# ---------------------------------------------------------------------------
# Exact Felzenszwalb & Huttenlocher O(W*H) 2D Euclidean Distance Transform
# ---------------------------------------------------------------------------

def _edt_1d(f: List[float]) -> Tuple[List[float], List[int]]:
    n = len(f)
    v = [0] * n
    z = [0.0] * (n + 1)
    k = 0
    v[0] = 0
    z[0] = -INF
    z[1] = INF
    for q in range(1, n):
        fq = f[q]
        if fq >= INF * 0.5:
            continue
        while True:
            vk = v[k]
            fvk = f[vk]
            if fvk >= INF * 0.5:
                s = -INF
            else:
                s = ((fq + q * q) - (fvk + vk * vk)) / (2.0 * (q - vk))
            if s <= z[k]:
                k -= 1
                if k < 0:
                    k = 0
                    break
            else:
                break
        k += 1
        v[k] = q
        z[k] = s
        z[k + 1] = INF

    d = [0.0] * n
    idx = [0] * n
    k = 0
    for q in range(n):
        while z[k + 1] < q:
            k += 1
        vk = v[k]
        dq = q - vk
        d[q] = dq * dq + f[vk]
        idx[q] = vk
    return d, idx


def edt_2d(
    foreground: Sequence[int], w: int, h: int
) -> Tuple[List[float], List[int]]:
    """Exact 2D EDT of `foreground` (nonzero = inside, 0 = feature/outside).

    Returns (distances, nearest_zero_flat_index) where distance at any zero pixel is 0.0
    and distance at any nonzero pixel is the exact Euclidean distance to the nearest 0 pixel.
    """
    # Pass 1: along rows (x)
    g = [INF] * (w * h)
    gx = [0] * (w * h)
    for y in range(h):
        off = y * w
        row_f = [0.0 if foreground[off + x] == 0 else INF for x in range(w)]
        d_row, idx_row = _edt_1d(row_f)
        g[off : off + w] = d_row
        gx[off : off + w] = idx_row

    # Pass 2: along columns (y)
    dist = [0.0] * (w * h)
    nearest = [0] * (w * h)
    for x in range(w):
        col_f = [g[y * w + x] for y in range(h)]
        d_col, idx_col = _edt_1d(col_f)
        for y in range(h):
            off = y * w + x
            val = d_col[y]
            dist[off] = math.sqrt(val) if val < INF * 0.5 else INF
            ny = idx_col[y]
            nx = gx[ny * w + x]
            nearest[off] = ny * w + nx
    return dist, nearest


# ---------------------------------------------------------------------------
# Separable Gaussian blur on flat float buffer
# ---------------------------------------------------------------------------

def gaussian_blur_2d(buf: Sequence[float], w: int, h: int, sigma: float) -> List[float]:
    if sigma <= 0.0:
        return list(buf)
    radius = max(1, int(math.ceil(sigma * 3.0)))
    kernel = [math.exp(-0.5 * (i / sigma) ** 2) for i in range(-radius, radius + 1)]
    ksum = sum(kernel)
    kernel = [k / ksum for k in kernel]

    tmp = [0.0] * (w * h)
    for y in range(h):
        off = y * w
        for x in range(w):
            acc = 0.0
            for ki, kv in enumerate(kernel):
                sx = x + ki - radius
                if sx < 0:
                    sx = 0
                elif sx >= w:
                    sx = w - 1
                acc += buf[off + sx] * kv
            tmp[off + x] = acc

    out = [0.0] * (w * h)
    for y in range(h):
        off = y * w
        for x in range(w):
            acc = 0.0
            for ki, kv in enumerate(kernel):
                sy = y + ki - radius
                if sy < 0:
                    sy = 0
                elif sy >= h:
                    sy = h - 1
                acc += tmp[sy * w + x] * kv
            out[off + x] = acc
    return out


# ---------------------------------------------------------------------------
# Binary morphology & connected components (4- or 8-connectivity)
# ---------------------------------------------------------------------------

def dilate_mask(mask: Sequence[int], w: int, h: int, radius: int = 1) -> List[int]:
    cur = list(mask)
    for _ in range(radius):
        nxt = [0] * (w * h)
        for y in range(h):
            y0 = max(0, y - 1)
            y1 = min(h - 1, y + 1)
            for x in range(w):
                if cur[y * w + x]:
                    nxt[y * w + x] = 1
                    continue
                x0 = max(0, x - 1)
                x1 = min(w - 1, x + 1)
                found = 0
                for ny in range(y0, y1 + 1):
                    noff = ny * w
                    for nx in range(x0, x1 + 1):
                        if cur[noff + nx]:
                            found = 1
                            break
                    if found:
                        break
                nxt[y * w + x] = found
        cur = nxt
    return cur


def erode_mask(mask: Sequence[int], w: int, h: int, radius: int = 1) -> List[int]:
    cur = list(mask)
    for _ in range(radius):
        nxt = [0] * (w * h)
        for y in range(h):
            if y == 0 or y == h - 1:
                continue
            for x in range(1, w - 1):
                if not cur[y * w + x]:
                    continue
                ok = 1
                for ny in (y - 1, y, y + 1):
                    noff = ny * w
                    if not (cur[noff + x - 1] and cur[noff + x] and cur[noff + x + 1]):
                        ok = 0
                        break
                nxt[y * w + x] = ok
        cur = nxt
    return cur


def close_mask(mask: Sequence[int], w: int, h: int, iterations: int = 1) -> List[int]:
    return erode_mask(dilate_mask(mask, w, h, iterations), w, h, iterations)


def open_mask(mask: Sequence[int], w: int, h: int, iterations: int = 1) -> List[int]:
    return dilate_mask(erode_mask(mask, w, h, iterations), w, h, iterations)


def fill_holes(mask: Sequence[int], w: int, h: int) -> List[int]:
    """Fill all enclosed 0-pixel cavities not reachable from image border (4-connected)."""
    visited = [0] * (w * h)
    q: deque[int] = deque()
    for x in range(w):
        for y in (0, h - 1):
            idx = y * w + x
            if mask[idx] == 0 and not visited[idx]:
                visited[idx] = 1
                q.append(idx)
    for y in range(h):
        for x in (0, w - 1):
            idx = y * w + x
            if mask[idx] == 0 and not visited[idx]:
                visited[idx] = 1
                q.append(idx)
    while q:
        idx = q.popleft()
        y, x = divmod(idx, w)
        if x > 0:
            n = idx - 1
            if mask[n] == 0 and not visited[n]:
                visited[n] = 1
                q.append(n)
        if x + 1 < w:
            n = idx + 1
            if mask[n] == 0 and not visited[n]:
                visited[n] = 1
                q.append(n)
        if y > 0:
            n = idx - w
            if mask[n] == 0 and not visited[n]:
                visited[n] = 1
                q.append(n)
        if y + 1 < h:
            n = idx + w
            if mask[n] == 0 and not visited[n]:
                visited[n] = 1
                q.append(n)
    return [0 if visited[i] else 1 for i in range(w * h)]


def connected_components(
    mask: Sequence[int], w: int, h: int, eight_connected: bool = True
) -> Tuple[List[int], List[dict]]:
    labels = [0] * (w * h)
    comps: List[dict] = []
    cid = 0
    nbrs = (
        ((-1, -1), (0, -1), (1, -1), (-1, 0), (1, 0), (-1, 1), (0, 1), (1, 1))
        if eight_connected
        else ((0, -1), (-1, 0), (1, 0), (0, 1))
    )
    for y in range(h):
        off = y * w
        for x in range(w):
            i0 = off + x
            if mask[i0] == 0 or labels[i0] != 0:
                continue
            cid += 1
            q: deque[Tuple[int, int]] = deque([(x, y)])
            labels[i0] = cid
            min_x = max_x = x
            min_y = max_y = y
            area = 0
            while q:
                cx, cy = q.popleft()
                area += 1
                if cx < min_x:
                    min_x = cx
                if cx > max_x:
                    max_x = cx
                if cy < min_y:
                    min_y = cy
                if cy > max_y:
                    max_y = cy
                for dx, dy in nbrs:
                    nx, ny = cx + dx, cy + dy
                    if 0 <= nx < w and 0 <= ny < h:
                        ni = ny * w + nx
                        if mask[ni] != 0 and labels[ni] == 0:
                            labels[ni] = cid
                            q.append((nx, ny))
            comps.append(
                {
                    "id": cid,
                    "area": area,
                    "bbox": [min_x, min_y, max_x - min_x + 1, max_y - min_y + 1],
                }
            )
    return labels, comps


def bbox_of_alpha(im: Image.Image, alpha_thresh: int = 1) -> Tuple[int, int, int, int] | None:
    rgba = im.convert("RGBA")
    w, h = rgba.size
    a = rgba.getchannel("A").getdata()
    min_x, min_y, max_x, max_y = w, h, -1, -1
    for idx, av in enumerate(a):
        if av >= alpha_thresh:
            y, x = divmod(idx, w)
            if x < min_x:
                min_x = x
            if x > max_x:
                max_x = x
            if y < min_y:
                min_y = y
            if y > max_y:
                max_y = y
    if max_x < min_x:
        return None
    return (min_x, min_y, max_x - min_x + 1, max_y - min_y + 1)


def quantize_qfixed_rgb(acc_rgb: Tuple[float, float, float], exposure: float = 1.0) -> Tuple[float, float, float]:
    """Exact zero-safe Q_fixed post-accumulation max-channel quantization."""
    a0 = exposure * acc_rgb[0]
    a1 = exposure * acc_rgb[1]
    a2 = exposure * acc_rgb[2]
    m = max(a0, a1, a2)
    if m <= 1e-6:
        return (0.0, 0.0, 0.0)
    v = m / (1.0 + m)
    vq = math.floor(v * 6.0 + 0.5) / 6.0
    scale = vq / m
    return (a0 * scale, a1 * scale, a2 * scale)


def load_binary_mask(path: str, expected_size: Tuple[int, int] | None = None, threshold: int = 128) -> Tuple[List[int], int, int]:
    im = Image.open(path).convert("RGBA")
    if expected_size is not None and im.size != expected_size:
        im = im.resize(expected_size, Image.Resampling.NEAREST)
    w, h = im.size
    data = list(im.getdata())
    # If image has transparent background, alpha marks foreground; otherwise grayscale brightness marks white=1
    has_transparency = any(p[3] < 250 for p in data)
    if has_transparency:
        mask = [1 if p[3] >= threshold else 0 for p in data]
    else:
        mask = [1 if luminance((p[0], p[1], p[2])) >= threshold else 0 for p in data]
    return mask, w, h
