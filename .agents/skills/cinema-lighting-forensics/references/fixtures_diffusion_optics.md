# Cinema Lighting, Diffusion, Optics & Blender Reference

Authoritative lookup tables grounded in *Set Lighting Technician's Handbook* (Harry C. Box), *Cinematography: Theory and Practice* (Blain Brown), LEE/Rosco specifications, and Blender Cycles physical optics.

---

## 1. Angular Size & Shadow Softness Reference

$$\theta = 2 \arctan\left(\frac{W}{2 D}\right)$$

| Quality | Angular Size ($\theta$) | Penumbra / Shadow Edge | Typical Real-Set Source Examples | Blender `AREA` Equivalent |
| :--- | :--- | :--- | :--- | :--- |
| **Hard** | `< 5°` | Razor-sharp shadow edge | Bare sun (`0.5°`), Fresnel (2K/5K/M18 bare), PAR, Leko | `SPOT` or `AREA` `0.15–0.25 m` @ `3–4 m` |
| **Medium-Hard** | `5° – 12°` | Crisp edge, tight feathering | Fresnel + Opal/251, small window @ `4–6 m`, HMI + 1/4 Grid far | `AREA` `0.4–0.7 m` @ `3.5 m` |
| **Medium-Soft** | `12° – 22°` | Defined nose shadow, clean cheek terminator | Bedroom window (`1.1–1.3 m`) @ `3.2–4.0 m`, `4×4'` frame @ `3.5 m` | `AREA` `1.0–1.3 m` @ `3.5 m` |
| **Soft** | `22° – 40°` | Gradual wrap, soft nose shadow | `6×6'` or `8×8'` frame @ `2.5–3.5 m`, Book Light | `AREA` `1.8–2.4 m` @ `3.0 m` |
| **Ultra-Soft** | `> 40°` | Shadowless beauty wrap | `8×8'`–`12×12'` Magic Cloth @ `1.5–2.0 m`, China Ball close | `AREA` `2.5–3.5 m` @ `2.0 m` |

---

## 2. Cinema Lighting Fixtures Catalog

| Fixture Category | Industry Examples | Native Beam | Typical Color Temp | Best Use Case |
| :--- | :--- | :--- | :--- | :--- |
| **HMI (Daylight)** | ARRI M18 (1.8K), M40 (4K), 18K Arrimax | Hard, high-punch | `5600 K` | Punching through windows from exterior, sun shafts, bouncing into 8×8'/12×12' |
| **Tungsten Fresnel** | ARRI 650W, 1K, 2K, 5K, 10K | Hard, focusable spot-to-flood | `3200 K` | Classic dramatic key, hair/rim kicker, controlled shafts with barn doors |
| **LED Point-Source** | Aputure 600d/1200d, Nanlux Evoke, ARRI Orbiter | Hard natively (needs modifiers) | `2700–6500 K` | Versatile key/rim with Fresnel, lantern, or bounced into frames |
| **LED Soft Panel** | ARRI SkyPanel S60/S360, LiteMat 4/8, Creamsource Vortex | Medium-Soft natively | `2800–10000 K` + RGB | Soft interior key/fill, overhead rigs, tight spaces with Snapgrid |
| **LED Tubes** | Astera Titan / Helios, Quasar Rainbow | Linear soft | `1750–20000 K` | Practical accents, car interiors, eye-lights, sci-fi/modern sets |
| **Ellipsoidal (Leko)** | ETC Source Four (19°, 26°, 36°) | Hard, razor-cut shutters | `3200 K` / LED | Window gobo patterns, precise background slashes, bouncing into small cards |
| **Book Light (Rig)** | Hard lamp → Bounce (Muslin/Beadboard) → Diffusion Frame | Ultra-Soft, directional | Varies (warmed by Unbleached Muslin) | High-end cinematic skin wrap with smooth falloff |

---

## 3. Diffusion & Grip Modifiers (LEE / Rosco / Textiles)

