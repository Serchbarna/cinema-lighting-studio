"""
Cinema Lighting Forensics Studio — Clean Objective Spot Meter & Colorimeter
===========================================================================
Lightweight, deterministic measurement helper (NO brittle azimuth/dual-color guesses).
Provides objective luminance (EV stops), contrast ratios, hex colors, saturation,
and approximate CCT (McCamy) to support direct visual inspection by the DP/agent.
"""

import argparse
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw


def load_srgb(path: str | Path, max_w: int = 960) -> np.ndarray:
    img = Image.open(path).convert("RGB")
    if img.width > max_w:
        h = max(1, int(round(img.height * (max_w / img.width))))
        img = img.resize((max_w, h), Image.Resampling.LANCZOS)
    return np.asarray(img, dtype=np.float32) / 255.0


def srgb_to_linear(rgb: np.ndarray) -> np.ndarray:
    return np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)


def linear_luma(lin: np.ndarray) -> np.ndarray:
    return 0.2126 * lin[..., 0] + 0.7152 * lin[..., 1] + 0.0722 * lin[..., 2]


def rgb_to_cct_k(r: float, g: float, b: float) -> int:
    # Linear RGB -> CIE XYZ (sRGB D65) -> McCamy CCT approximation
    X = 0.4124564 * r + 0.3575761 * g + 0.1804375 * b
    Y = 0.2126729 * r + 0.7151522 * g + 0.0721750 * b
    Z = 0.0193339 * r + 0.1191920 * g + 0.9503041 * b
    s = X + Y + Z
    if s < 1e-6:
        return 6500
    x, y = X / s, Y / s
    denom = 0.1858 - y
    if abs(denom) < 1e-4:
        return 6500
    n = (x - 0.3320) / denom
    cct = 449.0 * (n ** 3) + 3525.0 * (n ** 2) + 6823.3 * n + 5520.33
    return int(max(1800, min(14000, round(cct))))


def sample_region(lin: np.ndarray, srgb: np.ndarray, box_pct: tuple[float, float, float, float]) -> dict:
    H, W, _ = lin.shape
    x0 = max(0, min(W - 1, int(box_pct[0] / 100.0 * W)))
    y0 = max(0, min(H - 1, int(box_pct[1] / 100.0 * H)))
    x1 = max(x0 + 1, min(W, int(box_pct[2] / 100.0 * W)))
    y1 = max(y0 + 1, min(H, int(box_pct[3] / 100.0 * H)))

    sub_lin = lin[y0:y1, x0:x1]
    sub_srgb = srgb[y0:y1, x0:x1]
    lum = linear_luma(sub_lin)

    med_l = float(np.percentile(lum, 50))
    p90_l = float(np.percentile(lum, 90))
    mean_lin = sub_lin.reshape(-1, 3).mean(axis=0)
    mean_srgb = sub_srgb.reshape(-1, 3).mean(axis=0)
    r8, g8, b8 = [int(max(0, min(255, round(float(c) * 255)))) for c in mean_srgb]

    mx, mn = float(mean_srgb.max()), float(mean_srgb.min())
    sat = 0.0 if mx < 1e-5 else ((mx - mn) / mx) * 100.0

    return {
        "luma_p50": round(med_l, 4),
        "luma_p90": round(p90_l, 4),
        "hex": f"#{r8:02x}{g8:02x}{b8:02x}",
        "sat_pct": round(sat, 1),
        "cct_k": rgb_to_cct_k(float(mean_lin[0]), float(mean_lin[1]), float(mean_lin[2])),
    }


