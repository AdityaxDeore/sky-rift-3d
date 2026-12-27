import * as THREE from 'three';
import { Reflector } from 'three/examples/jsm/objects/Reflector.js';
import { EffectComposer } from 'three/examples/jsm/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/examples/jsm/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/examples/jsm/postprocessing/UnrealBloomPass.js';
import { SMAAPass } from 'three/examples/jsm/postprocessing/SMAAPass.js';
import { ShaderPass } from 'three/examples/jsm/postprocessing/ShaderPass.js';
import { OutputPass } from 'three/examples/jsm/postprocessing/OutputPass.js';
import { buildPlane, type PlaneRig } from './plane';
import { rockMaps, waterNormal, foliageTexture, grassTexture, cloudSprite, glowSprite } from './textures';

// ============================ renderer / scene ============================
const canvas = document.getElementById('game') as HTMLCanvasElement;
const renderer = new THREE.WebGLRenderer({ canvas, antialias: false, powerPreference: 'high-performance' });
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.04;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFShadowMap;
renderer.outputColorSpace = THREE.SRGBColorSpace;

const scene = new THREE.Scene();
scene.fog = new THREE.FogExp2(0xe0aa7e, 0.00245);
const camera = new THREE.PerspectiveCamera(64, innerWidth / innerHeight, 0.1, 1600);

// golden-hour sky shader -> PMREM environment (procedural HDRI substitute) + visible dome
const skyMat = new THREE.ShaderMaterial({
  side: THREE.BackSide, depthWrite: false, fog: false,
  vertexShader: 'varying vec3 vP; void main(){ vP=position; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.0); }',
  fragmentShader: `varying vec3 vP;
    void main(){ vec3 d=normalize(vP); float h=d.y;
      vec3 c=mix(vec3(0.98,0.55,0.30),vec3(0.24,0.42,0.72),smoothstep(-0.02,0.55,h));
      c=mix(vec3(0.55,0.32,0.24),c,smoothstep(-0.25,0.0,h));
      float sun=max(0.0,dot(d,normalize(vec3(-0.55,0.34,-0.76))));
      c+=vec3(1.0,0.62,0.30)*pow(sun,18.0)*0.85;
      c+=vec3(1.0,0.80,0.52)*pow(sun,240.0)*3.2;
      c+=vec3(1.0,0.45,0.35)*pow(max(0.0,1.0-abs(h-0.015)*6.0),3.0)*0.35;
      gl_FragColor=vec4(c,1.0); }`,
});
{
  const envScene = new THREE.Scene();
  envScene.add(new THREE.Mesh(new THREE.SphereGeometry(50, 32, 16), skyMat));
  const pmrem = new THREE.PMREMGenerator(renderer);
  scene.environment = pmrem.fromScene(envScene, 0.04).texture;
  scene.add(new THREE.Mesh(new THREE.SphereGeometry(1200, 48, 24), skyMat));
}
const sunSprite = new THREE.Sprite(new THREE.SpriteMaterial({
  map: glowSprite('#ffd9a0'), fog: false, transparent: true, opacity: .68,
  blending: THREE.AdditiveBlending, depthWrite: false,
}));
sunSprite.position.set(-520, 330, -720); sunSprite.scale.setScalar(310); scene.add(sunSprite);

scene.add(new THREE.HemisphereLight(0xbfd4ff, 0x8a5a38, 0.75));
const sun = new THREE.DirectionalLight(0xffc890, 2.6);
sun.position.set(-90, 95, -70);
sun.castShadow = true;
sun.shadow.mapSize.set(2048, 2048);
sun.shadow.camera.left = -70; sun.shadow.camera.right = 70;
sun.shadow.camera.top = 80; sun.shadow.camera.bottom = -60;
sun.shadow.camera.far = 380; sun.shadow.bias = -0.0006; sun.shadow.radius = 4;
scene.add(sun, sun.target);
const fill = new THREE.DirectionalLight(0x88aaff, 0.35);
fill.position.set(70, 40, 80); scene.add(fill);

// ============================ canyon terrain ============================
// Periodic heightfield (period = total segment length) so recycled segments
// join seamlessly forever. Displacement grid 128x30 per 60m segment.
const SEG = 60, NSEG = 13, PERIOD = SEG * NSEG;
const smooth = (a: number, b: number, x: number) => {
  const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t);
};
function riverCenter(wz: number) {
  const p = (wz / PERIOD) * Math.PI * 2;
  return Math.sin(p * 2) * 7 + Math.sin(p * 5 + 1.3) * 2.5;
}
function terrainH(x: number, wz: number): number {
  const p = (wz / PERIOD) * Math.PI * 2;
  const d = Math.abs(x - riverCenter(wz));
  const wallT = smooth(27, 118, d);
  let h = Math.pow(wallT, 1.55) * 66;
  // ridged noise on walls (periodic in z), strata terraces
  const ridge = Math.sin(x * 0.11 + Math.sin(p * 7) * 2.2) * Math.cos(p * 11 + x * 0.045)
    + 0.55 * Math.sin(x * 0.23 - p * 17) + 0.3 * Math.sin(x * 0.51 + p * 29);
  h += ridge * 7.5 * wallT;
  h += Math.sin(h * 0.55 + Math.sin(p * 9) * 1.4) * 1.35 * wallT; // terraces
  h += smooth(15, 30, d) * 4.2;                                    // banks
  h += (Math.sin(x * 0.35 + p * 13) + Math.cos(x * 0.8 - p * 21)) * 0.35 * smooth(14, 26, d);
  h -= (1 - smooth(9, 17, d)) * 1.6;                               // riverbed
  return h;
}
const rm = rockMaps();
rm.map.repeat.set(1, 1); rm.normalMap.repeat.set(1, 1); rm.roughnessMap.repeat.set(1, 1);
const terrainMat = new THREE.MeshStandardMaterial({
  map: rm.map, normalMap: rm.normalMap, normalScale: new THREE.Vector2(1.15, 1.15),
  roughnessMap: rm.roughnessMap, roughness: 1, metalness: 0, vertexColors: true,
  envMapIntensity: 0.35,
});
let seed = 41; const rnd = () => { seed = (seed * 16807) % 2147483647; return (seed - 1) / 2147483646; };

