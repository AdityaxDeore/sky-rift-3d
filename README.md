# Sky Rift 3D — Canyon Flight

Extreme-graphics browser flight game in **Three.js / WebGL2**, with a proper
**Blender** asset pipeline. Thread glowing ring gates through a golden-hour
canyon, skim floating rocks, ride the river light — smooth on integrated-GPU
laptops via adaptive quality.

**Play:** https://adityaxdeore.github.io/sky-rift-3d/

![Flight](docs/shot-flight.png)
![Menu](docs/shot-menu.png)
![Blender Cycles render](docs/blender-render.png)

## Gameplay

- **W A S D / arrows** or **drag** to fly, **SHIFT** boost, **SPACE** brake,
  **P** pause, **C** camera (3 views), touch buttons on mobile.
- Ring gates: bullseye / ring bonuses build your combo multiplier and refill
  boost; missing a ring resets the combo.
- Floating rocks: near-misses pay bonus, hits cost hull (3 hits = down).
- Two rival planes share the canyon. Best score persists locally.
- 8 paint colours, synthesized engine + wind audio (no audio files).

## Graphics

- **High-poly hero plane (~200k triangles runtime, ~259k in Blender):**
  112-segment lathe fuselage, NACA-airfoil extruded wings with taper/dihedral,
  radial engine with 9 finned cylinders, twisted 3-blade prop + blur disc,
  full cockpit (tandem leather seats, 15 emissive gauges, stick, harnesses),
  spatted landing gear, rivet fields, animated ailerons/elevator/rudder.
  Rivals are LOD versions (~52k tris).
- **Displacement canyon:** periodic heightfield (seamless infinite recycling),
  104×26 grid per 60 m segment, vertex-coloured sand/grass/moss/rock/snow,
  procedural rock albedo/normal/roughness maps with strata banding.
- **River:** true planar reflection under a translucent animated-normal water
  surface.
- **Vegetation:** ~2,000 instanced alpha-cut pines (3 foliage layers,
  per-instance colour variation, emissive subsurface feel) + instanced grass.
- **Atmosphere:** gradient sky shader → PMREM environment (procedural HDRI),
  volumetric-style fog banks + 72 cloud sprites, drifting pollen motes,
  exponential fog, warm sun with soft shadows.
- **Post:** ACES tone mapping, Unreal bloom, SMAA, chromatic aberration,
  radial speed blur, warm colour grade, vignette, film grain.
- **Adaptive quality:** GPU-tier auto-scaling — dynamic resolution first, then
  reflection/bloom/shadow/vegetation tiers — targeting a locked 60 fps on
  laptops with no dedicated GPU, climbing to ULTRA on capable hardware.
  Force with `?q=0|1|2`, pixel ratio with `?pr=0.75`.

## Blender pipeline

`blender/build_assets.py` (headless) builds the subdiv/bevel plane and the
displacement canyon, saves `blender/sky_rift.blend`, exports
`public/models/sky_plane.glb` + `public/models/sky_canyon.glb`
(modifiers applied), and renders `docs/blender-render.png` in Cycles.

```bash
blender -b --python blender/build_assets.py
```

The runtime plane is built procedurally in `src/plane.ts` mirroring the
Blender asset (animated prop/control surfaces, paint switching); the GLBs
ship in the repo as the authored source assets.

## Develop

```bash
npm install
npm run dev      # local dev server
npm run build    # typecheck + production build
npm run deploy   # build + publish to GitHub Pages (gh-pages branch)
node scripts/qa.mjs   # headless Chrome QA: screenshots + FPS/tris/errors
```

## Tech

Three.js 0.188 · TypeScript · Vite · Blender 4.0 · WebGL2. No external
assets at runtime — every texture is procedural, every sound synthesized.

MIT © Aditya Chandrajit Deore