| Material | Code | Stop Loss | Beam / Color Behavior |
| :--- | :--- | :--- | :--- |
| **1/8 White Diffusion** | LEE/Rosco 252 | `< 1/4 stop` | Minimal edge softening, keeps punch |
| **1/4 White Diffusion** | LEE/Rosco 251 | `1/3 – 1/2 stop` | Subtle softening, retains directionality |
| **Opal Frost** | LEE 410 / Rosco 3010 | `1/2 – 2/3 stop` | Softens facial/nose shadow edges without losing throw |
| **1/2 White Diffusion** | LEE/Rosco 250 | `3/4 – 1 stop` | Balanced medium diffusion, smooths hot spots |
| **Full White Diffusion** | LEE/Rosco 216 | `1 – 1.5 stops` | Heavy smooth gel diffusion |
| **1/4 Grid Cloth** | Silent/Standard | `1/2 – 1 stop` | Light frame diffusion, durable outdoors |
| **1/2 Grid Cloth (Lite Grid)** | Silent/Standard | `1 – 1.5 stops` | Medium-heavy frame diffusion, clean directional spread |
| **Full Grid Cloth** | Silent/Standard | `2 – 2.5 stops` | Heavy weather-resistant diffusion for HMIs outside windows |
| **Magic Cloth®** | Rag | `2 – 2.5 stops` | Seamless ultra-soft wrap, eliminates hotspots |
| **Unbleached Muslin** | Rag / Bounce | `~2 stops` | Warm creamy shift (~`-300K`), classic organic skin look |
| **Eggcrate / Snapgrid (LCD)** | `40°` or `50°` | `~1/3 – 1/2 stop` | Restricts lateral spill without hardening on-axis softness |
| **Negative Fill (Floppy / Solid)** | 4×4', 8×8' Duvetyne | N/A (absorbs) | Kills ambient bounce on shadow side to deepen contrast ratio |

---

## 4. Lighting Ratios & Exposure Stops

$$\text{Ratio} = \frac{\text{Key} + \text{Fill}}{\text{Fill}}$$

| Ratio | Stop Difference (EV) | Mood / Genre |
| :--- | :--- | :--- |
| `1:1` | `0 stops` | Flat, commercial, sitcom |
| `2:1` | `1.0 stop` | Naturalistic daylight, comedy, documentary |
| `3:1 – 4:1` | `1.5 – 2.0 stops` | Classic narrative drama |
| `6:1 – 8:1` | `2.5 – 3.0 stops` | Moody cinema drama (requires Negative Fill) |
| `16:1+` | `4.0+ stops` | Noir, horror, thriller, silhouette |

---

## 5. Cinema Sensor Sizes & Anamorphic FOV Math

| Format | Active Sensor Width × Height | Crop Factor vs FF |
| :--- | :--- | :--- |
| **Super 35 (3-perf / Digital)** | `24.89 × 14.02 mm` | `1.45×` |
| **4-Perf 35mm Anamorphic (2x)** | `21.95 × 18.60 mm` (de-squeezed `2.39:1`) | Horiz. `f_eff = f / 2.0` |
| **Full Frame / Large Format** | `36.00 × 24.00 mm` | `1.00×` |
| **65mm / Alexa 65** | `54.12 × 25.59 mm` | `0.67×` |

- **Horizontal FOV:** $\text{HFOV} = 2 \arctan\left(\frac{W_{\text{sensor}}}{2 f_{\text{horiz}}}\right)$
- **Anamorphic Horizontal Focal Length:** $f_{\text{horiz}} = f_{\text{lens}} / S$ (where $S \in \{1.33, 1.5, 1.8, 2.0\}$).

---

## 6. Exact Subject Framing, Background FOV & Practical Projection Math (MANDATORY)

Compute these directly from the reference image **during analysis** — NEVER guess `camera.y`, `camera.look_at`, or practical `(x, z)` coordinates!

