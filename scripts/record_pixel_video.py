#!/usr/bin/env python3
"""Pixel-crisp MP4 / GIF showcase recorder & loop seam / cadence validator (v4.0).

Solves two classic pixel-art video bugs:
  1. Odd-factor YUV420p chroma smearing (e.g. 480x270 x3 = 1440x810 blurs 1px red/amber details):
     automatically chooses an EVEN integer nearest-neighbor upscale (x2 or x4) or `--pix-fmt yuv444p`!
  2. Invisible loop seams & stuttery uneven stepped-FPS holds (e.g. 3-3-4 frame jitter):
     measures exact first-vs-last seam diff and frame-to-frame hold cadence before encoding.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from PIL import Image


def choose_even_upscale(w: int, h: int, target_max_w: int = 1920) -> int:
    """Choose the largest EVEN integer upscale factor (2, 4, 6...) fitting <= target_max_w."""
    if w >= target_max_w:
        return 1
    best = 2
    for factor in (2, 4, 6, 8):
        if w * factor <= target_max_w:
            best = factor
    return best


def find_ffmpeg() -> Optional[str]:
    for cand in (shutil.which("ffmpeg"), "/usr/local/bin/ffmpeg", "/opt/homebrew/bin/ffmpeg"):
        if cand and Path(cand).is_file():
            return str(cand)
    return None


def analyze_sequence_seam_and_cadence(frame_paths: Sequence[Path]) -> Dict[str, Any]:
    """Measure loop seam difference (first vs last) and stepped hold cadence uniformity."""
    if len(frame_paths) < 2:
        return {"frames": len(frame_paths), "seam_verdict": "TOO_SHORT", "cadence_verdict": "TOO_SHORT"}

    imgs: List[Image.Image] = []
    for p in frame_paths:
        with Image.open(p) as im:
            imgs.append(im.convert("RGB"))
    w, h = imgs[0].size
    total = max(1, w * h)

    def frame_diff_pct(a: Image.Image, b: Image.Image) -> float:
        pa, pb = a.load(), b.load()
        step = max(1, min(w, h) // 160)
        changed = 0
        checked = 0
        for y in range(0, h, step):
            for x in range(0, w, step):
                checked += 1
                ca, cb = pa[x, y], pb[x, y]
                if abs(ca[0] - cb[0]) + abs(ca[1] - cb[1]) + abs(ca[2] - cb[2]) >= 6:
                    changed += 1
        return (changed / float(max(1, checked))) * 100.0

    step_diffs = [frame_diff_pct(imgs[i], imgs[i + 1]) for i in range(len(imgs) - 1)]
    seam_diff = frame_diff_pct(imgs[-1], imgs[0])
    mean_step = sum(step_diffs) / float(max(1, len(step_diffs)))

    if seam_diff <= 0.001:
        seam_verdict = "SEAM_EXACT"
    elif mean_step > 0.01 and seam_diff <= max(1.8 * mean_step, 1.5):
        seam_verdict = "SEAM_OK"
    else:
        seam_verdict = "SEAM_POP"

    # Measure held-step run lengths (consecutive frames with <0.02% diff = held frame)
    holds: List[int] = []
    cur_hold = 1
    for d in step_diffs:
        if d < 0.02:
            cur_hold += 1
        else:
            holds.append(cur_hold)
            cur_hold = 1
    holds.append(cur_hold)
    inner_holds = holds[1:-1] if len(holds) > 2 else holds
    cadence_verdict = "CADENCE_OK"
    if inner_holds and (max(inner_holds) - min(inner_holds) > 1):
        cadence_verdict = "CADENCE_UNEVEN"

    return {
        "frames": len(frame_paths),
        "size": [w, h],
        "mean_step_diff_pct": round(mean_step, 3),
        "seam_diff_pct": round(seam_diff, 3),
        "seam_verdict": seam_verdict,
        "hold_lengths": inner_holds[:20],
        "cadence_verdict": cadence_verdict,
    }


def encode_pixel_video(
    frames_dir: Path,
    pattern: str,
    out_mp4: Path,
    fps: int = 24,
    upscale: Optional[int] = None,
    pix_fmt: str = "yuv420p",
    out_gif: Optional[Path] = None,
    check_only: bool = False,
) -> Dict[str, Any]:
    frame_paths = sorted(frames_dir.glob(pattern))
    if not frame_paths:
        raise FileNotFoundError(f"No frames matching `{pattern}` in {frames_dir}")

    analysis = analyze_sequence_seam_and_cadence(frame_paths)
    w, h = analysis["size"]
    scale = upscale if upscale is not None else choose_even_upscale(w, h)
    warnings: List[str] = []
    if pix_fmt == "yuv420p" and (scale % 2 == 1) and scale > 1:
        warnings.append(f"Odd upscale x{scale} with yuv420p can smear 1px pixel edges; prefer even upscale or --pix-fmt yuv444p.")

    result: Dict[str, Any] = {
        "status": "CHECK_ONLY" if check_only else "OK",
        "analysis": analysis,
        "upscale": scale,
        "output_size": [w * scale, h * scale],
        "pix_fmt": pix_fmt,
        "warnings": warnings,
    }
    if check_only:
        return result

    ffmpeg = find_ffmpeg()
    if not ffmpeg:
        result["status"] = "FFMPEG_MISSING"
        return result

    # Write concat demuxer list so arbitrary sorted PNG filenames work reliably
    list_file = out_mp4.parent / f".{out_mp4.stem}_frames.txt"
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    dur = 1.0 / float(max(1, fps))
    lines = []
    for p in frame_paths:
        esc = str(p.resolve()).replace("'", "'\\''")
        lines.append(f"file '{esc}'\nduration {dur:.6f}\n")
    # Repeat final frame per ffmpeg concat demuxer spec
    esc_last = str(frame_paths[-1].resolve()).replace("'", "'\\''")
    lines.append(f"file '{esc_last}'\n")
    list_file.write_text("".join(lines), encoding="utf-8")

    try:
        vf = f"scale={w * scale}:{h * scale}:flags=neighbor"
        cmd = [
            ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", str(list_file),
            "-vf", vf,
            "-r", str(fps),
            "-c:v", "libx264", "-crf", "14", "-preset", "slow",
            "-pix_fmt", pix_fmt, "-movflags", "+faststart",
            str(out_mp4),
        ]
        subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        result["mp4"] = str(out_mp4)

        if out_gif is not None:
            out_gif.parent.mkdir(parents=True, exist_ok=True)
            gif_scale = min(scale, 2)
            gvf = (
                f"scale={w * gif_scale}:{h * gif_scale}:flags=neighbor,"
                "split[s0][s1];[s0]palettegen=max_colors=256:stats_mode=diff[p];"
                "[s1][p]paletteuse=dither=none"
            )
            gcmd = [
                ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", str(list_file),
                "-vf", gvf, "-r", str(min(fps, 25)), str(out_gif),
            ]
            subprocess.run(gcmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            result["gif"] = str(out_gif)
    finally:
        list_file.unlink(missing_ok=True)
    return result


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Pixel-crisp MP4/GIF showcase encoder & loop seam/cadence validator (v4.0)")
    parser.add_argument("--frames-dir", type=Path, required=True)
    parser.add_argument("--pattern", type=str, default="f_*.png")
    parser.add_argument("--out", type=Path, required=True, help="Output .mp4 path")
    parser.add_argument("--gif", type=Path, default=None, help="Optional crisp nearest-neighbor palettegen .gif output")
    parser.add_argument("--fps", type=int, default=24)
    parser.add_argument("--upscale", type=int, default=None, help="Integer upscale factor (defaults to largest even factor <= 1920w)")
    parser.add_argument("--pix-fmt", choices=["yuv420p", "yuv444p"], default="yuv420p")
    parser.add_argument("--check-only", action="store_true", help="Only measure loop seam & cadence without invoking ffmpeg")
    args = parser.parse_args(argv)

    res = encode_pixel_video(
        frames_dir=args.frames_dir,
        pattern=args.pattern,
        out_mp4=args.out,
        fps=args.fps,
        upscale=args.upscale,
        pix_fmt=args.pix_fmt,
        out_gif=args.gif,
        check_only=args.check_only,
    )
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0 if res["status"] in ("OK", "CHECK_ONLY") else 2


if __name__ == "__main__":
    raise SystemExit(main())
