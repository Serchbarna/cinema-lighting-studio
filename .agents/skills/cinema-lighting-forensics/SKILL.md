---
name: cinema-lighting-forensics
description: >-
  Expert cinema cinematography & lighting reverse-engineering skill grounded in
  Set Lighting Technician's Handbook (Harry C. Box), Cinematography: Theory and
  Practice (Blain Brown), ASC/American Cinematographer standards, and physical
  optics. Use whenever analyzing a film frame to deduce camera, lens, sensor,
  lighting fixtures, diffusion, angular size, Kelvin, ratios, negative fill,
  background blocking, generating a proportional metric top-down lighting plot
  side-by-side with the reference frame, or translating a cinema lighting setup
  into Blender Cycles.
---

# Cinema Lighting Forensics & Blender Translation

You are acting as a **Director of Photography (DP) and Chief Lighting Technician (Gaffer)** performing forensic reverse-engineering of a film frame. Never guess superficially: every light position, size, diffusion material, distance, watt value, Kelvin/gel color, and camera framing coordinate MUST be computed from optical physics and observable evidence in the frame **during the analysis phase itself** — so the saved `shots/<id>.json` already produces a faithful scene in Blender on the very first click of **"Enviar a Blender"** without manual patching afterward.

**MANDATORY:** Always read [fixtures_diffusion_optics.md](./references/fixtures_diffusion_optics.md) before writing any shot JSON. It contains the exact formulas for subject framing (`head_pct` → `camera.y`, `look_at`), background practical 3D projection, and Cycles 5.x `normalize=True` watt calibration.

---

## Mandatory 6-Stage Forensic Protocol

When given a reference film frame, execute these 6 stages in order before drawing any plot or proposing any Blender rig:

### Stage 1: Frame Geometry, Camera & Optical Forensics
Inspect the frame for optical signatures:
1. **Aspect Ratio & Capture Format:**
   - `2.39:1` with vertically stretched oval bokeh, horizontal flares, or focus breathing → **2x Anamorphic** (Super 35 / 4-perf 35mm) or **1.8x/1.5x Anamorphic** (Full Frame).
   - `1.85:1` / `1.78:1` / `2.00:1` with circular bokeh → **Spherical** (Super 35, Full Frame/LF, or 65mm).
2. **Focal Length, Distance & STRICT Subject Framing / Proportion Math (MANDATORY — NEVER GUESS!):**
   - **Measure directly on the reference frame** before setting camera coordinates:
     - `head_pct`: vertical fraction of the frame occupied by the subject's head (crown to chin; `H_head ≈ 0.22 m` adult, `0.19 m` child).
     - `head_x_pct`: horizontal center of the head in the frame (`0%` = left edge, `50%` = center, `100%` = right edge).
     - `head_y_pct`: vertical position of the eyes/head center (`0%` = top edge, `50%` = center, `100%` = bottom edge).
     - **Headroom & bottom cut:** note the exact gap above the head and where the bottom edge of the frame cuts the body (neck, upper chest, mid-torso, waist).
   - Compute exact **vertical/horizontal frame coverage** at the subject plane (`Y = 0`) and exact **camera distance $D_{\text{cam}}$**:
     $$H_{\text{frame}} = \frac{H_{\text{head}}}{\text{head\_pct}}, \quad W_{\text{frame}} = H_{\text{frame}} \cdot \text{AR}_{\text{frame}}, \quad h_{\text{sensor}} = \frac{w_{\text{sensor}}}{\text{AR}_{\text{frame}}}, \quad D_{\text{cam}} = \frac{H_{\text{frame}} \cdot f_{\text{eff}}}{h_{\text{sensor}}}$$
     where $f_{\text{eff}} = f_{\text{lens}} / S_{\text{anamorphic}}$ (accounting for **Anamorphic De-Squeeze**).
   - Compute exact **`camera.look_at`** so the subject lands at the **exact** `(head_x_pct, head_y_pct)` position inside the frame (NEVER default lazily to `[0, 0, eye_z]`!):
     $$\text{look\_at}_x = x_{\text{subj}} + (0.50 - \text{head\_x\_pct}) \cdot W_{\text{frame}}, \quad \text{look\_at}_z = z_{\text{head}} + (\text{head\_y\_pct} - 0.50) \cdot H_{\text{frame}}$$
   - Cross-check perspective compression (nose-to-ear foreshortening, background magnification) to distinguish wide (`24–35 mm`), normal (`40–50 mm`), portrait/medium-tele (`65–85 mm`), and telephoto (`100–135+ mm`).
