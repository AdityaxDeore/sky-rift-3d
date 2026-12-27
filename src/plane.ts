import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/examples/jsm/geometries/RoundedBoxGeometry.js';

// High-poly aerobatic prop plane, built procedurally to mirror the Blender
// asset (blender/build_assets.py). Nose = -Z, up = +Y, span = X.
// detail=1 hero (>100k tris: lathe fuselage 160-seg, airfoil wings, radial
// engine fin stacks, rivet fields, full cockpit), detail~0.3 = LOD rivals.

export interface PlaneRig {
  group: THREE.Group;
  prop: THREE.Group;
  paint: THREE.MeshPhysicalMaterial;
  aileronL: THREE.Mesh; aileronR: THREE.Mesh;
  elevator: THREE.Mesh; rudder: THREE.Mesh;
  tris: number;
}

function countTris(root: THREE.Object3D): number {
  let n = 0;
  root.traverse(o => {
    if (o instanceof THREE.Mesh) {
      const g = o.geometry as THREE.BufferGeometry;
      const tris = (g.index ? g.index.count : g.attributes.position.count) / 3;
      n += tris * ((o as THREE.InstancedMesh).isInstancedMesh ? (o as THREE.InstancedMesh).count : 1);
    }
  });
  return Math.round(n);
}

