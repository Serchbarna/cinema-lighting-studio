---
name: light-direction-forensics
description: Visual 3D light orientation, azimuth, elevation, and terminator analysis rules for cinema lighting studies so lateral and back-side lights are never mistakenly placed in front of the subject (Y < 0).
---

# Light Direction Forensics (Visual-First)

Coordinate convention (Subject at `X=0, Y=0`, Camera at `Y < 0` looking toward `+Y`):
- **Left of frame = `-X`**, **Right of frame = `+X`**.
- **In front of subject (camera side) = `Y < 0`**.
- **Strictly lateral (90° side) = `Y ≈ 0`**.
- **Behind subject (back-side / rim / kicker) = `Y > 0`**.

## Anti-Frontal Checklist (Mandatory)
1. **Check which side of the frame is lit** (`-X` left vs `+X` right). Double-check before placing any light!
2. **Check the nose bridge & midline:**
   - Bright outer edge (ear/cheek/arm) + dark midline/nose = **strictly lateral (`Y ≈ 0`) or back-side (`Y > 0`)**. NEVER place at `Y < 0`.
   - Lit cheek + Rembrandt triangle on shadow cheek = ~45° front-side (`Y < 0`).
3. **Check elevation (`Z`):**
   - Downward nose shadow / dark eye sockets = high light (`Z > subject.z + 0.6m`).
   - Horizontal shadow / bright eyes = eye-level (`Z ≈ subject.z`).
4. **Multiple colors (e.g. warm + cool):** analyze each color's direction independently — never average two opposite lights into one frontal source.
5. **Control spill:** if a colored key/accent does not tint the background wall, tighten `spread_deg` or move the light more lateral (`Y ≥ 0`).