3. **Aperture (T-Stop) & Camera Height:**
   - Judge depth-of-field roll-off (e.g., eyes sharp while ear/hood/background at `1.5 m` is heavily blurred → `T1.4–T2.8`; background readable → `T4–T5.6`).
   - Determine camera elevation from horizon line / eye-line angle (eye-level, low-angle heroic, high-angle).

### Stage 2: Shadow Edge & Angular Size Analysis (Critical!)
**Never assume "soft light = giant softbox close up".** Softness is governed strictly by the **angular size** $\theta$ of the emitting/diffusing aperture as seen from the subject:
$$\theta = 2 \arctan\left(\frac{W}{2 D}\right)$$
where $W$ is the physical width of the light aperture (window, frame, softbox, bounce) and $D$ is the distance from that aperture to the subject.

Inspect the **penumbra width** (transition zone from lit side to shadow side) on the nose bridge, under the nose, under the chin, and across the cheek terminator:
- **Hard (`< 5°`):** Razor-sharp shadow edge (bare Fresnel, PAR, direct sun, Leko).
- **Medium-Hard (`5° – 12°`):** Crisp shadow with tight feathering (Fresnel + Opal/251/250, small source, or window far away `> 4 m`).
- **Medium-Soft (`12° – 22°`):** Defined nose shadow and clear cheek terminator with smooth skin roll-off (classic cinema narrative drama: e.g., `1.1–1.2 m` window or `4×4'` frame at `3.0–4.0 m`, or HMI punched through sheer/1/2 Grid outside a window).
- **Soft (`22° – 40°`):** Gradual wrap, soft/faint nose shadow (`6×6'` or `8×8'` frame at `2.5–3.5 m`, Book Light).
- **Ultra-Soft (`> 40°`):** Almost shadowless wrap (`8×8'`–`12×12'` Magic Cloth/Silk at `1.5–2.0 m`, China Ball close up).

**Verification Rule:** Before finalizing any light's size $W$ and distance $D$, compute $\theta = 2 \arctan(W / (2D))$ and verify it matches the observed shadow penumbra in the frame! Also check **Inverse Square Law** falloff: a light close to the subject drops off rapidly across the face and background; a light further away (e.g., HMI outside a window) produces gentler, more even falloff.

### Stage 3: Strict Azimuth, Elevation (Height Z) & Catchlight Forensics (ENGINE-MANDATED!)
**NEVER guess light azimuth by eye alone and NEVER default to frontal `Y < 0` placement!**
1. **MANDATORY — Execute `light_forensics_engine.py` & follow `light-direction-forensics` skill:**
   - Run `python light_forensics_engine.py <image_path> --face x0,y0,x1,y1 --yaw <deg> --focal <mm> --squeeze <S> --sensor <mm> --bg-y <m>` FIRST.
   - Read `face_light_orientation` (`estimated_azimuth_deg`, `midline_ratio_R_mid`, `peak_u_position`, `anti_frontal_warning`, `unit_dir_xy`, `y_coordinate_rule`) and `torso_crosscheck`.
   - **HARD ANTI-FRONTAL LOCK:** Whenever `anti_frontal_warning == true` (nose tip front, forehead center, and sternum are dark while outer cheek/temple/ear edge is peak bright), **it is STRICTLY FORBIDDEN to place the key light at `Y < 0`**! Compute `(X, Y)` from `unit_dir_xy = [sin(α), -cos(α)]` so the light sits strictly lateral (`Y = 0`) or upstage/back-side (`Y > 0`).
2. **Horizontal Azimuth ($\alpha$, off camera axis where `0°` = front `-Y`, `90°` = pure lateral `Y = 0`, `> 90°` = behind subject `Y > 0`):**
   - **Frontal (`0° – 35°`, `Y << 0`):** Forehead center, nose front, and both cheeks brightly lit (`R_mid > 0.72`).
   - **3/4 Rembrandt (`35° – 65°`, `Y < 0`):** Nose shadow angles diagonally onto far cheek; center forehead/nose still lit (`R_mid = 0.45 – 0.72`).
   - **Side-Front (`65° – 82°`, slightly `Y < 0`):** Glancing light on nose front (`R_mid = 0.30 – 0.45`).
   - **Pure Lateral / Split (`82° – 96°`, `Y ≈ 0`):** Exact midline split; center nose/forehead/sternum dark (`R_mid = 0.12 – 0.30`); outer cheek & outer shoulder lit.
   - **Upstage / Lateral-Back (`96° – 125°`, `Y > 0` STRICT!):** Terminator pulls behind midline onto lit cheek; nose front & chest front in shadow (`R_mid < 0.15`); bright outer cheek/jaw/ear rim.
   - **Back-Side Kicker (`125° – 180°`, `Y >> 0`):** Strong rim on hair/shoulders and ear SSS; entire front of face in shadow.
