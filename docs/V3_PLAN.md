# Sky Rift v3 — Structure & Layout Plan (Chunk 1)

Status: plan only. No game code until this is approved.
Source of truth for numbers: this file → turned into `blender/specs/<jet>.json` in Chunk 2. The same JSON feeds Blender (geometry), the runtime flight model, and the hangar stats, so dimensions are written down once and used everywhere.

**Inputs used**
- `docs/V3_BRIEF.md` (owner brief, v2 rejected).
- v2 evidence: `docs/shot-chase-sunset.png`, `docs/shot-cockpit.png`, `docs/blender-jets-lineup.png`, `blender/build_jets.py`, `src/main.ts`.
- **Ace Combat / MSFS reference JPGs (`~/workspace/user/files/1000297184..1000297203*.jpg`) could not be opened this session.** That path is outside the session's allowed read directories, so the silhouette checklist in §4 is built from real-aircraft three-views and the brief's own descriptions. Gate G2/G3 includes a side-by-side pass against those JPGs once read access is granted.
- Originality: the jets are "-like" generic fighters (no manufacturer names, logos or real unit markings), and the HUD is original green military symbology in the genre, not a copy of any game's HUD art. Country, insignia and place names are invented.

**Axis convention (all tables)**
- `x` = metres aft from the nose tip. `y` = metres to starboard (+) from the centreline. `z` = metres up from the Fuselage Reference Line (FRL).
- Blender: nose points +Y, X is starboard, Z is up. The glTF export is Y-up, so in three.js the nose points −Z (same as v2).
- GLB origin sits at the CG station `x_cg = 0.52·L`, z = 0.
- `z_ground` is where the wheel contact plane sits with the gear down (hangar only). `H` is measured from the fin tip down to `z_ground`.

---

## 1. v2 → exact fix (what was wrong, what replaces it)

| # | v2 failure (evidence) | Root cause in v2 code | v3 fix | Verified by |
|---|---|---|---|---|
| 1 | Floating/detached fins (Warthog fins ~2 m outboard of stabs in lineup) | `build_jets.py:131` one shared fin quad `(0,-1.7),(0,1.5),(1.9,0.4),(2.1,-1.2)` for every jet, placed at fixed `-half+1.9` regardless of body | Per-jet fin planform from §3 tables, fin root edge generated **on** the surface it mounts to (boom top / stab tip), parented to that part | `checks.py` contact test: every part's min distance to declared parent ≤ 2 mm, build fails otherwise |
| 2 | Toy fuselage | `sphere("Fuselage")` stretched UV-sphere + `cone("Nose")` + `sphere("Spine")` | Lofted fuselage through 11–13 measured stations (§3), Catmull-Rom interpolated to 48 rings × 64 segments | Ortho side/top renders with spec outline overlay, deviation ≤ 2% |
| 3 | Glowing disc exhausts (two white-yellow discs in sunset shot) | Emissive disc + additive flame always on | Convergent nozzle petals (12–18 per jet), dark interior, flameholder ring, turbine cone. Afterburner only when throttle ≥ 0.95 | Chase screenshot at cruise throttle shows no glow |
| 4 | Slab wings 0.22 m thick, sharp box edges | `prism("Wing")` extruded quad | Airfoil extrusion (NACA 64A-series, t/c per jet), taper/sweep/dihedral, 8 mm trailing edge, root fairing fillet r = 0.12 m | Front ortho render shows airfoil thickness taper; TE thickness check |
| 5 | Cone mountains | `terrainH`: one noise `m*m*2600` mask → rounded radial blobs | Ridged multifractal + domain warp + coast mask + carved canyon (§7) | Automated peak circularity test (§7.2) |
| 6 | Cone trees | `ConeGeometry(9,34,7)` × 2600 | 3 pine meshes (60–120 tris) + 2-tri cross billboards beyond 1.5 km | Screenshot gate |
| 7 | City = 1,100 random boxes | Random scatter in a 2.6 km square | Zoned districts on a street grid, 6 archetypes, window emissive atlas, harbour, cranes, bridge (§7.4) | City low-pass screenshot |
| 8 | Clouds = white streak decals | 1,100 flattened instanced spheres | Cumulus clusters of lit soft sprites with flat bases + cirrus sky layer + height fog (§7.6) | Chase day/sunset screenshots |
| 9 | HUD clutter: ~14 overlapping boxes, 4-digit unitless numbers ("AA TOWER 5234"), giant "MISSION START" | Every target labelled at every range, full boxes, no occlusion test | Bracket corners, max 6 labels, range/occlusion filter, label collision avoidance, units ("3.1 km") (§9) | Combat screenshot: zero overlapping labels |
| 10 | Cockpit = black blobs, green slab MFDs, ball stick, no frame | Primitive placeholders | Measured tub layout (§6), live canvas MFDs, framed HUD combiner, ejection seat, canopy bow + rails | Cockpit screenshot |
| 11 | 1,772K tris at 52 fps, 290k tris per jet | Subdivided primitives | Per-jet LOD0 ≤ 45k, LOD1 ≤ 12k, LOD2 ≤ 2.5k; frame ≤ 750k tris on integrated (§11) | `?bench` perf log |
| 12 | Flat single-colour materials | Solid `mat()` colours | Generated panel-line/rivet atlas, two-tone camo, ORM + normal, weathering, markings (§5) | Hangar close-up screenshot |
| 13 | Lineup render from rear-high, Raptor cut off | One fixed camera | 6 framed views per jet + contact sheet (§12) | `docs/renders/<jet>_sheet.png` |
| 14 | Oversized stores and boxy missile fins | Hard-coded store sizes | Stores to real scale: MRAAM-like 3.65 m × Ø0.178; SRAAM-like 2.87 m × Ø0.127; 2,000 lb bomb-like 3.84 m × Ø0.46 | Spec bbox check |
| 15 | FPS/tri counter in the player HUD | Always on | Only with `?debug` | Screenshot gate |
| 16 | Ships = box hull + cone bow | Primitives | Lofted hull from 9 stations, superstructure blocks, masts (§8.3) | Blender render of key objects |
| 17 | Shadow frustum ±900 m on a 2048 map gives ~0.9 m texels, so jets have blurry shadows | Single huge frustum | Jet shadow cascade ±60 m (6 cm texels); terrain self-shadow baked into vertex AO (§11) | Hangar/chase screenshot |

---

## 2. Jet roster and real dimensions

All six jets are built to these overall dimensions, with a tolerance of ±2% on L, span and H. The `checks.py` bbox test enforces it.

| id | Type (generic) | L m | Span m | H m | Wing area m² | Engines | Tails | z_ground | x_cg |
|---|---|---|---|---|---|---|---|---|---|
| eagle | F-15-like air superiority | 19.4 | 13.1 | 5.6 | 56.5 | 2 | twin vertical, cant 0° | −1.85 | 10.09 |
| viper | F-16-like light multirole | 15.1 | 9.4 (to rail outer) | 5.1 ¹ | 27.9 | 1 | single + 2 ventrals | −1.80 | 7.85 |
| hornet | F/A-18-like carrier multirole | 17.1 (span 12.3 incl. tip AAMs) | 12.3 | 4.7 | 37.2 | 2 | twin, cant 20° | −1.75 | 8.89 |
| tomcat | F-14-like swing-wing interceptor | 19.1 | 19.5 @20° / 11.0 @68° ² | 4.9 | 52.5 | 2 (wide nacelles) | twin, cant 5° + 2 ventrals | −1.65 | 9.93 |
| warthog | A-10-like CAS | 16.3 | 17.5 | 4.5 | 47.0 | 2 (pod, top-mounted) | H-tail on stab tips | −1.75 | 8.48 |
| raptor | F-22-like stealth air dominance | 18.9 | 13.6 | 5.1 | 78.0 | 2 (2D nozzles) | twin, cant 28° | −1.86 | 9.83 |

¹ The brief gives 5.1 m. The real block-50-type height is 4.88 m. We build to the brief, and the hangar shows the brief number.
² The real fully-swept span is 11.65 m. Our pivot geometry gives 11.0 m. Accepted, because the swept wing tucks into the glove the same way.

---

## 3. Per-jet structure: fuselage stations, wing, tails, canopy, intake, exhaust

### 3.0 How each jet is built (shared method)
- **Fuselage**: closed loft through the station table. Each station is a half-section mirrored about y = 0.
  - Upper half: superellipse `|y/hw|^nt + |(z−zw)/(zt−zw)|^nt = 1`.
  - Lower half: the same with `nb` and `zb`.
  - `zw` is the z of the maximum-width line.
  - Raptor uses an 8-point faceted polygon instead (§3.6).
  - Interpolation: Catmull-Rom between stations gives 48 rings. 64 radial segments on LOD0, 24 on LOD1, 10 on LOD2.
  - UVs come free from the loft: u = arc length around the section (seam on the bottom centreline), v = x/L.
- **Trunk/nacelle bodies** (intakes back to the nozzles) are separate lofts. They are joined to the core with Boolean Union (Exact solver), then given a 0.04 m bevel on the junction edge loop and Weighted Normals. The automated contact check runs after the union.
- **Wings, stabs, fins**: generated in Blender's `wing.py`.
  - Each surface is an airfoil section (NACA 64A00t symmetric, t/c below) swept along a straight quarter-chord line.
  - 32 chordwise points per side and 16 spanwise sections on LOD0.
  - Trailing edge thickness is 8 mm. The leading edge radius follows the airfoil formula.
  - Root fillet: a loft between the wing root section and a ring offset 0.12 m into the body, so there is no visible seam line.
- **Control surfaces** are separate mesh nodes with their origin on the hinge line. They animate at runtime from GLB node names (§10.4). Limits:

  | Surface | Deflection |
  |---|---|
  | Stabs (all-moving) | ±20° |
  | Ailerons | ±20° |
  | Rudders | ±30° |
  | LE flaps | 0–25°, scheduled with α |
  | Speed brake | 0–45° |
  | Tomcat wing pivot | 20–68° |

### 3.1 Eagle (F-15-like)
Fuselage stations (core loft). From x = 8.2 aft the section is the full engine trunk, so `hw` there includes the nacelle sides.

