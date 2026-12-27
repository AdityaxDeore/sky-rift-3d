# Sky Rift 3D — Ace Combat Flight

**Play:** https://adityaxdeore.github.io/sky-rift-3d/

Six Blender-built fighters, coastal strike mission, Three.js/WebGL2, Chrome playable.

![Chase](docs/shot-chase-sunset.png)
![Hangar](docs/shot-menu-raptor.png)
![Cockpit](docs/shot-cockpit.png)
![Blender lineup](docs/blender-jets-lineup.png)

## Jets (Blender, Draco GLB, loaded at runtime)
| Jet | Inspired by | Triangles |
|---|---|---|
| Eagle | F-15 twin-tail | 292,296 |
| Viper | F-16 single-engine | 280,840 |
| Hornet | F/A-18 carrier multirole | 293,448 |
| Tomcat | F-14 swing-wing | 293,064 |
| Warthog | A-10 ground attack | 318,312 |
| Raptor | F-22 stealth | 294,216 |

Each has a detailed cockpit interior (seat, helmet, MFDs, HUD glass, stick, consoles). Geometry is merged by material at load (~10 draw calls/jet) for integrated GPUs.

## Mission
Destroy 6 enemy fighters + 8 ground targets (destroyers, cruiser, SAMs, radar, fuel depot, AA tower) in 10:00. Enemy AI pursues/evades and fires guns/missiles; SAMs launch; allies fly formation. Lock-on missiles, gun, flares, afterburner, contrails, explosions, destructible targets, green Ace-Combat HUD with radar/target boxes.

## Controls
WASD/arrows fly · Q/E yaw · Shift afterburner · R/T throttle · Space gun · F missile (needs lock) · G flares · C cockpit/chase · P pause · drag steer · touch buttons on mobile.

## Graphics
ACES tone mapping, bloom + SMAA, soft shadows, planar ocean reflection + procedural wave normal sparkle, shader volumetric-style clouds (2 layers), displacement coast/mountains/city (1,100 instanced buildings, 2,600 pines), sunset/day, adaptive resolution + Auto/Ultra/High/Smooth tiers targeting 60fps on integrated GPUs.

## Build
```bash
npm install
npm run dev
npm run build
npm run deploy   # GitHub Pages
# Regenerate one jet (Blender 4.2):
blender -b --python blender/build_jets.py -- 5
node scripts/qa.mjs  # headless screenshots (serve dist on :8932 first)
```