2. **Vertical Elevation ($\phi$) & Physical Height ($Z$) — MANDATORY:**
   - Measure the **diagonal shadow slope** on background walls (e.g., window frame shadow cutting downward at `35°`) and shadow length under nose/chin/arms to determine elevation angle $\phi$.
   - Compute exact height $Z$ using trigonometry:
     $$Z_{\text{light}} = Z_{\text{subject}} + D_{xy} \cdot \tan(\phi)$$
   - Always report BOTH the top-down position `(X, Y)` AND the elevation profile `(Z, pitch angle φ)`!
3. **Eye Catchlights & SSS Cues:**
   - Clock position cross-checks azimuth & elevation; shape reveals aperture geometry; reddish ear SSS + crisp hair strands confirm a smaller angular size (`5°–12°`) back-side kicker.

### Stage 4: Physical Room Enclosure, Contrast Ratio, Negative Fill & Kelvin
**CRITICAL PHYSICAL RULE — NO NEGATIVE FILL IN A VOID:**
- In physical optics and Blender Cycles, **Negative Fill only works if there is a room/environment bouncing light**. Never place a Negative Fill flag in an empty black void without modeling the **Room Enclosure (Set Shell)**!
- Always estimate and include the **Room Shell** (`width`, `depth`, `ceiling height`, wall reflectance/color, and **window opening** coordinates/dimensions) so Global Illumination bounces and Negative Fill behave physically.
1. **Key-to-Fill Ratio & EXACT Cycles Watt Calculation (`watts` & `exposure_ev` — NEVER GUESS!):**
   - Estimate stop difference between lit side and shadow side (`2:1` = 1 stop, `4:1` = 2 stops, `6:1–8:1` = 2.5–3 stops, `10:1–16:1` = 3.3–4 stops) and background luminance relative to Key (`ev` stops).
   - Set `camera.exposure_ev` (e.g. `0.0` normal, `-0.7` moody dark, `+0.5` high-key) and `camera.look` (`"None"` or `"AgX - Medium High Contrast"`).
   - **Compute `watts` mathematically** (do NOT invent arbitrary values like `300 W`!) using the verified Cycles 5.x (`normalize = True`, `spread`-compensated) formulas in `references/fixtures_diffusion_optics.md` §7:
     $$W_{\text{key}} \approx 8.5 \cdot D_{\text{key}}^2 \cdot \sin^2\left(\frac{\text{spread}_{\text{key}}}{2}\right) \cdot 2^{-\text{exposure\_ev}} \cdot \frac{1}{L_{\text{gel}}}$$
     and scale every secondary/background/rim light by $2^{\Delta\text{EV}} \cdot (D_2/D_{\text{key}})^2 \cdot \frac{\sin^2(\text{spread}_2/2)}{\sin^2(\text{spread}_{\text{key}}/2)} \cdot \frac{0.55}{\max(A_{\text{target}}, 0.04)} \cdot \frac{L_{\text{gel,key}}}{L_{\text{gel},2}}$.