| x | hw | zt | zb | zw | nt | nb | note |
|---|---|---|---|---|---|---|---|
| 0.0 | 0 | 0.02 | 0.02 | 0.02 | – | – | radome tip |
| 0.8 | 0.26 | 0.24 | −0.22 | 0.00 | 2.0 | 2.0 | radome |
| 2.0 | 0.46 | 0.44 | −0.42 | −0.02 | 2.0 | 2.2 | |
| 3.4 | 0.60 | 0.62 | −0.58 | −0.05 | 2.0 | 2.4 | radome joint (major panel line) |
| 4.3 | 0.66 | 0.78 | −0.66 | −0.05 | 2.2 | 2.6 | windscreen base |
| 5.8 | 0.70 | 0.80 (sill) | −0.72 | −0.05 | 2.4 | 2.8 | cockpit |
| 6.6 | 0.74 | 0.82 | −0.80 | −0.10 | 2.6 | 3.0 | intake faces outboard (separate lofts) |
| 8.2 | 2.10 | 0.86 | −0.95 | −0.15 | 3.0 | 4.0 | wing root LE; trunk joins |
| 10.5 | 2.15 | 0.80 | −0.95 | −0.15 | 3.5 | 4.0 | max width; dorsal speed brake x 8.6–11.2, 1.1 m wide |
| 13.0 | 2.05 | 0.70 | −0.92 | −0.10 | 3.5 | 4.0 | |
| 14.4 | 1.95 | 0.62 | −0.88 | −0.10 | 4.0 | 4.0 | fin root LE, booms at y = ±1.55 |
| 16.5 | 1.75 | 0.55 | −0.80 | −0.10 | 4.0 | 3.5 | engine bays, flat web between engines |
| 18.0 | 1.30 | 0.55 | −0.65 | −0.05 | – | – | section splits into 2 circles r 0.62 at y ±0.66 + web |
| 19.4 | – | – | – | – | – | – | nozzle exits r 0.50 dry / 0.56 AB |

**Wing.**
- Root at y 2.10, LE x 8.2, root chord 5.26. Tip at y 6.55, chord 1.73.
- LE sweep 45°: tip LE x 12.63, tip TE 14.36, TE sweep 11.5°.
- Raked tip: 0.6 m chamfer.
- Dihedral −1°, mounted shoulder-high at z +0.20. t/c 6.6% root → 3.0% tip.
- No LE flaps. Aileron at 0.25c over the outer 40% of span; plain flap at 0.25c inboard.

**Stabs.**
- Root y 1.95, LE x 15.6, chord 3.10. Tip y 4.30, chord 1.10.
- LE 50°, so the tip TE is at x 19.5 (overhangs the nozzles, as on the real jet). z −0.05, dihedral 0°.
- Dogtooth notch at the LE at 35% span.

**Fins.**
- y ±1.55, root on the boom top at z 0.55, LE x 14.4. Root chord 3.40, tip chord 1.20, height 3.23, LE 36°.
- Cant 0°, t/c 4%. Rudder in the lower-aft 45% of the TE, chord 0.30c.
- Fin tip at z 3.78, which gives H = 5.63.

**Canopy.** Windscreen x 4.3–4.95 is 3-piece (flat front plus two sides, frame 0.05). Behind it, a one-piece bubble runs x 4.95–8.0, peak z 1.38 at x 5.6, half-width at the sill 0.58. Tint: neutral grey, 10% reflectance boost.

**Intakes.**
- Rectangular 2D ramp intakes. Face centre y ±1.38, width 0.95, height 1.30 (z +0.30 to −1.00).
- Raked so the top lip is forward: top at x 6.6, bottom at x 7.0. The top ramp hinges at the lip and droops −4° to +11° with α (visual only).
- Lip thickness 0.03.
- Splitter plate: 0.02 thick, 0.08 gap from the body, length 0.9 m from x 6.4.
- Duct depth 3.0 m. The interior is white for the first 0.4 m, then a vertex-AO fade to black. Compressor face disk r 0.45 at 2.6 m depth, with blades in the normal map.

**Exhaust.**
- 2 convergent–divergent nozzles with 16 petals each. Petal length 1.1 m. Exit r 0.50 (dry) → 0.56 (AB).
- Inside: corrugated liner, flameholder ring at 1.4 m depth, tail cone.
- Heat-tint ramp from straw `#b08a4a` → blue-violet `#4a4f7a` → titanium `#6f7378` along the petals.

### 3.2 Viper (F-16-like)
| x | hw | zt | zb | zw | nt | nb | note |
|---|---|---|---|---|---|---|---|
| 0.0 | 0 | 0.00 | 0.00 | 0.00 | – | – | radome tip; pitot +0.5 m, r 0.02 |
| 0.8 | 0.21 | 0.20 | −0.18 | 0.00 | 2.0 | 2.0 | |
| 2.0 | 0.38 | 0.38 | −0.28 | 0.02 | 2.0 | 2.2 | |
| 3.0 | 0.48 | 0.52 | −0.32 | 0.05 | 2.1 | 2.4 | windscreen base |
| 4.3 | 0.54 | 0.58 (sill) | −0.30 | 0.05 | 2.2 | 2.6 | canopy peak above |
| 4.9 | 0.56 | 0.60 | −0.22 | 0.05 | 2.4 | 3.0 | intake lip below (separate duct loft) |
| 6.6 | 0.62 core / 1.30 strake | 0.70 | −0.98 (duct) | 0.05 | 2.6 | 3.0 | wing root LE; strake edge z 0.05 |
| 8.5 | 0.95 | 0.78 (dorsal) | −0.92 | 0.05 | 2.8 | 3.0 | blended body max |
| 10.2 | 0.88 | 0.62 | −0.80 | 0.05 | 2.8 | 2.8 | fin root LE, dorsal fairing from x 8.0 |
| 12.4 | 0.75 | 0.55 | −0.66 | 0.00 | 2.6 | 2.6 | stab root; ventrals; split speedbrakes x 13.6–14.4 at y ±0.70 |
| 14.2 | 0.62 | 0.45 | −0.45 | 0.00 | 2.0 | 2.0 | nozzle start r 0.60 |
| 15.1 | – | – | – | – | – | – | exit r 0.45 dry / 0.56 AB |

**Strake (LEX).** Curved planform from (x 3.6, y 0.50) to (x 6.6, y 1.30). Edge thickness 0.10, sharp.

**Wing.**
- Root y 0.95, LE x 6.6, chord 4.05. Tip y 4.45, chord 1.10.
- LE 40°: tip LE x 9.54. TE is straight (≈0° sweep).
- Dihedral 0°, mid-mounted at z 0.05. t/c 4%.
- LE flap 0.15c full span. Flaperon 0.25c inboard 60%.
- Tip rail y 4.45–4.72 carrying an SRAAM, which makes the span 9.45.

**Fin.** Centreline, root z 0.62, LE x 10.2, root chord 3.60, tip chord 1.15, height 2.68, LE 47°. Tip at z 3.30 gives H = 5.1. Rudder 0.30c over the lower 70%. Fin-root fairing with drag-chute pod bump at x 13.6–14.6.

**Stabs.** Root y 0.70, LE x 12.4, chord 2.30. Tip y 2.79, chord 0.95. LE 40°, anhedral −10°, all-moving.

**Ventral fins.** y ±0.55, root z −0.62, x 11.8. Root chord 1.30, tip chord 0.80, span 0.80, canted 15° outward from vertical.

**Canopy.** Frameless one-piece forward bubble x 3.0–5.6. Transverse bow at x 5.6, aft section to 6.2. Peak z 1.12 at x 4.3, sill half-width 0.52. Gold tint at 25% (reflect `#c9a85a`).

**Intake.** Chin intake, lip at x 4.9. Mouth is a rounded rectangle 0.98 w × 0.68 h (corner r 0.18), z −0.30 to −0.98. Diverter gap 0.08 with 2 struts. The 2.8 m duct S-bends up. Compressor face at 2.6 m depth. Lip-to-ground 0.82 m.

**Exhaust.** 1 nozzle, 15 petals, length 1.2. Exit r 0.45 → 0.56. Outer seals offset half a petal.

### 3.3 Hornet (F/A-18-like)
| x | hw | zt | zb | zw | nt | nb | note |
|---|---|---|---|---|---|---|---|
| 0.0 | 0 | 0.00 | 0.00 | 0.00 | – | – | radome tip |
| 1.0 | 0.28 | 0.26 | −0.26 | 0.00 | 2.0 | 2.0 | |
| 2.4 | 0.46 | 0.46 | −0.44 | 0.00 | 2.0 | 2.2 | gun port, top centreline x 1.4 (soot decal) |
| 3.6 | 0.56 | 0.62 | −0.55 | 0.00 | 2.2 | 2.4 | windscreen base |
| 4.8 | 0.60 | 0.66 (sill) | −0.60 | 0.00 | 2.3 | 2.6 | LERX starts x 4.2 |
| 6.6 | 0.66 core / 1.10 LERX | 0.68 | −0.62 | 0.05 | 2.5 | 2.8 | |
| 7.4 | 0.70 core / 1.40 LERX | 0.62 | −0.65 core / −0.95 intake | 0.05 | 2.6 | 3.0 | intake lips |
| 8.8 | 1.70 (trunk) | 0.58 | −0.95 | 0.05 | 3.2 | 3.5 | wing root LE, LERX meets wing |
| 11.0 | 1.62 | 0.55 | −0.80 | 0.05 | 3.5 | 3.5 | fin root LE |
| 13.5 | 1.40 | 0.50 | −0.70 | 0.00 | 3.5 | 3.5 | |
| 14.6 | 1.30 | 0.48 | −0.65 | 0.00 | 3.5 | 3.0 | stab root LE |
| 16.2 | 1.05 | 0.40 | −0.55 | 0.00 | – | – | splits into 2 nozzles r 0.52 at y ±0.56 |
| 17.1 | – | – | – | – | – | – | exits r 0.40 dry / 0.50 AB |

**LERX.** From (x 4.2, y 0.62) to the wing LE root (x 8.8, y 1.65): LE sweep ≈ 77°, thickness 0.08, slight droop of −2°. A fence slot at x 6.8 (panel only).

