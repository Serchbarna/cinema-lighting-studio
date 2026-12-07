"""
Cinema Lighting Studio — Blender Add-on (Live Bridge + False Color Check Panel)
-------------------------------------------------------------------------------
Install once in Blender: Edit -> Preferences -> Add-ons -> Install from Disk...
  - Listens on 127.0.0.1:9880 to receive live lighting rigs from http://127.0.0.1:8765
  - Adds a dedicated 'Cinema Studio' tab in the 3D Viewport Sidebar (N-Panel) with:
      1. One-click AgX <-> False Color viewport toggle
      2. One-click 'Check False Color 2x2 (Original vs Blender)' directly in Blender's Image Editor
      3. Quick link to open the Cinema Lighting Studio web app
"""

import bpy
import json
import os
import queue
import socket
import tempfile
import threading
import traceback
import urllib.request
import webbrowser

bl_info = {
    "name": "Cinema Lighting Studio",
    "author": "Antigravity",
    "version": (1, 2, 0),
    "blender": (4, 0, 0),
    "location": "View3D > Sidebar (N) > Cinema Studio",
    "description": "Live bridge and False Color (IRE) luminance match panel for Cinema Lighting Forensics Studio",
    "category": "Lighting",
}

BRIDGE_HOST = "127.0.0.1"
BRIDGE_PORT = 9880
STUDIO_URL = "http://127.0.0.1:8765"
_CODE_QUEUE = queue.Queue()
_SERVER_THREAD = None
_STOP_EVENT = threading.Event()


def _find_view3d_override():
    wm = bpy.context.window_manager
    for win in wm.windows:
        for area in win.screen.areas:
            if area.type == 'VIEW_3D':
                for region in area.regions:
                    if region.type == 'WINDOW':
                        return {"window": win, "screen": win.screen, "area": area, "region": region}
    if wm.windows:
        win = wm.windows[0]
        return {"window": win, "screen": win.screen}
    return {}


def _detect_active_shot_id():
    """Return the active (non-excluded) Shot_<id> collection suffix, if any."""
    try:
        for lc in bpy.context.view_layer.layer_collection.children:
            name = lc.collection.name
            if name.startswith("Shot_") and not lc.exclude:
                return name[len("Shot_"):]
    except Exception:
        pass
    return ""


def _socket_worker():
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        srv.bind((BRIDGE_HOST, BRIDGE_PORT))
        srv.listen(4)
        srv.settimeout(1.0)
        print(f"[Cinema Bridge] Escuchando en {BRIDGE_HOST}:{BRIDGE_PORT}")
        while not _STOP_EVENT.is_set():
            try:
                conn, _ = srv.accept()
            except socket.timeout:
                continue
            with conn:
                conn.settimeout(65.0)
                buf = b""
                while True:
                    data = conn.recv(65536)
                    if not data:
                        break
                    buf += data
                    if b"\n<<END>>\n" in buf:
                        break
                raw = buf.split(b"\n<<END>>\n")[0].decode("utf-8", errors="replace")
                try:
                    payload = json.loads(raw)
                    done_evt = threading.Event()
                    res_box = {"ok": False, "msg": "Timeout ejecutando en Blender"}
                    _CODE_QUEUE.put((payload.get("code", ""), done_evt, res_box))
                    done_evt.wait(timeout=60.0)
                    prefix = "OK: " if res_box["ok"] else "ERROR: "
                    conn.sendall((prefix + res_box["msg"]).encode("utf-8"))
                except Exception as exc:
                    conn.sendall(f"ERROR: {exc}".encode("utf-8"))
    finally:
        srv.close()