1. **Subject Distance & Exact Framing (`head_pct`, `head_x_pct`, `head_y_pct`):**
   - Measure on the reference image:
     - `head_pct` = vertical fraction of image height from crown of head to chin (`H_head ≈ 0.22 m` adult, `0.19 m` child).
     - `head_x_pct` = horizontal center of head (`0.0` = left edge, `0.5` = center, `1.0` = right edge).
     - `head_y_pct` = vertical center of head/eyes (`0.0` = top edge, `0.5` = center, `1.0` = bottom edge).
   - Compute frame coverage at the subject plane (`Y = 0`):
     $$H_{\text{frame}} = \frac{H_{\text{head}}}{\text{head\_pct}}, \quad W_{\text{frame}} = H_{\text{frame}} \cdot \text{AR}_{\text{frame}}$$
   - Compute exact camera distance (`camera.y = -D_cam`):
     $$h_{\text{sensor}} = \frac{w_{\text{sensor}}}{\text{AR}_{\text{frame}}}, \quad f_{\text{eff}} = \frac{f_{\text{lens}}}{S_{\text{anamorphic}}}, \quad D_{\text{cam}} = \frac{H_{\text{frame}} \cdot f_{\text{eff}}}{h_{\text{sensor}}}$$
   - Compute exact `camera.look_at` (and `camera.x = look_at_x` for straight-on shots):
     $$\text{look\_at}_x = x_{\text{subj}} + (0.50 - \text{head\_x\_pct}) \cdot W_{\text{frame}}$$
     $$\text{look\_at}_z = z_{\text{head}} + (\text{head\_y\_pct} - 0.50) \cdot H_{\text{frame}}$$
     *(Check sign: if head is left of center `0.38`, `0.50 - 0.38 = +0.12`, so camera aims slightly right `+X` and pushes head left in frame. If head is near top `0.25`, `0.25 - 0.50 = -0.25`, so camera aims lower than eyes and pushes head toward the top of frame with exact headroom and chest cut!)*

2. **Background Distance (`background.y`) from DOF/Bokeh & Practical 3D Projection:**
   - Estimate `background.y` from depth-of-field blur at `t_stop`:
     - Crisp / readable background at `T2.0–T2.8` → `background.y ≈ 1.2 – 2.2 m`.
     - Softly blurred background at `T2.0` → `background.y ≈ 2.5 – 3.5 m`.
     - Heavily blurred background / big anamorphic bokeh at `T2.0` → `background.y ≈ 4.5 – 6.5 m`.
   - For ANY practical/prop visible on the background wall at image coordinates `(px_pct, py_pct)` and wall depth `Y_bg`:
     $$D_{\text{bg}} = Y_{\text{bg}} - y_{\text{cam}}, \quad W_{\text{bg}} = D_{\text{bg}} \cdot \frac{w_{\text{sensor}}}{f_{\text{eff}}}, \quad H_{\text{bg}} = \frac{W_{\text{bg}}}{\text{AR}_{\text{frame}}}$$
     $$X_{\text{prac}} = \text{center}_x(Y_{\text{bg}}) + (\text{px\_pct} - 0.50) \cdot W_{\text{bg}}, \quad Z_{\text{prac}} = \text{center}_z(Y_{\text{bg}}) + (0.50 - \text{py\_pct}) \cdot H_{\text{bg}}$$
     where $\text{center}(Y_{\text{bg}})$ is the camera ray extrapolated through `look_at` to `Y = Y_bg`.
     Width/height of a practical in meters: $W_{\text{prac}} = \text{w\_pct} \cdot W_{\text{bg}}$, $H_{\text{prac}} = \text{h\_pct} \cdot H_{\text{bg}}$.

---

## 7. Blender Cycles 5.x Physical Translation & Exact Watt Calibration

- **Coordinate System:** Subject at `(0, 0, 0)`, Camera along `-Y` looking `+Y`, Camera-Left `-X`, Camera-Right `+X`, Up `+Z`.
- **Light Size = Physical Aperture:** Set `light.shape = 'RECTANGLE'`, `light.size = W`, `light.size_y = H` in meters, **`light.normalize = True`**.
- **Spill Control:** Set `light.spread` in radians (`math.radians(50)` for eggcrate/window tunnel, `math.radians(140)` for ambient bounce).
- **Camera White Balance & Exposure (`scene.view_settings`):**
  - Always set `camera.white_balance_k` (e.g. `5400` cool daylight/sci-fi, `5600` daylight, `3200` tungsten interior), `camera.white_balance_tint` (`-10` to `+10`), `camera.exposure_ev` (`0.0` normal, `-0.7` moody dark, `+0.5` bright), and `camera.look` (`"None"` or `"AgX - Medium High Contrast"`).
  - Remember: Blender Cycles defaults to D65 (`6500K`). Without setting `white_balance_k`, a `5600K` light renders warm and a `3200K` tungsten interior renders overly orange.
