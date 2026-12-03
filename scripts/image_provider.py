#!/usr/bin/env python3
"""Unified Image Provider & Host-Native Cleanup CLI (pure Python stdlib + Pillow).

Supports:
  - host_native       (Zero API key; returns handoff spec + safe chroma key for built-in host tools like Codex Desktop / ChatGPT / Antigravity)
  - chroma-clean      (Zero API key; border chroma-key removal & binary-alpha cleanup for host-native sprite sheets)
  - openai_gpt_image  (OPENAI_API_KEY, POST /v1/images/generations & /v1/images/edits)
  - gemini_banana     (GEMINI_API_KEY, POST /v1beta/models/{model}:generateContent)
  - openai_compatible (custom OpenAI-compatible gateway/proxy)

Guarantees:
  - Zero mandatory third-party SDKs
  - Keys read strictly from environment variables (or gitignored .env.local), NEVER saved
  - Automatic white(255)->alpha(0) mask polarity conversion for OpenAI /images/edits
  - Automatic border chroma-key flood-fill -> hard binary alpha RGBA (preserving dark outlines on already-transparent PNGs)
  - Content-addressed SHA-256 disk cache + --dry-run + max_api_calls_per_run hard cap
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import io
import json
import os
import sys
import time
import urllib.error
import urllib.request
import uuid
from collections import deque
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _pixel_math import hex_to_rgb, pick_safe_chroma_key, rgb_to_hex  # noqa: E402


# ---------------------------------------------------------------------------
# Env & config loading (strict zero-secret-persistence)
# ---------------------------------------------------------------------------

def load_dotenv_local(start_dir: Path) -> None:
    """Optionally load .env.local without overwriting existing os.environ."""
    for candidate in (start_dir / ".env.local", start_dir.parent / ".env.local"):
        if not candidate.is_file():
            continue
        for raw in candidate.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            k = k.strip()
            v = v.strip().strip('"').strip("'")
            if k and k not in os.environ:
                os.environ[k] = v


def load_provider_config(config_path: Optional[Path]) -> Dict[str, Any]:
    if config_path and config_path.is_file():
        return json.loads(config_path.read_text(encoding="utf-8"))
    example = Path(__file__).resolve().parent.parent / "provider_config.example.json"
    return json.loads(example.read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# Image polarity & chroma-key helpers
# ---------------------------------------------------------------------------

def white_mask_to_openai_alpha_mask(mask_path: Path, target_size: Tuple[int, int]) -> bytes:
    """Convert canonical removal mask (white=255 = erase/inpaint) to OpenAI mask PNG (alpha=0 = edit hole)."""
    im = Image.open(mask_path).convert("RGBA")
    if im.size != target_size:
        im = im.resize(target_size, Image.Resampling.NEAREST)
    w, h = im.size
    src = list(im.getdata())
    out = Image.new("RGBA", (w, h))
    # White or opaque-mask pixels become alpha=0 (editable hole); kept pixels stay alpha=255
    has_trans = any(p[3] < 250 for p in src)
    dst = []
    for r, g, b, a in src:
        is_edit = (a >= 128) if has_trans else ((0.299 * r + 0.587 * g + 0.114 * b) >= 128.0)
        dst.append((0, 0, 0, 0) if is_edit else (0, 0, 0, 255))
    out.putdata(dst)
    buf = io.BytesIO()
    out.save(buf, format="PNG")
    return buf.getvalue()


def chroma_key_border_to_rgba(
    im: Image.Image,
    key_rgb: Optional[Tuple[int, int, int]] = None,
    tolerance: int = 42,
) -> Image.Image:
    """Flood-fill remove flat chroma backdrop from image borders and binarize alpha (0/255).

    If key_rgb is omitted and the input already has transparent corners (>=3 corners with alpha < 128),
    only binarize existing alpha to 0/255 so pure-black sprite outlines touching transparent borders are never eaten.
    """
    rgba = im.convert("RGBA")
    w, h = rgba.size
    px = list(rgba.getdata())

    corners = [px[0], px[w - 1], px[(h - 1) * w], px[h * w - 1]]
    if key_rgb is None and sum(1 for c in corners if c[3] < 128) >= 3:
        out_px = [
            (0, 0, 0, 0) if p[3] < 128 else (p[0], p[1], p[2], 255)
            for p in px
        ]
        out = Image.new("RGBA", (w, h))
        out.putdata(out_px)
        return out

    if key_rgb is None:
        key_rgb = (
            sorted(c[0] for c in corners)[1],
            sorted(c[1] for c in corners)[1],
            sorted(c[2] for c in corners)[1],
        )

    kr, kg, kb = key_rgb
    tol_sq = tolerance * tolerance

    def is_bg(p: Tuple[int, int, int, int]) -> bool:
        if p[3] < 128:
            return True
        dr, dg, db = p[0] - kr, p[1] - kg, p[2] - kb
        return (dr * dr + dg * dg + db * db) <= tol_sq

    visited = [0] * (w * h)
    q: deque[int] = deque()
    for x in range(w):
        for y in (0, h - 1):
            idx = y * w + x
            if not visited[idx] and is_bg(px[idx]):
                visited[idx] = 1
                q.append(idx)
    for y in range(h):
        for x in (0, w - 1):
            idx = y * w + x
            if not visited[idx] and is_bg(px[idx]):
                visited[idx] = 1
                q.append(idx)

    while q:
        idx = q.popleft()
        y, x = divmod(idx, w)
        for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
            if 0 <= nx < w and 0 <= ny < h:
                ni = ny * w + nx
                if not visited[ni] and is_bg(px[ni]):
                    visited[ni] = 1
                    q.append(ni)

    out_px = [
        (0, 0, 0, 0) if visited[i] else (px[i][0], px[i][1], px[i][2], 255)
        for i in range(w * h)
    ]
    out = Image.new("RGBA", (w, h))
    out.putdata(out_px)
    return out


# ---------------------------------------------------------------------------
# Multipart builder (stdlib only)
# ---------------------------------------------------------------------------

def build_multipart_form(
    fields: Sequence[Tuple[str, str]],
    files: Sequence[Tuple[str, str, bytes, str]],
) -> Tuple[bytes, str]:
    boundary = f"----PixelSceneBoundary{uuid.uuid4().hex}"
    chunks: List[bytes] = []
    for name, value in fields:
        chunks.append(
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="{name}"\r\n\r\n'
            f"{value}\r\n".encode("utf-8")
        )
    for field_name, filename, data, content_type in files:
        chunks.append(
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="{field_name}"; filename="{filename}"\r\n'
            f"Content-Type: {content_type}\r\n\r\n".encode("utf-8")
        )
        chunks.append(data)
        chunks.append(b"\r\n")
    chunks.append(f"--{boundary}--\r\n".encode("utf-8"))
    return b"".join(chunks), f"multipart/form-data; boundary={boundary}"


# ---------------------------------------------------------------------------
# Unified BYOK Client
# ---------------------------------------------------------------------------

class BudgetExceededError(RuntimeError):
    pass


class UnifiedImageClient:
    def __init__(
        self,
        config: Dict[str, Any],
        http_opener: Any = None,
        run_budget_file: Optional[Path] = None,
    ) -> None:
        self.config = config
        self.http_opener = http_opener or urllib.request.urlopen
        g = config.get("guardrails", {})
        self.dry_run: bool = bool(g.get("dry_run", False))
        self.max_calls: int = int(g.get("max_api_calls_per_run", 8))
        self.cache_dir = Path(g.get("cache_dir", "work/api_cache"))
        self.max_retries: int = int(g.get("max_retries", 2))
        self.retry_backoff: List[float] = [float(x) for x in g.get("retry_backoff_sec", [2, 6])]
        self.run_budget_file = run_budget_file
        self.calls_made = 0

    def _resolve_provider(self, task: str, explicit_provider: Optional[str]) -> Tuple[str, Dict[str, Any]]:
        if explicit_provider:
            pid = explicit_provider
        else:
            pid = self.config.get("task_routing", {}).get(task) or self.config.get("default_provider")
        providers = self.config.get("providers", {})
        if pid not in providers:
            raise ValueError(f"Unknown provider '{pid}'. Available: {sorted(providers.keys())}")
        return pid, providers[pid]

    def _get_api_key(self, prov: Dict[str, Any], pid: str) -> str:
        env_name = prov.get("api_key_env", "")
        key = os.environ.get(env_name, "").strip() if env_name else ""
        if not key:
            raise RuntimeError(
                f"Missing API key for provider '{pid}'. Export environment variable {env_name} (or place it in .env.local)."
            )
        return key

    def _budget_check_and_increment(self) -> None:
        if self.run_budget_file is not None:
            prior = 0
            if self.run_budget_file.is_file():
                prior = int(json.loads(self.run_budget_file.read_text(encoding="utf-8")).get("calls", 0))
            if prior >= self.max_calls:
                raise BudgetExceededError(
                    f"API call budget cap reached ({prior}/{self.max_calls}). Increase guardrails.max_api_calls_per_run to proceed."
                )
            self.calls_made += 1
            self.run_budget_file.parent.mkdir(parents=True, exist_ok=True)
            self.run_budget_file.write_text(
                json.dumps({"calls": prior + 1, "max_calls": self.max_calls}, indent=2),
                encoding="utf-8",
            )
            return

        if self.calls_made >= self.max_calls:
            raise BudgetExceededError(
                f"API call budget cap reached ({self.calls_made}/{self.max_calls}). Increase guardrails.max_api_calls_per_run to proceed."
            )
        self.calls_made += 1

    def _cache_key(self, payload_meta: Dict[str, Any], file_paths: Sequence[Path]) -> str:
        h = hashlib.sha256()
        h.update(json.dumps(payload_meta, sort_keys=True, ensure_ascii=True).encode("utf-8"))
        for p in file_paths:
            h.update(p.name.encode("utf-8"))
            h.update(p.read_bytes())
        return h.hexdigest()

    def _http_post_json(self, url: str, headers: Dict[str, str], body: bytes, timeout: int) -> Dict[str, Any]:
        last_err: Optional[Exception] = None
        for attempt in range(self.max_retries + 1):
            req = urllib.request.Request(url, data=body, headers=headers, method="POST")
            try:
                with self.http_opener(req, timeout=timeout) as resp:
                    return json.loads(resp.read().decode("utf-8"))
            except urllib.error.HTTPError as e:
                err_body = e.read().decode("utf-8", errors="replace")[:400]
                last_err = RuntimeError(f"HTTP {e.code} from {url}: {err_body}")
                if e.code in (429, 500, 502, 503, 504) and attempt < self.max_retries:
                    delay = self.retry_backoff[min(attempt, len(self.retry_backoff) - 1)]
                    time.sleep(delay)
                    continue
                raise last_err
            except Exception as e:
                last_err = e
                if attempt < self.max_retries:
                    delay = self.retry_backoff[min(attempt, len(self.retry_backoff) - 1)]
                    time.sleep(delay)
                    continue
                raise
        raise RuntimeError(f"Request failed: {last_err}")

    def _call_openai_image(
        self,
        prov: Dict[str, Any],
        pid: str,
        prompt: str,
        image_paths: Sequence[Path],
        mask_path: Optional[Path],
        transparent_bg: bool,
        size: Optional[str],
    ) -> Image.Image:
        api_key = self._get_api_key(prov, pid)
        base_url = prov.get("base_url", "https://api.openai.com/v1").rstrip("/")
        model = prov.get("model", "gpt-image-2.6-flare")
        timeout = int(prov.get("timeout_sec", 120))
        req_size = size or prov.get("size", "1024x1024")
        quality = prov.get("quality", "high")
        bg = "transparent" if transparent_bg else "opaque"

        if not image_paths:
            url = f"{base_url}/images/generations"
            payload = {
                "model": model,
                "prompt": prompt,
                "size": req_size,
                "quality": quality,
                "background": bg,
                "output_format": "png",
            }
            headers = {
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            }
            resp = self._http_post_json(url, headers, json.dumps(payload).encode("utf-8"), timeout)
        else:
            url = f"{base_url}/images/edits"
            fields = [
                ("model", model),
                ("prompt", prompt),
                ("size", req_size),
                ("quality", quality),
                ("background", bg),
                ("output_format", "png"),
            ]
            files: List[Tuple[str, str, bytes, str]] = []
            first_size = Image.open(image_paths[0]).size
            for idx, p in enumerate(image_paths):
                buf = io.BytesIO()
                Image.open(p).convert("RGBA").save(buf, format="PNG")
                files.append(("image[]", f"ref_{idx}.png", buf.getvalue(), "image/png"))
            if mask_path is not None:
                mask_bytes = white_mask_to_openai_alpha_mask(mask_path, first_size)
                files.append(("mask", "mask.png", mask_bytes, "image/png"))
            body, ctype = build_multipart_form(fields, files)
            headers = {
                "Authorization": f"Bearer {api_key}",
                "Content-Type": ctype,
            }
            resp = self._http_post_json(url, headers, body, timeout)

        data0 = resp["data"][0]
        if "b64_json" in data0:
            raw = base64.b64decode(data0["b64_json"])
        elif "url" in data0:
            with self.http_opener(urllib.request.Request(data0["url"]), timeout=timeout) as r:
                raw = r.read()
        else:
            raise RuntimeError(f"Unexpected OpenAI image response keys: {list(data0.keys())}")
        return Image.open(io.BytesIO(raw)).convert("RGBA")

    def _call_gemini_banana(
        self,
        prov: Dict[str, Any],
        pid: str,
        prompt: str,
        image_paths: Sequence[Path],
        aspect_ratio: Optional[str],
        image_size: Optional[str],
        chroma_key_rgb: Optional[Tuple[int, int, int]],
    ) -> Image.Image:
        api_key = self._get_api_key(prov, pid)
        base_url = prov.get("base_url", "https://generativelanguage.googleapis.com/v1beta").rstrip("/")
        model = prov.get("model", "gemini-3.1-flash-image-preview")
        timeout = int(prov.get("timeout_sec", 120))

        parts: List[Dict[str, Any]] = []
        for p in image_paths:
            buf = io.BytesIO()
            Image.open(p).convert("RGB").save(buf, format="PNG")
            parts.append(
                {
                    "inlineData": {
                        "mimeType": "image/png",
                        "data": base64.b64encode(buf.getvalue()).decode("ascii"),
                    }
                }
            )
        final_prompt = prompt
        if chroma_key_rgb is not None:
            key_hex = rgb_to_hex(chroma_key_rgb)
            final_prompt = (
                f"{prompt}\nRender all isolated sprites cleanly on a completely flat, solid, "
                f"unshaded {key_hex} background with zero drop shadows and crisp pixel edges."
            )
        parts.append({"text": final_prompt})

        img_cfg: Dict[str, Any] = {}
        if aspect_ratio:
            img_cfg["aspectRatio"] = aspect_ratio
        req_img_size = image_size or prov.get("image_size")
        if req_img_size:
            img_cfg["imageSize"] = req_img_size

        gen_cfg: Dict[str, Any] = {"responseModalities": ["IMAGE"]}
        if img_cfg:
            gen_cfg["imageConfig"] = img_cfg

        payload = {"contents": [{"parts": parts}], "generationConfig": gen_cfg}
        url = f"{base_url}/models/{model}:generateContent"
        headers = {
            "x-goog-api-key": api_key,
            "Content-Type": "application/json",
        }
        resp = self._http_post_json(url, headers, json.dumps(payload).encode("utf-8"), timeout)

        img_bytes: Optional[bytes] = None
        for cand in resp.get("candidates", []):
            for part in cand.get("content", {}).get("parts", []):
                inline = part.get("inlineData") or part.get("inline_data")
                if inline and "data" in inline:
                    img_bytes = base64.b64decode(inline["data"])
                    break
            if img_bytes:
                break
        if not img_bytes:
            raise RuntimeError(f"Gemini response did not contain image inlineData: {json.dumps(resp)[:400]}")

        im = Image.open(io.BytesIO(img_bytes)).convert("RGBA")
        if chroma_key_rgb is not None:
            im = chroma_key_border_to_rgba(im, key_rgb=chroma_key_rgb)
        return im

    def execute(
        self,
        task: str,
        prompt: str,
        out_path: Path,
        image_paths: Sequence[Path] = (),
        mask_path: Optional[Path] = None,
        provider_override: Optional[str] = None,
        transparent_bg: bool = False,
        aspect_ratio: Optional[str] = None,
        size: Optional[str] = None,
        palette_hex: Sequence[str] = (),
        dry_run_override: Optional[bool] = None,
    ) -> Dict[str, Any]:
        pid, prov = self._resolve_provider(task, provider_override)
        ptype = prov.get("type", pid)
        is_dry = self.dry_run if dry_run_override is None else dry_run_override

        chroma_rgb: Optional[Tuple[int, int, int]] = None
        if transparent_bg and ptype in ("gemini_banana", "host_native"):
            pal_rgb = [hex_to_rgb(h) for h in palette_hex] if palette_hex else []
            chroma_rgb = pick_safe_chroma_key(pal_rgb)

        if ptype == "host_native":
            next_steps = (
                [
                    "Generate the packed sprite sheet using the host's built-in image tool (transparent background or flat solid chroma backdrop).",
                    "Run `scripts/image_provider.py chroma-clean --image <raw_sheet.png> --out <out_rgba.png>` -> `scripts/sheet_slicer.py` -> `scripts/pixel_clean.py`.",
                ]
                if task == "sheet"
                else [
                    "Edit the reference plate directly using the host's built-in image tool matching the exact aspect ratio.",
                    "Pass the raw edited image through `scripts/plate_stitch.py --base <base.png> --edit <raw.png> --inpaint-mask <mask.png> --out <stitched.png>` for 0 px drift outside mask.",
                ]
            )
            return {
                "status": "HOST_NATIVE_HANDOFF",
                "task": task,
                "provider": pid,
                "provider_type": ptype,
                "model": prov.get("model", "host-builtin-image-tool"),
                "requires_api_key": False,
                "api_calls_used": 0,
                "inputs": [str(p) for p in image_paths],
                "mask": str(mask_path) if mask_path else None,
                "transparent_bg": transparent_bg,
                "chroma_key": rgb_to_hex(chroma_rgb) if chroma_rgb else None,
                "output": str(out_path),
                "next_steps": next_steps,
            }

        cache_meta = {
            "task": task,
            "provider": pid,
            "type": ptype,
            "model": prov.get("model"),
            "prompt": prompt,
            "transparent_bg": transparent_bg,
            "aspect_ratio": aspect_ratio,
            "size": size or prov.get("size") or prov.get("image_size"),
            "chroma": rgb_to_hex(chroma_rgb) if chroma_rgb else None,
        }
        all_files = list(image_paths) + ([mask_path] if mask_path else [])
        ckey = self._cache_key(cache_meta, all_files)
        cache_file = self.cache_dir / f"{ckey}.png"

        if cache_file.is_file():
            out_path.parent.mkdir(parents=True, exist_ok=True)
            Image.open(cache_file).save(out_path)
            return {
                "status": "CACHE_HIT",
                "task": task,
                "provider": pid,
                "model": prov.get("model"),
                "cache_key": ckey,
                "output": str(out_path),
                "api_calls_used": 0,
            }

        if is_dry:
            return {
                "status": "DRY_RUN",
                "task": task,
                "provider": pid,
                "provider_type": ptype,
                "model": prov.get("model"),
                "inputs": [str(p) for p in image_paths],
                "mask": str(mask_path) if mask_path else None,
                "transparent_bg": transparent_bg,
                "chroma_key": rgb_to_hex(chroma_rgb) if chroma_rgb else None,
                "cache_key": ckey,
                "output": str(out_path),
            }

        self._budget_check_and_increment()

        if ptype in ("openai_gpt_image", "openai_compatible"):
            im = self._call_openai_image(
                prov=prov,
                pid=pid,
                prompt=prompt,
                image_paths=image_paths,
                mask_path=mask_path,
                transparent_bg=transparent_bg,
                size=size,
            )
        elif ptype == "gemini_banana":
            im = self._call_gemini_banana(
                prov=prov,
                pid=pid,
                prompt=prompt,
                image_paths=image_paths,
                aspect_ratio=aspect_ratio,
                image_size=size,
                chroma_key_rgb=chroma_rgb,
            )
        else:
            raise ValueError(f"Unsupported provider type: {ptype}")

        self.cache_dir.mkdir(parents=True, exist_ok=True)
        im.save(cache_file, format="PNG")
        out_path.parent.mkdir(parents=True, exist_ok=True)
        im.save(out_path, format="PNG")
        return {
            "status": "OK",
            "task": task,
            "provider": pid,
            "model": prov.get("model"),
            "size": list(im.size),
            "cache_key": ckey,
            "output": str(out_path),
            "api_calls_used": 1,
        }


def clean_host_sheet_chroma(
    input_path: Path,
    out_path: Path,
    key_hex: Optional[str] = None,
    tolerance: int = 42,
) -> Dict[str, Any]:
    """Strip solid chroma backdrop (or binarize existing alpha) on a host-native sprite sheet."""
    im = Image.open(input_path).convert("RGBA")
    key_rgb = hex_to_rgb(key_hex) if key_hex else None
    cleaned = chroma_key_border_to_rgba(im, key_rgb=key_rgb, tolerance=tolerance)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    cleaned.save(out_path, format="PNG")
    alpha_vals = [p[3] for p in cleaned.getdata()]
    transparent_px = sum(1 for a in alpha_vals if a == 0)
    opaque_px = sum(1 for a in alpha_vals if a == 255)
    return {
        "status": "OK",
        "task": "chroma-clean",
        "input": str(input_path),
        "output": str(out_path),
        "size": list(cleaned.size),
        "key_hex": key_hex or "auto",
        "tolerance": tolerance,
        "transparent_pixels": transparent_px,
        "opaque_pixels": opaque_px,
        "api_calls_used": 0,
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    load_dotenv_local(Path.cwd())
    parser = argparse.ArgumentParser(description="Unified Image Provider & Host-Native Cleanup CLI")
    parser.add_argument("task", choices=["reproject", "edit", "sheet", "chroma-clean"], help="Image operation")
    parser.add_argument("--config", type=Path, default=None, help="Path to provider_config.json")
    parser.add_argument("--provider", type=str, default=None, help="Override provider id (e.g. host_native, openai_gpt_image, gemini_banana)")
    parser.add_argument("--prompt", type=str, default="", help="Text instruction (required for reproject/edit/sheet)")
    parser.add_argument("--image", type=Path, action="append", default=[], help="Input/reference PNG(s)")
    parser.add_argument("--mask", type=Path, default=None, help="Removal/edit mask PNG (white=255 = edit)")
    parser.add_argument("--out", type=Path, required=True, help="Output RGBA PNG path")
    parser.add_argument("--transparent", action="store_true", help="Request transparent RGBA output")
    parser.add_argument("--aspect-ratio", type=str, default=None, help="Aspect ratio e.g. 16:9 or 1:1")
    parser.add_argument("--size", type=str, default=None, help="Size e.g. 1024x1024 or 2K")
    parser.add_argument("--palette-json", type=Path, default=None, help="Optional master_palette.json for safe chroma key")
    parser.add_argument("--key-hex", type=str, default=None, help="Optional explicit hex chroma backdrop for chroma-clean (e.g. #ff00ff)")
    parser.add_argument("--tolerance", type=int, default=42, help="Chroma tolerance for chroma-clean (default 42)")
    parser.add_argument("--budget-file", type=Path, default=None, help="Optional per-run call counter JSON")
    parser.add_argument("--dry-run", action="store_true", help="Print planned request without calling API")
    args = parser.parse_args(argv)

    if args.task == "chroma-clean":
        if not args.image:
            parser.error("chroma-clean requires --image <raw_sheet.png>")
        res = clean_host_sheet_chroma(
            input_path=args.image[0],
            out_path=args.out,
            key_hex=args.key_hex,
            tolerance=args.tolerance,
        )
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0

    if not args.prompt:
        parser.error(f"{args.task} requires --prompt")

    cfg = load_provider_config(args.config)
    pal_hex: List[str] = []
    if args.palette_json and args.palette_json.is_file():
        pal_data = json.loads(args.palette_json.read_text(encoding="utf-8"))
        pal_hex = pal_data.get("colors_hex", pal_data) if isinstance(pal_data, dict) else list(pal_data)

    client = UnifiedImageClient(cfg, run_budget_file=args.budget_file)
    res = client.execute(
        task=args.task,
        prompt=args.prompt,
        out_path=args.out,
        image_paths=args.image,
        mask_path=args.mask,
        provider_override=args.provider,
        transparent_bg=args.transparent or (args.task == "sheet"),
        aspect_ratio=args.aspect_ratio,
        size=args.size,
        palette_hex=pal_hex,
        dry_run_override=True if args.dry_run else None,
    )
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
