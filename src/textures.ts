import * as THREE from 'three';

// Procedural PBR maps (canvas): canyon rock albedo/normal/roughness,
// alpha-cut pine foliage + grass, soft cloud puff, glow sprite.
// Blender pipeline bakes equivalents from the high-poly scene
// (blender/build_assets.py); runtime procedural maps keep download tiny.

function canvas(w: number, h: number) {
  const c = document.createElement('canvas'); c.width = w; c.height = h;
  return [c, c.getContext('2d')!] as const;
}
function tex(c: HTMLCanvasElement, srgb = true) {
  const t = new THREE.CanvasTexture(c);
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.anisotropy = 8;
  if (srgb) t.colorSpace = THREE.SRGBColorSpace;
  return t;
}
let seed = 13;
function rnd() { seed = (seed * 16807) % 2147483647; return (seed - 1) / 2147483646; }

// value-noise heightfield shared by albedo/normal/roughness so they agree
function noiseField(S: number, octaves: number[]): Float32Array {
  const out = new Float32Array(S * S);
  for (const cells of octaves) {
    const grid = new Float32Array((cells + 1) * (cells + 1));
    for (let i = 0; i < grid.length; i++) grid[i] = rnd();
    const amp = 1 / cells;
    for (let y = 0; y < S; y++) for (let x = 0; x < S; x++) {
      const gx = (x / S) * cells, gy = (y / S) * cells;
      const x0 = Math.floor(gx) % cells, y0 = Math.floor(gy) % cells;
      const fx = gx - Math.floor(gx), fy = gy - Math.floor(gy);
      const sx = fx * fx * (3 - 2 * fx), sy = fy * fy * (3 - 2 * fy);
      const v = (grid[y0 * (cells + 1) + x0] * (1 - sx) + grid[y0 * (cells + 1) + x0 + 1] * sx) * (1 - sy)
        + (grid[(y0 + 1) * (cells + 1) + x0] * (1 - sx) + grid[(y0 + 1) * (cells + 1) + x0 + 1] * sx) * sy;
      out[y * S + x] += v * amp * cells * 0.32;
    }
  }
  return out;
}

export interface RockMaps { map: THREE.Texture; normalMap: THREE.Texture; roughnessMap: THREE.Texture; }
export function rockMaps(): RockMaps {
  const S = 1024;
  const h = noiseField(S, [4, 8, 16, 32, 64, 128]);
  const [c, x] = canvas(S, S); const img = x.createImageData(S, S);
  const [cn, xn] = canvas(S, S); const imgn = xn.createImageData(S, S);
  const [cr, xr] = canvas(S, S); const imgr = xr.createImageData(S, S);
  for (let j = 0; j < S; j++) for (let i = 0; i < S; i++) {
    const k = j * S + i, v = h[k];
    // strata bands + noise -> warm sandstone / rust / shadow rock
    const band = 0.5 + 0.5 * Math.sin((j / S) * 46 + v * 9);
    const t = Math.min(1, Math.max(0, v * 0.85 + band * 0.3));
    img.data[k * 4] = 92 + t * 128;
    img.data[k * 4 + 1] = 58 + t * 78;
    img.data[k * 4 + 2] = 40 + t * 52;
    img.data[k * 4 + 3] = 255;
    const dx = (h[j * S + ((i + 1) % S)] - h[j * S + ((i - 1 + S) % S)]) * 2.6;
    const dy = (h[((j + 1) % S) * S + i] - h[((j - 1 + S) % S) * S + i]) * 2.6;
    const inv = 1 / Math.hypot(dx, dy, 1);
    imgn.data[k * 4] = (-dx * inv * 0.5 + 0.5) * 255;
    imgn.data[k * 4 + 1] = (-dy * inv * 0.5 + 0.5) * 255;
    imgn.data[k * 4 + 2] = inv * 255;
    imgn.data[k * 4 + 3] = 255;
    const rough = 205 + v * 45;
    imgr.data[k * 4] = imgr.data[k * 4 + 1] = imgr.data[k * 4 + 2] = rough;
    imgr.data[k * 4 + 3] = 255;
  }
  x.putImageData(img, 0, 0); xn.putImageData(imgn, 0, 0); xr.putImageData(imgr, 0, 0);
  return { map: tex(c), normalMap: tex(cn, false), roughnessMap: tex(cr, false) };
}

