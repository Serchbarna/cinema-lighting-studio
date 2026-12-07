"""
Cinema Lighting Forensics Studio — Clean Single-Instance HTTP Server
====================================================================
Thin HTTP API & static UI server delegating all domain work to modular blocks:
  - blender_rig_builder.py : Deterministic Blender Cycles GPU OptiX script generator (+ ray-clearance)
  - blender_bridge.py      : TCP bridge client to Blender (127.0.0.1:9880)
  - dp_evaluator.py        : 11-zone DP Spot Meter & honest >=95% calibration pipeline
"""

import base64
import json
import re
import threading
from datetime import datetime
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

import blender_bridge
import blender_rig_builder
import dp_evaluator
import light_forensics_engine as lfe

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
SHOTS_DIR = BASE_DIR / "shots"
HOST = "127.0.0.1"
PORT = 8765


class SingleInstanceHTTPServer(ThreadingHTTPServer):
    # Prevent Windows from silently binding two duplicate server.py processes on port 8765!
    allow_reuse_address = False


def list_shots_sorted() -> list[dict]:
    shots = []
    for jf in SHOTS_DIR.glob("*.json"):
        try:
            d = json.loads(jf.read_text(encoding="utf-8"))
            d.setdefault("updated_at", datetime.fromtimestamp(jf.stat().st_mtime).isoformat(timespec="seconds"))
            shots.append(d)
        except Exception:
            continue
    shots.sort(key=lambda s: s.get("updated_at", ""), reverse=True)
    return shots


