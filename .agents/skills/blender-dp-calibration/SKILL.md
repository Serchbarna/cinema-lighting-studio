---
name: blender-dp-calibration
description: Director of Photography (DP) visual & spot-meter calibration workflow for Blender Cycles renders against a reference film frame. Use when verifying or calibrating a Blender render until it matches the reference frame visually at >=95%.
---

# Blender DP Visual Calibration Workflow

1. **Always inspect BOTH RGB and False Color (IRE)** using `python light_forensics_engine.py <reference_image> --compare <rendered_image> --falsecolor-out shots/_falsecolor_<id>.png` and open the generated 2×2 False Color sheet with `read_file`. Never iterate blind.
2. **Match Composition first, then Luminance via False Color:**
   - Composition: framing, headroom, window/practical placement, light azimuth/elevation and shadow cut on the spherical mannequin.
   - False Color (ARRI/SmallHD IRE bands): match skin/key band (e.g. pink/grey/green), shadow band (blue/purple), background wall band, and highlight/window clipping (yellow/orange/red).
3. **Make directed physical adjustments** based on what you actually see:
   - Lit side too dim/bright -> scale key `watts` (e.g. x1.8–x3.0 if clearly underexposed) or adjust `camera.exposure_ev`.
   - Shadow side too dark/bright -> adjust `room.wall_albedo`, negative fill distance, or subtle fill/bounce.
   - Wrong shadow cut / angle -> move light along Y (more `+Y` = more lateral/back, more `-Y` = more frontal) or adjust Z height.
   - Wrong softness -> change light `width`/`height` (angular size θ).
   - Wrong color -> adjust `kelvin`, `gel_color`, `camera.white_balance_k`, or `background.color_hex`.
4. **Update in-place & re-render:** save `shots/<id>.json` (with `calibration_status: "calibrating"` and progress message), call `blender_bridge.send_code(blender_rig_builder.build_blender_script(shot))` (replaces `Shot_<id>` cleanly without duplicates), then `blender_bridge.render_camera_frame(render_path)` and wait for completion.
5. **Re-open the new render** with `read_file` and repeat until the visual match is genuinely **>=95%**. Only then set `calibration_status: "pass"` and remove `pending_blender_review.json`.