**Wing.**
- Root y 1.65, LE x 8.8, chord 3.92. Tip y 5.72, chord 1.69.
- LE 26.7°: tip LE x 10.85, TE ≈ −2.5° (slightly forward).
- Dihedral −3°, z +0.25. t/c 5% root → 3.5% tip.
- LEF 0.18c full span. Aileron 0.25c outer 45%. TEF inboard. Fold line at y 3.90 (deep panel line).
- Tip rail adds 0.43 m, giving span 12.31 with SRAAMs.

**Fins.** y ±1.10, root z 0.40, LE x 11.0. Root chord 3.50, tip chord 1.30, span 2.70, cant 20° outboard, LE 35°. Tip at z 2.94 gives H = 4.69.

**Stabs.** Root y 1.30, LE x 14.6, chord 2.60. Tip y 3.29, chord 1.00. LE 43°, so the tip TE at x 17.46 overhangs the nozzles. Anhedral −2°, z −0.10.

**Canopy.** Windscreen x 3.6–4.6 with 2 side frames (0.05). One-piece canopy x 4.6–6.8. Peak z 1.22 at x 5.0, sill half-width 0.56. Light grey tint.

**Intakes.** D-shaped: flat inner side vertical, half-ellipse outer. 0.72 w × 0.90 h, centre y ±1.15, z −0.05 to −0.95, under the LERX, lip at x 7.4 raked 8° (bottom forward). Splitter plate on the inner side, gap 0.07. Duct 3.2 m.

**Exhaust.** 2 nozzles with 12 petals each, length 1.0, exit r 0.40 → 0.50.

### 3.4 Tomcat (F-14-like)
Core forward fuselage, then a flat "pancake" centre body between two nacelles. Nacelle centres are at y ±1.90, max nacelle r 0.72.

| x | hw | zt | zb | zw | nt | nb | note |
|---|---|---|---|---|---|---|---|
| 0.0 | 0 | 0.00 | 0.00 | 0.00 | – | – | radome tip; pitot +0.6 |
| 1.2 | 0.34 | 0.32 | −0.30 | 0.00 | 2.0 | 2.0 | |
| 2.8 | 0.54 | 0.56 | −0.50 | 0.00 | 2.0 | 2.2 | |
| 4.2 | 0.62 | 0.70 | −0.60 | 0.00 | 2.2 | 2.4 | windscreen base |
| 6.0 | 0.66 | 0.74 (sill) | −0.66 | 0.00 | 2.3 | 2.6 | glove LE root starts x 5.2 at y 0.70 |
| 7.0 | 0.70 core / 2.62 intakes | 0.72 | −0.70 | 0.00 | 2.4 | 2.8 | intake faces |
| 9.5 | 2.62 (nacelle outer) | 0.50 pancake / 0.70 nacelle | −0.25 pancake / −0.75 nacelle | – | 4.0 | 4.0 | profile section |
| 12.0 | 2.62 | 0.48 / 0.72 | −0.25 / −0.75 | – | 4.0 | 4.0 | wing pivot at x 11.2, y ±2.70 |
| 13.8 | 2.60 | 0.45 / 0.70 | −0.22 / −0.72 | – | 4.0 | 4.0 | fin root LE |
| 16.0 | 2.55 | 0.40 / 0.65 | −0.20 / −0.70 | – | 4.0 | 4.0 | stab root LE |
| 17.6 | 2.45 | 0.30 / 0.62 | −0.15 / −0.62 | – | – | – | nozzles start r 0.62; beaver tail centre hw 1.0, thickness 0.25 |
| 19.1 | – | – | – | – | – | – | nozzle exits r 0.48 / 0.58; beaver tail tip hw 0.6, thickness 0.12 |

**Glove (fixed).**
- LE from (x 5.2, y 0.70) to (x 9.6, y 2.70): sweep 65.6°. Chord at the pivot is 5.4 (x 9.6–15.0). t/c 7%.
- Glove vanes: triangular, 0.8 m, in the glove LE at x 6.6–7.5. They extend when M > 1.0 (cosmetic).

**Outer wing.**
- Pivot (x 11.2, y 2.70). Panel length 7.50, root chord 3.40, tip chord 1.30, t/c 9% → 6%, dihedral 0°, z +0.35.
- Sweep schedule: 20° below 0.4 M; linear 20→50° from 0.4–0.9 M; 68° above 0.9 M. Manual override key.
- At 20° the tip is at y 9.75 (span 19.5). At 68° the tip is at y 5.51.
- Spoilers on top, full-span slats/flaps (panel lines plus separate nodes).

**Fins.** y ±1.62 on the nacelle inner tops, root z 0.70, LE x 13.8. Root chord 3.30, tip chord 1.20, span 2.60, cant 5°, LE 40°. Tip at z 3.29 gives H = 4.94.

**Stabs.** Root y 2.55, LE x 16.0, chord 3.20. Tip y 4.99, chord 1.20. LE 50°, so they overhang to x 20.1. z −0.05.

**Ventral fins.** Under the nacelles at y ±1.95, z −0.75, x 15.2. Chord 1.6, span 0.70, cant 20° out.

**Canopy.** Windscreen x 4.2–5.1 is 3-panel. One-piece clamshell x 5.1–8.3 with a mid bow at x 6.5 (between the seats). Peaks z 1.30 at x 5.6 (pilot) and 1.26 at x 7.0 (RIO). Sill half-width 0.60.

**Intakes.**
- Rectangular, 1.05 w × 1.40 h, centre y ±1.95, z +0.65 to −0.75.
- Raked 48°: top lip x 7.0, bottom lip x 7.9. Dark variable ramp panel on the top inside.
- Large splitter plate, gap 0.10. Duct 3.5 m.

**Exhaust.** 2 nozzles with 18 petals each, length 1.3, exit r 0.48 → 0.58. The beaver tail between them carries the speed brakes (top and bottom, 0–60°).

### 3.5 Warthog (A-10-like)
| x | hw | zt | zb | zw | nt | nb | note |
|---|---|---|---|---|---|---|---|
| −0.45 | – | – | – | – | – | – | 7-barrel gun cluster r 0.20 centred y −0.10, z −0.20; muzzle ring |
| 0.0 | 0.30 | 0.10 | −0.45 | −0.15 | 2.6 | 2.6 | blunt nose |
| 1.0 | 0.52 | 0.40 | −0.72 | −0.15 | 2.6 | 2.8 | |
| 2.0 | 0.66 | 0.70 | −0.85 | −0.10 | 2.6 | 3.0 | flat armoured windscreen base |
| 3.3 | 0.72 | 0.78 (sill) | −0.88 | −0.10 | 2.8 | 3.2 | canopy peak above |
| 4.8 | 0.76 | 0.92 | −0.88 | −0.10 | 3.0 | 3.2 | |
| 6.0 | 0.78 | 0.90 | −0.88 | −0.10 | 3.0 | 3.2 | wing root LE, low wing z −0.55 |
| 8.5 | 0.72 | 0.80 | −0.80 | −0.10 | 2.8 | 3.0 | |
| 9.6 | 0.65 | 0.75 | −0.70 | −0.05 | 2.6 | 2.8 | nacelle pylon LE |
| 11.5 | 0.55 | 0.62 | −0.55 | 0.00 | 2.4 | 2.4 | |
| 13.5 | 0.42 | 0.48 | −0.38 | 0.05 | 2.2 | 2.2 | |
| 14.2 | 0.38 | 0.42 | −0.32 | 0.05 | 2.0 | 2.0 | stab root LE |
| 16.3 | 0.10 | 0.20 | −0.05 | 0.08 | 2.0 | 2.0 | tail cone tip |

**Nacelles (podded, top-mounted).**
- Centre y ±1.75, z 1.25, x 9.4–13.6.
- Radius stations: lip r 0.62 (inner 0.56) at 9.4 → max 0.68 at 10.4 → 0.62 at 12.2 → nozzle r 0.48 at 13.6, plus a plug cone r 0.22 protruding 0.30.
- Fan visible at 0.35 m depth: 28 blades as real geometry, spinner r 0.18.
- Pylon: airfoil strut, chord 2.2, thickness 0.22. Root on the body at (y 0.50, z 0.62), tip on the nacelle inner-bottom at (y 1.25, z 0.90). It must intersect both, or the contact check fails.

**Wing.**
- Straight: LE x 6.0 constant (0° sweep). Root chord 3.04, tip 1.99 (TE swept forward).
- Centre section y 0.78–2.60 has 0° dihedral. Outer panels y 2.60–8.76 have 7° dihedral (tip rises 0.76).
- t/c 16% root → 13% tip, thick (NACA 6716-like).
- Drooped Hoerner tips: 0.35 m, −10°.
- Gear pods: y ±2.9, x 6.2–8.8, half-width 0.38, height 0.55 under the wing.
- 11 pylons.

**Stab.** Rectangular, span 5.74 (y ±2.87), chord 1.80, x 14.2–16.0, z 0.30, t/c 10%.

**Fins.** On the stab tips at y ±2.87, x 13.9–15.9, chord 2.0, rounded top r 0.6. They run from z −0.70 to 2.72, giving H = 4.47. Rudders 0.35c.

**Canopy.** Windscreen x 2.0–2.7 is flat armoured glass, 3 panels, heavy frames 0.08. Bubble x 2.7–4.7, peak z 1.45 at x 3.3, sill half-width 0.55, aft hinge. Clear tint.

**Exhaust.** No afterburner. Fixed tailpipe with plug. Light heat tint only, and an IR suppressor lip extended 0.15 m.

### 3.6 Raptor (F-22-like)
The section is an 8-point faceted polygon per station:
- top `(0, zt)`, shoulder `(±0.45hw, zt−0.06)`, chine `(±hw, zc)`, lower `(±0.55hw, zb+0.04)`, keel `(0, zb)`.
- Hard edges at the chine and shoulder. Auto-smooth 30°.