def _process_queue():
    while not _CODE_QUEUE.empty():
        code, done_evt, res_box = _CODE_QUEUE.get_nowait()
        try:
            ov = _find_view3d_override()
            ns = {"__builtins__": __builtins__, "bpy": bpy}
            if ov:
                with bpy.context.temp_override(**ov):
                    exec(code, ns)
            else:
                exec(code, ns)
            root = ns.get("root_col")
            cname = root.name if root else "Shot"
            res_box["ok"] = True
            res_box["msg"] = f"Colección '{cname}' creada correctamente en Blender."
        except Exception as exc:
            res_box["ok"] = False
            res_box["msg"] = f"{exc}"
            print(f"[Cinema Bridge] Error ejecutando rig:\n{traceback.format_exc()}")
        finally:
            done_evt.set()
    return 0.1 if not _STOP_EVENT.is_set() else None


def start_bridge():
    global _SERVER_THREAD
    if _SERVER_THREAD and _SERVER_THREAD.is_alive():
        if not bpy.app.timers.is_registered(_process_queue):
            bpy.app.timers.register(_process_queue, first_interval=0.1, persistent=True)
        return
    _STOP_EVENT.clear()
    _SERVER_THREAD = threading.Thread(target=_socket_worker, daemon=True)
    _SERVER_THREAD.start()
    bpy.app.timers.register(_process_queue, first_interval=0.1, persistent=True)


def _show_image_in_editor(img):
    """Display the generated 2x2 False Color sheet in an existing or new Image Editor."""
    wm = bpy.context.window_manager
    for win in wm.windows:
        for area in win.screen.areas:
            if area.type == 'IMAGE_EDITOR':
                area.spaces.active.image = img
                area.tag_redraw()
                return
    bpy.ops.wm.window_new()
    new_win = wm.windows[-1]
    if new_win.screen.areas:
        area = new_win.screen.areas[0]
        area.type = 'IMAGE_EDITOR'
        area.spaces.active.image = img
        area.tag_redraw()


class CINEMASTUDIO_OT_toggle_false_color(bpy.types.Operator):
    bl_idname = "cinemastudio.toggle_false_color"
    bl_label = "Alternar AgX / False Color"
    bl_description = "Alterna el View Transform del viewport entre AgX y False Color nativo de Blender"

    def execute(self, context):
        vs = context.scene.view_settings
        if vs.view_transform == 'False Color':
            vs.view_transform = 'AgX'
            self.report({'INFO'}, "View Transform: AgX")
        else:
            vs.view_transform = 'False Color'
            self.report({'INFO'}, "View Transform: False Color (IRE)")
        return {'FINISHED'}


class CINEMASTUDIO_OT_check_false_color_match(bpy.types.Operator):
    bl_idname = "cinemastudio.check_false_color_match"
    bl_label = "Check False Color 2×2 (Original vs Blender)"
    bl_description = "Renderiza la cámara actual en Cycles GPU, genera la comparativa 2×2 RGB + False Color IRE y la muestra en el Image Editor"

    def execute(self, context):
        scene = context.scene
        if not scene.camera:
            self.report({'ERROR'}, "No hay ninguna cámara activa en la escena.")
            return {'CANCELLED'}

        shot_id = _detect_active_shot_id()
        tmp_render = os.path.join(tempfile.gettempdir(), f"cinemastudio_render_{shot_id or 'active'}.png")

        # Preserve user settings while rendering clean AgX frame for IRE False Color comparison
        prev_vt = scene.view_settings.view_transform
        prev_pct = scene.render.resolution_percentage
        prev_samples = scene.cycles.samples
        prev_path = scene.render.filepath
        prev_fmt = scene.render.image_settings.file_format
        try:
            scene.view_settings.view_transform = 'AgX'
            scene.render.resolution_percentage = 50
            scene.cycles.samples = 32
            scene.render.image_settings.file_format = 'PNG'
            scene.render.filepath = tmp_render
            bpy.ops.render.render(write_still=True)
        except Exception as exc:
            self.report({'ERROR'}, f"Error al renderizar: {exc}")
            return {'CANCELLED'}
        finally:
            scene.view_settings.view_transform = prev_vt
            scene.render.resolution_percentage = prev_pct
            scene.cycles.samples = prev_samples
            scene.render.filepath = prev_path
            scene.render.image_settings.file_format = prev_fmt

        try:
            body = json.dumps({
                "id": shot_id,
                "render_in_blender": False,
                "render_path": tmp_render,
            }).encode("utf-8")
            req = urllib.request.Request(
                f"{STUDIO_URL}/api/blender/falsecolor",
                data=body,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=20.0) as resp:
                out = json.loads(resp.read().decode("utf-8"))
        except Exception as exc:
            self.report({'ERROR'}, f"No se pudo conectar con Cinema Studio ({STUDIO_URL}): {exc}")
            return {'CANCELLED'}

        if not out.get("ok") or not out.get("falsecolor_path"):
            self.report({'ERROR'}, out.get("message", "Error generando False Color 2×2"))
            return {'CANCELLED'}

        fc_path = out["falsecolor_path"]
        img_name = "CinemaStudio_FalseColor_2x2"
        old = bpy.data.images.get(img_name)
        if old:
            bpy.data.images.remove(old)
        img = bpy.data.images.load(fc_path, check_existing=False)
        img.name = img_name
        _show_image_in_editor(img)

        ire = out.get("ire") or {}
        rp = ire.get("ref_p10_p50_p90", [])
        bp = ire.get("render_p10_p50_p90", [])
        msg = f"False Color 2×2 listo · Ref IRE {rp} vs Blender IRE {bp}" if rp else "False Color 2×2 listo."
        self.report({'INFO'}, msg)
        return {'FINISHED'}