const trunkGeo = new THREE.CylinderGeometry(0.14, 0.24, 2.6, 9);
const trunkMat = new THREE.MeshStandardMaterial({ color: 0x4a2f1c, roughness: .95 });
const folTex = foliageTexture();
const folMat = new THREE.MeshStandardMaterial({
  map: folTex, alphaTest: 0.32, side: THREE.DoubleSide, roughness: .92,
  emissive: 0x274d14, emissiveIntensity: 0.5, color: 0xd8e8c8, // cheap subsurface-scattering feel
});
const coneGeo = new THREE.ConeGeometry(1, 1, 14, 1, true);
const grassMat = new THREE.MeshStandardMaterial({
  map: grassTexture(), alphaTest: 0.3, side: THREE.DoubleSide, roughness: .9,
  emissive: 0x2a4410, emissiveIntensity: 0.4,
});
const grassGeo = new THREE.PlaneGeometry(1.5, 1.1);
grassGeo.translate(0, 0.55, 0);
const boulderGeo = (() => {
  const geo = new THREE.IcosahedronGeometry(1, 2);
  const pos = geo.attributes.position, v = new THREE.Vector3();
  for (let i = 0; i < pos.count; i++) {
    v.fromBufferAttribute(pos, i);
    const n = 1 + 0.34 * Math.sin(v.x * 5.1 + v.y * 3.7) * Math.cos(v.z * 4.3 - v.x * 2.9);
    v.multiplyScalar(n); pos.setXYZ(i, v.x, v.y * 0.78, v.z);
  }
  geo.computeVertexNormals(); return geo;
})();
const boulderMat = new THREE.MeshStandardMaterial({
  map: rm.map, normalMap: rm.normalMap, roughness: .95, color: 0xcdb69c, envMapIntensity: .3,
});

const cSand = new THREE.Color(1.05, 0.92, 0.7), cGrass = new THREE.Color(0.58, 0.8, 0.46),
  cRock = new THREE.Color(1, 0.96, 0.92), cSnow = new THREE.Color(1.25, 1.28, 1.35),
  cMoss = new THREE.Color(0.62, 0.78, 0.45), tmpC = new THREE.Color();