| x | hw | zt | zb | zc (chine) | note |
|---|---|---|---|---|---|
| 0.0 | 0 | −0.02 | −0.02 | −0.02 | chined nose tip |
| 1.0 | 0.32 | 0.22 | −0.20 | −0.04 | |
| 2.5 | 0.60 | 0.46 | −0.36 | −0.06 | |
| 3.6 | 0.76 | 0.62 | −0.44 | −0.08 | windscreen base |
| 5.0 | 0.88 | 0.66 (sill) | −0.50 | −0.08 | canopy peak above |
| 6.4 | 0.95 core / 1.70 caret | 0.70 | −0.55 core / −0.95 intake | −0.08 | caret intake lip |
| 8.0 | 2.10 | 0.72 | −0.88 | −0.05 | wing root LE (chine becomes the wing LE line) |
| 10.5 | 2.30 | 0.70 | −0.85 | −0.05 | ventral weapons bay doors x 8.8–13.0, y ±0.9 (sawtooth edges) |
| 12.8 | 2.15 | 0.62 | −0.80 | −0.05 | fin root LE |
| 15.0 | 1.85 | 0.55 | −0.70 | −0.05 | stab root LE |
| 17.2 | 1.50 | 0.45 | −0.50 | −0.05 | 2D nozzle box start |
| 18.9 | 1.40 | – | – | – | nozzle exits |

**Wing.**
- Diamond planform. Root y 2.10, LE x 8.0, chord 8.00. Tip y 6.78, chord 2.36.
- LE 42°: tip LE x 12.21. TE −17° (forward-swept): tip TE x 14.57.
- Dihedral −3.25°, z 0.00. t/c 5.9% → 4.3%.
- LEF 0.15c. Flaperon + aileron. Tip clipped parallel to the axis.

**Fins.**
- y ±1.75, root z 0.55, LE x 12.8. Root chord 3.60, tip chord 1.10, span 3.05.
- Cant 28° outboard. LE 22.9°, TE swept forward ≈ 21.6°. Tip at z 3.24 gives H = 5.10.

**Stabs.** Root y 1.55, LE x 15.0, chord 3.40. Tip y 4.40, chord 0.95. LE 42°, z −0.05. TE notched at the root (sawtooth).

**Canopy.** Frameless one-piece x 3.6–7.2, peak z 1.22 at x 5.0, sill half-width 0.62. The frame's aft edge is a 3-tooth sawtooth. Gold tint at 35%.

**Intakes (caret).**
- The face is a parallelogram. Inner edge vertical, height 1.10. Top edge 0.75 wide, swept 42°. Outer edge raked 42°.
- Lip x 6.4 (top-inner) → 7.2 (bottom-outer).
- No splitter plate. A dark boundary-layer bleed slot (panel strip 0.05 wide) instead.
- Serpentine duct 3.5 m. Rendered black beyond 1.2 m (no line of sight to the compressor).

**Exhaust.** 2 rectangular 2D nozzles at y ±0.65. Each 1.05 wide. Exit height 0.48 (dry) / 0.62 (AB). Upper/lower flaps 0.9 long with sawtooth edges. Pitch vector ±20° (animated with pitch input). Sidewalls carry the heat tint.

### 3.7 Afterburner and exhaust behaviour (all AB jets)
- Dry (throttle < 0.95): no glow in daylight. At golden hour the turbine face gets emissive `#5a1a08` at 0.15, visible only from directly behind.
- AB (throttle ≥ 0.95, held at least 0.3 s): petals open to the AB radius over 0.4 s.
  - Inner core cone: additive, length 2.0 m, colour `#ffd9a0` → `#ff7a2a`.
  - Outer cone: translucent, length 4.5 m, `#3a6cff` at 0.25 alpha at the root, fading out.
  - 5 shock diamonds at 0.55 m spacing (shader cos-band, no extra geometry).
  - Flicker: ±6% at 18 Hz noise.
  - Point light: one pooled light, intensity 0 when off.

### 3.8 Stores (all jets, real scale)
| Store | Length | Ø | Fins | Used by |
|---|---|---|---|---|
| SRAAM-like | 2.87 | 0.127 | 4 canards + 4 tail, span 0.64 | tip rails: viper, hornet; eagle/tomcat/raptor side bays |
| MRAAM-like | 3.65 | 0.178 | 4 mid + 4 tail, span 0.53 | all except warthog |
| 2,000 lb bomb-like | 3.84 | 0.46 | 4 tail, span 0.64 | warthog, hornet |
| Rocket pod | 2.4 | 0.40 | – | warthog |
| Fuel tank 2,300 L | 7.2 | 0.75 | – | hangar loadout only |

Pylons are airfoil blades, chord 1.2, thickness 0.10. Each must touch both the wing underside and the store (contact check).

---

## 4. Silhouette checklist (gates G2/G3)
Every jet is rendered in 6 views (§12). A jet passes only when every line in its row holds in the renders. **Each row is also re-checked against the owner's JPG references once read access is granted.**

Shared checks for all six:
- [ ] Top view: the 2D outline from the spec JSON, drawn as a red emissive curve, overlays the mesh within 2% everywhere.
- [ ] Side view: canopy peak, fin tip and belly line match the spec within 2%.
- [ ] Front view: wing airfoil thickness is visible. Dihedral/anhedral reads correctly. Fins show the right cant.
- [ ] No gap is visible anywhere between a part and its parent at 1600 px render width.
- [ ] Trailing edges read as knife-thin. No box edges on lifting surfaces.
- [ ] A dark anti-glare panel sits ahead of the windscreen (not on the raptor).
- [ ] The nozzle interior is dark and the petals read as separate.
- [ ] At a 300 px thumbnail, the jet is identifiable without its colour.

| Jet | Must-read silhouette features |
|---|---|
| eagle | Top: near-rectangular body from intakes to tail, clipped-delta wing with cropped raked tip, stabs overhanging the nozzles with the dogtooth. Side: big bubble canopy high on a slim nose; tall vertical twin fins; boxy intakes hanging below the nose line. Front: wide flat body, intakes as two tall rectangles, fins parallel. |
| viper | Side: frameless bubble canopy sitting high and forward; chin intake under the cockpit; single tall fin; ventral fins visible. Top: strakes blending into a cropped-delta wing, tip missiles, short tail. Front: intake mouth below the centreline, stabs drooping 10°. |
| hornet | Top: long LERX from the windscreen to the wing; moderately swept trapezoid wing; fins well forward of the stabs. Front: fins canted 20° in a clear V; D-intakes under the LERX. Side: slender nose drooping slightly. |
| tomcat | Top at 20°: very wide span, glove triangle, wide flat pancake body, beaver tail between widely spaced nacelles. Top at 68°: compact arrowhead. Side: long tandem canopy with mid bow; raked rectangular intakes. Rear: two separated nozzles with the beaver tail between. |
| warthog | Side: engines high on the rear fuselage on pylons; nose gun protruding; tall bubble canopy; H-tail. Top: straight thick wing with gear pods; rectangular stab with fins on its tips. Front: outer-wing dihedral, drooped tips, fan faces visible. |
| raptor | Top: diamond wing (forward-swept TE), chined nose, caret intakes, stabs and fins forming one diamond family. Front: chine line continuous from the nose to the wing LE; fins canted 28°; faceted body. Rear: flat rectangular nozzles with sawtooth flaps. |

---

## 5. Material and panel-line system

### 5.1 Pipeline
1. **Blender** writes `public/models/<jet>.panels.json` alongside each GLB. It contains UV-space polylines tagged by type: `frame`, `longeron`, `surface-gap`, `access`, `fastener-row`, `walkway`, `marking-anchor`, `antiglare`. They come from the spec, so control-surface gaps match the real hinge lines.
2. **Runtime** `aircraft/panelTex.ts` runs in a Worker using OffscreenCanvas and rasterises 3 maps:
   - Albedo (sRGB).
   - ORM packed into one RGBA: AO, roughness, metalness.
   - Height, converted to a tangent normal by Sobel (strength 2.0).
3. **Micro detail** (rivets, 6 mm) is too small for the atlas. It comes from a shared tiling 512² detail normal repeated every 0.5 m and masked by the `fastener-row` lines.
4. For Blender QA renders, `scripts/gen-textures.mjs` runs the same generator in headless Chromium and saves PNGs to `blender/tex/`. The Blender renders and the game then use the same pixels.

### 5.2 Atlas layout (per jet)
- Size: 2048² (high), 1024² (medium/low). Enemies use 512².
- Regions (v): fuselage 0.00–0.58, wings top 0.58–0.72, wings bottom 0.72–0.86, tails/stabs 0.86–0.97, nozzles/intakes 0.97–1.00.
- Texel density: about 150 px/m on 2048. Panel line 0.6 cm ≈ 1 px plus AA. Surface gap 1.5 cm ≈ 2–3 px.
- Generation budget: ≤ 250 ms per jet at 2048 on an Iris Xe-class CPU. It runs behind the hangar fade.

### 5.3 Panel rules (from spec)
- **Fuselage frames**: every 0.9–1.3 m (seeded jitter), snapped to the major joints: radome joint, windscreen, wing LE root, wing TE root, fin root, nozzle start.
- **Longerons**: at section angles 0°, ±35°, ±90° (the zw line), ±140°.
- **Access panels**: 60–90 per jet, 0.3–1.2 m, corner r 0.03. Kept out of canopy, intake and nozzle areas. Fasteners along the perimeter every 5 cm.
- **Wings**: front spar line at 0.15c, rear spar at 0.70c, ribs every 0.55 m spanwise.
- **Control surfaces**: gap lines at double width and double depth.
- **Height values**: surface gaps −1.0, panel lines −0.6, fasteners −0.5. Panels raised by a random ±0.08.

### 5.4 Paint (two-tone, approximate FS595 colours — hex values are approximations)
| Jet | Upper | Lower / pattern | Paint roughness | Paint metalness |
|---|---|---|---|---|
| eagle | FS36320 `#6b7480` + FS36176 `#5c6670` disruptive band | FS36375 `#8a929a` | 0.55 | 0.05 |
| viper | FS36270 `#8a959e` + FS36118 `#4d5560` patches on top | FS36375 `#9ba3aa` | 0.55 | 0.05 |
| hornet | FS36320 `#6b7480` | FS36375 `#8a929a` | 0.58 | 0.05 |
| tomcat | FS36320 `#6b7480` | FS36375 `#8a929a`, radome `#5d6168` | 0.58 | 0.05 |
| warthog | FS36118 `#4d5560` | FS36231 `#5f666c` | 0.65 | 0.03 |
| raptor | FS36170 `#5c6168` | FS36176 `#6e737a` "mirage" patches | 0.35 | 0.30 (silvery sheen) |