def analyze_frame(image_path: str | Path) -> dict:
    """Return objective exposure, aspect ratio, and 5-zone color/luma telemetry."""
    with Image.open(image_path) as im:
        orig_w, orig_h = im.size
    srgb = load_srgb(image_path)
    lin = srgb_to_linear(srgb)
    lum = linear_luma(lin)

    p10 = float(np.percentile(lum, 10))
    p50 = float(np.percentile(lum, 50))
    p90 = float(np.percentile(lum, 90))
    dr_stops = round(math.log2(max(1e-4, p90) / max(1e-4, p10)), 2)

    zones = {
        "left": sample_region(lin, srgb, (4, 15, 30, 85)),
        "center": sample_region(lin, srgb, (35, 15, 65, 85)),
        "right": sample_region(lin, srgb, (70, 15, 96, 85)),
        "top_bg": sample_region(lin, srgb, (20, 3, 80, 22)),
        "bottom": sample_region(lin, srgb, (20, 75, 80, 97)),
    }

    return {
        "resolution": [orig_w, orig_h],
        "aspect_ratio": round(orig_w / max(1, orig_h), 3),
        "global_luma": {
            "p10_shadows": round(p10, 4),
            "p50_midtones": round(p50, 4),
            "p90_highlights": round(p90, 4),
            "contrast_stops_p90_p10": dr_stops,
        },
        "zones": zones,
    }


def compare_spot_meter(ref_path: str | Path, render_path: str | Path) -> dict:
    """
    Objective EV-stop and color delta comparison between reference frame and Blender render.
    Designed to support direct visual side-by-side inspection (NOT a blind auto-pass gate).
    """
    ref_srgb = load_srgb(ref_path)
    ren_srgb = load_srgb(render_path)
    ref_lin, ren_lin = srgb_to_linear(ref_srgb), srgb_to_linear(ren_srgb)
    ref_lum, ren_lum = linear_luma(ref_lin), linear_luma(ren_lin)

    def ev_diff(a: float, b: float) -> float:
        return round(math.log2(max(1e-4, a) / max(1e-4, b)), 2)

    global_ev = {
        "shadows_p10_delta_ev": ev_diff(float(np.percentile(ren_lum, 10)), float(np.percentile(ref_lum, 10))),
        "midtones_p50_delta_ev": ev_diff(float(np.percentile(ren_lum, 50)), float(np.percentile(ref_lum, 50))),
        "highlights_p90_delta_ev": ev_diff(float(np.percentile(ren_lum, 90)), float(np.percentile(ref_lum, 90))),
    }

    region_defs = {
        "left": (4, 15, 32, 85),
        "center": (34, 15, 66, 85),
        "right": (68, 15, 96, 85),
        "top_bg": (20, 3, 80, 22),
    }
    zones = {}
    for name, box in region_defs.items():
        mr = sample_region(ref_lin, ref_srgb, box)
        mb = sample_region(ren_lin, ren_srgb, box)
        d_ev = ev_diff(mb["luma_p50"], mr["luma_p50"])
        zones[name] = {
            "ref_hex": mr["hex"],
            "render_hex": mb["hex"],
            "delta_ev_p50": d_ev,
            "delta_ev_p90": ev_diff(mb["luma_p90"], mr["luma_p90"]),
            "suggested_watt_mult": round(2.0 ** (-d_ev), 2),
            "ref_cct_k": mr["cct_k"],
            "render_cct_k": mb["cct_k"],
        }

    return {"global_ev": global_ev, "zones": zones}


# ARRI / SmallHD cinema IRE False Color LUT bands: (max_ire, (R, G, B))
FALSE_COLOR_BANDS = [
    (5.0,   (75, 0, 130)),     # 0-5 IRE: Crushed black (deep purple)
    (12.0,  (24, 52, 168)),    # 5-12 IRE: Deep shadows (royal blue)
    (25.0,  (30, 144, 215)),   # 12-25 IRE: Dark shadows (cyan-blue)
    (40.0,  (88, 94, 102)),    # 25-40 IRE: Low midtones (dark grey)
    (48.0,  (46, 178, 76)),    # 40-48 IRE: Middle grey 18% (green)
    (53.0,  (132, 136, 142)),  # 48-53 IRE: Neutral midtones (mid grey)
    (60.0,  (235, 136, 172)),  # 53-60 IRE: Skin tone key zone (pink)
    (75.0,  (186, 190, 196)),  # 60-75 IRE: High midtones (light grey)
    (85.0,  (245, 224, 48)),   # 75-85 IRE: Bright highlights (yellow)
    (95.0,  (245, 134, 24)),   # 85-95 IRE: Near clip (orange)
    (101.0, (235, 28, 36)),    # 95-100 IRE: Clipping (red)
]


