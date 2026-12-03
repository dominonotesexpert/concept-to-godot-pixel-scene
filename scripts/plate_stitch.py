#!/usr/bin/env python3
"""Zero-drift mask plate stitcher.

Copies pixels from an AI-edited/inpainted image STRICTLY inside the dilated `inpaint_mask`,
and preserves the prior master/plate pixel-for-pixel (0 px drift!) everywhere outside the mask.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Optional, Sequence

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _pixel_math import dilate_mask, load_binary_mask  # noqa: E402


def stitch_plate(
    base_path: Path,
    edit_path: Path,
    inpaint_mask_path: Path,
    out_path: Path,
    dilate_px: int = 1,
) -> dict:
    base_im = Image.open(base_path).convert("RGBA")
    w, h = base_im.size
    edit_im = Image.open(edit_path).convert("RGBA")
    orig_edit_size = edit_im.size
    base_ar = w / float(h)
    edit_ar = orig_edit_size[0] / float(orig_edit_size[1])
    aspect_ratio_delta = round(abs(edit_ar - base_ar) / base_ar, 4)
    if edit_im.size != (w, h):
        edit_im = edit_im.resize((w, h), Image.Resampling.NEAREST)

    mask, mw, mh = load_binary_mask(str(inpaint_mask_path), expected_size=(w, h))
    if dilate_px > 0:
        mask = dilate_mask(mask, mw, mh, radius=dilate_px)

    base_px = list(base_im.getdata())
    edit_px = list(edit_im.getdata())
    out_px = []
    replaced = 0
    for i, m in enumerate(mask):
        if m:
            ep = edit_px[i]
            out_px.append((ep[0], ep[1], ep[2], 255))
            replaced += 1
        else:
            out_px.append(base_px[i])

    out_im = Image.new("RGBA", (w, h))
    out_im.putdata(out_px)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_im.save(out_path, format="PNG")

    # Self-verify 0 px drift outside mask
    outside_diff = sum(
        1 for i, m in enumerate(mask) if (not m) and out_px[i] != base_px[i]
    )
    res = {
        "status": "OK" if outside_diff == 0 else "DRIFT_ERROR",
        "size": [w, h],
        "edit_original_size": list(orig_edit_size),
        "aspect_ratio_delta": aspect_ratio_delta,
        "replaced_pixels": replaced,
        "outside_drift_pixels": outside_diff,
        "output": str(out_path),
    }
    if aspect_ratio_delta > 0.03:
        res["aspect_warning"] = (
            f"Edited image aspect ratio ({orig_edit_size[0]}x{orig_edit_size[1]}) differs from base "
            f"({w}x{h}) by {aspect_ratio_delta * 100:.1f}%; regenerate matching base aspect ratio or align/crop before stitching."
        )
    return res


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Zero-drift mask plate stitcher")
    parser.add_argument("--base", type=Path, required=True, help="Prior master or mid_plate PNG")
    parser.add_argument("--edit", type=Path, required=True, help="AI edited/inpainted plate PNG")
    parser.add_argument("--inpaint-mask", type=Path, required=True, help="Binary mask PNG (white=255 = replace)")
    parser.add_argument("--out", type=Path, required=True, help="Output stitched plate PNG")
    parser.add_argument("--dilate", type=int, default=1, help="Mask dilation in pixels (default 1)")
    args = parser.parse_args(argv)

    res = stitch_plate(args.base, args.edit, args.inpaint_mask, args.out, dilate_px=args.dilate)
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0 if res["outside_drift_pixels"] == 0 else 2


if __name__ == "__main__":
    raise SystemExit(main())
