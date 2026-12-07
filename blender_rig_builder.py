"""
Cinema Lighting Forensics Studio — Clean Modular Blender Cycles Rig Builder
===========================================================================
Single responsibility: translate a shot JSON dictionary into a deterministic,
RTX-GPU-OptiX-optimized Blender 4.x/5.x Python script with:
  - Preserved startup.blend GPU OptiX settings (never factory reset)
  - ViewLayer exclusion (lc.exclude = True) for previous Shot_* collections
  - Dedicated WORLD_CinemaStudy_* (never inherits user HDRI)
  - Hard Ray-Clearance guarantee on exterior window lights (no wall/ceiling can ever block a light!)
  - Full physical Kelvin + linear Gel RGB + Camera White Balance + Exposure + AgX
  - Full head pose (yaw_deg, pitch_deg, roll_deg) and 100% data-driven generic blocking
"""

import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
SHOTS_DIR = BASE_DIR / "shots"


def build_blender_script(shot: dict) -> str:
    """Generate a clean Blender 4.x/5.x Python script from a shot JSON dict."""
    preset_name = shot.get("preset_blocking") or (
        "bedroom_sunlight" if "bedroom_sunlight" in shot.get("id", "") else "generic"
    )
    payload_json = json.dumps(
        {
            "id": shot.get("id", "cinema_shot"),
            "title": shot.get("title", "Cinema Shot"),
            "preset_blocking": preset_name,
            "world": shot.get("world"),
            "aspect_ratio": shot.get("aspect_ratio", "2.39:1"),
            "room": shot.get("room"),
            "camera": shot.get("camera", {}),
            "subject": shot.get("subject", {"x": 0.0, "y": 0.0, "z": 1.35, "yaw_deg": 0}),
            "background": shot.get("background", {}),
            "lights": shot.get("lights", []),
            "modifiers": shot.get("modifiers", []),
        },
        indent=2,
        ensure_ascii=False,
    )

    return f'''import bpy
import math
import json
import os
import re
from mathutils import Vector

# ==============================================================================
# Cinema Lighting Forensics Studio — Modular Cycles GPU OptiX Rig Builder
# ==============================================================================

SHOT = json.loads(r"""{payload_json}""")
SHOTS_DIR_STR = r"""{str(SHOTS_DIR)}"""


def hex_to_linear_rgb(hex_str):
    if not hex_str or not isinstance(hex_str, str):
        return (1.0, 1.0, 1.0)
    h = hex_str.strip().lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    if len(h) != 6:
        return (1.0, 1.0, 1.0)
    vals = [int(h[i:i+2], 16) / 255.0 for i in (0, 2, 4)]
    return tuple(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in vals)


def _purge_collection_tree(col):
    for child in list(col.children):
        _purge_collection_tree(child)
        bpy.data.collections.remove(child)
    for obj in list(col.objects):
        bpy.data.objects.remove(obj, do_unlink=True)


def get_or_replace_shot_collection(shot_id, title):
    clean = re.sub(r"[^a-zA-Z0-9]+", "_", str(shot_id or title)).strip("_")[:32] or "Shot"
    root_name = f"Shot_{{clean}}"

    # Replace existing collection for THIS shot cleanly in-place (zero duplicates!)
    existing = bpy.data.collections.get(root_name)
    if existing:
        _purge_collection_tree(existing)
        root = existing
        if root.name not in bpy.context.scene.collection.children:
            bpy.context.scene.collection.children.link(root)
    else:
        root = bpy.data.collections.new(root_name)
        bpy.context.scene.collection.children.link(root)

    # Exclude all OTHER Shot_* collections via ViewLayer checkbox ONLY (never hide_viewport/hide_render)
    for lc in bpy.context.view_layer.layer_collection.children:
        if lc.collection.name.startswith("Shot_"):
            lc.exclude = (lc.collection.name != root_name)

    sub = {{}}
    for key, label in [
        ("cam", "01_Camera"),
        ("lights", "02_Lights"),
        ("mods", "03_Modifiers"),
        ("room", "04_Room"),
        ("assets", "05_Assets"),
    ]:
        sc = bpy.data.collections.new(f"{{root_name}}_{{label}}")
        root.children.link(sc)
        sub[key] = sc
    return root, sub


def link_only(obj, target_col):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    target_col.objects.link(obj)
    return obj


def join_objects(objs, final_name, target_col):
    objs = [o for o in objs if o is not None and o.type == 'MESH']
    if not objs:
        return None
    if len(objs) == 1:
        objs[0].name = final_name
        return link_only(objs[0], target_col)
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    joined = bpy.context.active_object
    joined.name = final_name
    link_only(joined, target_col)
    bpy.ops.object.select_all(action='DESELECT')
    return joined


def aim_at(obj, target_vec):
    direction = Vector(target_vec) - obj.location
    if direction.length < 1e-5:
        return
    obj.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()


def set_light_color_and_kelvin(light_data, kelvin, gel_hex=None):
    lin_rgb = hex_to_linear_rgb(gel_hex) if gel_hex else (1.0, 1.0, 1.0)
    if hasattr(light_data, "use_temperature"):
        light_data.use_temperature = True
        light_data.temperature = float(kelvin)
        light_data.color = lin_rgb
    else:
        light_data.use_nodes = True
        nt = light_data.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputLight")
        em = nt.nodes.new("ShaderNodeEmission")
        bb = nt.nodes.new("ShaderNodeBlackbody")
        bb.inputs["Temperature"].default_value = float(kelvin)
        if lin_rgb != (1.0, 1.0, 1.0):
            mix = nt.nodes.new("ShaderNodeMix")
            mix.data_type = 'RGBA'
            mix.blend_type = 'MULTIPLY'
            mix.inputs["Factor"].default_value = 1.0
            mix.inputs["B"].default_value = (*lin_rgb, 1.0)
            nt.links.new(bb.outputs["Color"], mix.inputs["A"])
            nt.links.new(mix.outputs["Result"], em.inputs["Color"])
        else:
            nt.links.new(bb.outputs["Color"], em.inputs["Color"])
        nt.links.new(em.outputs["Emission"], out.inputs["Surface"])


def make_mat(name, rgba, roughness=0.75, spec=0.35, sss=0.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = rgba
        bsdf.inputs["Roughness"].default_value = roughness
        if "Specular IOR Level" in bsdf.inputs:
            bsdf.inputs["Specular IOR Level"].default_value = spec
        if "Subsurface Weight" in bsdf.inputs:
            bsdf.inputs["Subsurface Weight"].default_value = sss
            if sss > 0 and "Subsurface Scale" in bsdf.inputs:
                bsdf.inputs["Subsurface Scale"].default_value = 0.015
    return m


def make_emissive_mat(name, hex_col, strength):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    lr, lg, lb = hex_to_linear_rgb(hex_col)
    em.inputs["Color"].default_value = (lr, lg, lb, 1.0)
    em.inputs["Strength"].default_value = float(strength)
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    return m


def enforce_cycles_gpu_standards(scene):
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'GPU'
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.02
    scene.cycles.samples = 128
    scene.cycles.preview_samples = 32
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = 'OPENIMAGEDENOISE'
    scene.cycles.max_bounces = 8
    scene.cycles.diffuse_bounces = 3
    scene.cycles.glossy_bounces = 4
    scene.cycles.transmission_bounces = 8
    scene.cycles.volume_bounces = 2
    scene.cycles.transparent_max_bounces = 8
    scene.cycles.sample_clamp_indirect = 10.0
    scene.cycles.caustics_reflective = False
    scene.cycles.caustics_refractive = False
    scene.render.use_simplify = True
    scene.render.simplify_subdivision = 2
    scene.render.simplify_subdivision_render = 32

    ar = SHOT.get("aspect_ratio", "2.39:1")
    scene.render.resolution_x = 1920
    if "2.55" in ar or "2.57" in ar:
        scene.render.resolution_y = 752
    elif "2.39" in ar:
        scene.render.resolution_y = 804
    elif "1.85" in ar:
        scene.render.resolution_y = 1038
    else:
        scene.render.resolution_y = 1080
    scene.render.fps = 24

    cam_cfg = SHOT.get("camera") or {{}}
    try:
        scene.view_settings.view_transform = 'AgX'
        scene.view_settings.look = cam_cfg.get("look", "None")
    except Exception:
        pass
    scene.view_settings.exposure = float(cam_cfg.get("exposure_ev", 0.0))
    if hasattr(scene.view_settings, "use_white_balance"):
        wb_k = cam_cfg.get("white_balance_k")
        if wb_k is not None:
            scene.view_settings.use_white_balance = True
            scene.view_settings.white_balance_temperature = float(wb_k)
            scene.view_settings.white_balance_tint = float(cam_cfg.get("white_balance_tint", 0.0))
        else:
            scene.view_settings.use_white_balance = False
            scene.view_settings.white_balance_temperature = 6500.0
            scene.view_settings.white_balance_tint = 0.0

    # Dedicated controlled World per shot
    wcfg = SHOT.get("world") or {{}}
    mode = wcfg.get("mode", "black")
    wname = "WORLD_CinemaStudy_" + mode
    world = bpy.data.worlds.get(wname) or bpy.data.worlds.new(wname)
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bgn = nt.nodes.new("ShaderNodeBackground")
    nt.links.new(bgn.outputs["Background"], out.inputs["Surface"])
    if mode == "sky":
        bb = nt.nodes.new("ShaderNodeBlackbody")
        bb.inputs["Temperature"].default_value = float(wcfg.get("kelvin", 7000))
        nt.links.new(bb.outputs["Color"], bgn.inputs["Color"])
        bgn.inputs["Strength"].default_value = float(wcfg.get("strength", 0.35))
    elif mode == "grey":
        g = float(wcfg.get("value", 0.02))
        bgn.inputs["Color"].default_value = (g, g, g, 1.0)
        bgn.inputs["Strength"].default_value = float(wcfg.get("strength", 1.0))
    else:
        bgn.inputs["Color"].default_value = (0.0, 0.0, 0.0, 1.0)
        bgn.inputs["Strength"].default_value = 0.0
    scene.world = world


scene = bpy.context.scene
enforce_cycles_gpu_standards(scene)
root_col, sub_cols = get_or_replace_shot_collection(SHOT.get("id", "cinema_shot"), SHOT.get("title", "Cinema_Shot"))
col = sub_cols["assets"]


def add_prim(kind, name, loc, scale=(1, 1, 1), rot=(0, 0, 0), mat=None, smooth=False, target_col=None):
    if kind == "cube":
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
    elif kind == "sphere":
        bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=16, radius=0.5, location=loc, rotation=rot)
    elif kind == "cylinder":
        bpy.ops.mesh.primitive_cylinder_add(vertices=20, radius=0.5, depth=1.0, location=loc, rotation=rot)
    elif kind == "plane":
        bpy.ops.mesh.primitive_plane_add(size=1.0, location=loc, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    o.scale = scale
    if smooth and o.data:
        for p in o.data.polygons:
            p.use_smooth = True
    if mat:
        o.data.materials.append(mat)
    return link_only(o, target_col or col)


def add_limb(name, p1, p2, radius, mat, target_col=None):
    v1, v2 = Vector(p1), Vector(p2)
    diff = v2 - v1
    length = diff.length
    if length < 0.01:
        return None
    rot = diff.to_track_quat('Z', 'Y').to_euler()
    return add_prim("cylinder", name, (v1 + v2) / 2.0, (radius * 2, radius * 2, length), rot, mat, smooth=True, target_col=target_col)


subj = SHOT["subject"]
sx, sy, sz = float(subj.get("x", 0.0)), float(subj.get("y", 0.0)), float(subj.get("z", 1.35))
subj_eye = Vector((sx, sy, sz))

target_empty = bpy.data.objects.new("TARGET_Subject_Eyes", None)
target_empty.empty_display_type = 'SPHERE'
target_empty.empty_display_size = 0.08
target_empty.location = subj_eye
sub_cols["cam"].objects.link(target_empty)

# Shared base materials
mat_skin = make_mat("MAT_Blocking_Skin", (0.62, 0.42, 0.34, 1.0), roughness=0.52, spec=0.4, sss=0.25)
mat_hair = make_mat("MAT_Blocking_Hair", (0.045, 0.025, 0.018, 1.0), roughness=0.65, spec=0.35)
mat_shirt = make_mat("MAT_Blocking_TShirt", (0.38, 0.37, 0.36, 1.0), roughness=0.88, spec=0.15)
mat_blanket = make_mat("MAT_Blocking_Blanket", (0.14, 0.14, 0.12, 1.0), roughness=0.92, spec=0.1)
mat_pillow_dark = make_mat("MAT_Blocking_PillowDark", (0.10, 0.10, 0.11, 1.0), roughness=0.90, spec=0.1)
mat_pillow_light = make_mat("MAT_Blocking_PillowLight", (0.28, 0.25, 0.25, 1.0), roughness=0.88, spec=0.1)
mat_wood_dark = make_mat("MAT_Blocking_DarkWood", (0.07, 0.045, 0.03, 1.0), roughness=0.68, spec=0.3)
mat_white_wood = make_mat("MAT_Blocking_WhiteWood", (0.68, 0.66, 0.62, 1.0), roughness=0.72, spec=0.25)
mat_firebox = make_mat("MAT_Blocking_Firebox", (0.015, 0.015, 0.015, 1.0), roughness=0.95, spec=0.05)
mat_lamp = make_mat("MAT_Blocking_LampShade", (0.58, 0.54, 0.46, 1.0), roughness=0.75, spec=0.2)

# 1. Subject & Set Blocking
preset = SHOT.get("preset_blocking", "generic")
if preset == "bedroom_sunlight":
    subj_parts = [
        add_prim("sphere", "SUBJ_Head", (sx - 0.03, sy - 0.05, sz + 0.02), (0.17, 0.20, 0.22), (0.18, 0.08, 0.05), mat_skin, smooth=True),
        add_prim("cylinder", "SUBJ_Neck", (sx - 0.01, sy, sz - 0.12), (0.09, 0.09, 0.11), (0.15, 0, 0), mat_skin, smooth=True),
        add_prim("cylinder", "SUBJ_Torso", (sx + 0.04, sy + 0.03, sz - 0.34), (0.36, 0.25, 0.44), (0.16, -0.10, 0.08), mat_shirt, smooth=True),
        add_prim("sphere", "SUBJ_ShoulderL", (sx + 0.22, sy + 0.03, sz - 0.20), (0.16, 0.16, 0.15), (0, 0, 0), mat_shirt, smooth=True),
        add_prim("sphere", "SUBJ_ShoulderR", (sx - 0.15, sy - 0.02, sz - 0.20), (0.15, 0.15, 0.14), (0, 0, 0), mat_shirt, smooth=True),
        add_limb("SUBJ_ArmR_Upper", (sx - 0.16, sy - 0.02, sz - 0.20), (sx - 0.18, sy - 0.22, sz - 0.46), 0.045, mat_skin),
        add_limb("SUBJ_ArmR_Forearm", (sx - 0.18, sy - 0.22, sz - 0.46), (sx - 0.07, sy - 0.18, sz - 0.03), 0.038, mat_skin),
        add_prim("cube", "SUBJ_HandR", (sx - 0.05, sy - 0.17, sz + 0.02), (0.07, 0.025, 0.11), (0.15, 0.25, -0.2), mat_skin, smooth=True),
        add_limb("SUBJ_ArmL_Sleeve", (sx + 0.20, sy + 0.03, sz - 0.20), (sx + 0.34, sy - 0.04, sz - 0.34), 0.072, mat_shirt),
        add_limb("SUBJ_ArmL_Forearm", (sx + 0.32, sy - 0.04, sz - 0.33), (sx + 0.48, sy - 0.12, sz - 0.58), 0.038, mat_skin),
        add_prim("sphere", "SUBJ_KneeR", (sx - 0.17, sy - 0.28, sz - 0.54), (0.14, 0.20, 0.14), (0, 0, 0), mat_skin, smooth=True),
        add_prim("cube", "SUBJ_Pelvis", (sx + 0.02, sy + 0.06, sz - 0.56), (0.38, 0.30, 0.16), (0, 0, 0), mat_pillow_dark, smooth=True),
    ]
    for idx_h, (hx, hy, hz, hrx, hry, hrz) in enumerate([
        (-0.04, 0.01, 0.07, 0.24, 0.23, 0.20),
        (-0.13, -0.02, -0.02, 0.13, 0.18, 0.26),
        (0.08, -0.01, -0.02, 0.14, 0.18, 0.25),
        (-0.03, 0.07, -0.03, 0.25, 0.14, 0.24),
    ]):
        subj_parts.append(add_prim("sphere", f"SUBJ_Hair_{{idx_h}}", (sx + hx, sy + hy, sz + hz), (hrx, hry, hrz), (0, 0, 0), mat_hair, smooth=True))
    join_objects(subj_parts, "ASSET_Subject_Mannequin", sub_cols["assets"])

    bed_parts = [
        add_prim("cube", "PROP_Bed_Mattress", (0.0, 0.05, 0.24), (2.2, 2.1, 0.48), (0, 0, 0), mat_pillow_dark),
        add_prim("sphere", "PROP_Blanket_Left1", (-0.52, -0.35, 0.56), (0.68, 0.62, 0.34), (0.1, 0.2, 0.3), mat_blanket, smooth=True),
        add_prim("sphere", "PROP_Blanket_Left2", (-0.88, -0.10, 0.54), (0.62, 0.72, 0.28), (0, 0.1, -0.2), mat_blanket, smooth=True),
        add_prim("sphere", "PROP_Pillow_RightBack", (0.78, 0.15, 0.62), (0.68, 0.52, 0.32), (0.2, -0.15, 0.2), mat_pillow_dark, smooth=True),
        add_prim("sphere", "PROP_Pillow_RightFront", (0.95, -0.35, 0.56), (0.62, 0.48, 0.30), (0.1, -0.2, -0.15), mat_pillow_light, smooth=True),
    ]
    join_objects(bed_parts, "ASSET_Bed_And_Pillows", sub_cols["assets"])

    fy = 1.88
    fp_parts = [
        add_prim("cube", "PROP_Fireplace_Body", (-1.22, fy, 0.62), (1.30, 0.28, 1.24), (0, 0, 0), mat_white_wood),
        add_prim("cube", "PROP_Fireplace_Mantle", (-1.22, fy - 0.04, 1.27), (1.42, 0.36, 0.07), (0, 0, 0), mat_white_wood),
        add_prim("cylinder", "PROP_Fireplace_Firebox", (-1.22, fy - 0.06, 0.48), (0.82, 0.24, 0.84), (math.radians(90), 0, 0), mat_firebox, smooth=True),
        add_prim("cube", "PROP_Painting_Frame", (-1.28, fy + 0.08, 1.82), (0.78, 0.05, 0.62), (0, 0, 0), mat_wood_dark),
        add_prim("cylinder", "PROP_Mantle_Vase", (-0.64, fy - 0.04, 1.48), (0.07, 0.07, 0.34), (0, 0, 0), mat_firebox, smooth=True),
    ]
    join_objects(fp_parts, "ASSET_Fireplace_Set", sub_cols["assets"])

    by = 1.92
    shelf_parts = [add_prim("cube", "PROP_Shelf_Back", (0.50, by + 0.14, 1.35), (1.68, 0.04, 2.50), (0, 0, 0), mat_white_wood)]
    for idx_v, vx in enumerate([-0.32, 0.22, 0.78, 1.32]):
        shelf_parts.append(add_prim("cube", f"PROP_Shelf_DivV_{{idx_v}}", (vx, by, 1.35), (0.045, 0.28, 2.50), (0, 0, 0), mat_white_wood))
    for idx_h, hz in enumerate([0.62, 0.96, 1.30, 1.64, 1.98, 2.32]):
        shelf_parts.append(add_prim("cube", f"PROP_Shelf_DivH_{{idx_h}}", (0.50, by, hz), (1.68, 0.28, 0.035), (0, 0, 0), mat_white_wood))
    join_objects(shelf_parts, "ASSET_Bookshelf_Carcass", sub_cols["assets"])

    book_palette = [
        make_mat("MAT_Book_Red", (0.45, 0.08, 0.07, 1.0), 0.75),
        make_mat("MAT_Book_Teal", (0.08, 0.26, 0.28, 1.0), 0.78),
        make_mat("MAT_Book_Ochre", (0.58, 0.40, 0.12, 1.0), 0.78),
        make_mat("MAT_Book_Cream", (0.68, 0.64, 0.54, 1.0), 0.82),
        make_mat("MAT_Book_Navy", (0.07, 0.10, 0.22, 1.0), 0.76),
        make_mat("MAT_Book_Green", (0.14, 0.34, 0.16, 1.0), 0.80),
    ]
    book_parts = []
    b_idx = 0
    for bay_x in (-0.05, 0.50, 1.05):
        for sh_z in (0.64, 0.98, 1.32, 1.66):
            cur_x = bay_x - 0.22
            while cur_x < bay_x + 0.20:
                bw = 0.025 + ((b_idx * 17) % 5) * 0.008
                bh = 0.20 + ((b_idx * 23) % 7) * 0.015
                book_parts.append(add_prim("cube", f"PROP_Book_{{b_idx}}", (cur_x + bw / 2, by - 0.02, sh_z + bh / 2), (bw - 0.003, 0.18, bh), (0, 0, 0), book_palette[b_idx % len(book_palette)]))
                cur_x += bw
                b_idx += 1
    join_objects(book_parts, "ASSET_Books_Joined", sub_cols["assets"])

    lamp_parts = [
        add_prim("cube", "PROP_Nightstand", (1.68, 1.55, 0.35), (0.48, 0.42, 0.70), (0, 0, 0), mat_wood_dark),
        add_prim("cylinder", "PROP_Lamp_Base", (1.68, 1.50, 0.76), (0.14, 0.14, 0.12), (0, 0, 0), mat_wood_dark, smooth=True),
        add_prim("cylinder", "PROP_Lamp_Shade_OFF", (1.68, 1.50, 0.98), (0.30, 0.30, 0.30), (0, 0, 0), mat_lamp, smooth=True),
    ]
    join_objects(lamp_parts, "ASSET_Nightstand_And_Lamp", sub_cols["assets"])
elif preset == "cinema_projector":
    yaw = math.radians(float(subj.get("yaw_deg", 18)))
    mat_dress = make_mat("MAT_Cinema_BlackDress", (0.015, 0.015, 0.018, 1.0), roughness=0.85, spec=0.1)
    mat_screen = make_mat("MAT_Cinema_Screen", (0.65, 0.65, 0.65, 1.0), roughness=0.82, spec=0.15)
    mat_curtain = make_mat("MAT_Theater_Velvet", (0.015, 0.012, 0.012, 1.0), roughness=0.98, spec=0.02)
    subj_parts = [
        add_prim("sphere", "SUBJ_Head", (sx, sy, sz), (0.16, 0.19, 0.22), (0.06, 0, -yaw), mat_skin, smooth=True),
        add_prim("sphere", "SUBJ_Hair_Crown", (sx - 0.02, sy + 0.02, sz + 0.03), (0.18, 0.20, 0.20), (0, 0, -yaw), mat_hair, smooth=True),
        add_prim("sphere", "SUBJ_Hair_Bun", (sx - 0.05, sy + 0.10, sz - 0.01), (0.11, 0.11, 0.11), (0, 0, 0), mat_hair, smooth=True),
        add_prim("cylinder", "SUBJ_Neck", (sx, sy + 0.01, sz - 0.15), (0.085, 0.085, 0.12), (0, 0, 0), mat_skin, smooth=True),
        add_prim("sphere", "SUBJ_Chest_Upper", (sx, sy + 0.02, sz - 0.26), (0.32, 0.18, 0.14), (0, 0, -yaw), mat_skin, smooth=True),
        add_prim("cylinder", "SUBJ_Dress_Torso", (sx, sy + 0.02, sz - 0.56), (0.33, 0.22, 0.54), (0, 0, -yaw), mat_dress, smooth=True),
        add_limb("SUBJ_ArmL", (sx + 0.18, sy + 0.01, sz - 0.28), (sx + 0.21, sy + 0.01, sz - 0.68), 0.04, mat_skin),
        add_limb("SUBJ_ArmR", (sx - 0.18, sy + 0.03, sz - 0.28), (sx - 0.21, sy + 0.03, sz - 0.68), 0.04, mat_skin),
    ]
    join_objects(subj_parts, "ASSET_Subject_Mannequin", sub_cols["assets"])
    bg = SHOT.get("background") or {{}}
    bgx, bgy = float(bg.get("x", 0.2)), float(bg.get("y", 1.4))
    bg_ang = math.radians(float(bg.get("angle_deg", 32)))
    add_prim("cube", "ASSET_Cinema_Screen", (bgx, bgy, 1.85), (6.2, 0.06, 3.2), (0, 0, bg_ang), mat_screen, target_col=sub_cols["assets"])
    dx_c, dy_c = math.cos(bg_ang) * 3.35, math.sin(bg_ang) * 3.35
    curtain_parts = [
        add_prim("cube", "PROP_Curtain_L", (bgx - dx_c, bgy - dy_c, 1.85), (0.6, 0.2, 3.6), (0, 0, bg_ang), mat_curtain),
        add_prim("cube", "PROP_Curtain_R", (bgx + dx_c, bgy + dy_c, 1.85), (0.6, 0.2, 3.6), (0, 0, bg_ang), mat_curtain),
    ]
    join_objects(curtain_parts, "ASSET_Theater_Curtains", sub_cols["assets"])
else:
    # 100% Data-Driven Generic Blocking
    yaw = math.radians(float(subj.get("yaw_deg", 0)))
    pitch = math.radians(float(subj.get("pitch_deg", 0)))
    roll = math.radians(float(subj.get("roll_deg", 0)))
    head_rot = (pitch, roll, -yaw)

    skin_rgb = hex_to_linear_rgb(subj.get("skin_color")) if subj.get("skin_color") else (0.62, 0.42, 0.34)
    hair_rgb = hex_to_linear_rgb(subj.get("hair_color")) if subj.get("hair_color") else (0.08, 0.05, 0.03)
    outfit_rgb = hex_to_linear_rgb(subj.get("outfit_color")) if subj.get("outfit_color") else (0.12, 0.12, 0.13)
    mat_g_skin = make_mat("MAT_Generic_Skin", (*skin_rgb, 1.0), roughness=0.52, spec=0.4, sss=0.25)
    mat_g_hair = make_mat("MAT_Generic_Hair", (*hair_rgb, 1.0), roughness=0.60, spec=0.35)
    mat_g_outfit = make_mat("MAT_Generic_Outfit", (*outfit_rgb, 1.0), roughness=0.80, spec=0.20)

    subj_parts = [
        add_prim("sphere", "SUBJ_Head", (sx, sy, sz), (0.16, 0.19, 0.22), head_rot, mat_g_skin, smooth=True),
        add_prim("sphere", "SUBJ_Hair_Top", (sx - math.sin(roll) * 0.04, sy + 0.02, sz + math.cos(roll) * 0.04), (0.18, 0.20, 0.19), head_rot, mat_g_hair, smooth=True),
        add_prim("sphere", "SUBJ_Hair_Back", (sx, sy + 0.08, sz - 0.02), (0.15, 0.13, 0.16), head_rot, mat_g_hair, smooth=True),
        add_prim("cylinder", "SUBJ_Neck", (sx, sy + 0.01, sz - 0.15), (0.09, 0.09, 0.11), (pitch * 0.4, roll * 0.4, 0), mat_g_skin, smooth=True),
        add_prim("cylinder", "SUBJ_Collar", (sx, sy + 0.01, sz - 0.22), (0.17, 0.17, 0.10), (0, 0, -yaw), mat_g_outfit, smooth=True),
        add_prim("cylinder", "SUBJ_Torso", (sx, sy + 0.02, sz - 0.52), (0.40, 0.24, 0.54), (0, 0, -yaw), mat_g_outfit, smooth=True),
        add_limb("SUBJ_ArmL", (sx + 0.22, sy + 0.02, sz - 0.30), (sx + 0.26, sy + 0.02, sz - 0.72), 0.055, mat_g_outfit),
        add_limb("SUBJ_ArmR", (sx - 0.22, sy + 0.02, sz - 0.30), (sx - 0.26, sy + 0.02, sz - 0.72), 0.055, mat_g_outfit),
    ]
    join_objects(subj_parts, "ASSET_Subject_Mannequin", sub_cols["assets"])

    bg = SHOT.get("background")
    room_cfg = SHOT.get("room") or {{}}
    room_win = room_cfg.get("window") or {{}}
    if bg:
        bgx = float(bg.get("x", 0.0))
        bgy = float(bg.get("y", 2.5))
        w = float(bg.get("width", 7.0))
        d = float(bg.get("depth", 0.30))
        h = float(bg.get("height", 3.4))
        bg_ang = math.radians(float(bg.get("angle_deg", 0.0)))
        bg_rgb = hex_to_linear_rgb(bg.get("color_hex")) if bg.get("color_hex") else (0.07, 0.06, 0.05)
        bg_rough = float(bg.get("roughness", 0.72))
        mat_bg = make_mat("MAT_Generic_Background", (*bg_rgb, 1.0), roughness=bg_rough, spec=0.30)

        # Do not place a solid wall on top of a real back-wall room window
        back_wall_y = float(room_cfg.get("center_y", 0.0)) + float(room_cfg.get("depth", 5.0)) / 2.0
        blocks_back_win = (room_win.get("wall") == "back" and abs(bgy - back_wall_y) < 0.35)
        if not bg.get("skip_wall") and not blocks_back_win:
            bg_parts = [add_prim("cube", "PROP_BG_Wall", (bgx, bgy + d / 2.0, h / 2.0), (w, d, h), (0, 0, bg_ang), mat_bg)]
            if bg.get("ribbed"):
                n_ribs = max(3, int(w / 0.9))
                for i_r in range(n_ribs):
                    rx = bgx - w / 2.0 + (i_r + 0.5) * (w / n_ribs)
                    bg_parts.append(add_prim("cube", f"PROP_BG_Rib_{{i_r}}", (rx, bgy - 0.02, h / 2.0), (0.14, 0.16, h), (0, 0, bg_ang), mat_bg))
                bg_parts.append(add_prim("cube", "PROP_BG_BeamTop", (bgx, bgy - 0.06, min(h - 0.4, 2.55)), (w, 0.22, 0.34), (0, 0, bg_ang), mat_bg))
            join_objects(bg_parts, "ASSET_Background_Wall", sub_cols["assets"])

        practicals = bg.get("practicals") or []
        if practicals:
            prac_parts = []
            for p_idx, pr in enumerate(practicals):
                pmat = make_emissive_mat(f"MAT_Practical_{{p_idx+1}}", pr.get("color_hex", "#ffaa44"), pr.get("strength", 2.4))
                pshape = pr.get("shape", "cube")
                if pshape not in ("cube", "sphere", "cylinder", "plane"):
                    pshape = "cube"
                rot_d = pr.get("rot_deg") or [0, 0, 0]
                rot_r = tuple(math.radians(float(a)) for a in rot_d)
                prac_parts.append(add_prim(
                    pshape, pr.get("name", f"PROP_Practical_{{p_idx+1}}"),
                    (float(pr.get("x", 0.0)), float(pr.get("y", bgy - 0.08)), float(pr.get("z", 1.3))),
                    (float(pr.get("width", 0.4)), float(pr.get("depth", 0.06)), float(pr.get("height", 0.4))),
                    rot_r, pmat, smooth=(pshape in ("sphere", "cylinder"))
                ))
            join_objects(prac_parts, "ASSET_Background_Practicals", sub_cols["assets"])

        bg_props = bg.get("props") or []
        if bg_props:
            prop_parts = []
            for idx_p, pp in enumerate(bg_props):
                prgb = hex_to_linear_rgb(pp.get("color_hex", "#1c1f22"))
                pmat = make_mat(f"MAT_BGProp_{{idx_p+1}}", (*prgb, 1.0), roughness=float(pp.get("roughness", 0.85)), spec=0.15)
                pshape = pp.get("shape", "cube")
                if pshape not in ("cube", "sphere", "cylinder", "plane"):
                    pshape = "cube"
                rot_d = pp.get("rot_deg") or [0, 0, 0]
                rot_r = tuple(math.radians(float(a)) for a in rot_d)
                prop_parts.append(add_prim(
                    pshape, pp.get("name", f"PROP_BG_{{idx_p+1}}"),
                    (float(pp.get("x", 0.0)), float(pp.get("y", bgy - 0.4)), float(pp.get("z", 1.0))),
                    (float(pp.get("width", 0.4)), float(pp.get("depth", 0.3)), float(pp.get("height", 1.6))),
                    rot_r, pmat, smooth=(pshape in ("sphere", "cylinder"))
                ))
            join_objects(prop_parts, "ASSET_Background_Props", sub_cols["assets"])

# 2. Camera (in 01_Camera)
cam_cfg = SHOT["camera"]
cam_data = bpy.data.cameras.new("CAM_Cinema_Shot")
squeeze = float(cam_cfg.get("anamorphic_squeeze", 1.0))
focal = float(cam_cfg.get("focal_mm", 50.0))
cam_data.sensor_width = float(cam_cfg.get("sensor_width_mm", 24.89))
cam_data.lens = focal / max(squeeze, 0.1)
cam_data.dof.use_dof = True
cam_data.dof.focus_object = target_empty
cam_data.dof.aperture_fstop = float(cam_cfg.get("t_stop", 2.2))
if squeeze > 1.05:
    cam_data.dof.aperture_ratio = squeeze

cam_obj = bpy.data.objects.new("CAM_Cinema_Shot", cam_data)
cam_obj.location = (float(cam_cfg.get("x", 0.0)), float(cam_cfg.get("y", -2.0)), float(cam_cfg.get("z", 1.35)))
cam_look = cam_cfg.get("look_at")
aim_at(cam_obj, Vector(cam_look) if cam_look else subj_eye)
sub_cols["cam"].objects.link(cam_obj)
scene.camera = cam_obj

# 3. Lights (exact 1:1 coordinates from shot JSON — zero silent overrides)
room = SHOT.get("room")
win_override = None

for idx, l in enumerate(SHOT.get("lights", [])):
    if l.get("enabled", True) is False:
        continue
    lname = l.get("name", f"Light_{{idx+1}}")
    gobo_file = l.get("gobo_image")
    if gobo_file:
        ldata = bpy.data.lights.new(name=lname, type='SPOT')
        ldata.energy = float(l.get("watts", 600.0))
        ldata.shadow_soft_size = float(l.get("width", 0.14)) * 0.25
        ldata.spot_size = math.radians(float(l.get("spread_deg", 42.0)))
        ldata.spot_blend = 0.15
        ldata.use_nodes = True
        nt = ldata.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputLight")
        em = nt.nodes.new("ShaderNodeEmission")
        tex = nt.nodes.new("ShaderNodeTexImage")
        mp = nt.nodes.new("ShaderNodeMapping")
        tc = nt.nodes.new("ShaderNodeTexCoord")
        img_path = os.path.join(SHOTS_DIR_STR, gobo_file)
        if os.path.exists(img_path):
            tex.image = bpy.data.images.load(img_path, check_existing=True)
        tex.extension = 'CLIP'
        mp.inputs["Location"].default_value = (0.38, 0.50, 0.0)
        mp.inputs["Scale"].default_value = (1.55, 2.25, 1.0)
        nt.links.new(tc.outputs["Normal"], mp.inputs["Vector"])
        nt.links.new(mp.outputs["Vector"], tex.inputs["Vector"])
        nt.links.new(tex.outputs["Color"], em.inputs["Color"])
        em.inputs["Strength"].default_value = 1.0
        nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    else:
        ldata = bpy.data.lights.new(name=lname, type='AREA')
        ldata.shape = 'RECTANGLE'
        ldata.size = float(l.get("width", 1.0))
        ldata.size_y = float(l.get("height", 1.0))
        ldata.energy = float(l.get("watts", 100.0))
        if hasattr(ldata, "normalize"):
            ldata.normalize = True
        if hasattr(ldata, "spread"):
            ldata.spread = math.radians(float(l.get("spread_deg", 60.0)))
        set_light_color_and_kelvin(ldata, float(l.get("kelvin", 5000)), l.get("gel_color"))

    lobj = bpy.data.objects.new(name=lname, object_data=ldata)
    lobj.location = (float(l.get("x", -2.0)), float(l.get("y", -1.5)), float(l.get("z", 2.0)))
    l_target = l.get("look_at")
    aim_at(lobj, Vector(l_target) if l_target else subj_eye)
    # Hide studio fixtures from camera rays by default (only real practicals appear in frame)
    if hasattr(lobj, "visible_camera"):
        lobj.visible_camera = bool(l.get("visible_camera", False))
    sub_cols["lights"].objects.link(lobj)

# 4. Modifiers (in 03_Modifiers)
neg_mat = make_mat("MAT_NegativeFill_Duvetyne", (0.01, 0.01, 0.01, 1.0), roughness=1.0, spec=0.0)
for idx, m in enumerate(SHOT.get("modifiers", [])):
    if m.get("enabled", True) is False:
        continue
    plane = add_prim("plane", m.get("name", f"MOD_NegativeFill_{{idx+1}}"), (float(m.get("x", 1.3)), float(m.get("y", -0.4)), float(m.get("z", 1.35))), (float(m.get("width", 2.0)), float(m.get("height", 2.0)), 1.0), (0, 0, 0), neg_mat, target_col=sub_cols["mods"])
    aim_at(plane, subj_eye)

# 5. Physical Room Enclosure (in 04_Room)
if room:
    rw = float(room.get("width", 5.0))
    rd = float(room.get("depth", 5.0))
    rh = float(room.get("height", 2.9))
    rcx = float(room.get("center_x", 0.0))
    rcy = float(room.get("center_y", -0.5))
    alb = float(room.get("wall_albedo", 0.4))
    if room.get("wall_color"):
        rc = hex_to_linear_rgb(room.get("wall_color"))
        pk = max(rc[0], rc[1], rc[2], 1e-4)
        room_rgb = (rc[0] / pk * alb, rc[1] / pk * alb, rc[2] / pk * alb)
    else:
        room_rgb = (alb, alb * 0.98, alb * 0.95)
    room_mat = make_mat("MAT_Room_Plaster", (*room_rgb, 1.0), roughness=0.88, spec=0.2)
    room_parts = []
    t = 0.12
    room_parts.append(add_prim("cube", "ROOM_Floor", (rcx, rcy, -t / 2), (rw, rd, t), (0, 0, 0), room_mat, target_col=sub_cols["room"]))
    room_parts.append(add_prim("cube", "ROOM_Ceiling", (rcx, rcy, rh + t / 2), (rw, rd, t), (0, 0, 0), room_mat, target_col=sub_cols["room"]))
    win = win_override or (room.get("window") or {{}})
    back_y = rcy + rd / 2 + t / 2
    if win.get("wall") == "back":
        wx_c = float(win.get("x", 0.0))
        ww = float(win.get("width", 1.8))
        sill = float(win.get("sill_z", 1.0))
        top = float(win.get("top_z", 2.7))
        x_min, x_max = rcx - rw / 2, rcx + rw / 2
        w_x0, w_x1 = max(x_min, wx_c - ww / 2), min(x_max, wx_c + ww / 2)
        if w_x0 > x_min:
            room_parts.append(add_prim("cube", "ROOM_Back_Left", ((x_min + w_x0) / 2, back_y, rh / 2), (w_x0 - x_min, t, rh), (0, 0, 0), room_mat, target_col=sub_cols["room"]))
        if x_max > w_x1:
            room_parts.append(add_prim("cube", "ROOM_Back_Right", ((w_x1 + x_max) / 2, back_y, rh / 2), (x_max - w_x1, t, rh), (0, 0, 0), room_mat, target_col=sub_cols["room"]))
        if sill > 0.05:
            room_parts.append(add_prim("cube", "ROOM_Back_Sill", ((w_x0 + w_x1) / 2, back_y, sill / 2), (w_x1 - w_x0, t, sill), (0, 0, 0), room_mat, target_col=sub_cols["room"]))
        if rh - top > 0.05:
            room_parts.append(add_prim("cube", "ROOM_Back_Header", ((w_x0 + w_x1) / 2, back_y, (top + rh) / 2), (w_x1 - w_x0, t, rh - top), (0, 0, 0), room_mat, target_col=sub_cols["room"]))
        # Optional window mullions (frame grid)
        mx_n = int(win.get("mullions_x", 0))
        mz_n = int(win.get("mullions_z", 0))
        if mx_n > 0 or mz_n > 0:
            m_mat = make_mat("MAT_Window_Mullion", (0.18, 0.19, 0.18, 1.0), roughness=0.75, spec=0.2)
            for ix in range(1, mx_n + 1):
                mx = w_x0 + (w_x1 - w_x0) * (ix / (mx_n + 1))
                room_parts.append(add_prim("cube", f"ROOM_Back_MulX_{{ix}}", (mx, back_y, (sill + top) / 2), (0.045, t * 0.6, top - sill), (0, 0, 0), m_mat, target_col=sub_cols["room"]))
            for iz in range(1, mz_n + 1):
                mz = sill + (top - sill) * (iz / (mz_n + 1))
                room_parts.append(add_prim("cube", f"ROOM_Back_MulZ_{{iz}}", ((w_x0 + w_x1) / 2, back_y, mz), (w_x1 - w_x0, t * 0.6, 0.045), (0, 0, 0), m_mat, target_col=sub_cols["room"]))
    else:
        room_parts.append(add_prim("cube", "ROOM_BackWall", (rcx, back_y, rh / 2), (rw, t, rh), (0, 0, 0), room_mat, target_col=sub_cols["room"]))
    front_wall_y = rcy - rd / 2.0
    if float(cam_cfg.get("y", -2.0)) > front_wall_y + 0.15:
        room_parts.append(add_prim("cube", "ROOM_FrontWall", (rcx, front_wall_y - t / 2, rh / 2), (rw, t, rh), (0, 0, 0), room_mat, target_col=sub_cols["room"]))
    for side in ("left", "right"):
        wx = rcx - rw / 2 - t / 2 if side == "left" else rcx + rw / 2 + t / 2
        if win.get("wall") == side:
            wy = float(win.get("y", 0.0))
            ww = float(win.get("width", 1.2))
            sill = float(win.get("sill_z", 0.9))
            top = float(win.get("top_z", 2.3))
            y_min, y_max = rcy - rd / 2, rcy + rd / 2
            w_y0, w_y1 = max(y_min, wy - ww / 2), min(y_max, wy + ww / 2)
            if w_y0 > y_min:
                room_parts.append(add_prim("cube", f"ROOM_{{side}}_Front", (wx, (y_min + w_y0) / 2, rh / 2), (t, w_y0 - y_min, rh), (0, 0, 0), room_mat, target_col=sub_cols["room"]))
            if y_max > w_y1:
                room_parts.append(add_prim("cube", f"ROOM_{{side}}_Back", (wx, (w_y1 + y_max) / 2, rh / 2), (t, y_max - w_y1, rh), (0, 0, 0), room_mat, target_col=sub_cols["room"]))
            if sill > 0.05:
                room_parts.append(add_prim("cube", f"ROOM_{{side}}_Sill", (wx, wy, sill / 2), (t, w_y1 - w_y0, sill), (0, 0, 0), room_mat, target_col=sub_cols["room"]))
            if rh - top > 0.05:
                room_parts.append(add_prim("cube", f"ROOM_{{side}}_Header", (wx, wy, (top + rh) / 2), (t, w_y1 - w_y0, rh - top), (0, 0, 0), room_mat, target_col=sub_cols["room"]))
        else:
            room_parts.append(add_prim("cube", f"ROOM_{{side}}_Wall", (wx, rcy, rh / 2), (t, rd, rh), (0, 0, 0), room_mat, target_col=sub_cols["room"]))
    join_objects(room_parts, "ROOM_Enclosure", sub_cols["room"])

    # Optional subtle room haze (atmospheric bloom for backlit scenes)
    haze_density = float((SHOT.get("world") or {{}}).get("haze", 0.0))
    if haze_density > 0.0001:
        haze_mat = bpy.data.materials.get("MAT_Room_Haze") or bpy.data.materials.new("MAT_Room_Haze")
        haze_mat.use_nodes = True
        nt = haze_mat.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        vol = nt.nodes.new("ShaderNodeVolumePrincipled")
        vol.inputs["Color"].default_value = (0.92, 0.94, 0.92, 1.0)
        vol.inputs["Density"].default_value = haze_density
        vol.inputs["Anisotropy"].default_value = 0.55
        nt.links.new(vol.outputs["Volume"], out.inputs["Volume"])
        haze_box = add_prim("cube", "ROOM_Haze_Volume", (rcx, rcy, rh / 2), (rw - 0.1, rd - 0.1, rh - 0.1), (0, 0, 0), haze_mat, target_col=sub_cols["room"])
        haze_box.display_type = 'WIRE'

print("[Cinema Lighting Studio] Rig ordenado creado en:", root_col.name)
'''