class StudioHandler(SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def _send_json(self, data: dict, status: int = 200):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self) -> dict:
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length) if length > 0 else b"{}"
        return json.loads(raw.decode("utf-8"))

    def do_GET(self):
        path = urlparse(self.path).path

        if path == "/api/shots":
            return self._send_json({"shots": list_shots_sorted()})

        if path == "/api/health":
            return self._send_json({"ok": True, "url": f"http://{HOST}:{PORT}"})

        if path.startswith("/shots/"):
            rel = path[len("/shots/"):]
            target = (SHOTS_DIR / rel).resolve()
            if not str(target).startswith(str(SHOTS_DIR.resolve())) or not target.exists():
                self.send_error(404)
                return
            return self._serve_file(target)

        if path in ("/", ""):
            return self._serve_file(STATIC_DIR / "index.html")

        target = (STATIC_DIR / path.lstrip("/")).resolve()
        if str(target).startswith(str(STATIC_DIR.resolve())) and target.is_file():
            return self._serve_file(target)

        self.send_error(404)

    def do_DELETE(self):
        path = urlparse(self.path).path
        if path.startswith("/api/shots/"):
            shot_id = re.sub(r"[^a-zA-Z0-9_-]", "_", path[len("/api/shots/"):])
            jf = SHOTS_DIR / f"{shot_id}.json"
            if jf.exists():
                jf.unlink()
            return self._send_json({"ok": True, "shots": list_shots_sorted()})
        self.send_error(404)

    def do_POST(self):
        path = urlparse(self.path).path

        if path == "/api/shots/save":
            data = self._read_json()
            dp_evaluator.save_shot_state(data)
            return self._send_json({"ok": True, "id": data["id"], "shot": data, "shots": list_shots_sorted()})

        if path == "/api/upload":
            data = self._read_json()
            orig_name = Path(data.get("filename", "frame.jpg")).name
            stem = re.sub(r"[^a-zA-Z0-9_-]", "_", Path(orig_name).stem)[:32] or "frame"
            ext = Path(orig_name).suffix.lower() or ".jpg"
            shot_id = f"{stem}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            img_filename = f"{shot_id}{ext}"

            data_url = data.get("data_url", "")
            b64 = data_url.split(",", 1)[1] if "," in data_url else data_url
            (SHOTS_DIR / img_filename).write_bytes(base64.b64decode(b64))

            new_shot = {
                "id": shot_id,
                "title": stem.replace("_", " ").title(),
                "image": f"/shots/{img_filename}",
                "status": "pending",
                "aspect_ratio": "1.85:1",
                "notes": "Imagen cargada. Pulsa 'Ejecutar estudio de luz' para generar el análisis forense.",
                "room": None,
                "pins": [],
                "camera": {"id": "camera", "name": "Cámara", "x": 0.0, "y": -2.2, "z": 1.35, "sensor_width_mm": 24.89, "focal_mm": 50.0, "anamorphic_squeeze": 1.0, "t_stop": 2.2},
                "subject": {"id": "subject", "name": "Sujeto", "x": 0.0, "y": 0.0, "z": 1.35, "yaw_deg": 0},
                "background": None,
                "lights": [],
                "modifiers": [],
            }
            dp_evaluator.save_shot_state(new_shot)
            return self._send_json({"ok": True, "shot": new_shot, "shots": list_shots_sorted()})

        if path == "/api/request_study":
            data = self._read_json()
            shot_id = re.sub(r"[^a-zA-Z0-9_-]", "_", data.get("id", ""))
            jf = SHOTS_DIR / f"{shot_id}.json"
            if not jf.exists():
                return self._send_json({"ok": False, "message": "No se encontró el shot."}, status=404)
            shot = json.loads(jf.read_text(encoding="utf-8"))
            shot["status"] = "analyzing"
            dp_evaluator.save_shot_state(shot)
            img_rel = shot.get("image", "")
            img_abs = str((SHOTS_DIR / img_rel[len("/shots/"):]).resolve()) if img_rel.startswith("/shots/") else ""
            (BASE_DIR / "pending_request.json").write_text(json.dumps({
                "shot_id": shot_id,
                "title": shot.get("title", shot_id),
                "image_path": img_abs,
                "shot_json_path": str(jf.resolve()),
                "requested_at": datetime.now().isoformat(timespec="seconds"),
            }, indent=2, ensure_ascii=False), encoding="utf-8")
            return self._send_json({"ok": True, "shot": shot, "shots": list_shots_sorted(), "prompt": "Analiza el estudio de luz pendiente"})

        if path == "/api/blender/generate_script":
            shot = self._read_json()
            return self._send_json({"ok": True, "script": blender_rig_builder.build_blender_script(shot)})

        if path == "/api/blender/falsecolor":
            data = self._read_json()
            shot_id = re.sub(r"[^a-zA-Z0-9_-]", "_", data.get("id", ""))
            # Auto-detect latest shot if Blender panel didn't specify one
            if not shot_id or not (SHOTS_DIR / f"{shot_id}.json").exists():
                shots_list = list_shots_sorted()
                if not shots_list:
                    return self._send_json({"ok": False, "message": "No hay ningún estudio guardado."}, status=404)
                shot = shots_list[0]
                shot_id = shot["id"]
            else:
                shot = json.loads((SHOTS_DIR / f"{shot_id}.json").read_text(encoding="utf-8"))

            img_rel = shot.get("image", "")
            ref_path = (SHOTS_DIR / img_rel[len("/shots/"):]).resolve() if img_rel.startswith("/shots/") else None
            if not ref_path or not ref_path.exists():
                return self._send_json({"ok": False, "message": "No se encontró el fotograma original."}, status=404)

            render_path = (SHOTS_DIR / f"_render_{shot_id}.png").resolve()
            fc_path = (SHOTS_DIR / f"_falsecolor_{shot_id}.png").resolve()

            # Optional: render directly via bridge unless Blender add-on already rendered it locally
            if data.get("render_in_blender", True):
                if data.get("send_first", False):
                    ok_s, msg_s = blender_bridge.send_code(blender_rig_builder.build_blender_script(shot), timeout=45.0)
                    if not ok_s:
                        return self._send_json({"ok": False, "message": f"Error enviando a Blender: {msg_s}"}, status=502)
                ok_r, msg_r = blender_bridge.render_camera_frame(render_path, resolution_pct=50, samples=32)
                if not ok_r or not render_path.exists():
                    return self._send_json({"ok": False, "message": f"Error renderizando en Blender: {msg_r}"}, status=502)
            elif data.get("render_path"):
                render_path = Path(data["render_path"]).resolve()

            if not render_path.exists():
                return self._send_json({"ok": False, "message": "No existe el render de Blender para comparar."}, status=404)

            fc = lfe.generate_false_color_comparison(ref_path, render_path, fc_path)
            ts = int(datetime.now().timestamp())
            return self._send_json({
                "ok": True,
                "shot_id": shot_id,
                "title": shot.get("title", shot_id),
                "falsecolor_url": f"/shots/_falsecolor_{shot_id}.png?t={ts}",
                "falsecolor_path": str(fc_path),
                "ire": fc.get("ire_percentiles", {}),
            })

        if path == "/api/blender/send":
            shot = self._read_json()
            shot["calibration_status"] = "calibrating"
            shot["calibration_progress"] = 15
            shot["calibration_message"] = "Enviando a Blender y tirando render Cycles GPU..."
            dp_evaluator.save_shot_state(shot)
            threading.Thread(target=dp_evaluator.send_and_render_for_visual_review, args=(shot,), daemon=True).start()
            return self._send_json({
                "ok": True,
                "message": "Enviando a Blender y renderizando. He copiado 'Verifica y calibra el render en Blender' para revisión visual hasta ≥95%.",
                "prompt": "Verifica y calibra el render en Blender",
                "shot": shot,
                "shots": list_shots_sorted(),
            })

        self.send_error(404)

    def _serve_file(self, file_path: Path):
        mime = {
            ".html": "text/html; charset=utf-8",
            ".js": "application/javascript; charset=utf-8",
            ".css": "text/css; charset=utf-8",
            ".json": "application/json; charset=utf-8",
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
            ".png": "image/png",
            ".webp": "image/webp",
            ".svg": "image/svg+xml",
        }.get(file_path.suffix.lower(), "application/octet-stream")
        data = file_path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)


def main():
    SHOTS_DIR.mkdir(parents=True, exist_ok=True)
    STATIC_DIR.mkdir(parents=True, exist_ok=True)
    server = SingleInstanceHTTPServer((HOST, PORT), StudioHandler)
    print(f"Cinema Lighting Studio escuchando en http://{HOST}:{PORT}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