- **Kelvin + Physical Gel Color (`kelvin` + `gel_color`):**
  - Blender 4.5+/5.x multiplies `light.color` (linear RGB from `gel_color`) × `blackbody(kelvin)`.
  - Pure Planckian sources (sun, tungsten, neutral HMI) → `gel_color: "#ffffff"`.
  - Off-Planckian cinema sources (cyan/teal industrial fluorescent, Plus Green, sodium vapor, steel blue, neon) → ALWAYS set `gel_color` to the physical gel hex (e.g., `"#26a89c"` for dark industrial teal, `"#eef6f4"` for subtle cool fluorescent key, `"#ff5500"` for deep amber gel).
- **EXACT Cycles `AREA` Watt Formula (`normalize = True`, AgX):**
  - Because Cycles `AREA` lights with `normalize = True` conserve total power $W$ while concentrating it into the `spread` cone ($\propto 1 / \sin^2(\text{spread}/2)$), NEVER guess arbitrary hundreds of watts! Compute directly:
    $$W_{\text{key}} \approx 8.5 \cdot D_{\text{key}}^2 \cdot \sin^2\left(\frac{\text{spread}_{\text{key}}}{2}\right) \cdot 2^{-\text{exposure\_ev}} \cdot \frac{1}{L_{\text{gel}}}$$
    where $D_{\text{key}}$ is 3D distance from key to subject (m), $\text{spread}$ is in radians, `exposure_ev` is `camera.exposure_ev`, and $L_{\text{gel}} \in (0.15, 1.0]$ is the relative linear luminance of `gel_color` (`1.0` for `#ffffff`, `~0.35` for saturated teal `#26a89c`).
  - **Quick sanity check values (for `exposure_ev = 0.0`, neutral gel `#ffffff`):**
    - `D = 2.3 m, spread = 55°` (`sin² = 0.213`) → `W_key ≈ 9.6 W` (at `exposure_ev = -0.7`, `× 1.62` → `~15.5 W`).
    - `D = 3.5 m, spread = 55°` (`sin² = 0.213`) → `W_key ≈ 22 W`.
    - `D = 2.5 m, spread = 120°` (`sin² = 0.75`) → `W_key ≈ 40 W`.
    - `D = 4.0 m, spread = 180°` (`sin² = 1.00`) → `W_key ≈ 136 W`.
  - **Secondary / Background / Rim Lights:**
    $$W_2 = W_{\text{key}} \cdot 2^{\Delta\text{EV}} \cdot \left(\frac{D_2}{D_{\text{key}}}\right)^2 \cdot \frac{\sin^2(\text{spread}_2 / 2)}{\sin^2(\text{spread}_{\text{key}} / 2)} \cdot \frac{0.55}{\max(A_{\text{target}}, 0.04)} \cdot \frac{L_{\text{gel,key}}}{L_{\text{gel},2}}$$
    where $A_{\text{target}}$ is the linear albedo of the surface hit (`~0.55` skin, `~0.06` dark metal bulkhead, `~0.40` plaster wall, `~0.70` white screen).
- **Emissive Practicals under `AgX` (No Washout Rule):**
  - Under `AgX`, emission `Strength > 5.0` desaturates highlights toward white/peach!
  - For saturated cinema practicals (orange panels, neon, traffic lights, colored screens), use pure saturated `color_hex` (e.g., `#ff4800`, `#00d4c8`, `#ff1a1a`) with `strength = 1.8 – 3.0` (only use `5.0+` when the practical itself is clipped white-hot in the reference frame).
