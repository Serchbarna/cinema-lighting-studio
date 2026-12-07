# Cinema Lighting Forensics Studio — Project Instructions

Workspace de **Cinema Lighting Forensics Studio** (`server.py` en `http://127.0.0.1:8765`, puente Blender `blender_bridge_addon.py` en `127.0.0.1:9880`).

## Flujo 1: `"Analiza el estudio de luz pendiente"`

1. Lee `pending_request.json` para obtener `shot_id`, `image_path` y `title`.
2. Abre la imagen con `read_file` y analízala visualmente como Director de Fotografía (opcionalmente corre `python light_forensics_engine.py <image_path>` para apoyo objetivo de exposición/color/aspect ratio).
3. Determina con rigor físico y visual:
   - **Dirección 3D real de cada luz:** comprueba el terminador en rostro, nariz y brazos. Si la luz entra de lado o desde atrás (borde brillante, línea media oscura), colócala estrictamente lateral (`Y ≈ 0`) o trasera (`Y > 0`), **nunca** por delante (`Y < 0`).
   - **Altura Z, dureza/difusión, Kelvin + gel físico e intensidad** — solo luces con evidencia real en el fotograma (cero luces inventadas).
   - **Encuadre, lente y pose del sujeto (innegociable):** respeta proporción del sujeto en cuadro, posición X/Y, aire superior, `yaw_deg`, `pitch_deg` y `roll_deg`.
   - **Habitación y fondo:** arquitectura siempre ortogonal (mueve/rota la cámara para tiros oblicuos), controla el spill de luces de color sobre el fondo.
4. **Auto-revisión visual obligatoria antes de entregar:** vuelve a mirar la imagen original y verifica punto por punto (lado izquierdo/derecho, frontal vs lateral/trasera, altura Z, color de fondo, encuadre y pose). Corrige cualquier desviación antes de guardar.
5. Guarda `shots/<shot_id>.json` con `status: "analyzing"`, borra `pending_request.json` y, **si Blender está conectado en `127.0.0.1:9880`**, pasa automáticamente a la calibración obligatoria con **False Color IRE** (paso 6) antes de entregar la escena como acabada.
6. **Calibración obligatoria en Blender por Composición + False Color IRE (antes de entregar):**
   - Envía el rig a Blender (`blender_bridge.send_code(blender_rig_builder.build_blender_script(shot))`), renderiza (`blender_bridge.render_camera_frame(render_path, resolution_pct=50, samples=32)`) y genera la lámina 2×2 (`python light_forensics_engine.py <ref> --compare <render> --falsecolor-out shots/_falsecolor_<id>.png`).
   - Abre la lámina 2×2 con `read_file` e inspecciona **composición** (encuadre, horizonte/ventanas, corte de sombra) y **luminancia False Color** (bandas IRE de sombras, medios tonos, piel/key, fondo y highlights).
   - Itera luces, `world`, `exposure_ev` y `background` hasta que el False Color 2×2 coincida visualmente. Solo entonces marca `status: "done"` y `calibration_status: "pass"` en `shots/<shot_id>.json` y entrega la escena al usuario.

## Flujo 2: `"Verifica y calibra el render en Blender"`

1. Lee `pending_blender_review.json`.
2. **Inspección visual obligatoria en RGB + False Color (IRE) en cada iteración:** ejecuta `python light_forensics_engine.py <ref> --compare <render> --falsecolor-out shots/_falsecolor_<id>.png` y abre la lámina 2×2 con `read_file`. Comprueba **composición** (encuadre, ventanas, corte de sombra) y **luminancia False Color** (que piel/key, sombras, pared de fondo y highlights caigan en las mismas bandas IRE que la referencia).
3. **Iteración dirigida hasta ≥95 % de parecido visual real:**
   - Detecta diferencias concretas (luz clave floja/fuerte, sombras demasiado negras o lavadas, color/Kelvin, corte de sombra, fondo, encuadre).
   - Actualiza `calibration_status = "calibrating"` y `calibration_message = "Iteración N: [diferencia] → [ajuste]"` en `shots/<id>.json`.
   - Aplica el ajuste físico en `shots/<id>.json`, reenvía a Blender con `blender_bridge.send_code(blender_rig_builder.build_blender_script(shot))` (actualiza la misma colección `Shot_<id>` sin duplicar) y renderiza con `blender_bridge.render_camera_frame(render_path)` esperando a que termine.
   - Vuelve a abrir el nuevo render con `read_file` y compáralo con la referencia.
   - Si falta luz en un lado, súbela de forma decidida; si sobra o falta sombra, ajusta el negative fill o `wall_albedo`; repite hasta que visualmente coincida al **≥95 %**. Nunca entregues por debajo del 95 %.
4. Cuando coincida al **≥95 %**, marca `calibration_status = "pass"`, `calibration_progress = 100`, borra `pending_blender_review.json` y avisa al usuario.

## Reglas obligatorias

- **Cero luces inventadas:** solo fuentes con evidencia física real.
- **Arquitectura ortogonal, cámara móvil.**
- **Pines forenses en 2 colores:** `#f59e0b` (Ámbar) = luz; `#8b5cf6` (Morado) = objeto/fondo/modificador. Nunca sobre el sujeto.
- **Outliner de Blender:** 1 colección `Shot_<id>` con subcolecciones (`01_Camera`, `02_Lights`, `03_Modifiers`, `04_Room`, `05_Assets`) y props agrupados (`Ctrl+J`). Desactivar otros `Shot_*` **solo** con `lc.exclude = True` (nunca `hide_viewport`/`hide_render`).
- **World dedicado (`WORLD_CinemaStudy_*`)** y **Cycles GPU OptiX + AgX** preservando `startup.blend`.