def srgb_to_false_color(srgb: np.ndarray) -> np.ndarray:
    """Map sRGB [0..1] image to ARRI/SmallHD-style IRE False Color uint8 RGB."""
    # Rec.709 display-referred luma (IRE 0..100)
    ire = (0.2126 * srgb[..., 0] + 0.7152 * srgb[..., 1] + 0.0722 * srgb[..., 2]) * 100.0
    out = np.zeros((*ire.shape, 3), dtype=np.uint8)
    prev = -1.0
    for hi, rgb in FALSE_COLOR_BANDS:
        mask = (ire > prev) & (ire <= hi)
        out[mask] = rgb
        prev = hi
    out[ire <= 0.0] = FALSE_COLOR_BANDS[0][1]
    out[ire > 100.0] = FALSE_COLOR_BANDS[-1][1]
    return out


def generate_false_color_comparison(ref_path: str | Path, render_path: str | Path, out_path: str | Path, tile_w: int = 640) -> dict:
    """
    Create a 2x2 visual calibration sheet:
      Top-Left: Reference (RGB)     | Top-Right: Blender Cycles Render (RGB)
      Bot-Left: Reference (IRE FC)  | Bot-Right: Blender Cycles Render (IRE FC)
      Bottom bar: IRE False Color legend (0..100 IRE)
    Also returns IRE histogram band percentages for both images.
    """
    ref_im = Image.open(ref_path).convert("RGB")
    ren_im = Image.open(render_path).convert("RGB")
    tile_h = max(120, int(round(tile_w * (ref_im.height / max(1, ref_im.width)))))
    ref_im = ref_im.resize((tile_w, tile_h), Image.Resampling.LANCZOS)
    ren_im = ren_im.resize((tile_w, tile_h), Image.Resampling.LANCZOS)

    ref_arr = np.asarray(ref_im, dtype=np.float32) / 255.0
    ren_arr = np.asarray(ren_im, dtype=np.float32) / 255.0

    ref_fc = Image.fromarray(srgb_to_false_color(ref_arr))
    ren_fc = Image.fromarray(srgb_to_false_color(ren_arr))

    pad = 8
    header_h = 24
    legend_h = 34
    canvas_w = tile_w * 2 + pad * 3
    canvas_h = (tile_h + header_h) * 2 + pad * 3 + legend_h
    canvas = Image.new("RGB", (canvas_w, canvas_h), (14, 16, 22))
    draw = ImageDraw.Draw(canvas)

    panels = [
        (pad, pad, "REFERENCIA ORIGINAL (RGB)", ref_im),
        (pad * 2 + tile_w, pad, "RENDER BLENDER CYCLES (RGB)", ren_im),
        (pad, pad * 2 + header_h + tile_h, "REFERENCIA - FALSE COLOR (IRE)", ref_fc),
        (pad * 2 + tile_w, pad * 2 + header_h + tile_h, "RENDER BLENDER - FALSE COLOR (IRE)", ren_fc),
    ]
    for x, y, title, im in panels:
        draw.text((x + 4, y + 5), title, fill=(226, 232, 240))
        canvas.paste(im, (x, y + header_h))

    # Draw IRE legend bar at bottom
    ly = canvas_h - legend_h + 4
    bar_w = canvas_w - pad * 2
    n_bands = len(FALSE_COLOR_BANDS)
    sw = bar_w / n_bands
    labels = ["0-5", "5-12", "12-25", "25-40", "40-48 (18%)", "48-53", "53-60 (Piel)", "60-75", "75-85", "85-95", "95+ Clip"]
    for i, ((_, rgb), lbl) in enumerate(zip(FALSE_COLOR_BANDS, labels)):
        x0 = int(pad + i * sw)
        x1 = int(pad + (i + 1) * sw) - 2
        draw.rectangle([x0, ly, x1, ly + 14], fill=rgb)
        draw.text((x0 + 2, ly + 16), lbl, fill=(180, 190, 205))

    ref_ire = (0.2126 * ref_arr[..., 0] + 0.7152 * ref_arr[..., 1] + 0.0722 * ref_arr[..., 2]) * 100.0
    ren_ire = (0.2126 * ren_arr[..., 0] + 0.7152 * ren_arr[..., 1] + 0.0722 * ren_arr[..., 2]) * 100.0

    # Per-zone IRE telemetry (matches real DP reading: subject peak/shadow, top bg, bottom/horizon)
    H_t, W_t = ref_ire.shape
    def zone_stats(arr, x0, y0, x1, y1):
        sub = arr[int(y0 * H_t):int(y1 * H_t), int(x0 * W_t):int(x1 * W_t)]
        return {
            "p15": round(float(np.percentile(sub, 15)), 1),
            "p50": round(float(np.percentile(sub, 50)), 1),
            "p95": round(float(np.percentile(sub, 95)), 1),
        }

    zone_boxes = {
        "subject_center": (0.35, 0.10, 0.65, 0.75),
        "top_bg":         (0.05, 0.04, 0.95, 0.30),
        "bottom_horizon": (0.05, 0.76, 0.95, 0.96),
        "left_bg":        (0.04, 0.20, 0.30, 0.72),
        "right_bg":       (0.70, 0.20, 0.96, 0.72),
    }
    zones_ire = {}
    diffs = []
    for zname, (x0, y0, x1, y1) in zone_boxes.items():
        zr = zone_stats(ref_ire, x0, y0, x1, y1)
        zb = zone_stats(ren_ire, x0, y0, x1, y1)
        d50 = round(zb["p50"] - zr["p50"], 1)
        d95 = round(zb["p95"] - zr["p95"], 1)
        zones_ire[zname] = {"ref": zr, "render": zb, "delta_p50": d50, "delta_p95": d95}
        diffs.append(abs(d50))
        if zname == "subject_center":
            diffs.append(abs(d95))

    # Mean absolute IRE error -> intuitive 0..100% match score
    mae_ire = float(np.mean(diffs))
    match_pct = round(max(0.0, min(100.0, 100.0 - mae_ire * 2.2)), 1)

    # Stamp summary metrics directly on top-right header of the 2x2 sheet
    sc = zones_ire["subject_center"]
    tb = zones_ire["top_bg"]
    bh = zones_ire["bottom_horizon"]
    summary_txt = (
        f"MATCH IRE: {match_pct}%  |  "
        f"Sujeto Pico: {sc['ref']['p95']} vs {sc['render']['p95']}  |  "
        f"Top/Cielo: {tb['ref']['p50']} vs {tb['render']['p50']}  |  "
        f"Base/Horiz: {bh['ref']['p50']} vs {bh['render']['p50']}"
    )
    draw.text((pad * 2 + tile_w + 185, pad + 5), summary_txt, fill=(253, 230, 138))
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path)

    return {
        "false_color_sheet": str(out_path.resolve()),
        "match_pct": match_pct,
        "ire_percentiles": {
            "ref_p10_p50_p90": [round(float(np.percentile(ref_ire, p)), 1) for p in (10, 50, 90)],
            "render_p10_p50_p90": [round(float(np.percentile(ren_ire, p)), 1) for p in (10, 50, 90)],
        },
        "zones_ire": zones_ire,
    }


def main():
    p = argparse.ArgumentParser(description="Cinema Lighting Studio — Objective Spot Meter & False Color")
    p.add_argument("image", help="Path to reference film frame")
    p.add_argument("--compare", help="Optional path to Blender render for objective EV/color comparison")
    p.add_argument("--falsecolor-out", help="Optional output PNG path for 2x2 False Color comparison sheet")
    args = p.parse_args()

    res = compare_spot_meter(args.image, args.compare) if args.compare else analyze_frame(args.image)
    if args.compare and args.falsecolor_out:
        res["false_color"] = generate_false_color_comparison(args.image, args.compare, args.falsecolor_out)
    print(json.dumps(res, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