function makeSegment(idx: number): THREE.Group {
  const g = new THREE.Group();
  const zOff = -idx * SEG; // world-z phase of this segment's local origin
  const NX = 104, NZ = 26, W = 270;
  const geo = new THREE.PlaneGeometry(W, SEG, NX, NZ);
  geo.rotateX(-Math.PI / 2);
  const pos = geo.attributes.position;
  const colors = new Float32Array(pos.count * 3);
  const uvs = geo.attributes.uv;
  for (let i = 0; i < pos.count; i++) {
    const x = pos.getX(i), z = pos.getZ(i);
    const h = terrainH(x, zOff + z);
    pos.setY(i, h);
    const slope = Math.abs(terrainH(x + 2.2, zOff + z) - h) / 2.2;
    if (h > 47 && slope < 0.85) tmpC.copy(cSnow);
    else if (h < 1.1) tmpC.copy(cSand);
    else if (h < 7 && slope < 0.55) tmpC.copy(cGrass).lerp(cSand, smooth(4.5, 7, h));
    else if (h < 20 && slope < 0.7) tmpC.copy(cMoss).lerp(cRock, smooth(9, 20, h));
    else tmpC.copy(cRock);
    const shade = 0.86 + 0.14 * Math.sin(x * 1.7 + z * 2.3);
    colors.set([tmpC.r * shade, tmpC.g * shade, tmpC.b * shade], i * 3);
    uvs.setXY(i, x * 0.09, (zOff + z) * 0.09);
  }
  geo.setAttribute('color', new THREE.BufferAttribute(colors, 3));
  geo.computeVertexNormals();
  const terrain = new THREE.Mesh(geo, terrainMat);
  terrain.receiveShadow = true;
  g.add(terrain);

  // instanced pines on banks/slopes
  const TREES = 150;
  const trunks = new THREE.InstancedMesh(trunkGeo, trunkMat, TREES);
  const layers = [0, 1, 2].map(() => new THREE.InstancedMesh(coneGeo, folMat, TREES));
  const m4 = new THREE.Matrix4(), q = new THREE.Quaternion(), e = new THREE.Euler(),
    sc = new THREE.Vector3(), pv = new THREE.Vector3();
  let placed = 0, guard = 0;
  while (placed < TREES && guard++ < TREES * 30) {
    const x = (rnd() - .5) * 230, z = (rnd() - .5) * SEG;
    const h = terrainH(x, zOff + z);
    const slope = Math.abs(terrainH(x + 2, zOff + z) - h);
    if (h < 1.6 || h > 34 || slope > 2.6) continue;
    const s = 0.8 + rnd() * 1.5;
    e.set((rnd() - .5) * .07, rnd() * Math.PI * 2, (rnd() - .5) * .07); q.setFromEuler(e);
    pv.set(x, h + 1.2 * s, z); sc.set(s, s, s);
    m4.compose(pv, q, sc); trunks.setMatrixAt(placed, m4);
    const layerSpec: [number, number, number][] = [[2.05, 3.4, 3.1], [1.55, 2.9, 4.9], [1.0, 2.4, 6.5]];
    layers.forEach((layer, li) => {
      const [r, hh, yy] = layerSpec[li];
      pv.set(x, h + yy * s, z); sc.set(r * s, hh * s, r * s);
      m4.compose(pv, q, sc); layer.setMatrixAt(placed, m4);
    });
    placed++;
  }
  trunks.count = placed; layers.forEach(l => { l.count = placed; l.castShadow = true; g.add(l); });
  trunks.castShadow = true; g.add(trunks);

  // grass tufts near river banks
  const GRASS = 330;
  const grass = new THREE.InstancedMesh(grassGeo, grassMat, GRASS);
  let gp = 0; guard = 0;
  while (gp < GRASS && guard++ < GRASS * 24) {
    const z = (rnd() - .5) * SEG;
    const x = riverCenter(zOff + z) + (rnd() < .5 ? -1 : 1) * (13 + rnd() * 17);
    const h = terrainH(x, zOff + z);
    if (h < 0.4 || h > 8) continue;
    e.set(0, rnd() * Math.PI, 0); q.setFromEuler(e);
    const s = 0.8 + rnd() * 1.6;
    pv.set(x, h - 0.05, z); sc.set(s, s, s);
    m4.compose(pv, q, sc); grass.setMatrixAt(gp++, m4);
  }
  grass.count = gp; grass.name = 'grass'; g.add(grass);

  // boulders
  const boulders = new THREE.InstancedMesh(boulderGeo, boulderMat, 28);
  for (let i = 0; i < 28; i++) {
    const z = (rnd() - .5) * SEG;
    const x = riverCenter(zOff + z) + (rnd() - .5) * 90;
    const h = terrainH(x, zOff + z);
    const s = 0.5 + rnd() * 2.6;
    e.set(rnd() * 3, rnd() * 3, rnd() * 3); q.setFromEuler(e);
    pv.set(x, h + s * 0.25, z); sc.set(s, s * (0.7 + rnd() * .5), s);
    m4.compose(pv, q, sc); boulders.setMatrixAt(i, m4);
  }
  boulders.castShadow = true; boulders.receiveShadow = true; g.add(boulders);
  return g;
}
const segments: THREE.Group[] = [];
for (let i = 0; i < NSEG; i++) {
  const s = makeSegment(i);
  s.position.z = SEG / 2 - i * SEG;
  scene.add(s); segments.push(s);
}

// ============================ river (planar reflection + animated normals) ============================
const reflector = new Reflector(new THREE.PlaneGeometry(52, 980), {
  clipBias: 0.003, textureWidth: 1024, textureHeight: 1024, color: 0x9db3a8,
});
reflector.rotation.x = -Math.PI / 2; reflector.position.set(0, 0.02, -420); scene.add(reflector);
const waterN = waterNormal(); waterN.repeat.set(3, 60);
const waterMat = new THREE.MeshStandardMaterial({
  color: 0x1d6f74, transparent: true, opacity: 0.52, roughness: 0.07, metalness: 0.05,
  normalMap: waterN, normalScale: new THREE.Vector2(0.55, 0.55), envMapIntensity: 1.7,
});
const water = new THREE.Mesh(new THREE.PlaneGeometry(52, 980), waterMat);
water.rotation.x = -Math.PI / 2; water.position.set(0, 0.07, -420); scene.add(water);

