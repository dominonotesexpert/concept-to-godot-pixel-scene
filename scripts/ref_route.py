#!/usr/bin/env python3
"""On-demand reference router for concept-to-godot-pixel-scene v4.0.

Prevents Agents from loading irrelevant genre instructions into context, and lets lint/QA errors
point directly to exact reference sections (`scripts/ref_route.py 04 2`).

Usage:
  python3 scripts/ref_route.py --scene-kind <cinematic_sideview|topdown_village|cyberpunk_rain|interior_dungeon|pure_nature> [--phase 1..5]
  python3 scripts/ref_route.py <01|02|03|04> [section_number]
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

SKILL_ROOT = Path(__file__).resolve().parent.parent
REFS_DIR = SKILL_ROOT / "references"

REF_FILES: Dict[str, str] = {
    "01": "01-concept-intake-and-peeling.md",
    "02": "02-godot-architecture-rules.md",
    "03": "03-benchmark-pitfalls-and-qa.md",
    "04": "04-lighting-world-color-and-foliage-rules.md",
}

SCENE_ROUTES: Dict[str, Dict[str, Any]] = {
    "cinematic_sideview": {
        "summary": "Side-view / deep-parallax cinematic scene (rainy stall, ruined station, sunset rooftop, harbor).",
        "phases": {
            "1": [("01", "0"), ("01", "1"), ("01", "2")],
            "2": [("01", "3"), ("01", "4")],
            "3": [("04", "1"), ("04", "3")],
            "4": [("02", "1"), ("02", "2"), ("02", "3"), ("04", "1"), ("04", "4")],
            "5": [("03", "2"), ("03", "3"), ("03", "4")],
        },
        "skip": "3/4 top-down walkable bridge portals & Bayer roof see-through (unless player walks behind overhangs).",
    },
    "topdown_village": {
        "summary": "3/4 top-down RPG village / town with walkable bridges, Y-sort trees, and Bayer roof occlusion.",
        "phases": {
            "1": [("01", "0"), ("01", "1"), ("01", "2")],
            "2": [("01", "3"), ("01", "4")],
            "3": [("04", "1"), ("04", "2"), ("04", "3")],
            "4": [("02", "1"), ("02", "2"), ("02", "4"), ("02", "5"), ("04", "4")],
            "5": [("03", "1"), ("03", "2"), ("03", "3"), ("03", "4")],
        },
        "skip": "Indoor wall shadowcasting unless enterable interior.",
    },
    "cyberpunk_rain": {
        "summary": "Nocturnal rainy neon alley / wet asphalt puddle reflections + animated emissive signage.",
        "phases": {
            "1": [("01", "0"), ("01", "2")],
            "2": [("01", "3"), ("01", "4")],
            "3": [("04", "1"), ("04", "3")],
            "4": [("02", "1"), ("02", "2"), ("04", "1"), ("04", "4")],
            "5": [("03", "1"), ("03", "2"), ("03", "3"), ("03", "4")],
        },
        "skip": "Broadleaf canopy wind splitting & pastoral meadow tall grass.",
    },
    "interior_dungeon": {
        "summary": "Interior shrine / clocktower / dungeon with volumetric shafts, dust motes, and wall-occluded lights.",
        "phases": {
            "1": [("01", "0"), ("01", "2")],
            "2": [("01", "3"), ("01", "4")],
            "3": [("04", "1")],
            "4": [("02", "1"), ("02", "2"), ("04", "1"), ("04", "4")],
            "5": [("03", "1"), ("03", "2"), ("03", "3"), ("03", "4")],
        },
        "skip": "Parallax sky bands, outdoor riverbank erosion, and broadleaf trees.",
    },
    "pure_nature": {
        "summary": "Natural forest / river / meadow scene with layered foliage, water SDF, critters, and shafts.",
        "phases": {
            "1": [("01", "0"), ("01", "1")],
            "2": [("01", "3"), ("01", "4")],
            "3": [("04", "1"), ("04", "2"), ("04", "3")],
            "4": [("02", "1"), ("02", "2"), ("02", "3"), ("02", "4"), ("04", "4")],
            "5": [("03", "2"), ("03", "3"), ("03", "4")],
        },
        "skip": "Building roof Bayer occlusion, neon emissive slots, and street puddles.",
    },
}


def parse_sections(ref_key: str) -> List[Tuple[str, str, str]]:
    """Return list of (section_number, heading_title, section_text) for `## N. Title` blocks."""
    fname = REF_FILES.get(ref_key)
    if not fname:
        raise ValueError(f"Unknown ref key `{ref_key}`. Valid: {sorted(REF_FILES.keys())}")
    p = REFS_DIR / fname
    text = p.read_text(encoding="utf-8")
    matches = list(re.finditer(r"^##\s+(\d+(?:\.\d+)?)\.\s+(.+)$", text, flags=re.MULTILINE))
    out: List[Tuple[str, str, str]] = []
    for i, m in enumerate(matches):
        start = m.start()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        out.append((m.group(1), m.group(2).strip(), text[start:end].strip()))
    return out


def get_section(ref_key: str, sec_num: str) -> Tuple[str, str]:
    for num, title, body in parse_sections(ref_key):
        if num == sec_num:
            return title, body
    avail = [num for num, _, _ in parse_sections(ref_key)]
    raise ValueError(f"Ref {ref_key} has no section `{sec_num}` (available: {avail})")


def format_route(scene_kind: str, phase: Optional[str] = None) -> str:
    cfg = SCENE_ROUTES[scene_kind]
    lines = [
        f"ROUTE: {scene_kind} — {cfg['summary']}",
        f"SKIP:  {cfg['skip']}",
    ]
    phases = [phase] if phase else sorted(cfg["phases"].keys())
    for ph in phases:
        refs = cfg["phases"].get(ph, [])
        total_b = 0
        parts: List[str] = []
        for rk, sn in refs:
            try:
                title, body = get_section(rk, sn)
                total_b += len(body.encode("utf-8"))
                parts.append(f"{rk} §{sn} ({title})")
            except ValueError:
                parts.append(f"{rk} §{sn}")
        lines.append(f"  Phase {ph} ({total_b / 1000.0:.1f} KB): " + " · ".join(parts))
    lines.append("Read one section on demand: python3 scripts/ref_route.py <01|02|03|04> <section>")
    return "\n".join(lines)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="On-demand reference router for concept-to-godot-pixel-scene v4.0")
    parser.add_argument("ref_key", nargs="?", choices=sorted(REF_FILES.keys()))
    parser.add_argument("section", nargs="?", default=None)
    parser.add_argument("--scene-kind", choices=sorted(SCENE_ROUTES.keys()), default=None)
    parser.add_argument("--phase", choices=["1", "2", "3", "4", "5"], default=None)
    args = parser.parse_args(argv)

    if args.scene_kind:
        print(format_route(args.scene_kind, args.phase))
        return 0
    if not args.ref_key:
        parser.print_help()
        return 2
    if args.section is None:
        secs = parse_sections(args.ref_key)
        print(f"Sections in references/{REF_FILES[args.ref_key]}:")
        for num, title, body in secs:
            print(f"  {args.ref_key} §{num:<4} ({len(body.encode('utf-8'))/1000.0:4.1f} KB)  {title}")
        return 0
    title, body = get_section(args.ref_key, args.section)
    print(f"=== references/{REF_FILES[args.ref_key]} §{args.section}: {title} ===\n")
    print(body)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