- Enemy livery ("Kessel Federation", invented): upper `#6a5a45` sand-brown + `#3f4a3a`, lower `#9aa0a3`, red tail band `#9a2a22`.
- Per-panel variation: roughness ±0.05, albedo value ±3%.

### 5.5 Other materials
| Material | Settings |
|---|---|
| Anti-glare panel | `#1d1f22`, roughness 0.9 |
| Radome | paint −8% value, roughness 0.5 |
| Canopy glass | Custom shader. Base tint per jet (§3). Opacity 0.18 at normal incidence → 0.85 at grazing (Schlick, F0 = 0.04). Env reflection from the sky PMREM. Gold jets reflect F0 `#c9a85a`. Inner frame sealant line `#2b2b2b`. |
| Nozzles | Metalness 0.9, roughness 0.35, heat-tint ramp (§3.1), interior `#111214` |
| Intake interior | `#e8e8e6` for the first 0.4 m → AO fade to `#0a0a0a` |
| Tyres | `#1a1a1a`, roughness 0.92; hub `#9a9a9a` (hangar only) |

### 5.6 Weathering and markings
- **Streaks**: 180–220 strokes per jet starting at panel corners and fasteners, running aft along u-flow. Alpha 0.05–0.12, length 0.2–1.0 m.
- **Exhaust soot**: gradient over the aft 12% of L around the nozzles.
- **Gun soot**: eagle right wing root, viper left strake, hornet nose top, warthog nose.
- **LE erosion**: a 2 cm lighter band on all leading edges and intake lips. Walkway areas get roughness 0.45.
- **Markings** (all invented, no logos):
  - Tail code: 2 letters + 3 digits, low-vis dark grey (paint −25% value).
  - "Rift Coalition" insignia: circle with a three-point star and side bars, on the upper-left and lower-right wing and the intake sides.
  - Rescue arrow and ejection triangle near the canopy (red/white).
  - "NO STEP" stencils on flaps.
  - Intake warning chevrons.
  - Fin-tip unit band in a muted colour per jet.

---

## 6. Cockpit layout (eye point and part positions)
**Design Eye Point (DEP) per jet** (x, z), on the centreline:

| Jet | DEP x | DEP z | Headroom to canopy peak | Seats |
|---|---|---|---|---|
| eagle | 5.40 | 1.00 | 0.38 | 1 |
| viper | 4.20 | 0.80 | 0.32 | 1 (reclined 30°) |
| hornet | 4.90 | 0.92 | 0.30 | 1 |
| tomcat | 5.40 | 0.95 | 0.35 | 2 (RIO tub at x 7.0, simplified) |
| warthog | 3.30 | 1.10 | 0.35 | 1 |
| raptor | 5.00 | 0.92 | 0.30 | 1 |

**Parts**, positions relative to DEP (−x is forward):

| Part | Position | Size / details |
|---|---|---|
| HUD combiner | (−0.62, 0, −0.05) | 2 panes 0.17 w × 0.14 h, tilted 35° back, side posts 12 mm. Raptor: one wide pane 0.22 × 0.16 |
| Glareshield | top at (−0.55, 0, −0.17) | width 0.62, depth 0.18, rolled lip |
| Up-front control panel | under the HUD at (−0.62, 0, −0.27) | 0.18 × 0.10, keypad from the normal map |
| Main panel | plane at x −0.72, z −0.30 to −0.70 | width 0.72, tilted 15° back |
| MFDs | left (−0.72, −0.20, −0.45), right (−0.72, +0.20, −0.45) | 0.14 × 0.14 active area, 0.19 bezel, 20 OSB buttons (5 per side, 12 mm) as instanced geometry |
| Centre MFD | (−0.73, 0, −0.58) | hornet, raptor, tomcat |
| Raptor displays | | 6 total: centre 0.20 × 0.20, 2 × 0.15 × 0.15, 3 small up-front |
| Side consoles | top at z −0.45, x −0.35 → +0.45, centred y ±0.36 | 0.18 wide, ~200 instanced knobs/switches/guards across both |
| Throttle | (−0.05, −0.30, −0.38) | grip 0.08 × 0.06 × 0.12, travels 0.14 along x with throttle |
| Centre stick | grip top at (−0.38, 0, −0.40) | 0.26 tall; deflects ±12° pitch/roll with input |
| Viper side-stick | (−0.15, +0.30, −0.40) | |
| Ejection seat | headbox top at (+0.22, 0, +0.10), seat pan z −0.75 | yellow/black pull handle at (−0.05, 0, −0.70), harness straps |
| Tub | walls y ±0.44, floor z −1.05, from x −1.1 to +0.6 | |
| Canopy frame inside | bow at the windscreen junction; sill rails at y ±0.42, z −0.35 | 3 rear-view mirrors 0.10 × 0.04 on the bow |

**Materials.** Tub `#4f5357` (FS36231-like), roughness 0.8. Seat cushion `#3d4a36`. MFD glass gets a 0.04 reflection layer over emissive content at 1.2.

**MFD content.** Each MFD is a 256² canvas. Updates run round-robin so at most one texture uploads per frame (each MFD refreshes at ~10 Hz).
- Left: radar B-scope, range 10/20/40 km.
- Right: stores page with pylon icons and counts.
- Centre: map from the heightmap plus targets.

**HUD on the combiner.** HUD symbology is drawn by the screen HUD canvas, clipped to the combiner glass rectangle projected to screen. This mimics collimation: symbols stay world-fixed. Outside the glass, only radar, weapons and messages show.

**Cockpit camera.**
- Vertical FOV 60°.
- Head look: mouse or right stick ±120° yaw, −30/+60° pitch.
- G effects: head offset −0.015 m per G. Vignette from 6.5 G, grey-out at 8.5 G sustained for 3 s.
- Two-pass render:
  1. World with near 1.0, far 70,000.
  2. Clear depth.
  3. Cockpit layer (layer 1) with near 0.02, far 5.
- This gives no depth fighting in the cockpit and full world range.

Cockpit budget: ≤ 25k tris, 1 shared 1024² cockpit atlas (panel decals, labels, knob tops) plus 3 MFD canvases.

---

## 7. World layout
Units are km in the X (east) / Z (south) plane. In three.js −Z is north. The playable area is X, Z ∈ [−20, +20] (40 × 40 km): a soft warning at 19 km, a forced turn-back at 21 km. A far ring with ocean plus low-poly mountain impostors runs to 60 km.

```
 Z=-20 (N)   X=-20 ................ X=0 ............ X=+10 ........... X=+20
   -20  OCEAN        ~coast(-3,-20)       farmland/hills     ▲ P4 2300 (18,-15)
   -12  OCEAN   Cape+lighthouse(-4,-12)   ✈ AIRBASE (6,-9) runway N-S     ▲ P1 2450 (15,-8)
    -6  OCEAN        coast(-2,-6)          forest belt     ═══ SKY RIFT CANYON ═══ (9,-3)→(19,-1)
     0  OCEAN  strait+BRIDGE(0,1.6..2.7)  DOWNTOWN(3.5,0.6) river→(14,-4)
     3  OCEAN        headlands       BAY(3,2.5)  HARBOUR(5.8,2.6)    ▲ P2 2620 (17,3)
     5  FLEET(-9,5)→090   south shore lowrise(3.5,5)  foothills
    10  ISLANDS(-12,10) SAM×2                                          ▲ P3 2100 (13,12)
    20  OCEAN                         coast curves east to (4,20)       range continues
 Z=+20 (S)
```

### 7.1 Features (coordinates in km)
| Feature | Centre / extent | Details |
|---|---|---|
| Coastline | spline (−3,−20) (−4,−12) (−2,−6) (0,−1) strait (0,4) (2,9) (4,20) | Sand beaches 40–120 m wide; cliffs 80–140 m from Z −14 to −9 |
| Bay | centre (3, 2.5), r ≈ 2.5 | Max depth 25 m, sheltered (low wave amplitude) |
| Strait | x 0, Z 1.6–2.7 (1.1 km wide) | Bay mouth |
| **Landmark 1: cable-stayed bridge** | across the strait at x 0 | 2 A-pylons 180 m tall at Z 1.85 and 2.45. Deck 1,100 m at 65 m above water, 28 m wide. 2 × 18 stays per pylon. Lit at golden hour |
| Downtown "Port Halden" | (3.5, 0.6), 1.6 × 1.2 km | 300 towers 80–320 m; tallest 3 form a skyline cluster |
| Midrise ring | radius 1.5–3.0 km round downtown | 900 buildings 20–60 m |
| Lowrise | south shore (3.5, 5.0) and edges | 1,200 buildings 8–20 m |
| Harbour / container terminal | east bay shore (5.8, 2.6), 1.4 × 0.8 km | 4 gantry cranes 60 m, 1,200 instanced containers, 2 moored cargo ships 190 m |
| River | (14,−4) → (6, 2) | 80–140 m wide, flattened valley, 2 truss bridges at (8, 0.5) and (10, −1.5) |
| Airbase | (6, −9) | Runway 3,000 × 45 m on heading 000/180, apron, 3 hangars, tower |
| **Landmark 2: Sky Rift canyon** | spline (9,−3) → (19,−1), 10 km | Floor 350 m wide, rim-to-rim 800 m, depth 650 m below the rims, meander amplitude 400 m. Radar target at the east end |
| Mountain range "Kessel Spine" | X 9–20 | Peaks P1 (15,−8) 2,450 m, P2 (17,3) 2,620 m, P3 (13,12) 2,100 m, P4 (18,−15) 2,300 m. Ridges oriented NNE |
| Foothills / forest | X 5–10 | 150–900 m |
| Cape + lighthouse | (−4,−12) | 34 m tower on a 120 m cliff |
| Archipelago | (−12, 10) | 5 islands 0.5–2 km, max 340 m, SAM sites on 2 |
| Enemy fleet | (−9, 5) | Cruiser + 2 destroyers, heading 090 at 8 m/s, 300 m spacing |
| Player start | airborne at (2, −12), 1,200 m | Heading 160 (city, bridge and range in view) |

### 7.2 Terrain (no cones)
**Heightfield.** Generated once in a Worker at load into a Float32 1025² grid (39 m spacing) over 40 km. It is reused for collision, AI ground avoidance, tree/city placement and the MFD map.