// ============================ clouds / fog banks / particles ============================
const cloudTex = cloudSprite();
const clouds: THREE.Sprite[] = [];
for (let i = 0; i < 72; i++) {
  const sp = new THREE.Sprite(new THREE.SpriteMaterial({
    map: cloudTex, transparent: true, depthWrite: false,
    opacity: 0.32 + Math.random() * 0.4,
    color: Math.random() < .4 ? 0xffd9bd : 0xffffff,
  }));
  const side = Math.random() < .5 ? -1 : 1;
  sp.position.set(side * (35 + Math.random() * 150), 34 + Math.random() * 70, 40 - Math.random() * 760);
  sp.scale.set(70 + Math.random() * 130, 26 + Math.random() * 42, 1);
  sp.name = 'cloud';
  scene.add(sp); clouds.push(sp);
}
// low mist banks over the river (volumetric-fog feel)
const mists: THREE.Sprite[] = [];
for (let i = 0; i < 34; i++) {
  const sp = new THREE.Sprite(new THREE.SpriteMaterial({
    map: cloudTex, transparent: true, depthWrite: false, opacity: 0.16 + Math.random() * 0.14, color: 0xffe4c8,
  }));
  sp.position.set((Math.random() - .5) * 40, 3 + Math.random() * 7, 20 - Math.random() * 700);
  sp.scale.set(46 + Math.random() * 50, 9 + Math.random() * 10, 1);
  scene.add(sp); mists.push(sp);
}
// drifting pollen/dust motes around the plane
const MOTES = 900, motePos = new Float32Array(MOTES * 3);
for (let i = 0; i < MOTES; i++) motePos.set([(Math.random() - .5) * 90, 2 + Math.random() * 46, 16 - Math.random() * 190], i * 3);
const moteGeo = new THREE.BufferGeometry();
moteGeo.setAttribute('position', new THREE.BufferAttribute(motePos, 3));
const motes = new THREE.Points(moteGeo, new THREE.PointsMaterial({
  color: 0xffe2b0, size: .14, transparent: true, opacity: .5,
  blending: THREE.AdditiveBlending, depthWrite: false,
}));
scene.add(motes);

// ============================ planes ============================
const PAINTS = [0xd90429, 0x0066ff, 0xff7a00, 0x12c95e, 0xb26bff, 0xf2f4f8, 0xffd60a, 0x0e7490];
const player: PlaneRig = buildPlane(PAINTS[0], 1);
scene.add(player.group);
console.info(`[SkyRift] hero plane triangles: ${player.tris.toLocaleString()}`);
const rivals: { rig: PlaneRig; x: number; y: number; z: number; ph: number }[] = [];
for (const [c, x, y, z] of [[0x0066ff, -17, 21, -64], [0xffd60a, 19, 25, -118]] as const) {
  const rig = buildPlane(c, 0.22);
  scene.add(rig.group);
  rivals.push({ rig, x, y, z, ph: Math.random() * 9 });
}
console.info(`[SkyRift] rival plane triangles: ${rivals[0].rig.tris.toLocaleString()} (LOD 0.22)`);

// ============================ rings + floating rocks ============================
interface Ring { group: THREE.Group; x: number; y: number; z: number; passed: boolean; mat: THREE.MeshStandardMaterial; }
const rings: Ring[] = [];
const ringGeo = new THREE.TorusGeometry(5.4, 0.34, 24, 96);
const ringInnerGeo = new THREE.TorusGeometry(4.9, 0.1, 14, 80);
for (let i = 0; i < 7; i++) {
  const mat = new THREE.MeshStandardMaterial({
    color: 0x201404, emissive: 0xffb300, emissiveIntensity: 2.6, roughness: .3, metalness: .4,
  });
  const group = new THREE.Group();
  const outer = new THREE.Mesh(ringGeo, mat); outer.castShadow = true; group.add(outer);
  group.add(new THREE.Mesh(ringInnerGeo, new THREE.MeshBasicMaterial({ color: 0xfff3b6, toneMapped: false })));
  for (let b = 0; b < 8; b++) { // beacon bulbs around ring
    const a = (b / 8) * Math.PI * 2;
    const bulb = new THREE.Mesh(new THREE.SphereGeometry(0.24, 18, 14),
      new THREE.MeshBasicMaterial({ color: 0xffcf5e, toneMapped: false }));
    bulb.position.set(Math.cos(a) * 5.4, Math.sin(a) * 5.4, 0); group.add(bulb);
  }
  scene.add(group);
  rings.push({ group, x: 0, y: 16, z: -170 - i * 98, passed: false, mat });
}
function placeRing(r: Ring, z: number) {
  r.z = z; r.x = (Math.random() - .5) * 34; r.y = 9 + Math.random() * 22; r.passed = false;
  r.mat.emissive.set(0xffb300);
}
rings.forEach(r => placeRing(r, r.z));

interface Rock { mesh: THREE.Mesh; x: number; y: number; z: number; r: number; passed: boolean; spin: number; }
const rocks: Rock[] = [];
for (let i = 0; i < 15; i++) {
  const geo = new THREE.IcosahedronGeometry(1, 4);
  const pos = geo.attributes.position, v = new THREE.Vector3();
  const s1 = Math.random() * 9, s2 = Math.random() * 9;
  for (let j = 0; j < pos.count; j++) {
    v.fromBufferAttribute(pos, j);
    const n = 1 + 0.3 * Math.sin(v.x * 4.2 + s1) * Math.cos(v.y * 3.6 + s2)
      + 0.16 * Math.sin(v.z * 7.1 - s1);
    v.multiplyScalar(n); pos.setXYZ(j, v.x, v.y * 1.18, v.z);
  }
  geo.computeVertexNormals();
  const mesh = new THREE.Mesh(geo, boulderMat);
  mesh.castShadow = true;
  const r = 2.1 + Math.random() * 2.3;
  mesh.scale.setScalar(r);
  scene.add(mesh);
  rocks.push({ mesh, x: (Math.random() - .5) * 44, y: 7 + Math.random() * 26, z: -130 - i * 52, r, passed: false, spin: (Math.random() - .5) * .5 });
}
console.info(`[SkyRift] floating rock triangles: ${(rocks[0].mesh.geometry.attributes.position.count / 3).toLocaleString()} each`);

