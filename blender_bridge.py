"""
Cinema Lighting Forensics Studio — Clean Blender Live TCP Bridge Client
=======================================================================
Single responsibility: send Python code to blender_bridge_addon.py (127.0.0.1:9880)
and trigger fast Cycles GPU (OptiX) camera renders for visual comparison.
"""

import json
import socket
from pathlib import Path

BLENDER_BRIDGE_HOST = "127.0.0.1"
BLENDER_BRIDGE_PORT = 9880


def send_code(code: str, timeout: float = 60.0) -> tuple[bool, str]:
    try:
        with socket.create_connection((BLENDER_BRIDGE_HOST, BLENDER_BRIDGE_PORT), timeout=timeout) as sock:
            sock.settimeout(timeout)
            payload = json.dumps({"code": code}).encode("utf-8")
            sock.sendall(payload + b"\n<<END>>\n")
            resp = sock.recv(4096).decode("utf-8", errors="replace").strip()
            if resp.startswith("ERROR:"):
                return False, resp
            return True, resp or "Rig enviado y ejecutado en Blender."
    except Exception as exc:
        return False, (
            f"No se detectó el puente de Blender en {BLENDER_BRIDGE_HOST}:{BLENDER_BRIDGE_PORT} ({exc}). "
            "Ejecuta 'blender_bridge_addon.py' en Blender (Scripting -> Run) o usa 'Copiar .py'."
        )


def render_camera_frame(output_path: Path, resolution_pct: int = 50, samples: int = 32) -> tuple[bool, str]:
    code = f'''
import bpy
s = bpy.context.scene
orig_pct, orig_samp = s.render.resolution_percentage, s.cycles.samples
s.render.resolution_percentage = {int(resolution_pct)}
s.cycles.samples = {int(samples)}
s.render.filepath = r"""{str(output_path)}"""
bpy.ops.render.render(write_still=True)
s.render.resolution_percentage, s.cycles.samples = orig_pct, orig_samp
'''
    return send_code(code, timeout=60.0)