class CINEMASTUDIO_OT_open_web(bpy.types.Operator):
    bl_idname = "cinemastudio.open_web"
    bl_label = "Abrir Cinema Studio Web"
    bl_description = "Abre http://127.0.0.1:8765 en tu navegador"

    def execute(self, context):
        webbrowser.open(STUDIO_URL)
        return {'FINISHED'}


class CINEMASTUDIO_PT_panel(bpy.types.Panel):
    bl_label = "Cinema Lighting Studio"
    bl_idname = "CINEMASTUDIO_PT_panel"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Cinema Studio"

    def draw(self, context):
        layout = self.layout
        is_alive = bool(_SERVER_THREAD and _SERVER_THREAD.is_alive())
        shot_id = _detect_active_shot_id()

        box = layout.box()
        row = box.row()
        row.label(text="Bridge 9880: Activo" if is_alive else "Bridge 9880: Inactivo", icon='CHECKMARK' if is_alive else 'ERROR')
        if shot_id:
            box.label(text=f"Shot: {shot_id[:26]}", icon='CAMERA_DATA')

        col = layout.column(align=True)
        col.scale_y = 1.35
        col.operator("cinemastudio.check_false_color_match", icon='IMAGE_RGB')

        vt = context.scene.view_settings.view_transform
        col2 = layout.column(align=True)
        col2.scale_y = 1.15
        lbl = "Volver a AgX (Color Real)" if vt == 'False Color' else "Viewport: False Color (IRE)"
        col2.operator("cinemastudio.toggle_false_color", text=lbl, icon='SHADING_RENDERED')

        layout.separator()
        layout.operator("cinemastudio.open_web", icon='URL')


_CLASSES = (
    CINEMASTUDIO_OT_toggle_false_color,
    CINEMASTUDIO_OT_check_false_color_match,
    CINEMASTUDIO_OT_open_web,
    CINEMASTUDIO_PT_panel,
)


def register():
    for cls in _CLASSES:
        bpy.utils.register_class(cls)
    start_bridge()


def unregister():
    _STOP_EVENT.set()
    for cls in reversed(_CLASSES):
        bpy.utils.unregister_class(cls)


if __name__ == "__main__":
    for cls in _CLASSES:
        try:
            bpy.utils.unregister_class(cls)
        except Exception:
            pass
        bpy.utils.register_class(cls)
    start_bridge()