// ============================ post-processing ============================
const composer = new EffectComposer(renderer);
composer.addPass(new RenderPass(scene, camera));
const bloom = new UnrealBloomPass(new THREE.Vector2(innerWidth, innerHeight), 0.42, 0.55, 0.85);
composer.addPass(bloom);
const gradePass = new ShaderPass({
  uniforms: { tDiffuse: { value: null }, uTime: { value: 0 }, uSpeed: { value: 0 } },
  vertexShader: 'varying vec2 vUv; void main(){ vUv=uv; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.0); }',
  fragmentShader: `
    uniform sampler2D tDiffuse; uniform float uTime; uniform float uSpeed; varying vec2 vUv;
    void main(){
      vec2 c = vUv - 0.5; float r2 = dot(c,c);
      vec2 dir = c * (0.0028 + uSpeed*0.009);
      vec3 col;
      col.r = texture2D(tDiffuse, vUv + dir).r;
      col.g = texture2D(tDiffuse, vUv).g;
      col.b = texture2D(tDiffuse, vUv - dir).b;
      if (uSpeed > 0.02) {
        vec3 acc = col;
        for (int i = 1; i <= 4; i++) acc += texture2D(tDiffuse, vUv - c * uSpeed * 0.014 * float(i)).rgb;
        col = acc / 5.0;
      }
      col = mix(col, col * vec3(1.07, 1.0, 0.9), 0.5);          // warm golden grade
      col += vec3(0.03, 0.016, 0.0) * (1.0 - smoothstep(0.0, 0.6, length(col)));
      col *= 1.0 - r2 * 0.72;                                     // vignette
      float grain = fract(sin(dot(vUv * (uTime+13.0), vec2(12.9898,78.233))) * 43758.5453);
      col += (grain - 0.5) * 0.012;
      gl_FragColor = vec4(col, 1.0);
    }`,
});
composer.addPass(gradePass);
const smaa = new SMAAPass();
composer.addPass(smaa);
composer.addPass(new OutputPass());

// ============================ quality scaling ============================
const isMobile = matchMedia('(pointer: coarse)').matches;
let pixelRatio = Math.min(devicePixelRatio || 1, isMobile ? 1.5 : 1.75);
let qualityTier = 2;
const _qp = new URLSearchParams(location.search);
if (_qp.has('q')) qualityTier = Math.max(0, Math.min(2, +_qp.get('q')!));
if (_qp.has('pr')) pixelRatio = Math.max(0.35, +_qp.get('pr')!);
function applySize() {
  renderer.setPixelRatio(pixelRatio);
  renderer.setSize(innerWidth, innerHeight);
  composer.setPixelRatio(pixelRatio);
  composer.setSize(innerWidth, innerHeight);
  camera.aspect = innerWidth / innerHeight; camera.updateProjectionMatrix();
}
function applyTier() {
  reflector.visible = qualityTier >= 1;
  waterMat.opacity = qualityTier >= 1 ? 0.52 : 0.88;
  bloom.enabled = qualityTier >= 1;
  bloom.strength = qualityTier === 2 ? 0.34 : 0.27;
  smaa.enabled = qualityTier >= 1;
  renderer.shadowMap.enabled = qualityTier >= 1;
  sun.castShadow = qualityTier >= 1;
  motes.visible = qualityTier >= 1;
  clouds.forEach((c, i) => c.visible = qualityTier === 2 || i % 2 === 0);
  scene.traverse(o => {
    if (o.name === 'grass') o.visible = qualityTier >= 1;
    if (o instanceof THREE.Mesh && o.material) (o.material as THREE.Material).needsUpdate = true;
  });
}
applySize(); applyTier();
addEventListener('resize', applySize);

// ============================ game state / input ============================
const $ = (id: string) => document.getElementById(id)!;
const shot = new URLSearchParams(location.search).has('shot');
let state: 'menu' | 'race' | 'pause' | 'over' = 'menu';
let speed = 30, px = 0, py = 16, vx = 0, vy = 0, roll = 0, pitch = 0;
let score = 0, combo = 1, hull = 3, boost = 1, distance = 0, invuln = 0, camMode = 0;
let menuAngle = 0, shake = 0, best = +(localStorage.getItem('sr-best') || 0);
const keys = new Set<string>();
addEventListener('keydown', e => {
  keys.add(e.code);
  if (e.code === 'KeyP' || e.code === 'Escape') togglePause();
  if (e.code === 'KeyC') camMode = (camMode + 1) % 3;
  if (['ArrowUp', 'ArrowDown', 'Space'].includes(e.code)) e.preventDefault();
});
addEventListener('keyup', e => keys.delete(e.code));
let drag: { x: number; y: number } | null = null;
canvas.addEventListener('pointerdown', e => { drag = { x: e.clientX, y: e.clientY }; });
addEventListener('pointermove', e => {
  if (drag && state === 'race') {
    vx += (e.clientX - drag.x) * 0.09;
    vy -= (e.clientY - drag.y) * 0.09;
    drag = { x: e.clientX, y: e.clientY };
  }
});
addEventListener('pointerup', () => drag = null);
const touchState: Record<string, boolean> = {};
for (const [id, k] of [['t-left', 'left'], ['t-right', 'right'], ['t-up', 'up'], ['t-down', 'down'], ['t-boost', 'boost']] as const) {
  const el = $(id);
  el.addEventListener('pointerdown', e => { e.preventDefault(); touchState[k] = true; });
  el.addEventListener('pointerup', () => touchState[k] = false);
  el.addEventListener('pointerleave', () => touchState[k] = false);
}
const paintsEl = $('paints');
PAINTS.forEach((c, i) => {
  const b = document.createElement('button');
  b.className = 'paint' + (i === 0 ? ' sel' : '');
  b.style.background = `radial-gradient(circle at 32% 30%, #ffffff88, transparent 42%), #${c.toString(16).padStart(6, '0')}`;
  b.onclick = () => {
    player.paint.color.set(c);
    paintsEl.querySelectorAll('.paint').forEach((p, j) => p.classList.toggle('sel', j === i));
  };
  paintsEl.appendChild(b);
});
if (best) $('best').textContent = `BEST ${best.toLocaleString()}`;