2. **Color Temperature (Kelvin), Camera White Balance & Physical Gel/RGB Colors (CRITICAL!):**
   - **Camera White Balance (`camera.white_balance_k`, `camera.white_balance_tint`):** Always determine the camera's white balance (e.g., `5600K` daylight, `4800–5200K` cool cinema/sci-fi, `3200K` tungsten interior). In Blender Cycles (`D65 = 6500K` default), failing to set `white_balance_k` shifts every Kelvin light warm/cool incorrectly!
   - **Kelvin (`kelvin`):** Record the true correlated color temperature of each source (`2100K` sodium/amber practical, `2700K` tungsten bulb, `3200K` tungsten Fresnel, `4200K` golden sun, `5600–6000K` HMI/daylight, `7500–9000K` cool sky).
   - **Physical Gel / Off-Planckian Tint (`gel_color`):** Blackbody Kelvin alone CANNOT produce cyan/teal, industrial green, steel blue, or magenta! Whenever a light has a colored gel, fluorescent spike, or RGB LED hue (e.g. `#14b8a6` teal/cyan hangar wash, `#d8f5f0` subtle cool-cyan key, `#ff4500` deep amber gel), ALWAYS set `"gel_color": "#rrggbb"` (in addition to `kelvin`). Use `"#ffffff"` only for pure Planckian white/kelvin lights.
   - **Emissive Practicals under AgX:** Under Blender's `AgX` view transform, high Emission strengths (`> 5.0`) clip and desaturate toward white/peach. For vivid saturated practicals (deep orange panels, neon, red/cyan signs), use pure saturated hex colors (e.g. `#ff3300`) with calibrated Emission strength (`1.8 – 3.2`).
3. **Check Practicals Carefully:** Never assume a visible lamp is turned ON — verify whether its shade is glowing from inside or merely catching external light on one edge!

### Stage 5: Background Blocking, Wall Angle & Light Interaction
1. **Keep Architecture Orthogonal & Move the Camera (CRITICAL!):**
   - Real rooms, theaters, and walls are **square/orthogonal** (`angle_deg = 0` aligned to the X/Y grid).
   - When the reference frame shows an oblique perspective on the background wall (e.g., text or shelves larger on the left and receding to the right), **MOVE THE CAMERA OFF-AXIS** (e.g. `X = -1.1 m, Y = -1.7 m` looking obliquely at `(0, 0)`) instead of rotating the entire room/screen!
   - Align the subject's `yaw_deg` to their real physical facing direction inside the square room (e.g. `0°` = facing `-Y` straight forward, parallel to the room walls).
2. **Background Distance (`background.y`), Appearance & 3D Practical Projection (NO Hardcoded Presets Needed!):**
   - Estimate real `background.y` from DOF/bokeh blur at `t_stop` (crisp `1.2–2.2 m`, soft blur `2.5–3.5 m`, heavy anamorphic bokeh `4.5–6.5 m`).
   - Describe background appearance directly in the JSON so the generic Blender builder reproduces it accurately on ANY film without movie presets:
     - `background.color_hex` (real wall/bulkhead albedo color, e.g. `#1d282c` dark teal-grey hangar metal, `#3a2a1e` dark wood, `#9c968e` plaster), `background.roughness`, `background.ribbed` (`true` for industrial ribbed/paneled walls).
     - `background.practicals`: for EVERY visible emissive practical (light panels, windows, neon, lamps, screens), compute its exact 3D `(x, y, z, width, height)` in meters from its screen coordinates `(px_pct, py_pct, w_pct, h_pct)` using the camera FOV projection math in `references/fixtures_diffusion_optics.md` §6, and set `color_hex` + AgX-safe `strength` (`1.8–3.0` for saturated colors).
   - Also record `subject.hair_color`, `subject.outfit_color`, and `subject.yaw_deg` in the JSON so the generic mannequin matches the subject's reflectance and facing direction automatically!
3. Classify background behavior:
   - **Passive / Absorptive** (dark wood, matte fabric, books) → absorbs spill, creates figure-ground separation.
   - **Reflective / Projection Surface** (white walls, cinema screen, wet pavement) → catches light and bounces naturally via Cycles GI.
   - **Emissive / Practical** (lamps, screens, neon) → verify whether it is actually turned ON!
