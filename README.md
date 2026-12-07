# Cinema Lighting Forensics Studio

Aplicación web local + add-on en tiempo real para **Blender (Cycles GPU)** pensada para analizar la iluminación, óptica y composición de cualquier fotograma de cine, visualizar su planta y alzado a escala métrica 1:1, y verificar el match en Blender mediante **False Color (IRE)**.

---

## Características principales

- **Planta 2D y Alzado Z interactivos** con medidas reales en metros, FOV de cámara, tamaño angular de fuentes ($\theta$), ventanas (laterales y traseras), modificadores (*Negative Fill*) y `practicals`.
- **Puente en vivo con Blender (`blender_bridge_addon.py`)**: envía la escena completa en 1 clic a una colección organizada (`01_Camera`, `02_Lights`, `03_Modifiers`, `04_Room`, `05_Assets`), manteniendo **Cycles GPU + AgX** y sin tocar tu `startup.blend`.
- **Calibración por False Color (IRE estilo ARRI/SmallHD)**:
  - Toggle **False Color** en tiempo real sobre el fotograma original en la web.
  - Botón **`🎨 Match False Color`** en la web y **`Check False Color 2×2`** en el panel **`N → Cinema Studio`** de Blender: genera una comparativa 2×2 (`RGB + False Color IRE`) con puntuación **`MATCH IRE (%)`** por zonas.
- **Compatible con agentes IA (Antigravity)**: incluye `AGENTS.md` y skills en `.agents/skills/` para automatizar el análisis forense y la calibración en Blender.

---

## Instalación rápida (3 pasos)

### 1. Requisitos
- **Python 3.10+**
- **Blender 4.0+** (recomendado Blender 4.2 / 5.x con Cycles GPU)

### 2. Clonar e instalar dependencias
```bash
git clone https://github.com/Serchbarna/cinema-lighting-studio.git
cd cinema-lighting-studio
pip install -r requirements.txt
```

### 3. Instalar el add-on en Blender (una sola vez)
1. Abre Blender y ve a **Edit → Preferences → Add-ons → Install from Disk...**
2. Selecciona **`blender_bridge_addon.py`** dentro de esta carpeta y activa **Cinema Lighting Studio**.
3. En el Viewport 3D pulsa **`N`** y abre la pestaña **`Cinema Studio`**: el bridge escucha automáticamente en `127.0.0.1:9880`.

---

## Uso

- **Windows:** doble clic en **`start_studio.bat`** (o `python server.py`).
- **macOS / Linux:** `./start_studio.sh` (o `python3 server.py`).
- Abre **`http://127.0.0.1:8765`** en tu navegador.

### Flujo de trabajo
1. Pulsa **`+ Nuevo Frame`** y arrastra una imagen de referencia.
2. Ajusta la planta 2D y el alzado Z (o pulsa **`🎬 Ejecutar estudio de luz`** si trabajas desde Antigravity).
3. Pulsa **`Enviar a Blender (Live)`** para montar el rig de luces y cámara en Cycles.
4. Pulsa **`🎨 Match False Color`** en la web (o **`Check False Color 2×2`** en la pestaña **`N → Cinema Studio`** de Blender) para comprobar y afinar la luminancia IRE hasta igualar el fotograma original.

---

## Estructura del proyecto

- `server.py` — Servidor HTTP local (`127.0.0.1:8765`) y API de render/False Color.
- `blender_rig_builder.py` — Generador determinista de rigs Cycles GPU en Blender.
- `blender_bridge.py` — Cliente TCP hacia el add-on de Blender (`127.0.0.1:9880`).
- `blender_bridge_addon.py` — Add-on único para Blender (Live Bridge + panel `N → Cinema Studio`).
- `light_forensics_engine.py` — Fotómetro puntual y generador de comparativas 2×2 en False Color IRE.
- `dp_evaluator.py` — Gestor de guardado de estudios y cola de revisión visual.
- `static/index.html` & `static/app.js` — Interfaz web interactiva.
- `.agents/skills/` & `AGENTS.md` — Skills e instrucciones para análisis automático con Antigravity.