let toastTimer = 0;
function toast(msg: string) {
  const t = $('toast'); t.textContent = msg; t.style.opacity = '1';
  clearTimeout(toastTimer); toastTimer = window.setTimeout(() => t.style.opacity = '0', 1150);
}
function startRace() {
  state = 'race'; speed = 34; px = 0; py = 16; vx = vy = 0;
  score = 0; combo = 1; hull = 3; boost = 1; distance = 0; invuln = 0;
  rings.forEach((r, i) => placeRing(r, -170 - i * 98));
  rocks.forEach((r, i) => { r.z = -140 - i * 52; r.passed = false; });
  $('menu').classList.add('hidden'); $('gameover').classList.add('hidden');
  $('hud').classList.remove('hidden');
  if (isMobile) $('touch').classList.remove('hidden');
  toast('GO!');
}
function gameOver() {
  state = 'over';
  best = Math.max(best, Math.floor(score)); localStorage.setItem('sr-best', String(best));
  $('final-stats').innerHTML = `Score <b>${Math.floor(score).toLocaleString()}</b> · Distance <b>${(distance / 1000).toFixed(2)} km</b><br/>Best <b>${best.toLocaleString()}</b>`;
  $('gameover').classList.remove('hidden');
  $('touch').classList.add('hidden');
}
function togglePause() {
  if (state === 'race') { state = 'pause'; toast('PAUSED — P to resume'); }
  else if (state === 'pause') { state = 'race'; toast('GO!'); }
}
$('start').onclick = startRace;
$('restart').onclick = startRace;
$('pause-btn').onclick = togglePause;

// engine + wind audio (synthesized, starts on user gesture)
let audio: { ctx: AudioContext; osc: OscillatorNode; osc2: OscillatorNode; gain: GainNode; windGain: GainNode } | null = null;
function ensureAudio() {
  if (audio) return;
  try {
    const ctx = new AudioContext();
    const osc = ctx.createOscillator(); osc.type = 'sawtooth';
    const osc2 = ctx.createOscillator(); osc2.type = 'triangle';
    const filter = ctx.createBiquadFilter(); filter.type = 'lowpass'; filter.frequency.value = 700;
    const gain = ctx.createGain(); gain.gain.value = 0;
    osc.connect(filter); osc2.connect(filter); filter.connect(gain); gain.connect(ctx.destination);
    osc.start(); osc2.start();
    const buf = ctx.createBuffer(1, ctx.sampleRate * 2, ctx.sampleRate);
    const d = buf.getChannelData(0);
    for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1;
    const wind = ctx.createBufferSource(); wind.buffer = buf; wind.loop = true;
    const wf = ctx.createBiquadFilter(); wf.type = 'bandpass'; wf.frequency.value = 620; wf.Q.value = 0.55;
    const windGain = ctx.createGain(); windGain.gain.value = 0;
    wind.connect(wf); wf.connect(windGain); windGain.connect(ctx.destination);
    wind.start();
    audio = { ctx, osc, osc2, gain, windGain };
  } catch { /* no audio */ }
}
$('start').addEventListener('click', ensureAudio);
$('restart').addEventListener('click', ensureAudio);