export function waterNormal(): THREE.Texture {
  const S = 512;
  const h = noiseField(S, [6, 12, 24, 48, 96]);
  const [c, x] = canvas(S, S); const img = x.createImageData(S, S);
  for (let j = 0; j < S; j++) for (let i = 0; i < S; i++) {
    const k = j * S + i;
    const dx = (h[j * S + ((i + 1) % S)] - h[j * S + ((i - 1 + S) % S)]) * 1.15;
    const dy = (h[((j + 1) % S) * S + i] - h[((j - 1 + S) % S) * S + i]) * 1.15;
    const inv = 1 / Math.hypot(dx, dy, 1);
    img.data[k * 4] = (-dx * inv * 0.5 + 0.5) * 255;
    img.data[k * 4 + 1] = (-dy * inv * 0.5 + 0.5) * 255;
    img.data[k * 4 + 2] = inv * 255; img.data[k * 4 + 3] = 255;
  }
  x.putImageData(img, 0, 0);
  return tex(c, false);
}

// alpha-cut pine branch texture (needles) for instanced foliage cones
export function foliageTexture(): THREE.Texture {
  const S = 512;
  const [c, x] = canvas(S, S);
  x.clearRect(0, 0, S, S);
  for (let i = 0; i < 5200; i++) {
    const px = rnd() * S, py = rnd() * S, len = 9 + rnd() * 26;
    const a = Math.PI / 2 + (rnd() - .5) * 1.5; // needles droop downward
    const g = 52 + rnd() * 95;
    x.strokeStyle = `rgba(${g * 0.34 | 0},${g | 0},${g * 0.42 | 0},${0.75 + rnd() * 0.25})`;
    x.lineWidth = 1.6 + rnd() * 1.8;
    x.beginPath(); x.moveTo(px, py);
    x.lineTo(px + Math.cos(a) * len, py + Math.sin(a) * len); x.stroke();
  }
  const t = tex(c); return t;
}

export function grassTexture(): THREE.Texture {
  const S = 256;
  const [c, x] = canvas(S, S);
  x.clearRect(0, 0, S, S);
  for (let i = 0; i < 340; i++) {
    const px = S * 0.5 + (rnd() - .5) * S * 0.72;
    const hgt = S * (0.42 + rnd() * 0.55), lean = (rnd() - .5) * 46;
    const g = 96 + rnd() * 105;
    x.strokeStyle = `rgba(${g * 0.52 | 0},${g | 0},${g * 0.3 | 0},0.95)`;
    x.lineWidth = 2.4 + rnd() * 2.2;
    x.beginPath(); x.moveTo(px, S);
    x.quadraticCurveTo(px + lean * 0.3, S - hgt * 0.6, px + lean, S - hgt); x.stroke();
  }
  return tex(c);
}

export function cloudSprite(): THREE.Texture {
  const S = 256;
  const [c, x] = canvas(S, S);
  for (let i = 0; i < 46; i++) {
    const px = S / 2 + (rnd() - .5) * S * 0.62;
    const py = S / 2 + (rnd() - .5) * S * 0.34;
    const r = 22 + rnd() * 54;
    const gr = x.createRadialGradient(px, py, 0, px, py, r);
    gr.addColorStop(0, 'rgba(255,250,244,0.20)');
    gr.addColorStop(0.62, 'rgba(255,240,228,0.10)');
    gr.addColorStop(1, 'rgba(255,240,228,0)');
    x.fillStyle = gr; x.beginPath(); x.arc(px, py, r, 0, 7); x.fill();
  }
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; return t;
}

export function glowSprite(color: string): THREE.Texture {
  const S = 128;
  const [c, x] = canvas(S, S);
  const gr = x.createRadialGradient(S / 2, S / 2, 0, S / 2, S / 2, S / 2);
  gr.addColorStop(0, color); gr.addColorStop(0.28, color + 'aa'); gr.addColorStop(1, color + '00');
  x.fillStyle = gr; x.fillRect(0, 0, S, S);
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; return t;
}
