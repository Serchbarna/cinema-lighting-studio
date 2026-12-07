"""
Cinema Lighting Forensics Studio — Clean Blender Send + Render Snapshot Module
==============================================================================
Single responsibility:
  1. Build/update the shot rig cleanly in Blender (replacing the shot's collection in-place).
  2. Render a real Cycles GPU (OptiX) camera image to shots/_render_<id>.png and wait for it.
  3. Record objective Spot Meter telemetry and write pending_blender_review.json
     so Antigravity visually compares BOTH images and iterates until >= 95% visual match.
"""

import json
import re
from datetime import datetime
from pathlib import Path

import blender_bridge
import blender_rig_builder
import light_forensics_engine as lfe

BASE_DIR = Path(__file__).resolve().parent
SHOTS_DIR = BASE_DIR / "shots"


def save_shot_state(shot: dict):
    sid = re.sub(r"[^a-zA-Z0-9_-]", "_", shot.get("id", "custom_shot")) or "custom_shot"
    shot["id"] = sid
    shot["updated_at"] = datetime.now().isoformat(timespec="seconds")
    (SHOTS_DIR / f"{sid}.json").write_text(
        json.dumps(shot, indent=2, ensure_ascii=False), encoding="utf-8"
    )


def send_and_render_for_visual_review(shot: dict):
    """
    Mount/update rig in Blender, render Cycles GPU camera image to disk,
    and queue pending_blender_review.json for visual side-by-side calibration in Antigravity.
    """
    sid = re.sub(r"[^a-zA-Z0-9_-]", "_", shot.get("id", "custom_shot")) or "custom_shot"
    shot["id"] = sid
    img_rel = shot.get("image", "")
    ref_path = (SHOTS_DIR / img_rel[len("/shots/"):]).resolve() if img_rel.startswith("/shots/") else None
    render_path = (SHOTS_DIR / f"_render_{sid}.png").resolve()

    try:
        shot["calibration_status"] = "calibrating"
        shot["calibration_progress"] = 30
        shot["calibration_message"] = "Enviando rig a Blender..."
        save_shot_state(shot)

        script = blender_rig_builder.build_blender_script(shot)
        ok, msg = blender_bridge.send_code(script, timeout=45.0)
        if not ok:
            shot["calibration_status"] = "error"
            shot["calibration_progress"] = 0
            shot["calibration_message"] = msg
            save_shot_state(shot)
            return

        shot["calibration_progress"] = 65
        shot["calibration_message"] = "Renderizando Cycles GPU (OptiX) en Blender..."
        save_shot_state(shot)

        ok_r, msg_r = blender_bridge.render_camera_frame(render_path, resolution_pct=50, samples=32)
        if not ok_r or not render_path.exists():
            shot["calibration_status"] = "error"
            shot["calibration_progress"] = 0
            shot["calibration_message"] = f"Error renderizando en Blender: {msg_r[:140]}"
            save_shot_state(shot)
            return

        telemetry = {}
        if ref_path and ref_path.exists():
            telemetry = lfe.compare_spot_meter(ref_path, render_path)

        (BASE_DIR / "pending_blender_review.json").write_text(json.dumps({
            "shot_id": sid,
            "title": shot.get("title", sid),
            "reference_image": str(ref_path) if ref_path else "",
            "rendered_image": str(render_path),
            "shot_json_path": str((SHOTS_DIR / f"{sid}.json").resolve()),
            "spot_meter": telemetry,
            "requested_at": datetime.now().isoformat(timespec="seconds"),
        }, indent=2, ensure_ascii=False), encoding="utf-8")

        shot["calibration_status"] = "reviewing"
        shot["calibration_progress"] = 100
        shot["calibration_message"] = (
            "Render listo — Pega 'Verifica y calibra el render en Blender' en Antigravity "
            "para comparar visualmente e iterar hasta ≥95%."
        )
        save_shot_state(shot)
    except Exception as exc:
        shot["calibration_status"] = "error"
        shot["calibration_progress"] = 0
        shot["calibration_message"] = f"Error Blender: {exc}"
        save_shot_state(shot)