```
h = coastMask(d_coast) * ( base + mountains ) − canyon + cityFlatten
base      = 120 + 180 * fbm(p * 1/6km, 4 oct)
mountains = rangeMask(x) * 2600 * ridged(warp(p), 6 oct, lacunarity 2.0, gain 0.5, offset 1.0) ^ 1.6
warp(p)   = p + 400 m * fbm2(p * 1/3km)
canyon    = 650 * (1 − smoothstep(175, 400, dist_to_canyon_spline))
erosion   = 2 passes of thermal erosion (talus 35°), done in the worker (~120 ms)
```
- `coastMask` is a signed distance to the coast spline, giving beaches 0–8 m and the sea floor down to −60 m.
- `cityFlatten` lerps toward 6–20 m plates inside district polygons.

**Mesh.** 16 × 16 chunks of 2.5 km. Geomipmap LODs of 64² / 32² / 16² / 8² quads, chosen by distance (0–3 / 3–7 / 7–14 / 14+ km). Skirts 30 m to hide LOD cracks. Chunks are frustum-culled.

**Material** (one shader, vertex-blended weights):
| Layer | Rule |
|---|---|
| Sand | h < 8 m and slope < 0.3 |
| Grass (2 tones, macro noise 2 km) | 8–900 m |
| Rock | slope > 0.55 or h > 1,200 m |
| Snow | h > 1,700 ± 150 m noise and slope < 0.6 |

- Detail textures: 512² canvas-generated per layer, tiled every 8 m near and 64 m far (distance blend).
- Triplanar on rock only.
- Sun self-shadow and AO baked into vertex colour at load (horizon scan, 8 directions).

**No-cone gate.** `scripts/terrain-check.mjs` finds the 20 highest local maxima and measures the circularity `4πA/P²` of the contour 200 m below each peak. Pass if ≥ 90% are < 0.75 (circles = 1.0). A v2-style cone scores ≈ 0.95.

**Trees.**
- 3 pine meshes (60, 90, 120 tris) + 1 broadleaf (110 tris) within 1.5 km.
- Cross billboards (2 tris) from 1.5 to 6 km. None beyond.
- Placed on grass, slope < 0.45, 30–1,300 m, by a density map with clustering.
- Counts: 40k high / 25k medium / 12k low.

### 7.3 Ocean
- 3 rings: 0–2 km at 128², 2–10 km at 64², 10–60 km at 16².
- Vertex Gerstner waves (4 waves, amplitude 0.2–0.9 m, wavelengths 18–120 m) on the inner ring only.
- 2 scrolling normal maps (512² canvas, 40 m and 7 m tiling).
- Colour by depth from the heightfield: shallow `#1f7f8a` → deep `#0b3a5c`.
- Shore foam where depth < 1.5 m, plus a wave-crest foam mask.
- Sun glitter: Blinn specular, power 900, on the perturbed normal, × 4 at golden hour.
- Reflection: planar reflector at 0.5 resolution on high tier only. Medium and low reflect the sky PMREM. The bay gets a lower wave amplitude (×0.3).

### 7.4 City
- **Grid.** Downtown blocks 120 × 90 m, streets 18 m. Road and lane markings are painted into a city ground texture (2048² over 6 km), not separate meshes, so there is no z-fighting.
- **6 archetypes**, as unit meshes scaled per instance: box tower, setback tower (2–3 tiers), glass slab, cylinder tower, L-block, lowrise with roof clutter.
  - 20–80 tris each, roofs with HVAC boxes merged in.
  - 6 InstancedMesh draws plus LOD (box-only beyond 4 km).
- **Facade atlas.** 1024² canvas, 8 window-grid variants (glass curtain, punched windows, bands) plus albedo variation per instance (instanceColor).
  - Window emissive: 0 by day; 0.6 with 35% of windows lit (hash per window) at golden hour.
- **Harbour.**
  - Crane: lattice legs, boom, cab, ~600 tris, 4 instances.
  - Containers: 1,200 instanced boxes in 6 colours, stacks of 1–4.
  - Ships: lofted hulls (§8.3).
- **Landmark bridge**: Blender mesh, ~9k tris, rendered at G5.
- Total city LOD0: ≤ 180k tris visible, ≤ 14 draws.

### 7.5 Sky and lighting
- Sky: three.js Sky addon (Preetham), plus a sun disk drawn in the same shader.

| Preset | Sun elevation / azimuth | Turbidity | Rayleigh | Mie / mieG | Exposure |
|---|---|---|---|---|---|
| Day | 52° / 215° (SW) | 6 | 1.2 | 0.005 / 0.8 | 1.0 |
| Golden hour | 6° / 255° (WSW, sets over the ocean) | 10 | 2.5 | 0.008 / 0.85 | 1.15 |

- After each time-of-day change, PMREMGenerator bakes the sky once into the IBL environment for jets and glass. v2 jets had no proper environment reflection.
- Sun directional light: colour from the sky model (day `#fff1da` at 3.2, golden `#ffc890` at 2.6). Hemisphere fill: sky colour / ground `#4a4a3a` at 0.35.
- Fog: one shared GLSL chunk injected into all world materials.
  - Exp² distance fog, density 1.6e-5 (day) / 2.4e-5 (golden).
  - Height falloff, scale height 900 m (aerial perspective).
  - Fog colour = the sky horizon colour in the view direction, so the horizon blends seamlessly.
  - Golden hour adds a marine haze layer over the ocean: +40% density below 300 m.

### 7.6 Clouds
- **Cumulus clusters** of soft lit sprites.
  - 120 clusters: 60 over the mountains (orographic), 40 over land, 20 over the ocean.
  - Each cluster has 12–28 puffs (high) or 6–12 (low). Puffs are 120–420 m, cluster footprint 600–1,600 m.
  - Bases are flat: puff centres are clamped so the bottoms sit on a base altitude of 1,400–1,800 m. Tops reach 2,600 m.
- **Puff texture.** 256² canvas, 4-octave Perlin-Worley, radial falloff, 4 variants in a 512² atlas.
- **Puff lighting** (shader):
  - Normal = normalize(puff − clusterCentre + sprite-local sphere normal).
  - Lit = mix(shadowCol, sunCol, 0.5 + 0.5·dot(n, sun)).
  - Forward-scatter silver lining = pow(max(dot(v, sun), 0), 8) · (1 − α) · 1.5.
  - Darker bases: −35% value below the cluster's mid-height.
  - Fogged with the shared chunk.
- **Sorting and overdraw.**
  - Clusters are sorted back-to-front every 100 ms; puffs within a cluster are sorted by depth.
  - Puffs with screen height > 40% fade out.
  - When the camera is inside a cluster AABB: full-screen whiteout tint at 0.6, plus a speed-streak particle burst.
  - Soft-particle depth fade on high tier only.
- **Cirrus**: a sky-shader layer at 9 km (scrolling 2D noise, alpha 0.35).
- **Cloud shadows**: 256² coverage texture projected from the sun onto terrain and ocean (medium and high).

---

## 8. Key non-jet objects (Blender-built, rendered at G5)
### 8.1 Ground targets
| Object | Size | Tris | Parts |
|---|---|---|---|
| SAM site | launcher truck 10 × 3 m + radar truck + 4 canisters | 4k | Revetment berm ring r 18 m |
| Radar station | 30 m lattice tower + 9 m radome | 3k | |
| Fuel depot | 6 tanks Ø14 × 10 m + 2 sheds + pipe rack | 3k | |
| AA gun | 4 m twin-barrel mount | 1.2k | |

### 8.2 Enemy aircraft
The 6 jets reused in the enemy livery, at LOD1 (12k) or below. HUD names: "BANDIT" + type (e.g. "VIPER-E").

### 8.3 Ships (lofted hulls, 9 stations)
| Ship | L × B × draft | Notes |
|---|---|---|
| Cruiser | 172 × 17 × 6.5 m | Superstructure blocks, 2 gun turrets, VLS hatches, mast with radar faces |
| Destroyer | 154 × 20 × 6.3 m | |
| Cargo ship | 190 × 32 m | Container deck |

Hull sections are V-forward to U-aft, with bow flare 15°. A wake foam trail sprite ribbon follows moving ships.

---

## 9. HUD, combat, AI, physics

### 9.1 HUD layout
Reference canvas is 1920 × 1080, scaled by `min(W/1920, H/1080)`. One 2D canvas, redrawn every frame. CPU budget ≤ 0.5 ms.

**Colours and type**
- Symbology `#6CFF8E` at 90% with a 1 px `rgba(0,0,0,0.35)` shadow.
- Enemy `#FF5A4E`, ally `#5AB4FF`, mission target tag "TGT" blinking at 2 Hz.
- Font: bundled JetBrains Mono 600 (OFL, ~60 KB woff2).

**Elements**
| Element | Position (1920×1080) | Spec |
|---|---|---|
| Flight path marker + gun cross | velocity vector / boresight | Pitch ladder ±5° bars, each 120 px, only within a 260 px radius |
| Speed tape | x 560, y 380–700 | Box with current speed at 28 px, km/h; throttle bar + AB tick below; "G 4.3" |
| Altitude tape | x 1360, y 380–700 | m; radar-alt "R 140" when AGL < 300 |
| Heading tape | top centre y 90, 480 wide | 10° ticks |
| Radar | bottom-left centre (180, 900), r 150 | Heading-up, 8/16 km range; air ▲, ground ■, allies blue, TGT blink |
| Weapons | bottom-right (1700, 880) | `GUN 1800 / MSL 32 / SP 8 / FLR 12`, selected item highlighted |
| Damage | under weapons | Planform icon drawn from the spec outline, coloured by damage, "DMG 34%" |
| Mission | top-left | `08:42  SCORE 4,300  TGT 11/18`, 20 px |
| Target markers | at target | Bracket corners only: 28 px (air), 24 px (ground). Label below: "SAM · 3.1 km" |
| Lock | at target | Red brackets, rotating diamond, lock arc filling over the lock time |
| Off-screen current target | screen edge | Arrow + distance |
| Warnings | centre y 230 | "MISSILE" (red, 4 Hz), "STALL", "PULL UP" (AGL < 150 m and sink > 20 m/s) |
| Radio subtitles | bottom centre y 980 | Max 2 lines, 4 s each |
| "MISSION START" | centre | 32 px, fades over 1.5 s (v2 was huge and permanent) |