export function buildPlane(paintColor: number, detail = 1): PlaneRig {
  const S = (n: number) => Math.max(6, Math.round(n * detail));
  const g = new THREE.Group();
  const paint = new THREE.MeshPhysicalMaterial({
    color: paintColor, metalness: 0.32, roughness: 0.24,
    clearcoat: 1, clearcoatRoughness: 0.08, envMapIntensity: 1.5, side: THREE.DoubleSide,
  });
  const cream = new THREE.MeshPhysicalMaterial({ color: 0xf5ead2, metalness: .15, roughness: .32, clearcoat: .8, envMapIntensity: 1.2, side: THREE.DoubleSide });
  const glass = new THREE.MeshPhysicalMaterial({
    color: 0x9fd4ff, metalness: 0, roughness: 0.03, transparent: true, opacity: 0.34,
    clearcoat: 1, envMapIntensity: 2.2, side: THREE.DoubleSide,
  });
  const darkMetal = new THREE.MeshStandardMaterial({ color: 0x2a2e36, metalness: .92, roughness: .34 });
  const chrome = new THREE.MeshStandardMaterial({ color: 0xd7dee9, metalness: 1, roughness: .12 });
  const rubber = new THREE.MeshStandardMaterial({ color: 0x0b0b0d, roughness: .94 });
  const leather = new THREE.MeshStandardMaterial({ color: 0x5a3420, roughness: .78 });
  const carbon = new THREE.MeshStandardMaterial({ color: 0x14161c, metalness: .55, roughness: .42 });

  const add = (geo: THREE.BufferGeometry, mat: THREE.Material, x = 0, y = 0, z = 0,
    rx = 0, ry = 0, rz = 0, parent: THREE.Object3D = g) => {
    const m = new THREE.Mesh(geo, mat);
    m.position.set(x, y, z); m.rotation.set(rx, ry, rz);
    m.castShadow = true;
    parent.add(m); return m;
  };

  // ---- fuselage: lathe profile (tail z=+3.4 -> nose z=-3.2), 160 radial segs
  const profile: [number, number][] = [ // [radius, z]
    [0.02, 3.45], [0.16, 3.3], [0.30, 2.9], [0.42, 2.3], [0.52, 1.6], [0.60, 0.9],
    [0.66, 0.2], [0.68, -0.5], [0.66, -1.2], [0.62, -1.9], [0.60, -2.5], [0.56, -3.0], [0.40, -3.25], [0.10, -3.38],
  ];
  const pts: THREE.Vector2[] = [];
  for (let i = 0; i < profile.length - 1; i++) {
    const [r0, z0] = profile[i], [r1, z1] = profile[i + 1];
    for (let j = 0; j < 4; j++) {
      const t = j / 4, s = t * t * (3 - 2 * t);
      pts.push(new THREE.Vector2(r0 + (r1 - r0) * s, -(z0 + (z1 - z0) * t)));
    }
  }
  pts.push(new THREE.Vector2(0.02, -3.45));
  const fuselage = add(new THREE.LatheGeometry(pts, S(112)), paint, 0, 0, 0, -Math.PI / 2);
  fuselage.scale.set(0.92, 1, 1.08); // slightly oval section (taller than wide)

  // cream cheatline stripe + tail band (thin lathe shells)
  for (const [z0, z1, r] of [[-2.55, -2.2, 0.615], [2.55, 2.85, 0.365]] as const) {
    const band = add(new THREE.CylinderGeometry(r, r, Math.abs(z1 - z0), S(96), 1, true), cream,
      0, 0, (z0 + z1) / 2, Math.PI / 2);
    band.scale.set(0.93, 1, 1.09);
  }

  // ---- engine cowling ring + radial engine (9 cylinders w/ cooling fins)
  add(new THREE.TorusGeometry(0.52, 0.13, S(28), S(96)), paint, 0, 0, -3.28);
  add(new THREE.CylinderGeometry(0.5, 0.5, 0.1, S(72)), darkMetal, 0, 0, -3.3, Math.PI / 2);
  for (let i = 0; i < 9; i++) {
    const a = (i / 9) * Math.PI * 2;
    const cx = Math.cos(a) * 0.34, cy = Math.sin(a) * 0.34;
    add(new THREE.CylinderGeometry(0.085, 0.1, 0.34, S(24)), darkMetal, cx, cy, -3.36, Math.PI / 2);
    for (let f = 0; f < 5; f++)
      add(new THREE.TorusGeometry(0.105, 0.016, 6, S(28)), carbon, cx, cy, -3.24 - f * 0.06);
    add(new RoundedBoxGeometry(0.16, 0.16, 0.12, 3, 0.03), chrome, cx * 1.12, cy * 1.12, -3.5);
  }
  // exhaust stacks
  for (const side of [1, -1]) {
    const curve = new THREE.CatmullRomCurve3([
      new THREE.Vector3(side * 0.45, -0.32, -3.0), new THREE.Vector3(side * 0.62, -0.5, -2.6),
      new THREE.Vector3(side * 0.6, -0.58, -2.1), new THREE.Vector3(side * 0.52, -0.55, -1.7),
    ]);
    add(new THREE.TubeGeometry(curve, S(40), 0.055, S(16)), chrome);
  }

  // ---- propeller: spinner + 3 twisted blades + motion-blur disc
  const prop = new THREE.Group(); prop.position.set(0, 0, -3.62); g.add(prop);
  add(new THREE.LatheGeometry([
    new THREE.Vector2(0.02, 0.55), new THREE.Vector2(0.14, 0.34), new THREE.Vector2(0.21, 0.1),
    new THREE.Vector2(0.23, -0.12), new THREE.Vector2(0.16, -0.24),
  ], S(96)), chrome, 0, 0, 0, -Math.PI / 2, 0, 0, prop);
  for (let i = 0; i < 3; i++) {
    const blade = add(new THREE.SphereGeometry(1, S(36), S(26)), carbon, 0, 0, 0, 0, 0, 0, prop);
    blade.scale.set(0.16, 1.28, 0.035);
    blade.position.set(0, 1.32, 0);
    const holder = new THREE.Group();
    holder.rotation.z = (i / 3) * Math.PI * 2;
    prop.remove(blade); holder.add(blade); prop.add(holder);
    blade.rotation.y = 0.42; // pitch twist
    const tip = add(new THREE.SphereGeometry(1, S(32), S(24)), cream, 0, 2.42, 0, 0, 0, 0, holder);
    tip.scale.set(0.145, 0.22, 0.04); tip.rotation.y = 0.42;
  }
  const blur = new THREE.Mesh(new THREE.CircleGeometry(2.62, S(96)),
    new THREE.MeshBasicMaterial({ color: 0xcfd8e2, transparent: true, opacity: 0.08, side: THREE.DoubleSide, depthWrite: false }));
  blur.position.z = 0.02; prop.add(blur);

  // ---- wings: airfoil extrusion, tapered tips, ailerons/flaps, rib stitching
  function airfoilGeo(span: number, chord: number, thick: number) {
    const shape = new THREE.Shape();
    const N = 40;
    for (let i = 0; i <= N; i++) { // NACA-ish upper surface, x: 0..chord
      const t = i / N;
      const yt = 5 * thick * (0.2969 * Math.sqrt(t) - 0.126 * t - 0.3516 * t * t + 0.2843 * t ** 3 - 0.1015 * t ** 4);
      const x = t * chord, y = yt * chord;
      if (i === 0) shape.moveTo(x, y); else shape.lineTo(x, y);
    }
    for (let i = N; i >= 0; i--) {
      const t = i / N;
      const yt = 5 * thick * (0.2969 * Math.sqrt(t) - 0.126 * t - 0.3516 * t * t + 0.2843 * t ** 3 - 0.1015 * t ** 4);
      shape.lineTo(t * chord, -yt * chord * 0.72);
    }
    const geo = new THREE.ExtrudeGeometry(shape, {
      depth: span, steps: S(30), bevelEnabled: true, bevelThickness: 0.05, bevelSize: 0.05, bevelSegments: 4,
    });
    // taper + washout toward tips
    const pos = geo.attributes.position;
    for (let i = 0; i < pos.count; i++) {
      const z = pos.getZ(i), t = z / span;
      const taper = 1 - 0.34 * t;
      pos.setX(i, pos.getX(i) * taper + 0.16 * t);
      pos.setY(i, pos.getY(i) * (1 - 0.3 * t) + t * t * 0.34); // dihedral curve
    }
    geo.rotateY(-Math.PI / 2); // span -> -X, chord -> +Z
    geo.scale(-1, 1, 1);      // span -> +X (winding fixed by DoubleSide paint)
    geo.computeVertexNormals();
    return geo;
  }
  // wing geometry axes: shape x=chord (nose->tail), y=thickness, extrude z=span
  const wingGeo = airfoilGeo(4.9, 1.55, 0.13);
  add(wingGeo, paint, 0.32, -0.28, -1.62);
  const wingL = add(wingGeo, paint, -0.32, -0.28, -1.62);
  wingL.scale.x = -1;
  // cream wing tips
  for (const side of [1, -1]) {
    const tip = add(airfoilGeo(0.85, 1.06, 0.13), cream, side * 4.42, 0.02, -1.42);
    if (side < 0) tip.scale.x = -1;
  }
  // ailerons (animated) + flaps
  const ailGeo = airfoilGeo(1.7, 0.42, 0.09);
  const aileronR = add(ailGeo, cream, 3.1, -0.16, -0.28);
  const aileronL = add(ailGeo, cream, -3.1, -0.16, -0.28); aileronL.scale.x = -1;
  for (const side of [1, -1]) {
    const flap = add(airfoilGeo(1.5, 0.46, 0.09), paint, side * 0.35, -0.3, -0.24);
    if (side < 0) flap.scale.x = -1;
    // wing struts (2 per side) + jury struts
    for (const zz of [-1.35, -0.55]) {
      const from = new THREE.Vector3(side * 0.5, -0.52, zz + 0.25);
      const to = new THREE.Vector3(side * 2.5, -0.2, zz);
      const dir = to.clone().sub(from), len = dir.length();
      const strut = add(new THREE.CylinderGeometry(0.035, 0.035, len, S(16)), chrome);
      strut.position.copy(from.clone().add(to).multiplyScalar(0.5));
      strut.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), dir.normalize());
    }
    // pitot tube + nav light
    add(new THREE.CylinderGeometry(0.014, 0.014, 0.55, 10), chrome, side * 3.4, -0.34, -1.75, Math.PI / 2.4);
    const nav = add(new THREE.SphereGeometry(0.055, S(20), S(14)),
      new THREE.MeshStandardMaterial({ color: 0x110000, emissive: side > 0 ? 0x00ff55 : 0xff2233, emissiveIntensity: 5 }),
      side * 5.28, 0.1, -1.15);
    nav.castShadow = false;
  }

  // ---- tail: horizontal stabilizer + elevator, vertical fin + rudder
  const stabGeo = airfoilGeo(1.75, 0.95, 0.1);
  for (const side of [1, -1]) {
    const stab = add(stabGeo, paint, side * 0.14, 0.16, 2.62);
    if (side < 0) stab.scale.x = -1;
  }
  const elevator = add(airfoilGeo(3.1, 0.4, 0.08), cream, -1.55, 0.17, 3.52);
  const finShape = new THREE.Shape();
  finShape.moveTo(0, 0); finShape.quadraticCurveTo(0.15, 0.95, 0.72, 1.28);
  finShape.quadraticCurveTo(1.05, 1.34, 1.12, 0.9); finShape.lineTo(1.18, 0); finShape.lineTo(0, 0);
  const fin = add(new THREE.ExtrudeGeometry(finShape, {
    depth: 0.09, steps: S(24), bevelEnabled: true, bevelThickness: 0.035, bevelSize: 0.035, bevelSegments: 4, curveSegments: S(36),
  }), paint, 0.045, 0.18, 2.42, 0, -Math.PI / 2, 0);
  const rudder = add(new RoundedBoxGeometry(0.07, 1.05, 0.52, 4, 0.03), cream, 0, 0.78, 3.62);
  // dorsal fin fillet
  add(new THREE.SphereGeometry(1, S(48), S(32)), paint, 0, 0.42, 2.2).scale.set(0.09, 0.34, 1.05);

  // ---- canopy + cockpit interior (seats, panel, gauges, stick)
  const canopy = add(new THREE.SphereGeometry(1, S(72), S(48)), glass, 0, 0.52, -0.42);
  canopy.scale.set(0.52, 0.5, 1.28); canopy.castShadow = false;
  add(new THREE.TorusGeometry(0.5, 0.035, S(16), S(72)), paint, 0, 0.5, -1.42, 0, 0, 0).scale.set(1, 1.06, 1);
  add(new THREE.TorusGeometry(0.48, 0.03, S(16), S(72)), paint, 0, 0.52, 0.55);
  for (const zz of [-0.95, -0.1]) { // tandem seats
    add(new RoundedBoxGeometry(0.52, 0.14, 0.52, 4, 0.05), leather, 0, 0.02, zz);
    const back = add(new RoundedBoxGeometry(0.52, 0.78, 0.14, 4, 0.05), leather, 0, 0.42, zz + 0.3);
    back.rotation.x = 0.16;
    add(new RoundedBoxGeometry(0.3, 0.2, 0.1, 3, 0.04), leather, 0, 0.92, zz + 0.38);
    // harness straps
    for (const sx of [-0.14, 0.14])
      add(new THREE.BoxGeometry(0.07, 0.72, 0.02), carbon, sx, 0.44, zz + 0.21, 0.16);
  }
  const panel = add(new RoundedBoxGeometry(0.86, 0.52, 0.08, 3, 0.03), carbon, 0, 0.42, -1.52);
  panel.rotation.x = -0.18;
  for (let r = 0; r < 3; r++) for (let c = 0; c < 5; c++) {
    const gx = -0.32 + c * 0.16, gy = 0.58 - r * 0.16;
    add(new THREE.CylinderGeometry(0.062, 0.062, 0.03, S(28)), chrome, gx, gy, -1.47, Math.PI / 2 - 0.18);
    add(new THREE.CylinderGeometry(0.052, 0.052, 0.034, S(28)),
      new THREE.MeshStandardMaterial({ color: 0x0a1420, emissive: [0x22ccff, 0xffaa22, 0x33ff88][(r + c) % 3], emissiveIntensity: 0.9 }),
      gx, gy, -1.468, Math.PI / 2 - 0.18);
  }
  const stick = add(new THREE.CylinderGeometry(0.022, 0.03, 0.42, S(16)), darkMetal, 0, 0.24, -0.72);
  stick.rotation.x = 0.22;
  add(new THREE.SphereGeometry(0.05, S(20), S(14)), leather, 0, 0.46, -0.77);
  // headrest fairing behind canopy
  add(new THREE.SphereGeometry(1, S(48), S(34)), paint, 0, 0.5, 0.95).scale.set(0.3, 0.36, 0.85);

  // ---- landing gear: spatted main wheels + tail wheel
  for (const side of [1, -1]) {
    const leg = add(new THREE.CylinderGeometry(0.05, 0.06, 1.05, S(20)), chrome, side * 0.78, -0.95, -1.55);
    leg.rotation.z = side * 0.32;
    const spat = add(new THREE.SphereGeometry(1, S(48), S(34)), paint, side * 0.96, -1.38, -1.5);
    spat.scale.set(0.17, 0.44, 0.78);
    const wheel = add(new THREE.TorusGeometry(0.3, 0.13, S(24), S(56)), rubber, side * 0.96, -1.52, -1.5, 0, Math.PI / 2);
    add(new THREE.CylinderGeometry(0.2, 0.2, 0.12, S(48)), chrome, side * 0.96, -1.52, -1.5, 0, 0, Math.PI / 2);
    for (let i = 0; i < 8; i++) {
      const a = (i / 8) * Math.PI * 2;
      add(new THREE.CylinderGeometry(0.02, 0.02, 0.3, 8), darkMetal,
        side * 0.96, -1.52 + Math.sin(a) * 0.13, -1.5 + Math.cos(a) * 0.13, a, 0, 0);
    }
    void wheel;
  }
  add(new THREE.CylinderGeometry(0.03, 0.04, 0.55, S(14)), chrome, 0, -0.42, 3.25, 0.5);
  add(new THREE.TorusGeometry(0.14, 0.065, S(20), S(44)), rubber, 0, -0.68, 3.38, 0, Math.PI / 2);

  // ---- rivet fields (instanced): fuselage rings + wing spar lines
  if (detail > 0.5) {
    const rivetGeo = new THREE.SphereGeometry(0.016, 6, 5);
    const spots: THREE.Vector3[] = [];
    for (let ring = 0; ring < 13; ring++) {
      const z = -2.9 + ring * 0.46;
      const r = 0.62 - Math.max(0, z - 0.6) * 0.13 - Math.max(0, -2.2 - z) * 0.05;
      const n = 36;
      for (let i = 0; i < n; i++) {
        const a = (i / n) * Math.PI * 2;
        spots.push(new THREE.Vector3(Math.cos(a) * r * 0.93, Math.sin(a) * r * 1.09, z));
      }
    }
    for (const side of [1, -1]) for (let i = 0; i < 38; i++) {
      const x = side * (0.6 + i * 0.12);
      spots.push(new THREE.Vector3(x, -0.14 + Math.pow(Math.abs(x) / 5.2, 2) * 0.34, -1.28));
      spots.push(new THREE.Vector3(x, -0.16 + Math.pow(Math.abs(x) / 5.2, 2) * 0.34, -0.62));
    }
    const rivets = new THREE.InstancedMesh(rivetGeo, chrome, spots.length);
    const m4 = new THREE.Matrix4();
    spots.forEach((p, i) => { m4.setPosition(p); rivets.setMatrixAt(i, m4); });
    g.add(rivets);
  }

  // antenna mast + wire to fin
  add(new THREE.CylinderGeometry(0.012, 0.02, 0.42, 10), darkMetal, 0, 1.02, 0.72, -0.2);
  const wire = new THREE.Line(
    new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(0, 1.22, 0.76), new THREE.Vector3(0, 1.52, 2.9)]),
    new THREE.LineBasicMaterial({ color: 0x222222 }));
  g.add(wire);

  return { group: g, prop, paint, aileronL, aileronR, elevator, rudder, tris: countTris(g) };
}