4. **Zero Invented Lights (Occam's Razor of Cinema Lighting):**
   - **NEVER invent extra lights that do not physically exist on set.**
   - A single movie projector or gobo = **1 light** (never split it into 2 lights unless two real fixtures exist).
   - Never add a fake "bounce light" on a wall/screen when Cycles Global Illumination + a physical Room/Screen already computes real bounce!
   - When a frame is from a recognizable film, identify the film & DP and cross-check real cinematography/BTS references when helpful to confirm the authentic fixture setup.

### Stage 6: Visual Deliverable & Blender Cycles Mapping
1. **Always display the Reference Frame side-by-side** with the proportional top-down lighting plot (1:1 metric grid in meters, with scale bar, FOV frustum, light beams, distance callouts, and interactive inspector).
2. **Verify every coordinate** in right-handed metric space `(X, Y, Z)` where Subject = `(0, 0, 0)`, Camera looks along `+Y`, Camera-Left = `-X`, Camera-Right = `+X`, Up = `+Z`.
3. **Translate to Blender Cycles accurately (ONLY when the user clicks "Enviar a Blender" or explicitly requests Blender):**
   - **NEVER auto-send to Blender** when the user only runs a lighting study (`"Analiza el estudio de luz pendiente"`). Save `shots/<id>.json` and stop so the user can inspect/edit the plot first.
   - Map physical aperture dimensions (`W × H` in meters) directly to `AREA` light `size` / `size_y` (`normalize = True`) so Blender reproduces the exact angular size $\theta$, penumbra, and inverse-square falloff!
   - Map eggcrates / barn doors / window frames to `AREA` light `spread` (radians) and physical flag/cutter planes.
   - Map Negative Fill to real matte black `PLANE` meshes (`Base Color = 0.01`, `Roughness = 1.0`, `Specular IOR Level = 0.0`).
   - Map `camera.white_balance_k`, `camera.white_balance_tint`, and `camera.exposure_ev` to `scene.view_settings`, and map each light's `kelvin` + linear `gel_color` to `light.use_temperature = True`, `light.temperature`, and `light.color`.
   - Always verify real background & practical distances (`background.y`, `background.practicals`) against camera FOV and DOF blur — never leave a background wall too close or practicals outside the frame!
   - Always enforce workspace Blender Cycles GPU OptiX optimization standards.
4. **World / Environment (MANDATORY — never inherit the user's default HDRI):**
   - Every shot JSON must define `"world"`: `{"mode": "black"}` for pure studio/interior control (default), `{"mode": "grey", "value": 0.02}` for a neutral near-black studio, or `{"mode": "sky", "kelvin": 6500–9000, "strength": 0.2–1.0}` ONLY when exterior sky is physically motivated through windows/openings.
   - The generator creates a dedicated `WORLD_CinemaStudy_*` datablock and assigns it, so the user's HDRI never contaminates the study.
5. **Mandatory DP Spot-Meter & Colorimeter Verification Gate (when building in Blender — follow `blender-dp-calibration` skill!):**
   - After sending a study to Blender, render a fast Cycles GPU (OptiX) camera verification frame (`~45%` res, `32` samples), inspect visually via `read_file`, **AND ALWAYS run the 11-zone quantitative DP Spot Meter & Colorimeter**:
     ```powershell
     python light_forensics_engine.py <reference_image> --compare <blender_render> --face x0,y0,x1,y1 --torso tx0,ty0,tx1,ty1
     ```
   - Verify **ALL 5 pillars quantitatively** (`verdict == "PASS"` — NEVER approve by eyeball alone if ANY zone or ratio fails!):
     1. **Subject Position & Proportion in Frame (STRICT!):** Head horizontal/vertical screen position (`head_x_pct`, `head_y_pct`), head-to-frame height ratio (`head_pct`), headroom, and bottom body cut MUST match the reference frame cleanly.
     2. **Rim, Key, Midline & Shadow Stops (`ΔEV` ≤ `±0.35–0.40 EV`):** `rim_lit_edge`, `rim_hair_top`, `key_cheek`, `face_midline`, `shadow_cheek`, `torso_*` plus exact `Key-to-Fill` and `Rim-to-Key` ratios (catches over-hot rims immediately!).
     3. **Background Distances, Optical Depth & Stops (`ΔEV` ≤ `±0.45 EV`):** `bg_left`, `bg_center_top`, `bg_right` luminance (`BG-vs-Key`), bokeh blur (DOF), and practical screen positions.
     4. **Per-Zone Colorimetry (`Hue°`, `Sat%`, `Val%`, `CCT K`, `Duv`):** Match skin, shadow, background, and practical HSV/Kelvin within `±15° Hue / ±12% Sat` without AgX washout.
     5. **Shadow Direction & Softness:** `midline_vs_key` stop falloff, penumbra width, and shadow vector match $\theta$, azimuth $\alpha$, and elevation $\phi$.
   - While `verdict == "FAIL"`, apply the exact meter-computed corrections (`watts *= 2^(-ΔEV)`, `gel_color`, `white_balance_k`, `exposure_ev`, `wall_albedo`, Negative Fill distance, azimuth `Y`), update `shots/<id>.json`, re-send to Blender, re-render, and re-run `--compare` until **`verdict == "PASS"`**. Only then present the final Spot Meter & Colorimeter summary and give the OK (*"Ya está lista la escena"*).