**Declutter rules (fix for v2 #9)**
- Labels only for targets < 12 km and not occluded. Occlusion: 16 heightfield samples along the line of sight, 5 Hz per target, staggered.
- Max 6 labels, chosen by priority (locked > TGT > nearest).
- Greedy label placement (below → above → right → left) with no overlap. If none fits, show the brackets only.
- 4–12 km: brackets 60% alpha, no label. Beyond 12 km: radar only.

### 9.2 Weapons
| Weapon | Numbers |
|---|---|
| Gun 20 mm | 100 rds/s, 1,050 m/s muzzle, 1.5 mrad dispersion, tracer every 4th round, effective 900 m, 4 dmg/hit, 1,800 rds |
| Gun 30 mm (warthog) | 65 rds/s, 1,000 m/s, 9 dmg/hit, ×3 vs ground, 1,150 rds |
| MSL (standard) | Lock range 3.5 km air / 3.0 km ground, seeker cone 30°, lock time 0.75 s. 1,000 m/s, max 30 g, proportional nav N = 4, life 7 s. Proximity fuse 15 m (dmg 100 direct → 60 at the edge). 2 rails ripple, 1.2 s reload per rail |
| SP (per jet) | eagle/tomcat/raptor: long-range AAM (7 km lock, 4 per salvo). viper/hornet: 4-target AAM. warthog: rocket pods (16 per salvo, unguided, 200 dmg area r 25 m) |
| Flares | 12; each burst 3 flares over 1 s; each pursuing missile is decoyed with p = 0.7 if within 2.5 km; 2 s cooldown |

**Missile smoke trail.** Pooled ribbon, 256 points × 32 missiles, width 0.6 → 3 m, fades over 6 s, lit by sun direction (dark underside).

### 9.3 Damage and scoring
- Player HP 100. Damage taken: AAM hit 45, SAM 55, gun 3 per hit. No repair.
- Target HP: fighter 100, SAM 120, radar 150, depot tank 80 each, AA gun 60, destroyer 400, cruiser 600.
- Score: fighter 200, SAM 150, radar 200, depot 100/tank, AA 80, destroyer 600, cruiser 800. Time bonus 10/s remaining.
- Mission 01 "Coastal Rift", 10:00. Targets: 8 air (2 flights of 4), 3 ships, 4 SAM, 2 radar, 3 depots, 4 AA.
- Win: all TGT-tagged targets (14) destroyed, or ≥ 12,000 points.

### 9.4 Enemy and ally AI (state machine, 10 Hz decisions, 120 Hz control)
| State | Enter when | Behaviour |
|---|---|---|
| PATROL | default | Waypoint loop at 2,500–4,000 m, 700 km/h |
| DETECT | player within radar 12 km and 120° cone, or visual 4 km (raptor player: radar 6 km) | Turn toward the contact |
| PURSUE | contact held | Lead pursuit, lead time = dist/(closure+300) clamped 0–2 s. Max G: rookie 5, veteran 7, ace 8.5 |
| ATTACK | target in 30° cone at 1.2–4 km (MSL) or 6° at < 800 m (gun) | Missile cooldown 6–10 s |
| EVADE | missile within 2.5 km | Break turn perpendicular to the missile at max G, flares (p by skill 0.3/0.5/0.7), 4 s |
| EXTEND | speed < 450 km/h | Unload, AB, 10° dive for 5 s |
| GROUND AVOID | 4 s predicted path below heightfield + 150 m | Overrides all states; pull up at max G |

- **Allies**: 2 wingmen in formation at (−40, 0, +25) and (+40, 0, +25) m. On attack they engage the player's target or the nearest. Ally damage ×0.5 so the player still gets most kills.
- **SAM**: launches when the player is within 6 km with line of sight, every 9 s. SAM missile 750 m/s, 20 g.
- **AA**: 2.5 km range, tracer stream, 8 mrad dispersion.
- **Ships**: SAM launches plus AA from the cruiser/destroyers.

### 9.5 Flight model (analytic 6DOF, fixed 120 Hz substeps)
- **Lift**: `L = q·S·CL`, with `CL = CLα·α` (CLα = 0.075 /deg) up to `α_stall`. Past stall, CL falls to 0.7·CLmax by α_stall + 10°.
- **Drag**: `D = q·S·(Cd0·W(M) + k·CL²)`.
  - `k = 1/(π·0.8·AR)`.
  - Wave drag `W(M) = 1 + 2.0·smoothstep(0.85, 1.05, M)`.
  - **Cd0 is solved at load** (binary search) so that full-AB thrust equals drag at Vmax at 9 km (ρ = 0.467). Real thrust and top speed then produce the drag, with no hand tuning.
- **Atmosphere**: ISA ρ(h), speed of sound a(h).
- **Thrust**: dry → AB, lapse `T·(ρ/ρ0)^0.7`.
- **Control**: fly-by-wire rate commands.
  - Pitch rate capped by the G limit: `q_max = g·n_max / V`.
  - Roll and yaw rates from the table below, with 0.15 s first-order lag.
- **Stall**: α > α_stall gives pitch authority ×0.5, random wing drop ±15°/s, buffet camera shake amplitude 0.02 m, warning tone. Recovery: unload below α_stall.
- **Collision**: heightfield sample under the aircraft plus 6 hull points per jet, then a crash. Ocean is h = 0.
- Readouts in km/h and m (an option switches to kt/ft).

**Per-jet flight data**
Columns: real empty mass; game mass = empty + 35% fuel/stores; total thrust dry/AB.

| Jet | Empty t | Game t | Thrust dry/AB kN | Vmax km/h | Vstall km/h | Roll °/s | Pitch °/s | α_stall | n_max | MSL | SP |
|---|---|---|---|---|---|---|---|---|---|---|---|
| eagle | 12.7 | 17.1 | 130 / 212 | 2,650 | 210 | 200 | 22 | 22° | 9.0 | 32 | LRAAM ×8 |
| viper | 8.6 | 11.6 | 76 / 129 | 2,120 | 200 | 270 | 26 | 25° | 9.0 | 26 | 4-target ×12 |
| hornet | 10.4 | 14.0 | 98 / 158 | 1,915 | 180 | 220 | 25 | 35° | 7.5 | 28 | 4-target ×12 |
| tomcat | 18.2 | 24.6 | 124 / 186 | 2,480 | 190 | 160 | 20 | 24° | 7.5 | 30 | LRAAM ×6 |
| warthog | 11.3 | 15.3 | 80 / – | 720 | 220 | 140 | 18 | 18° | 7.3 | 18 | rockets ×64 |
| raptor | 19.7 | 26.6 | 232 / 312 | 2,410 | 200 | 240 | 28 | 60° (TVC) | 9.0 | 30 | LRAAM ×6 |

**Hangar stat bars** come from this table, normalised across the 6 jets: Speed (Vmax), Mobility (roll + pitch), Stability (1/roll × α_stall), Air-to-Air (MSL + SP), Air-to-Ground (warthog high), Stealth (raptor only).

### 9.6 Effects (Effekseer-style pooled system)
- One instanced billboard system: 4,096 particles (high) / 1,536 (low), single draw, 4×4 atlas (smoke, fire, spark, flash, debris, flare, splash, dust).
- Emitter presets live in `effects.json` (spawn rate, life, size curve, colour curve, drag, gravity).
- Explosion: flash sprite (0.1 s) + 12 fireball + 20 smoke + 8 instanced debris chunks + 1 pooled point light (intensity 0 when idle) + a camera shake that falls off with distance.
- Contrails: wingtip vortex ribbons when G > 4 or altitude > 8,000 m. Engine contrails above 8,000 m.
- Water splash when ships or debris hit the sea.

### 9.7 Audio (WebAudio synth, no samples)
| Sound | Synthesis |
|---|---|
| Engine | Sawtooth 55–110 Hz by throttle + band-passed noise; AB adds low-pass noise rumble |
| Gun | Noise burst plus a 70 Hz thump per 4 rounds |
| Missile launch | Swept noise |
| Lock tone | 1 kHz beeps at 4 Hz, solid tone once locked |
| Missile alert | 2.2 kHz pulsed at 8 Hz |
| Explosion | Noise burst + decaying 40 Hz sine |
| Wind | Noise with gain from q |
| Radio | Band-passed chirp before subtitles |

### 9.8 Input
**Keyboard**
- W/S pitch, A/D roll, Q/E yaw.
- Shift/Ctrl throttle up/down. Hold Shift at max for AB.
- Space: gun. F: missile. R: switch to SP. X: flares. T: next target. C: camera (chase / cockpit / far). Esc: pause.

**Touch** (layout checked at 390 px wide)
- Left virtual stick r 70 px.
- Right side: vertical throttle slider, GUN / MSL / FLR / TGT buttons at 64 px.
- Swipe on empty space for head look.

**Gamepad**: standard mapping.

---

## 10. File structure
```
blender/
  specs/{eagle,viper,hornet,tomcat,warthog,raptor}.json   # §2–3 tables as data (single source of truth)
  specs/objects/{sam,radar,depot,aa,cruiser,destroyer,cargo,bridge,crane}.json
  lib/loft.py        # station → superellipse/faceted rings, Catmull-Rom, UVs
  lib/wing.py        # airfoil surfaces, sweep/taper/dihedral/cant, root fillet, control-surface split
  lib/intake.py lib/nozzle.py lib/canopy.py lib/stores.py lib/cockpit.py
  lib/panels.py      # UV polylines → <jet>.panels.json
  lib/checks.py      # contact ≤2 mm, bbox ±2 %, manifold, tri budget, normals, naming
  build_jet.py       # --jet eagle --lod 0,1,2 → GLB + panels.json; exits non-zero on any check failure
  build_objects.py   # ground targets, ships, bridge, cranes
  render_qa.py       # 6 views + spec overlay + contact sheet → docs/renders/
  tex/               # QA textures from gen-textures.mjs (gitignored)
public/models/       # <jet>.glb (meshopt + quantized), <jet>.panels.json, objects.glb
src/
  main.ts            # boot only (≤ 80 lines)
  core/   renderer.ts loop.ts tiers.ts dynres.ts input.ts audio.ts assets.ts fogChunk.glsl.ts
  world/  heightfield.worker.ts terrain.ts ocean.ts sky.ts clouds.ts city.ts trees.ts landmarks.ts
  aircraft/ jetSpecs.ts (imports blender/specs JSON) loader.ts materials.ts panelTex.worker.ts
            flightModel.ts surfaces.ts afterburner.ts
  cockpit/  cockpit.ts mfd.ts
  combat/   weapons.ts missiles.ts ai.ts targets.ts damage.ts particles.ts effects.json mission01.ts
  ui/       hud.ts hangar.ts menus.ts touch.ts
scripts/
  qa.mjs             # Playwright screenshots + console-error count + ?bench perf log
  gen-textures.mjs   # panelTex in headless Chromium → blender/tex/*.png
  terrain-check.mjs  # peak circularity gate
docs/
  V3_PLAN.md  renders/  shots/  perf.json
```
- **Compression**: meshopt plus quantization via glTF-Transform. Exact CLI flags are confirmed against its docs in Chunk 2. The Draco decoder (`public/draco/`, ~300 KB wasm) is removed in favour of the much smaller meshopt decoder.
- **GLB budget**: ≤ 1.2 MB per jet with 3 LODs. No embedded textures, because textures are generated at runtime.

### 10.4 GLB node naming (runtime contract)
`Body`, `Canopy`, `CanopyFrame`, `Wing_L/R`, `Aileron_L/R`, `Flap_L/R`, `LEF_L/R`, `Stab_L/R`, `Fin_L/R` (or `Fin`), `Rudder_L/R`, `Nozzle_L/R` (with petals as `Petal_*` children, scaled for dry↔AB), `SpeedBrake`, `WingPivot_L/R` (tomcat), `Gear_*` (hangar only), `Pylon_*`, `Store_*`, `Cockpit` (layer 1), `HardPoint_*` (empty nodes used for launch and gun positions), `LOD1`, `LOD2`.

**Engine equivalents** (brief item 8):
| Brief asks for | Used here |
|---|---|
| Wicked-class renderer | three.js r188 WebGL2 + shared GLSL chunks |
| Jolt | Analytic 6DOF flight model + heightfield/sphere collision (no rigid-body library needed; documented in README) |
| Effekseer | Pooled instanced particles with JSON presets |
| ozz | Not needed: no skeletons, node rotations only |
| meshoptimizer | glTF-Transform meshopt |

---

## 11. Performance budget (integrated GPU, Chrome)
Reference hardware: Intel Iris Xe (medium tier target, 60 fps at 1080p) and Intel UHD 620 (low tier target, ≥ 30 fps).

| Budget | Low (UHD 620) | Medium (Iris Xe) | High (dGPU) |
|---|---|---|---|
| Render scale (dynres range) | 0.60–0.75 | 0.75–0.95 | 0.9–1.0 × DPR ≤ 1.5 |
| Triangles / frame (incl. shadow pass) | ≤ 450k | ≤ 750k | ≤ 1.5M |
| Draw calls | ≤ 150 | ≤ 220 | ≤ 350 |
| GPU texture memory | ≤ 96 MB | ≤ 160 MB | ≤ 320 MB |
| Player jet atlas | 1024 | 1024 | 2048 |
| Shadows | off (baked AO only) | jet cascade 1024, ±60 m | jet 2048 ±60 m + terrain 2048 ±4 km |
| Ocean reflection | sky PMREM | sky PMREM | planar, 0.5 resolution |
| Clouds | 60 clusters × 8 | 120 × 12 | 120 × 24 + soft particles |
| Trees | 12k | 25k | 40k |
| Post | FXAA, no bloom | ACES + bloom (half-res, strength 0.25, threshold 0.9) + SMAA | same, full-res bloom |
| Particles | 1,536 | 3,072 | 4,096 |

**Per-asset tris (LOD0 / LOD1 / LOD2)**
| Asset | Tris |
|---|---|
| Player jet | 45k / 12k / 2.5k; beyond 6 km a 2-tri impostor dot (v2 was 290k) |
| Cockpit | 25k |
| Terrain visible | ≤ 250k |
| City | ≤ 180k |
| Trees | ≤ 120k |
| Ships | 15k each |

**Frame budget on Iris Xe, medium, 16.6 ms**
- GPU (~14.5 ms): terrain 2.5, ocean 1.5, city 1.5, trees 1.0, clouds 2.5, jets + cockpit 1.5, shadows 1.5, post 2.0.
- CPU (~4 ms): sim + AI 1.5, HUD 0.5, culling/sort 1.0, three.js render submission 1.0.

**Dynamic resolution**
- GPU time comes from `EXT_disjoint_timer_query_webgl2` when available, otherwise a frame-time EMA.
- Target 15.5 ms. Step ±0.05 every 1 s, with hysteresis (drop if > 17 ms for 0.5 s, raise if < 13 ms for 2 s).
- Tier auto-picked from the first 3 s benchmark plus GPU renderer string. Manual override in pause.

**Loading**
- ≤ 6 MB before the menu: JS, the selected jet GLB, fonts.
- World chunks, other jets and object GLBs lazy-load behind the hangar.
- Textures are generated in workers.

**Tone and colour**: ACES filmic, `outputColorSpace` sRGB, exposure per time of day (§7.5).

---

## 12. Chunks and QA gates
Every chunk ends with the following before the next one starts:
1. `npm run build` clean (tsc + vite).
2. `scripts/qa.mjs`: 0 console errors/warnings from our code.
3. Screenshots in `docs/shots/`.
4. Commit and push.

| Chunk | Scope | Gate (all must pass) |
|---|---|---|
| **C1** | This plan | Owner approves the plan; reference-image read access granted for the G2/G3 side-by-side |
| **C2** | Blender lib (`loft`, `wing`, `intake`, `nozzle`, `canopy`, `checks`, `render_qa`) + **Eagle only**, end to end | **G2**: `checks.py` green (contact ≤ 2 mm, bbox ±2%, 0 non-manifold edges on closed lofts, LOD0 ≤ 45k / LOD1 ≤ 12k / LOD2 ≤ 2.5k). 6 renders (front/side/top ortho with red spec overlay, front-¾ 35 mm, rear-¾, underside) at 1600 × 900. §4 eagle row ticked. Owner looks at `eagle_sheet.png` |
| **C3** | Remaining 5 jets + stores + lineup render | **G3**: same as G2 for each jet, plus `lineup_top.png` / `lineup_34.png` with all 6 framed (no cut-offs). §4 table fully ticked |
| **C4** | Panel-line/material generator + hangar scene (turntable, studio light + sky PMREM, stat bars) | **G4**: hangar screenshot of each jet at 1920 and 390 wide. Panel lines visible at 2 m. Canopy fresnel visible. Nozzles dark at dry. Blender material renders using `gen-textures` PNGs match the hangar |
| **C5** | Heightfield worker, terrain LOD, ocean, sky, fog, clouds | **G5a**: `terrain-check.mjs` pass. Chase day + chase sunset screenshots: no cones, flat-based lit clouds, seamless horizon. Perf medium ≤ 9 ms GPU for world-only |
| **C6** | City, harbour, bridge, trees, ground targets, ships | **G5b**: Blender renders of bridge, crane, cruiser, destroyer, SAM, radar, depot in `docs/renders/`. City low-pass screenshot at 180 m AGL. Draw calls within budget |
| **C7** | Flight model, cameras, control-surface animation, cockpit + MFDs | **G6**: cockpit screenshot (HUD on combiner, MFDs live). Stall test (α sweep logged). Cd0 solver logs Vmax error < 2% per jet |
| **C8** | HUD, weapons, missiles/trails, AI, allies, mission 01, damage/score | **G7**: combat screenshot with ≥ 4 targets on screen and zero overlapping labels. Scripted 60 s bot run completes the mission loop without errors |
| **C9** | Particles, explosions, afterburner, contrails, audio, touch, tiers, dynres, meshopt | **G8**: `?bench` 20 s scripted flight → `docs/perf.json`. Medium tier ≤ 16.6 ms average and ≤ 25 ms p99 at render scale ≥ 0.75 on the VM's software/integrated path (state the GPU string honestly). Touch layout screenshot at 390 px |
| **C10** | Polish, README (honest limits), deploy | **G9**: full screenshot set — hangar ×6, chase day, chase sunset, cockpit, city low pass, combat. Fresh-load 0 console errors. README limits section written |

**Blender render settings**
- Cycles, 64 spp + OpenImageDenoise, 1600 × 900, filmic.
- If one view takes more than 90 s on this VM's CPU, switch to EEVEE Next and put the engine name in the filename (`_eevee`) and the sheet caption log.

**Canonical screenshot cameras** (fixed seeds, scripted, so before/after compare is apples to apples):
| Shot | Position (km) | Altitude | Heading | Notes |
|---|---|---|---|---|
| Chase day | (1.5, −6) | 900 m | 160 | Chase cam 16 m behind, 4 m up |
| Chase sunset | (8, 1) | 700 m | 260 | Bridge and sun over the ocean |
| Cockpit | (0, −10) | 1,500 m | 180 | |
| City low pass | over downtown | 180 m AGL | 090 | |
| Combat | near the canyon | – | – | Against 4 bandits |
| Hangar | – | – | – | Each jet, front-¾ |

---

## 13. Honest limits (README draft, to be confirmed in C10)
- Flight model is analytic arcade-sim (no CFD, no real aero tables); speeds and agility come from public figures and the Cd0 solve.
- Clouds are lit sprites, not ray-marched volumes. Flying through one is a screen effect.
- No heat-haze distortion. No real-time terrain shadows on low tier (baked AO only).
- Cockpits share one tub layout per jet class. Switches are decorative. The tomcat back seat is simplified.
- Jet shapes are "-like" approximations from public three-view dimensions, not licensed or exact CAD.
- Hex values for FS595 colours are approximations.
- Performance numbers are measured on the dev VM; real integrated-GPU results may differ and will be reported as measured.

## 14. Needed from the owner before Chunk 2
1. Approve this plan, or mark changes.
2. Allow reading `~/workspace/user/files/1000297184..1000297203*.jpg` in the build session so the §4 checklist gets a real side-by-side pass.
3. Confirm the Viper height: brief 5.1 m vs real 4.88 m (plan builds 5.1).