// ============================ main loop ============================
let lastT = performance.now();
let fpsEMA = 60, adaptTimer = 0, elapsed = 0;
const camPos = new THREE.Vector3(11, 19, 12), camTarget = new THREE.Vector3();
function animate() {
  requestAnimationFrame(animate);
  const nowT = performance.now(); const dt = Math.min((nowT - lastT) / 1000, 0.05); lastT = nowT;
  elapsed += dt;
  const racing = state === 'race';
  const up = keys.has('KeyW') || keys.has('ArrowUp') || touchState.up;
  const down = keys.has('KeyS') || keys.has('ArrowDown') || touchState.down;
  const left = keys.has('KeyA') || keys.has('ArrowLeft') || touchState.left;
  const right = keys.has('KeyD') || keys.has('ArrowRight') || touchState.right;
  const brake = keys.has('Space');
  const wantBoost = (keys.has('ShiftLeft') || keys.has('ShiftRight') || touchState.boost) && boost > 0.02;

  if (racing) {
    const target = brake ? 21 : wantBoost ? 60 : 36;
    speed += (target - speed) * Math.min(1, dt * (wantBoost ? 1.15 : 0.8));
    if (wantBoost) boost = Math.max(0, boost - dt * 0.3);
    else boost = Math.min(1, boost + dt * 0.05);
    vx += ((right ? 1 : 0) - (left ? 1 : 0)) * 34 * dt;
    vy += ((up ? 1 : 0) - (down ? 1 : 0)) * 30 * dt;
    vx *= Math.pow(0.12, dt); vy *= Math.pow(0.12, dt);
    px = THREE.MathUtils.clamp(px + vx * dt, -27, 27);
    py = THREE.MathUtils.clamp(py + vy * dt, 3.6, 38);
    if (py <= 3.65 && vy < -4) { shake = Math.max(shake, .5); toast('TOO LOW!'); }
    distance += speed * dt;
    score += speed * dt * 2.1 * combo;
    invuln = Math.max(0, invuln - dt);
  } else if (state === 'menu') {
    speed = THREE.MathUtils.lerp(speed, 26, dt);
    px = Math.sin(elapsed * 0.32) * 7; py = 16 + Math.sin(elapsed * 0.5) * 2.4;
    vx = Math.cos(elapsed * 0.32) * 7; vy = Math.cos(elapsed * 0.5) * 2.4;
  } else {
    speed = THREE.MathUtils.lerp(speed, state === 'over' ? 8 : 0, dt * 1.6);
    if (state === 'over') py = Math.max(2.2, py - dt * 3.2);
  }

  // world streams past the plane
  const move = speed * dt;
  for (const s of segments) {
    s.position.z += move;
    if (s.position.z - SEG / 2 > SEG) s.position.z -= PERIOD;
  }
  waterN.offset.y -= move * 0.004 + dt * 0.012; // animated river flow
  for (const c of clouds) { c.position.z += move * 0.92; if (c.position.z > 70) c.position.z -= 780; }
  for (const m of mists) { m.position.z += move; if (m.position.z > 50) m.position.z -= 720; }
  if (motes.visible) {
    const p = moteGeo.attributes.position.array as Float32Array;
    for (let i = 0; i < MOTES; i++) {
      p[i * 3 + 2] += move;
      p[i * 3 + 1] += Math.sin(elapsed * 2 + i) * dt * 0.7;
      if (p[i * 3 + 2] > 18) p[i * 3 + 2] -= 195;
    }
    moteGeo.attributes.position.needsUpdate = true;
  }

  // rings
  for (const r of rings) {
    r.z += move;
    r.group.position.set(r.x, r.y + Math.sin(elapsed * 1.3 + r.z * 0.02) * 0.5, r.z);
    r.group.rotation.z += dt * 0.55;
    if (racing && !r.passed && r.z > 0) {
      r.passed = true;
      const dist = Math.hypot(px - r.x, py - r.y);
      if (dist < 2.3) {
        combo = Math.min(9, combo + 1);
        const bonus = 500 * combo; score += bonus; boost = Math.min(1, boost + .3);
        r.mat.emissive.set(0x33ff88); toast(`BULLSEYE +${bonus}  ×${combo}`);
      } else if (dist < 5.4) {
        combo = Math.min(9, combo + 1);
        const bonus = 250 * combo; score += bonus; boost = Math.min(1, boost + .16);
        r.mat.emissive.set(0x33ff88); toast(`RING +${bonus}  ×${combo}`);
      } else {
        combo = 1; r.mat.emissive.set(0xff3355); toast('MISSED RING');
      }
    }
    if (r.z > 42) placeRing(r, r.z - 7 * 98 - Math.random() * 40);
  }
  // floating rocks
  for (const r of rocks) {
    r.z += move;
    r.mesh.position.set(r.x, r.y + Math.sin(elapsed * 0.8 + r.z * 0.05) * 0.7, r.z);
    r.mesh.rotation.y += dt * r.spin; r.mesh.rotation.x += dt * r.spin * 0.6;
    if (racing && !r.passed && r.z > 1) {
      r.passed = true;
      const dist = Math.hypot(px - r.x, py - r.y);
      if (dist > r.r + 1.1 && dist < r.r + 4.6 && speed > 30) {
        combo = Math.min(9, combo + 1);
        const bonus = 200 * combo; score += bonus;
        toast(`NEAR MISS +${bonus}  ×${combo}`);
      }
    }
    if (racing && invuln <= 0 && Math.abs(r.z) < r.r + 1.2
      && Math.hypot(px - r.x, py - r.y) < r.r + 0.9) {
      hull--; invuln = 1.7; combo = 1; shake = 1; speed *= 0.55;
      toast(hull > 0 ? `ROCK HIT! HULL ${'♥'.repeat(hull)}` : 'GOING DOWN');
      if (hull <= 0) gameOver();
    }
    if (r.z > 36) {
      r.z -= 15 * 52 + Math.random() * 60;
      r.x = (Math.random() - .5) * 44; r.y = 7 + Math.random() * 26; r.passed = false;
    }
  }

  // player pose: bank/pitch from velocity, control surfaces, prop blur spin
  const targetRoll = THREE.MathUtils.clamp(-vx * 0.045, -1.05, 1.05);
  const targetPitch = THREE.MathUtils.clamp(vy * 0.028, -0.5, 0.5);
  roll += (targetRoll - roll) * Math.min(1, dt * 5.5);
  pitch += (targetPitch - pitch) * Math.min(1, dt * 5.5);
  player.group.position.set(px, py + Math.sin(elapsed * 2.1) * 0.07, 0);
  player.group.rotation.set(-pitch, -vx * 0.006, roll);
  player.group.visible = invuln <= 0 || Math.sin(elapsed * 26) > -0.2;
  player.prop.rotation.z -= dt * (14 + speed * 1.15);
  player.aileronR.rotation.x = roll * 0.5; player.aileronL.rotation.x = -roll * 0.5;
  player.elevator.rotation.x = pitch * 0.7; player.rudder.rotation.y = -roll * 0.4;
  for (const rv of rivals) {
    rv.rig.group.position.set(rv.x + Math.sin(elapsed * .4 + rv.ph) * 2.4,
      rv.y + Math.sin(elapsed * .7 + rv.ph) * 1.6, rv.z + Math.sin(elapsed * .23 + rv.ph) * 7);
    rv.rig.group.rotation.z = Math.cos(elapsed * .4 + rv.ph) * .3;
    rv.rig.prop.rotation.z -= dt * 52;
  }

  // camera
  shake = Math.max(0, shake - dt * 2.4);
  const shX = (Math.random() - .5) * shake * .6, shY = (Math.random() - .5) * shake * .45;
  if (state === 'menu' && !shot) {
    menuAngle += dt * 0.26;
    camPos.set(px + Math.sin(menuAngle) * 13.5, py + 2.6 + Math.sin(elapsed * .5) * .8, Math.cos(menuAngle) * 13.5);
    camera.position.lerp(camPos, Math.min(1, dt * 3));
    camera.lookAt(px - 5.5, py + 0.4, 0); // plane framed right of menu card
    camera.fov = THREE.MathUtils.lerp(camera.fov, 54, dt * 3);
  } else {
    const modes: [number, number, number][] = [[0, 3.4, 12.5], [0, 1.7, 8.2], [0, 7.5, 19]];
    const [mx, my, mz] = shot ? [8.6, 2.2, 10.5] : modes[camMode];
    camPos.set(px * 0.74 + mx, py + my, mz);
    camera.position.lerp(camPos, Math.min(1, dt * (shot ? 10 : 4.4)));
    camera.position.x += shX; camera.position.y += shY;
    camTarget.set(px * 0.92, py + 0.6, shot ? -4 : -22);
    camera.lookAt(camTarget);
    const targetFov = 62 + ((speed - 21) / 39) * 14 + (wantBoost ? 4 : 0);
    camera.fov = THREE.MathUtils.lerp(camera.fov, targetFov, dt * 3.2);
  }
  camera.updateProjectionMatrix();
  gradePass.uniforms.uTime.value = elapsed;
  gradePass.uniforms.uSpeed.value = racing ? THREE.MathUtils.clamp((speed - 34) / 34, 0, 1) : 0;

  if (audio) {
    const rpm = 46 + speed * 1.9 + (wantBoost ? 22 : 0);
    audio.osc.frequency.value = rpm; audio.osc2.frequency.value = rpm * 2.02;
    audio.gain.gain.value = racing || state === 'menu' ? 0.02 + speed / 60 * 0.035 : 0.008;
    audio.windGain.gain.value = racing ? (speed / 60) * 0.055 : 0.012;
  }
  if (racing || state === 'pause') {
    $('score').textContent = Math.floor(score).toLocaleString();
    $('combo').textContent = '×' + combo;
    $('hull').textContent = '♥'.repeat(Math.max(0, hull)) + '♡'.repeat(3 - Math.max(0, hull));
    $('alt').textContent = `${Math.round(py * 3)} m`;
    $('speed').textContent = String(Math.round(speed * 3.6));
    ($('nitro') as HTMLElement).style.width = (boost * 100).toFixed(1) + '%';
  }

  // adaptive quality: dynamic resolution first, then tier drops — target 60fps
  if (dt > 0) fpsEMA = fpsEMA * 0.96 + (1 / dt) * 0.04;
  adaptTimer += dt;
  if (adaptTimer > 1.6 && !shot) {
    adaptTimer = 0;
    const maxPR = Math.min(devicePixelRatio || 1, isMobile ? 1.5 : 1.75);
    if (fpsEMA < 47 && pixelRatio > 0.62) { pixelRatio = Math.max(0.62, pixelRatio - 0.18); applySize(); }
    else if (fpsEMA < 40 && qualityTier > 0) { qualityTier--; applyTier(); }
    else if (fpsEMA > 58 && pixelRatio < maxPR) { pixelRatio = Math.min(maxPR, pixelRatio + 0.12); applySize(); }
    else if (fpsEMA > 59 && qualityTier < 2 && pixelRatio >= maxPR - 0.01) { qualityTier++; applyTier(); }
  }
  $('fps').textContent = `${Math.round(fpsEMA)} · ${['SMOOTH', 'HIGH', 'ULTRA'][qualityTier]}`;

  composer.render();
}
animate();
$('loading').style.display = 'none';
if (shot) { startRace(); speed = 44; px = 3; py = 15; }
(window as unknown as { __sr: object }).__sr = { renderer, scene, camera, player, rivals, rings, rocks };
